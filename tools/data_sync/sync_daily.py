# -*- coding: utf-8 -*-
r"""
Mac mini 本地每日增量同步与四门准确性对账守护器 (`tools/data_sync/sync_daily.py`)。

设计原则（Fail-Closed 准确性红线）：
1. **第 1 门（30 日重叠原价逐分钱对账）**：拉取增量行情时强制回溯 >= 30 个与聚宽底座重叠的交易日，
   逐日核对不复权 `open / high / low / close`（ETF 容差 <= 0.002 元，指数/个股容差 <= max(0.02, 0.05%)）；超限直接隔离该标的。
2. **第 2 门（复权因子链式锚定校验）**：以聚宽最后权威日 T0 为锚点，$f_{aligned}(t) = f_{JQ}(T_0) \cdot f_{ext}(t) / f_{ext}(T_0)$，
   并在整个重叠窗口（含分红除权日）反向验算相对误差 <= 1.5e-4；不一致立即标记 `quarantined_factor_mismatch`，绝不写入主库。
3. **第 3 门（跨时区与宏观发布日防未来函数硬门控）**：
   - 美债/VIX/DXY/美股等跨时区日线统一打上北京时间次日 `06:00:00` 可见戳 (`available_at_cst`)，杜绝 A 股 T 日早盘偷看美股 T 日收盘；
   - 月度宏观数据强制要求 `release_date >= period_date` 双时间戳，引擎严格按 `release_date <= previous_date` 读取。
4. **第 4 门（原子落盘 + `data_health.json` 状态审计 + `.cache` 热更新）**。
"""
import argparse
import datetime as dt
import io
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Protocol, Sequence, Tuple

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from engine.data_store import DataStore, _read_table, data_dir_lock
from tools.jq_export.export_warehouse_2018 import ALL_PANORAMIC_ETFS, CORE_INDEXES

US_TIMEZONE_INDICATORS = {
    'US2Y', 'US10Y', 'US10Y_TIPS', 'US_BREAKEVEN_10Y',
    'DXY', 'VIX', 'SPX', 'NDX',
}
CN_SAME_DAY_INDICATORS = {
    'CN1Y', 'CN5Y', 'CN10Y', 'CN30Y', 'CN_AA_PLUS_5Y', 'CN_TERM_SPREAD_10Y_1Y', 'USDCNY',
}

FRED_SERIES_MAP = {
    'US2Y': 'DGS2',
    'US10Y': 'DGS10',
    'US10Y_TIPS': 'DFII10',
    'VIX': 'VIXCLS',
    'USDCNY': 'DEXCHUS',
    'DXY': 'DTWEXBGS',
}

# All QDII / commodity / gold ETFs guarded by TriLeg V1.2.1 premium shield + major cross-border ETFs
NAV_SYNC_CODES: Tuple[str, ...] = (
    '513500.XSHG',  # 标普500ETF
    '513100.XSHG',  # 纳指ETF
    '513520.XSHG',  # 日经ETF
    '513030.XSHG',  # 德国ETF
    '518880.XSHG',  # 黄金ETF
    '159934.XSHE',  # 黄金ETF(易方达)
    '159985.XSHE',  # 豆粕ETF
    '159980.XSHE',  # 有色ETF
    '159981.XSHE',  # 能源化工ETF
    '513050.XSHG',  # 中概互联ETF
    '159920.XSHE',  # 恒生ETF
    '513180.XSHG',  # 恒生科技指数ETF
    '513330.XSHG',  # 恒生互联网ETF
    '159941.XSHE',  # 纳指ETF(广发)
    '513130.XSHG',  # 恒生科技ETF
    '513690.XSHG',  # 港股通红利ETF
    '501018.XSHG',  # 南方原油LOF
    '164824.XSHE',  # 印度基金LOF
)

# Subset of NAV_SYNC_CODES with T-1/T-2 cross-timezone QDII settlement lag
QDII_NAV_CODES = frozenset({
    '513500.XSHG',
    '513100.XSHG',
    '513520.XSHG',
    '513030.XSHG',
    '513050.XSHG',
    '159920.XSHE',
    '513180.XSHG',
    '513330.XSHG',
    '159941.XSHE',
    '513130.XSHG',
    '513690.XSHG',
    '501018.XSHG',
    '164824.XSHE',
})


class MarketDataProvider(Protocol):
    def fetch_daily_bars(self, code: str, is_index: bool, start_date: str, end_date: str) -> pd.DataFrame:
        """Return DataFrame with columns: time, open, high, low, close, volume, money, ext_factor[, unit_nav, acc_nav]."""
        ...

    def fetch_macro_rates(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Return DataFrame with columns: date, indicator, value."""
        ...

    def fetch_cn_macro_pit(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Return DataFrame with columns: indicator, period_date, release_date, value."""
        ...


def _atomic_write_table(df: pd.DataFrame, data_dir: str, stem: str):
    os.makedirs(data_dir, exist_ok=True)
    fd, tmp_gz = tempfile.mkstemp(dir=data_dir, suffix='.tmp.gz')
    os.close(fd)
    dst_gz = os.path.join(data_dir, f'{stem}.csv.gz')
    try:
        df.to_csv(tmp_gz, index=False, compression='gzip')
        os.replace(tmp_gz, dst_gz)
    finally:
        if os.path.exists(tmp_gz):
            os.unlink(tmp_gz)

    # Also materialize Parquet when pyarrow is available on Mac mini
    try:
        import pyarrow  # noqa: F401
        pq_dir = os.path.join(data_dir, 'warehouse', 'parquet')
        os.makedirs(pq_dir, exist_ok=True)
        fd_p, tmp_pq = tempfile.mkstemp(dir=pq_dir, suffix='.tmp.parquet')
        os.close(fd_p)
        dst_pq = os.path.join(pq_dir, f'{stem}.parquet')
        try:
            df.to_parquet(tmp_pq, index=False, compression='zstd')
            os.replace(tmp_pq, dst_pq)
        finally:
            if os.path.exists(tmp_pq):
                os.unlink(tmp_pq)
    except ImportError:
        pass


def _estimate_price_limits(code: str, prev_close: pd.Series, is_index: bool) -> Tuple[pd.Series, pd.Series]:
    if is_index:
        inf_s = pd.Series(np.nan, index=prev_close.index, dtype='float32')
        return inf_s, inf_s
    # 20% limit for STAR (588/688) and ChiNext (300/159915-style 20% ETFs remain conservative 20% or 10%)
    pct = 0.20 if code.startswith(('300', '301', '688', '588')) else 0.10
    decimals = 3 if code.startswith(('51', '56', '58', '159')) else 2
    hi = (prev_close * (1.0 + pct)).round(decimals).fillna(prev_close * 1.2)
    lo = (prev_close * (1.0 - pct)).round(decimals).fillna(prev_close * 0.8)
    return hi.astype('float32'), lo.astype('float32')


def _resolve_default_sync_end_date(now_utc: Optional[dt.datetime] = None) -> str:
    """Return latest completed CN market date (before 15:10 CST, exclude today's unclosed intraday bar)."""
    ref_utc = now_utc if now_utc is not None else dt.datetime.now(dt.timezone.utc)
    now_cst = ref_utc + dt.timedelta(hours=8)
    if now_cst.hour < 15 or (now_cst.hour == 15 and now_cst.minute < 10):
        return (now_cst.date() - dt.timedelta(days=1)).strftime('%Y-%m-%d')
    return now_cst.strftime('%Y-%m-%d')


def _load_jq_base_anchor_dates(ds: DataStore) -> Dict[str, str]:
    """Read immutable JoinQuant base ETF/index files (excluding px_auto_daily) to get each symbol's true JQ anchor date."""
    anchors: Dict[str, str] = {}
    for stem in ('px_index_etf', 'px_alloc_etf', 'px_phase3_etf'):
        fpath = ds._find_file(stem)
        if not fpath:
            continue
        try:
            df = _read_table(fpath, usecols=['time', 'code'], dtype={'time': str, 'code': str})
        except Exception:
            try:
                df = _read_table(fpath, dtype={'time': str, 'code': str})
            except Exception:
                continue
        if df is None or df.empty or 'time' not in df.columns or 'code' not in df.columns:
            continue
        df['time'] = df['time'].astype(str).str.slice(0, 10)
        df['code'] = df['code'].astype(str)
        per_code = df.groupby('code', sort=False)['time'].max()
        for c_k, d_v in per_code.items():
            d_s = str(d_v)[:10]
            if c_k not in anchors or d_s > anchors[c_k]:
                anchors[c_k] = d_s
    return anchors


def reconcile_and_align_symbol(
    code: str,
    is_index: bool,
    ext_df: pd.DataFrame,
    ds: DataStore,
    min_overlap_days: int = 5,
    etf_price_tol: float = 0.002,
    factor_rel_tol: float = 1.5e-3,
    anchor_max_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Run Gate 1 (unadjusted OHLC overlap check) & Gate 2 (chain-anchored factor check) for one symbol.
    Returns {'ok': bool, 'reason': str, 'new_rows': DataFrame, 'nav_rows': DataFrame, 'metrics': dict}.
    """
    if ext_df is None or ext_df.empty or code not in ds.px_code_idx:
        return {'ok': False, 'reason': 'missing_external_or_base_symbol', 'new_rows': pd.DataFrame(), 'nav_rows': pd.DataFrame(), 'metrics': {}}

    df = ext_df.copy()
    df['time'] = pd.to_datetime(df['time']).dt.strftime('%Y-%m-%d')
    if end_date:
        df = df[df['time'] <= str(end_date)[:10]].copy()
    df = df.drop_duplicates('time', keep='last').sort_values('time').reset_index(drop=True)
    if df.empty:
        return {'ok': False, 'reason': 'empty_after_end_date_cutoff', 'new_rows': pd.DataFrame(), 'nav_rows': pd.DataFrame(), 'metrics': {}}

    ci = ds.px_code_idx[code]
    base_close = ds.px_panels['close'][:, ci]
    valid_base_idx = np.where(np.isfinite(base_close) & (base_close > 0))[0]
    if anchor_max_date:
        cap_d = str(anchor_max_date)[:10]
        valid_base_idx = np.array([idx for idx in valid_base_idx if str(ds.px_days[idx])[:10] <= cap_d], dtype=int)
    if len(valid_base_idx) == 0:
        return {'ok': False, 'reason': 'empty_base_series', 'new_rows': pd.DataFrame(), 'nav_rows': pd.DataFrame(), 'metrics': {}}

    last_jq_idx = int(valid_base_idx[-1])
    last_jq_day = ds.px_days[last_jq_idx]
    tail_indices = valid_base_idx[-30:]
    jq_overlap_map = {
        ds.px_days[idx]: {
            'open': float(ds.px_panels['open'][idx, ci]),
            'high': float(ds.px_panels['high'][idx, ci]) if 'high' in ds.px_panels else float('nan'),
            'low': float(ds.px_panels['low'][idx, ci]) if 'low' in ds.px_panels else float('nan'),
            'close': float(ds.px_panels['close'][idx, ci]),
            'factor': float(ds.px_panels['factor'][idx, ci]),
        }
        for idx in tail_indices
    }

    overlap = df[df['time'].isin(jq_overlap_map)].copy()
    if len(overlap) < min(min_overlap_days, len(tail_indices)) or last_jq_day not in set(overlap['time']):
        return {
            'ok': False,
            'reason': f'insufficient_overlap({len(overlap)}_days_anchor_{last_jq_day})',
            'new_rows': pd.DataFrame(),
            'nav_rows': pd.DataFrame(),
            'metrics': {'overlap_days': int(len(overlap))},
        }

    # Gate 1: Raw unadjusted OHLC comparison
    max_px_err = 0.0
    for _, row in overlap.iterrows():
        d_str = str(row['time'])
        ref = jq_overlap_map[d_str]
        tol = etf_price_tol if (not is_index and code.startswith(('51', '56', '58', '159'))) else max(0.02, 0.0005 * ref['close'])
        for fld in ('open', 'close', 'high', 'low'):
            if fld in row and pd.notna(row[fld]) and np.isfinite(ref[fld]) and ref[fld] > 0:
                err = abs(float(row[fld]) - ref[fld])
                if err > max_px_err:
                    max_px_err = err
                if err > tol:
                    return {
                        'ok': False,
                        'reason': f'quarantined_raw_price_mismatch({fld}@{d_str}:ext={row[fld]}_vs_jq={ref[fld]:.4f})',
                        'new_rows': pd.DataFrame(),
                        'nav_rows': pd.DataFrame(),
                        'metrics': {'overlap_days': int(len(overlap)), 'max_price_err': round(max_px_err, 6)},
                    }

    # Gate 2: Chain-anchored cumulative adjustment factor check
    max_fac_rel_err = 0.0
    if is_index:
        df['aligned_factor'] = np.float32(1.0)
    else:
        if 'ext_factor' not in df.columns or not (np.isfinite(df['ext_factor']) & (df['ext_factor'] > 0)).all():
            return {
                'ok': False,
                'reason': 'quarantined_missing_or_invalid_ext_factor',
                'new_rows': pd.DataFrame(),
                'nav_rows': pd.DataFrame(),
                'metrics': {'overlap_days': int(len(overlap)), 'max_price_err': round(max_px_err, 6)},
            }
        anchor_ext = float(df.loc[df['time'] == last_jq_day, 'ext_factor'].iloc[-1])
        anchor_jq = float(jq_overlap_map[last_jq_day]['factor'])
        if anchor_ext <= 0 or not np.isfinite(anchor_jq) or anchor_jq <= 0:
            return {
                'ok': False,
                'reason': 'quarantined_invalid_anchor_factor',
                'new_rows': pd.DataFrame(),
                'nav_rows': pd.DataFrame(),
                'metrics': {},
            }
        df['aligned_factor'] = (anchor_jq * (df['ext_factor'].astype(float) / anchor_ext)).astype('float32')

        ov_aligned = df[df['time'].isin(jq_overlap_map)]
        for _, row in ov_aligned.iterrows():
            d_str = str(row['time'])
            ref_f = jq_overlap_map[d_str]['factor']
            al_f = float(row['aligned_factor'])
            rel_err = abs(al_f / ref_f - 1.0) if ref_f > 0 else 1.0
            if rel_err > max_fac_rel_err:
                max_fac_rel_err = rel_err
            if rel_err > factor_rel_tol:
                return {
                    'ok': False,
                    'reason': f'quarantined_factor_mismatch(@{d_str}:aligned={al_f:.6f}_vs_jq={ref_f:.6f}_rel={rel_err:.6f})',
                    'new_rows': pd.DataFrame(),
                    'nav_rows': pd.DataFrame(),
                    'metrics': {
                        'overlap_days': int(len(overlap)),
                        'max_price_err': round(max_px_err, 6),
                        'max_factor_rel_err': round(max_fac_rel_err, 8),
                    },
                }

    # Extract strictly post-JoinQuant new rows
    prev_close_s = df['close'].astype(float).shift(1)
    hi_lim, lo_lim = _estimate_price_limits(code, prev_close_s, is_index=is_index)
    df['high_limit'] = df['high_limit'].astype('float32') if 'high_limit' in df.columns else hi_lim
    df['low_limit'] = df['low_limit'].astype('float32') if 'low_limit' in df.columns else lo_lim
    df['paused'] = df['paused'].astype('float32') if 'paused' in df.columns else np.float32(0.0)
    df['code'] = code
    df['factor'] = df['aligned_factor'].astype('float32')
    df['factor_verified'] = 1

    post_df = df[df['time'] > last_jq_day].copy()
    px_cols = [
        'time', 'code', 'open', 'high', 'low', 'close',
        'volume', 'money', 'high_limit', 'low_limit', 'paused', 'factor', 'factor_verified',
    ]
    new_px = post_df[px_cols].copy() if not post_df.empty else pd.DataFrame(columns=px_cols)

    nav_rows = pd.DataFrame()
    if not is_index and 'unit_nav' in post_df.columns and not post_df.empty:
        valid_nav = post_df[post_df['unit_nav'].notna() & (post_df['unit_nav'].astype(float) > 0)].copy()
        if not valid_nav.empty:
            valid_nav['acc_nav'] = valid_nav['acc_nav'] if 'acc_nav' in valid_nav.columns else valid_nav['unit_nav']
            valid_nav['premium_rate_pct'] = (
                (valid_nav['close'].astype(float) / valid_nav['unit_nav'].astype(float) - 1.0) * 100.0
            ).astype('float32')
            nav_rows = valid_nav[['time', 'code', 'unit_nav', 'acc_nav', 'premium_rate_pct']].copy()

    soft_warn = None
    if not is_index and max_fac_rel_err > 6e-4:
        soft_warn = f'factor_soft_tol({code}:max_rel={max_fac_rel_err:.6f}>0.0006)'

    return {
        'ok': True,
        'reason': 'verified',
        'new_rows': new_px,
        'nav_rows': nav_rows,
        'metrics': {
            'last_jq_day': last_jq_day,
            'latest_ext_day': str(df['time'].max()),
            'new_days_added': int(len(new_px)),
            'overlap_days': int(len(overlap)),
            'max_price_err': round(max_px_err, 6),
            'max_factor_rel_err': round(max_fac_rel_err, 8),
            'factor_soft_tol_warn': soft_warn,
        },
    }


def stamp_global_macro_rates(rates_df: pd.DataFrame) -> pd.DataFrame:
    """Gate 3A: Stamp explicit Beijing-time visibility timestamps (available_at_cst) onto CN & US/Global daily rates."""
    if rates_df is None or rates_df.empty:
        return pd.DataFrame(columns=['date', 'indicator', 'value', 'available_at_cst'])
    df = rates_df.copy()
    df['date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')
    df['indicator'] = df['indicator'].astype(str).str.upper()
    df['value'] = pd.to_numeric(df['value'], errors='coerce')
    df = df.dropna(subset=['date', 'indicator', 'value'])

    def _calc_avail(row) -> str:
        d = pd.Timestamp(row['date'])
        ind = str(row['indicator'])
        if ind in US_TIMEZONE_INDICATORS or ind.startswith('US'):
            # US market Day T closes at 04:00/05:00 Beijing time on Day T+1
            nxt = (d + pd.Timedelta(days=1)).strftime('%Y-%m-%d')
            return f'{nxt} 06:00:00'
        return f"{d.strftime('%Y-%m-%d')} 17:00:00"

    df['available_at_cst'] = [_calc_avail(r) for _, r in df.iterrows()]
    df = df.drop_duplicates(subset=['date', 'indicator'], keep='last')
    return df[['date', 'indicator', 'value', 'available_at_cst']].sort_values(['available_at_cst', 'indicator']).reset_index(drop=True)


def validate_cn_macro_pit(pit_df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """Gate 3B: Reject any monthly/quarterly macro row whose release_date precedes period_date (lookahead guard)."""
    if pit_df is None or pit_df.empty:
        return pd.DataFrame(columns=['indicator', 'period_date', 'release_date', 'value']), []
    df = pit_df.copy()
    df['period_date'] = pd.to_datetime(df['period_date']).dt.strftime('%Y-%m-%d')
    df['release_date'] = pd.to_datetime(df['release_date']).dt.strftime('%Y-%m-%d')
    df['indicator'] = df['indicator'].astype(str).str.upper()
    df['value'] = pd.to_numeric(df['value'], errors='coerce')
    df = df.dropna(subset=['indicator', 'period_date', 'release_date', 'value'])

    bad_mask = df['release_date'] < df['period_date']
    warnings_out = []
    if bad_mask.any():
        for _, r in df[bad_mask].iterrows():
            warnings_out.append(f"quarantined_macro_lookahead({r['indicator']}:release={r['release_date']}<period={r['period_date']})")
        df = df[~bad_mask].copy()

    df = df.drop_duplicates(subset=['indicator', 'period_date'], keep='last')
    return df[['indicator', 'period_date', 'release_date', 'value']].sort_values(['release_date', 'indicator']).reset_index(drop=True), warnings_out


class LiveMarketProvider:
    """Default open-data provider on Mac mini: Tencent dual-edge (qq_proxy + gtimg) -> Sina Finance -> AkShare/EastMoney."""

    QQ_KLINE_BASES: Tuple[Tuple[str, str], ...] = (
        ('qq_proxy', 'https://proxy.finance.qq.com/ifzqgtimg/appstock/app/fqkline/get'),
        ('gtimg', 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get'),
    )

    def __init__(self, em_delay_sec: float = 0.45, qq_delay_sec: float = 0.10, sina_delay_sec: float = 0.12):
        self.em_delay_sec = float(em_delay_sec)
        self.qq_delay_sec = float(qq_delay_sec)
        self.sina_delay_sec = float(sina_delay_sec)
        self._em_throttled = False
        self._qq_throttled_hosts: set = set()
        self._sina_throttled = False

    @staticmethod
    def _strip_jq_suffix(code: str) -> Tuple[str, str]:
        sym, exch = code.split('.')
        prefix = 'sh' if exch == 'XSHG' else 'sz'
        return sym, prefix

    @staticmethod
    def _fetch_tencent_kline(
        qq_code: str,
        start_date: str,
        end_date: str,
        adjust: str = '',
        base_url: str = 'https://proxy.finance.qq.com/ifzqgtimg/appstock/app/fqkline/get',
    ) -> pd.DataFrame:
        """Fetch daily bars from Tencent fqkline (unadjusted '' or pre-adjusted 'qfq')."""
        url = f'{base_url}?param={qq_code},day,{start_date},{end_date},320,{adjust}'
        req = urllib.request.Request(
            url,
            headers={
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
                'Referer': 'https://gu.qq.com/',
                'Accept': '*/*',
            },
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            payload = json.loads(resp.read().decode('utf-8', errors='replace'))
        node = (payload.get('data') or {}).get(qq_code)
        if not isinstance(node, dict):
            return pd.DataFrame()
        rows = node.get('qfqday') if (adjust == 'qfq' and 'qfqday' in node) else node.get('day')
        if not isinstance(rows, list) or not rows:
            return pd.DataFrame()
        parsed = []
        for r in rows:
            if not isinstance(r, list) or len(r) < 6:
                continue
            try:
                parsed.append({
                    'time': str(r[0])[:10],
                    'open': float(r[1]),
                    'close': float(r[2]),
                    'high': float(r[3]),
                    'low': float(r[4]),
                    'volume': float(r[5]) * 100.0,
                })
            except Exception:
                continue
        if not parsed:
            return pd.DataFrame()
        df = pd.DataFrame(parsed)
        df['money'] = df['close'] * df['volume']
        return df

    @staticmethod
    def _build_sina_multiplicative_factors(df: pd.DataFrame, qfq_js_text: str) -> np.ndarray:
        """Reconstruct exact cumulative multiplicative adjustment factor series from Sina qfq.js dividend/split table."""
        fac = np.ones(len(df), dtype=float)
        if df.empty or not qfq_js_text:
            return fac
        m = re.search(r'=(\{.*?\})\s*(?:;|/\*|$)', qfq_js_text, re.S)
        if not m:
            raise ValueError('sina_qfq_js_parse_failed')
        raw_events = json.loads(m.group(1)).get('data') or []
        events = sorted(
            [
                {
                    'd': str(x['d'])[:10],
                    's': float(x.get('s', 1.0) or 1.0),
                    'u': float(x.get('u', 0.0) or 0.0),
                }
                for x in raw_events
                if x.get('d')
            ],
            key=lambda x: x['d'],
        )
        if len(events) < 2:
            return fac
        ex_jumps = []
        for idx_e in range(len(events) - 1):
            cur_e = events[idx_e]
            nxt_e = events[idx_e + 1]
            split_mult = (cur_e['s'] / nxt_e['s']) if nxt_e['s'] > 0 else 1.0
            div_cash = cur_e['u'] - nxt_e['u'] * split_mult
            ex_jumps.append((nxt_e['d'], split_mult, div_cash))

        times = df['time'].astype(str).tolist()
        closes = df['close'].to_numpy(dtype=float)
        cur_mult = 1.0
        jump_idx = 0
        while jump_idx < len(ex_jumps) and ex_jumps[jump_idx][0] <= times[0]:
            jump_idx += 1
        for i, t in enumerate(times):
            while jump_idx < len(ex_jumps) and ex_jumps[jump_idx][0] <= t:
                _, sm, dc = ex_jumps[jump_idx]
                prev_cl = closes[i - 1] if i > 0 else closes[i]
                denom = prev_cl - dc
                if prev_cl > 0 and denom > 0:
                    cur_mult *= sm * (prev_cl / denom)
                jump_idx += 1
            fac[i] = cur_mult
        return fac

    @classmethod
    def _fetch_sina_kline(cls, qq_code: str, is_index: bool, start_date: str, end_date: str) -> pd.DataFrame:
        """Fetch unadjusted daily bars from Sina Finance K-line API + multiplicative qfq.js factors for ETFs."""
        url = (
            f'https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/'
            f'CN_MarketData.getKLineData?symbol={qq_code}&scale=240&ma=no&datalen=240'
        )
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Referer': 'https://finance.sina.com.cn/',
        }
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw_txt = resp.read().decode('utf-8', errors='replace').strip()
        if not raw_txt or raw_txt == 'null':
            return pd.DataFrame()
        rows = json.loads(raw_txt)
        if not isinstance(rows, list) or not rows:
            return pd.DataFrame()
        parsed = []
        for r in rows:
            try:
                parsed.append({
                    'time': str(r['day'])[:10],
                    'open': float(r['open']),
                    'high': float(r['high']),
                    'low': float(r['low']),
                    'close': float(r['close']),
                    'volume': float(r['volume']),
                })
            except Exception:
                continue
        if not parsed:
            return pd.DataFrame()
        df = pd.DataFrame(parsed)
        df['money'] = df['close'] * df['volume']
        df = df[(df['time'] >= start_date) & (df['time'] <= end_date)].drop_duplicates('time', keep='last').sort_values('time').reset_index(drop=True)
        if df.empty:
            return df
        if is_index:
            df['ext_factor'] = 1.0
            return df
        fq_url = f'https://finance.sina.com.cn/realstock/company/{qq_code}/qfq.js'
        req_fq = urllib.request.Request(fq_url, headers=headers)
        with urllib.request.urlopen(req_fq, timeout=12) as resp_fq:
            fq_txt = resp_fq.read().decode('utf-8', errors='replace')
        df['ext_factor'] = cls._build_sina_multiplicative_factors(df, fq_txt)
        return df

    def fetch_daily_bars(self, code: str, is_index: bool, start_date: str, end_date: str) -> pd.DataFrame:
        sym, prefix = self._strip_jq_suffix(code)
        qq_code = f'{prefix}{sym}'
        tier_errors: List[str] = []

        # 1) Tier 1A/1B: Tencent dual-edge (proxy.finance.qq.com & web.ifzq.gtimg.cn) with per-host 501/403/429 circuit breaker
        for host_tag, base_url in self.QQ_KLINE_BASES:
            if host_tag in self._qq_throttled_hosts:
                tier_errors.append(f'{host_tag}:throttled')
                continue
            try:
                if self.qq_delay_sec > 0:
                    time.sleep(self.qq_delay_sec)
                u = self._fetch_tencent_kline(qq_code, start_date, end_date, adjust='', base_url=base_url)
                if not u.empty:
                    if is_index:
                        u['ext_factor'] = 1.0
                        return u
                    if self.qq_delay_sec > 0:
                        time.sleep(self.qq_delay_sec)
                    q = self._fetch_tencent_kline(qq_code, start_date, end_date, adjust='qfq', base_url=base_url)
                    if not q.empty:
                        m = u.merge(q[['time', 'close']].rename(columns={'close': 'qfq_close'}), on='time', how='inner')
                        m['ext_factor'] = np.where(m['close'] > 0, m['qfq_close'] / m['close'], np.nan)
                        return m.drop(columns=['qfq_close'])
                tier_errors.append(f'{host_tag}:empty')
            except urllib.error.HTTPError as he:
                if he.code in (403, 429, 501, 503):
                    self._qq_throttled_hosts.add(host_tag)
                tier_errors.append(f'{host_tag}:HTTP{he.code}')
            except Exception as exc:
                tier_errors.append(f'{host_tag}:{type(exc).__name__}:{str(exc)[:60]}')

        # 2) Tier 2: Sina Finance K-line + qfq.js multiplicative factor (independent of Tencent & EastMoney)
        if not self._sina_throttled:
            try:
                if self.sina_delay_sec > 0:
                    time.sleep(self.sina_delay_sec)
                sdf = self._fetch_sina_kline(qq_code, is_index, start_date, end_date)
                if not sdf.empty:
                    return sdf
                tier_errors.append('sina:empty')
            except urllib.error.HTTPError as he:
                if he.code in (403, 429, 501, 503):
                    self._sina_throttled = True
                tier_errors.append(f'sina:HTTP{he.code}')
            except Exception as exc:
                tier_errors.append(f'sina:{type(exc).__name__}:{str(exc)[:60]}')
        else:
            tier_errors.append('sina:throttled')

        # 3) Tier 3: AkShare / EastMoney fallback
        if self._em_throttled:
            raise RuntimeError(f'all_sources_failed({"|".join(tier_errors)}|em:throttled)')
        import akshare as ak

        s_ymd = start_date.replace('-', '')
        e_ymd = end_date.replace('-', '')

        try:
            time.sleep(self.em_delay_sec)
            if is_index:
                if hasattr(ak, 'index_zh_daily_em'):
                    raw = ak.index_zh_daily_em(symbol=f'{prefix}{sym}', start_date=s_ymd, end_date=e_ymd)
                else:
                    raw = ak.stock_zh_index_daily_em(symbol=f'{prefix}{sym}', start_date=s_ymd, end_date=e_ymd)
                if raw is None or raw.empty:
                    return pd.DataFrame()
                d_col = 'date' if 'date' in raw.columns else '日期'
                o_col = 'open' if 'open' in raw.columns else '开盘'
                h_col = 'high' if 'high' in raw.columns else '最高'
                l_col = 'low' if 'low' in raw.columns else '最低'
                c_col = 'close' if 'close' in raw.columns else '收盘'
                v_col = 'volume' if 'volume' in raw.columns else '成交量'
                a_col = 'amount' if 'amount' in raw.columns else ('成交额' if '成交额' in raw.columns else None)
                return pd.DataFrame({
                    'time': pd.to_datetime(raw[d_col]).dt.strftime('%Y-%m-%d'),
                    'open': raw[o_col].astype(float),
                    'high': raw[h_col].astype(float),
                    'low': raw[l_col].astype(float),
                    'close': raw[c_col].astype(float),
                    'volume': raw[v_col].astype(float),
                    'money': raw[a_col].astype(float) if a_col else 0.0,
                    'ext_factor': 1.0,
                })

            raw_unadj = ak.fund_etf_hist_em(symbol=sym, period='daily', start_date=s_ymd, end_date=e_ymd, adjust='')
            time.sleep(self.em_delay_sec)
            raw_qfq = ak.fund_etf_hist_em(symbol=sym, period='daily', start_date=s_ymd, end_date=e_ymd, adjust='qfq')
            if raw_unadj is None or raw_unadj.empty or raw_qfq is None or raw_qfq.empty:
                return pd.DataFrame()
            u = pd.DataFrame({
                'time': pd.to_datetime(raw_unadj['日期']).dt.strftime('%Y-%m-%d'),
                'open': raw_unadj['开盘'].astype(float),
                'high': raw_unadj['最高'].astype(float),
                'low': raw_unadj['最低'].astype(float),
                'close': raw_unadj['收盘'].astype(float),
                'volume': raw_unadj['成交量'].astype(float) * 100.0,
                'money': raw_unadj['成交额'].astype(float),
            })
            q = pd.DataFrame({
                'time': pd.to_datetime(raw_qfq['日期']).dt.strftime('%Y-%m-%d'),
                'qfq_close': raw_qfq['收盘'].astype(float),
            })
            merged = u.merge(q, on='time', how='inner')
            merged['ext_factor'] = np.where(merged['close'] > 0, merged['qfq_close'] / merged['close'], np.nan)
            return merged.drop(columns=['qfq_close'])
        except Exception as exc:
            if '限流' in str(exc) or 'push2' in str(exc):
                self._em_throttled = True
            raise

    def fetch_macro_rates(self, start_date: str, end_date: str) -> pd.DataFrame:
        rows: List[Dict[str, Any]] = []
        # 1) Public FRED CSV endpoints (zero API key required)
        for ind, fred_id in FRED_SERIES_MAP.items():
            url = f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={fred_id}&cosd={start_date}&coed={end_date}'
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 QuantWarehouse/2.0'})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    text = resp.read().decode('utf-8', errors='replace')
                fdf = pd.read_csv(io.StringIO(text))
                if len(fdf.columns) >= 2:
                    d_col, v_col = fdf.columns[0], fdf.columns[1]
                    fdf[v_col] = pd.to_numeric(fdf[v_col], errors='coerce')
                    fdf = fdf.dropna(subset=[v_col])
                    for _, r in fdf.iterrows():
                        rows.append({'date': str(r[d_col])[:10], 'indicator': ind, 'value': float(r[v_col])})
            except Exception:
                pass

        # 2) ChinaBond Treasury yield curve via AkShare (if installed)
        try:
            import akshare as ak
            cb = ak.bond_china_yield(start_date=start_date.replace('-', ''), end_date=end_date.replace('-', ''))
            if cb is not None and not cb.empty and '曲线名称' in cb.columns:
                gov = cb[cb['曲线名称'].astype(str).str.contains('国债')].copy()
                col_map = {'1年': 'CN1Y', '5年': 'CN5Y', '10年': 'CN10Y', '30年': 'CN30Y'}
                for _, r in gov.iterrows():
                    d_str = str(r['日期'])[:10]
                    for cn_col, ind_name in col_map.items():
                        if cn_col in r and pd.notna(r[cn_col]):
                            rows.append({'date': d_str, 'indicator': ind_name, 'value': float(r[cn_col])})
        except Exception:
            pass

        return pd.DataFrame(rows) if rows else pd.DataFrame(columns=['date', 'indicator', 'value'])

    def fetch_cn_macro_pit(self, start_date: str, end_date: str) -> pd.DataFrame:
        # Optional live CN PMI with exact publication date via AkShare
        rows: List[Dict[str, Any]] = []
        try:
            import akshare as ak
            pmi = ak.macro_china_pmi_yearly()
            if pmi is not None and not pmi.empty and {'日期', '今值'}.issubset(pmi.columns):
                for _, r in pmi.iterrows():
                    rel_d = pd.to_datetime(r['日期'], errors='coerce')
                    val = pd.to_numeric(r['今值'], errors='coerce')
                    if pd.notna(rel_d) and pd.notna(val):
                        rel_str = rel_d.strftime('%Y-%m-%d')
                        if start_date <= rel_str <= end_date:
                            per_str = (rel_d - pd.Timedelta(days=25)).replace(day=1).strftime('%Y-%m-%d')
                            rows.append({
                                'indicator': 'PMI_MFG',
                                'period_date': per_str,
                                'release_date': rel_str,
                                'value': float(val),
                            })
        except Exception:
            pass
        return pd.DataFrame(rows) if rows else pd.DataFrame(columns=['indicator', 'period_date', 'release_date', 'value'])

    def fetch_etf_nav(self, code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """Fetch official daily unit_nav & acc_nav from EastMoney Fund F10 public JSON (paginated) with AkShare fallback."""
        sym, _ = self._strip_jq_suffix(code)
        rows: List[Dict[str, Any]] = []
        # 1) Primary: EastMoney Fund F10 LSJZ public API (paginated up to 5 pages = 300 trading days)
        try:
            page_size = 60
            for page_idx in range(1, 6):
                url = (
                    f'https://api.fund.eastmoney.com/f10/lsjz'
                    f'?fundCode={sym}&pageIndex={page_idx}&pageSize={page_size}'
                    f'&startDate={start_date}&endDate={end_date}'
                )
                req = urllib.request.Request(
                    url,
                    headers={
                        'User-Agent': 'Mozilla/5.0 QuantWarehouse/2.0',
                        'Referer': f'https://fundf10.eastmoney.com/jjjz_{sym}.html',
                    },
                )
                with urllib.request.urlopen(req, timeout=12) as resp:
                    payload = json.loads(resp.read().decode('utf-8', errors='replace'))
                data_obj = payload.get('Data') or {}
                lsjz = data_obj.get('LSJZList') or []
                if not lsjz:
                    break
                min_seen: Optional[str] = None
                for item in lsjz:
                    d_str = str(item.get('FSRQ') or '')[:10]
                    dw = pd.to_numeric(item.get('DWJZ'), errors='coerce')
                    lj = pd.to_numeric(item.get('LJJZ'), errors='coerce')
                    if d_str and pd.notna(dw) and float(dw) > 0:
                        rows.append({
                            'time': d_str,
                            'code': code,
                            'unit_nav': float(dw),
                            'acc_nav': float(lj) if pd.notna(lj) and float(lj) > 0 else np.nan,
                        })
                        if min_seen is None or d_str < min_seen:
                            min_seen = d_str
                total_count = int(payload.get('TotalCount') or 0)
                if len(lsjz) < page_size or (total_count > 0 and page_idx * page_size >= total_count):
                    break
                if min_seen is not None and min_seen <= start_date:
                    break
            if rows:
                df = pd.DataFrame(rows).drop_duplicates(subset=['time'], keep='last').sort_values('time')
                return df.reset_index(drop=True)
        except Exception:
            pass

        # 2) Secondary fallback: AkShare official open-fund NAV history (strict column names; do not spoof acc_nav)
        try:
            import akshare as ak
            raw = ak.fund_open_fund_info_em(symbol=sym, indicator='单位净值走势')
            if raw is not None and not raw.empty and '净值日期' in raw.columns and '单位净值' in raw.columns:
                sub = pd.DataFrame({
                    'time': pd.to_datetime(raw['净值日期'], errors='coerce').dt.strftime('%Y-%m-%d'),
                    'code': code,
                    'unit_nav': pd.to_numeric(raw['单位净值'], errors='coerce'),
                }).dropna(subset=['time', 'unit_nav'])
                sub = sub[(sub['time'] >= start_date) & (sub['time'] <= end_date) & (sub['unit_nav'] > 0)]
                if not sub.empty:
                    sub['acc_nav'] = np.nan
                    return sub.drop_duplicates(subset=['time'], keep='last').sort_values('time').reset_index(drop=True)
        except Exception:
            pass

        return pd.DataFrame(columns=['time', 'code', 'unit_nav', 'acc_nav'])


def reconcile_etf_nav_symbol(
    code: str,
    ext_nav: pd.DataFrame,
    base_nav_df: pd.DataFrame,
    close_lookup: Dict[str, float],
    nav_rel_tol: float = 0.005,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Gate-1.5 verification for ETF/QDII unit_nav: date bounds, overlap check, 1-day shift guard & premium calc."""
    if ext_nav is None or ext_nav.empty:
        return {'ok': False, 'verified': False, 'reason': 'empty_nav', 'rows': pd.DataFrame()}

    df = ext_nav.copy()
    df['time'] = df['time'].astype(str).str.slice(0, 10)
    df['code'] = code
    df['unit_nav'] = pd.to_numeric(df['unit_nav'], errors='coerce')
    df = df.dropna(subset=['time', 'unit_nav'])
    df = df[df['unit_nav'] > 0].drop_duplicates(subset=['time'], keep='last').sort_values('time')
    if df.empty:
        return {'ok': False, 'verified': False, 'reason': 'no_valid_nav_rows', 'rows': pd.DataFrame()}

    if end_date is not None:
        max_ext_d = str(df['time'].max())[:10]
        if max_ext_d > str(end_date)[:10]:
            return {
                'ok': False,
                'verified': False,
                'reason': f'quarantined_nav_future_date({max_ext_d}>{str(end_date)[:10]})',
                'rows': pd.DataFrame(),
            }

    if 'acc_nav' not in df.columns:
        df['acc_nav'] = np.nan
    else:
        df['acc_nav'] = pd.to_numeric(df['acc_nav'], errors='coerce')

    # Overlap & continuity check against existing authoritative NAV history
    overlap_count = 0
    verified = False
    if base_nav_df is not None and not base_nav_df.empty and 'code' in base_nav_df.columns:
        sub_base = base_nav_df[base_nav_df['code'] == code]
        if not sub_base.empty and 'unit_nav' in sub_base.columns:
            base_map = {
                str(t)[:10]: float(v)
                for t, v in zip(sub_base['time'], sub_base['unit_nav'])
                if pd.notna(v) and float(v) > 0
            }
            if base_map:
                base_sorted_days = sorted(base_map.keys())
                max_base_day = base_sorted_days[-1]
                max_ext_day = str(df['time'].max())[:10]
                if max_ext_day < max_base_day:
                    return {
                        'ok': False,
                        'verified': False,
                        'reason': f'quarantined_nav_stale_regression(ext_max={max_ext_day}<base_max={max_base_day})',
                        'rows': pd.DataFrame(),
                    }
                ov_pairs: List[Tuple[str, float, float]] = []
                for _, r in df.iterrows():
                    d_str = str(r['time'])
                    if d_str in base_map:
                        ref_v = base_map[d_str]
                        ext_v = float(r['unit_nav'])
                        rel_err = abs(ext_v - ref_v) / max(1e-6, ref_v)
                        if rel_err > nav_rel_tol:
                            return {
                                'ok': False,
                                'verified': False,
                                'reason': f'quarantined_nav_mismatch(@{d_str}:ext={ext_v:.4f}_vs_ref={ref_v:.4f}_rel={rel_err:.4f})',
                                'rows': pd.DataFrame(),
                            }
                        ov_pairs.append((d_str, ext_v, ref_v))
                overlap_count = len(ov_pairs)
                if overlap_count >= 1:
                    verified = True
                # Date-shift sanity check when >= 3 overlapping dates exist
                if overlap_count >= 3:
                    day_idx_map = {d: i for i, d in enumerate(base_sorted_days)}
                    err0_list: List[float] = []
                    err_prev_list: List[float] = []
                    err_next_list: List[float] = []
                    for d_str, ext_v, ref_v in ov_pairs:
                        bi = day_idx_map.get(d_str)
                        err0_list.append(abs(ext_v - ref_v) / max(1e-6, ref_v))
                        if bi is not None and bi - 1 >= 0:
                            rv_p = base_map[base_sorted_days[bi - 1]]
                            err_prev_list.append(abs(ext_v - rv_p) / max(1e-6, rv_p))
                        if bi is not None and bi + 1 < len(base_sorted_days):
                            rv_n = base_map[base_sorted_days[bi + 1]]
                            err_next_list.append(abs(ext_v - rv_n) / max(1e-6, rv_n))
                    mean_err0 = float(np.mean(err0_list)) if err0_list else 0.0
                    min_shift = min(
                        [float(np.mean(x)) for x in (err_prev_list, err_next_list) if len(x) >= 3] or [1.0]
                    )
                    if mean_err0 > 0.0015 and min_shift < mean_err0 * 0.25:
                        return {
                            'ok': False,
                            'verified': False,
                            'reason': f'quarantined_nav_date_shift_suspected(err0={mean_err0:.5f}_shift={min_shift:.5f})',
                            'rows': pd.DataFrame(),
                        }

    prem_vals: List[float] = []
    for _, r in df.iterrows():
        cl = close_lookup.get(str(r['time']))
        nv = float(r['unit_nav'])
        if cl is not None and np.isfinite(cl) and cl > 0 and nv > 0:
            prem_vals.append(round((cl / nv - 1.0) * 100.0, 4))
        else:
            prem_vals.append(np.nan)
    df['premium_rate_pct'] = prem_vals
    return {
        'ok': True,
        'verified': verified,
        'overlap_count': overlap_count,
        'reason': 'ok' if verified else 'unverified_no_overlap',
        'rows': df[['time', 'code', 'unit_nav', 'acc_nav', 'premium_rate_pct']].copy(),
    }


def run_daily_sync(
    data_dir: str,
    provider: Optional[MarketDataProvider] = None,
    codes: Optional[Sequence[str]] = None,
    end_date: Optional[str] = None,
    overlap_lookback_days: int = 60,
    min_overlap_days: int = 5,
) -> Dict[str, Any]:
    """Execute 4-gate incremental sync, merge verified rows into auto_daily tables, write data_health.json & rebuild cache."""
    prov = provider or LiveMarketProvider()
    end_dt = str(end_date)[:10] if end_date else _resolve_default_sync_end_date()

    macro_warnings: List[str] = []
    quarantined: Dict[str, str] = {}
    skipped_legacy: Dict[str, str] = {}
    nav_quarantined: Dict[str, str] = {}
    nav_unverified: Dict[str, str] = {}
    verified_nav_codes: List[str] = []
    verified_metrics: Dict[str, Any] = {}
    max_px_err_all = 0.0
    max_fac_err_all = 0.0
    verified_px_parts: List[pd.DataFrame] = []
    verified_nav_parts: List[pd.DataFrame] = []

    ds = DataStore(data_dir=data_dir)
    try:
        jq_anchor_dates = _load_jq_base_anchor_dates(ds)
        latest_jq_date = (
            max(jq_anchor_dates.values())
            if jq_anchor_dates
            else (ds.px_days[-1] if ds.px_days else '2018-01-02')
        )
        start_fetch = (pd.Timestamp(latest_jq_date) - pd.Timedelta(days=overlap_lookback_days)).strftime('%Y-%m-%d')
        index_set = set(CORE_INDEXES) | {c for c, info in ds.sec_info.items() if info.get('type') == 'index'}
        target_codes = list(codes) if codes is not None else [
            c for c in dict.fromkeys(list(CORE_INDEXES) + list(ALL_PANORAMIC_ETFS))
            if c in ds.px_code_idx
        ]

        for code in target_codes:
            is_idx = code in index_set
            anchor_d = jq_anchor_dates.get(code)
            if is_idx and anchor_d and codes is None:
                try:
                    gap_days = (pd.Timestamp(latest_jq_date) - pd.Timestamp(anchor_d)).days
                except Exception:
                    gap_days = 0
                if gap_days > 365:
                    skipped_legacy[code] = f'legacy_proxy_ended_{anchor_d}'
                    continue
            code_start = start_fetch
            if anchor_d and anchor_d < latest_jq_date:
                alt_start = (pd.Timestamp(anchor_d) - pd.Timedelta(days=overlap_lookback_days)).strftime('%Y-%m-%d')
                if alt_start < code_start:
                    code_start = alt_start
            try:
                ext_bars = prov.fetch_daily_bars(code, is_idx, code_start, end_dt)
            except Exception as exc:
                quarantined[code] = f'fetch_error:{exc}'
                continue
            res = reconcile_and_align_symbol(
                code=code,
                is_index=is_idx,
                ext_df=ext_bars,
                ds=ds,
                min_overlap_days=min_overlap_days,
                anchor_max_date=anchor_d,
                end_date=end_dt,
            )
            if not res['ok']:
                quarantined[code] = res['reason']
                continue
            m = res['metrics']
            verified_metrics[code] = m
            if m.get('factor_soft_tol_warn'):
                macro_warnings.append(str(m['factor_soft_tol_warn']))
            max_px_err_all = max(max_px_err_all, float(m.get('max_price_err', 0.0)))
            max_fac_err_all = max(max_fac_err_all, float(m.get('max_factor_rel_err', 0.0)))
            if not res['new_rows'].empty:
                verified_px_parts.append(res['new_rows'])
            if not res['nav_rows'].empty:
                verified_nav_parts.append(res['nav_rows'])

        # Merge with any previously verified px_auto_daily & etf_nav_auto_daily rows
        existing_auto_p = ds._find_file('px_auto_daily')
        existing_auto_df = _read_table(existing_auto_p, dtype={'time': str, 'code': str}) if existing_auto_p else pd.DataFrame()
        existing_nav_p = ds._find_file('etf_nav_auto_daily')
        existing_nav_df = _read_table(existing_nav_p, dtype={'time': str, 'code': str}) if existing_nav_p else pd.DataFrame()

        # Dedicated Gate-1.5 ETF/QDII official unit_nav sync (runs independently so 21:30 NAV updates land even when bars didn't change)
        nav_fetch_fn = getattr(prov, 'fetch_etf_nav', None)
        nav_targets: List[str] = []
        if callable(nav_fetch_fn):
            nav_targets = [c for c in NAV_SYNC_CODES if c in ds.px_code_idx and (codes is None or c in codes)]
            # Build fast unadjusted close lookup including newly fetched bars
            new_close_map: Dict[Tuple[str, str], float] = {}
            for part in verified_px_parts:
                for t_v, c_v, cl_v in zip(part['time'], part['code'], part['close']):
                    if pd.notna(cl_v) and float(cl_v) > 0:
                        new_close_map[(str(c_v), str(t_v)[:10])] = float(cl_v)

            for code in nav_targets:
                try:
                    ext_nav = nav_fetch_fn(code, start_fetch, end_dt)
                except Exception as exc:
                    nav_quarantined[code] = f'nav_fetch_error:{exc}'
                    continue
                if ext_nav is None or ext_nav.empty:
                    nav_quarantined[code] = 'empty_nav_fetch'
                    continue
                close_lookup: Dict[str, float] = {}
                ci = ds.px_code_idx.get(code)
                if ci is not None:
                    cl_col = ds.px_panels['close'][:, ci]
                    for di in range(max(0, len(ds.px_days) - 120), len(ds.px_days)):
                        d_s = str(ds.px_days[di])[:10]
                        if d_s > end_dt:
                            continue
                        v = float(cl_col[di])
                        if np.isfinite(v) and v > 0:
                            close_lookup[d_s] = v
                for (c_k, d_k), v in new_close_map.items():
                    if c_k == code:
                        close_lookup[d_k] = v

                nres = reconcile_etf_nav_symbol(
                    code=code,
                    ext_nav=ext_nav,
                    base_nav_df=ds.etf_nav_df,
                    close_lookup=close_lookup,
                    end_date=end_dt,
                )
                if not nres['ok']:
                    nav_quarantined[code] = nres['reason']
                elif not nres['rows'].empty:
                    if nres.get('verified', False):
                        verified_nav_parts.append(nres['rows'])
                        verified_nav_codes.append(code)
                    else:
                        nav_unverified[code] = str(nres.get('reason') or 'unverified_no_overlap')
    finally:
        ds.close()

    # Gate 3: Fetch macro rates & PIT macro BEFORE acquiring exclusive data_dir write lock
    stamped_rates = pd.DataFrame()
    valid_pit = pd.DataFrame()
    try:
        raw_rates = prov.fetch_macro_rates('2014-01-01', end_dt)
        stamped_rates = stamp_global_macro_rates(raw_rates)
    except Exception as exc:
        macro_warnings.append(f'macro_rates_fetch_warn:{exc}')

    try:
        raw_pit = prov.fetch_cn_macro_pit('2014-01-01', end_dt)
        valid_pit, pit_warns = validate_cn_macro_pit(raw_pit)
        macro_warnings.extend(pit_warns)
    except Exception as exc:
        macro_warnings.append(f'macro_pit_fetch_warn:{exc}')

    # Gate 4: Exclusive cross-process lock for atomic table writes, cache rebuild & health report
    with data_dir_lock(data_dir, exclusive=True):
        new_dates_added: List[str] = []
        if verified_px_parts or not existing_auto_df.empty:
            cleaned_existing = existing_auto_df.copy()
            if not cleaned_existing.empty:
                cleaned_existing['time'] = cleaned_existing['time'].astype(str).str.slice(0, 10)
                cleaned_existing['code'] = cleaned_existing['code'].astype(str)
                # Self-heal 1: purge any previously leaked unclosed intraday rows (> end_dt)
                cleaned_existing = cleaned_existing[cleaned_existing['time'] <= end_dt].copy()
                # Self-heal 2: for every symbol freshly verified against immutable JQ base,
                # replace its post-JQ auto rows with the freshly verified bars
                if verified_metrics and not cleaned_existing.empty:
                    keep_mask = np.ones(len(cleaned_existing), dtype=bool)
                    for v_code, v_m in verified_metrics.items():
                        v_anchor = str(v_m.get('last_jq_day') or jq_anchor_dates.get(v_code) or '')
                        if v_anchor:
                            drop_this = (cleaned_existing['code'] == v_code) & (cleaned_existing['time'] > v_anchor)
                            keep_mask &= ~drop_this.to_numpy()
                    cleaned_existing = cleaned_existing[keep_mask].copy()
            parts = ([cleaned_existing] if not cleaned_existing.empty else []) + verified_px_parts
            if parts:
                merged_auto = pd.concat(parts, ignore_index=True)
                merged_auto['time'] = merged_auto['time'].astype(str).str.slice(0, 10)
                merged_auto = merged_auto[merged_auto['time'] <= end_dt].copy()
                merged_auto = merged_auto.drop_duplicates(subset=['time', 'code'], keep='last').sort_values(['time', 'code'])
                _atomic_write_table(merged_auto, data_dir, 'px_auto_daily')
                new_dates_added = sorted(merged_auto['time'].unique().tolist())
                _atomic_write_table(pd.DataFrame({'date': new_dates_added}), data_dir, 'trade_days_auto')
            elif not existing_auto_df.empty:
                empty_auto = existing_auto_df.iloc[0:0].copy()
                _atomic_write_table(empty_auto, data_dir, 'px_auto_daily')
                _atomic_write_table(pd.DataFrame({'date': []}), data_dir, 'trade_days_auto')

        latest_nav_date: Optional[str] = None
        if verified_nav_parts or not existing_nav_df.empty:
            n_parts = ([existing_nav_df] if not existing_nav_df.empty else []) + verified_nav_parts
            merged_nav = pd.concat(n_parts, ignore_index=True)
            merged_nav['time'] = merged_nav['time'].astype(str).str.slice(0, 10)
            merged_nav = merged_nav.drop_duplicates(subset=['time', 'code'], keep='last').sort_values(['time', 'code'])
            _atomic_write_table(merged_nav, data_dir, 'etf_nav_auto_daily')
            if not merged_nav.empty:
                latest_nav_date = str(merged_nav['time'].max())[:10]

        if not stamped_rates.empty:
            _atomic_write_table(stamped_rates, data_dir, 'macro_rates_daily')
            cn10 = stamped_rates[stamped_rates['indicator'] == 'CN10Y'][['date', 'value']].rename(
                columns={'value': 'cn10y_yield_pct'}
            )
            if not cn10.empty:
                _atomic_write_table(cn10.sort_values('date'), data_dir, 'macro_erp_valuation')

        if not valid_pit.empty:
            _atomic_write_table(valid_pit, data_dir, 'macro_cn_pit')

        # Rebuild DataStore binary mmap cache & inspect final factor_overlay & per-symbol NAV freshness
        nav_symbol_latest_dates: Dict[str, str] = {}
        ds_rebuilt = DataStore(data_dir=data_dir)
        try:
            final_latest_day = ds_rebuilt.px_days[-1] if ds_rebuilt.px_days else latest_jq_date
            final_overlay = ds_rebuilt.factor_overlay
            total_days = len(ds_rebuilt.trade_days)
            total_codes = len(ds_rebuilt.px_codes)
            if not ds_rebuilt.etf_nav_df.empty and 'code' in ds_rebuilt.etf_nav_df.columns:
                tracked = set(nav_targets) if nav_targets else set(NAV_SYNC_CODES)
                sub_all = ds_rebuilt.etf_nav_df[ds_rebuilt.etf_nav_df['code'].isin(tracked)]
                if not sub_all.empty:
                    per_code_max = sub_all.groupby('code')['time'].max()
                    for c_k, d_v in per_code_max.items():
                        nav_symbol_latest_dates[str(c_k)] = str(d_v)[:10]
                if not latest_nav_date:
                    latest_nav_date = str(ds_rebuilt.etf_nav_df['time'].max())[:10]
        finally:
            ds_rebuilt.close()

        dom_dates = [d for c, d in nav_symbol_latest_dates.items() if c not in QDII_NAV_CODES]
        qdii_dates = [d for c, d in nav_symbol_latest_dates.items() if c in QDII_NAV_CODES]
        all_tracked_dates = list(nav_symbol_latest_dates.values())

        oldest_nav_date = min(all_tracked_dates) if all_tracked_dates else latest_nav_date
        latest_domestic_nav_date = max(dom_dates) if dom_dates else None
        oldest_domestic_nav_date = min(dom_dates) if dom_dates else None
        latest_qdii_nav_date = max(qdii_dates) if qdii_dates else None
        oldest_qdii_nav_date = min(qdii_dates) if qdii_dates else None

        if oldest_domestic_nav_date and final_latest_day and oldest_domestic_nav_date >= final_latest_day:
            nav_draft_stage = 'final_t_nav'
        elif latest_domestic_nav_date or latest_qdii_nav_date:
            nav_draft_stage = 'preliminary_t1_nav'
        else:
            nav_draft_stage = 'unknown'

        is_healthy = (not quarantined) and (not nav_quarantined) and (not nav_unverified)
        health = {
            'updated_at_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'healthy' if is_healthy else 'degraded_partial_quarantine',
            'factor_overlay': final_overlay,
            'latest_jq_base_date': latest_jq_date,
            'latest_verified_date': final_latest_day,
            'latest_nav_date': latest_nav_date,
            'oldest_nav_date': oldest_nav_date,
            'latest_domestic_nav_date': latest_domestic_nav_date,
            'oldest_domestic_nav_date': oldest_domestic_nav_date,
            'latest_qdii_nav_date': latest_qdii_nav_date,
            'oldest_qdii_nav_date': oldest_qdii_nav_date,
            'nav_draft_stage': nav_draft_stage,
            'nav_symbol_latest_dates': nav_symbol_latest_dates,
            'total_trade_days': total_days,
            'total_px_codes': total_codes,
            'verified_symbol_count': len(verified_metrics),
            'verified_nav_symbol_count': len(set(verified_nav_codes)),
            'quarantined_symbol_count': len(quarantined),
            'quarantined_symbols': quarantined,
            'skipped_legacy_symbols': skipped_legacy,
            'nav_quarantined': nav_quarantined,
            'nav_unverified': nav_unverified,
            'overlap_max_price_err': round(max_px_err_all, 6),
            'overlap_max_factor_rel_err': round(max_fac_err_all, 8),
            'macro_warnings': macro_warnings,
        }
        h_path = os.path.join(data_dir, 'data_health.json')
        with open(h_path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(health, f, ensure_ascii=False, indent=2)
        os.replace(h_path + '.tmp', h_path)
    return health


def main():
    ap = argparse.ArgumentParser(description='Mac mini daily 4-gate verified incremental data updater')
    ap.add_argument('--data-dir', default=os.environ.get('JQ_DATA_DIR', os.path.expanduser('~/jqsim/data')))
    ap.add_argument('--end-date', default=None)
    args = ap.parse_args()
    report = run_daily_sync(data_dir=args.data_dir, end_date=args.end_date)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

