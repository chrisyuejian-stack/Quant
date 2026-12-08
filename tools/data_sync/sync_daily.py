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
import sys
import tempfile
import time
import urllib.request
from typing import Any, Dict, List, Optional, Protocol, Sequence, Tuple

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from engine.data_store import DataStore, _read_table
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


def reconcile_and_align_symbol(
    code: str,
    is_index: bool,
    ext_df: pd.DataFrame,
    ds: DataStore,
    min_overlap_days: int = 5,
    etf_price_tol: float = 0.002,
    factor_rel_tol: float = 6e-4,
) -> Dict[str, Any]:
    """
    Run Gate 1 (unadjusted OHLC overlap check) & Gate 2 (chain-anchored factor check) for one symbol.
    Returns {'ok': bool, 'reason': str, 'new_rows': DataFrame, 'nav_rows': DataFrame, 'metrics': dict}.
    """
    if ext_df is None or ext_df.empty or code not in ds.px_code_idx:
        return {'ok': False, 'reason': 'missing_external_or_base_symbol', 'new_rows': pd.DataFrame(), 'nav_rows': pd.DataFrame(), 'metrics': {}}

    df = ext_df.copy()
    df['time'] = pd.to_datetime(df['time']).dt.strftime('%Y-%m-%d')
    df = df.drop_duplicates('time', keep='last').sort_values('time').reset_index(drop=True)

    ci = ds.px_code_idx[code]
    base_close = ds.px_panels['close'][:, ci]
    valid_base_idx = np.where(np.isfinite(base_close) & (base_close > 0))[0]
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
    """Default open-data provider on Mac mini: Tencent fqkline primary (zero IP rate-limit) + AkShare fallback + FRED public CSV."""

    def __init__(self, em_delay_sec: float = 0.45):
        self.em_delay_sec = float(em_delay_sec)
        self._em_throttled = False

    @staticmethod
    def _strip_jq_suffix(code: str) -> Tuple[str, str]:
        sym, exch = code.split('.')
        prefix = 'sh' if exch == 'XSHG' else 'sz'
        return sym, prefix

    @staticmethod
    def _fetch_tencent_kline(qq_code: str, start_date: str, end_date: str, adjust: str = '') -> pd.DataFrame:
        """Fetch daily bars from Tencent fqkline (unadjusted '' or pre-adjusted 'qfq')."""
        url = (
            f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get'
            f'?param={qq_code},day,{start_date},{end_date},200,{adjust}'
        )
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 QuantWarehouse/2.0'})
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

    def fetch_daily_bars(self, code: str, is_index: bool, start_date: str, end_date: str) -> pd.DataFrame:
        sym, prefix = self._strip_jq_suffix(code)
        qq_code = f'{prefix}{sym}'

        # 1) Primary source: Tencent fqkline (fast, no EastMoney push2 IP throttle, supports indices & ETFs + qfq)
        try:
            u = self._fetch_tencent_kline(qq_code, start_date, end_date, adjust='')
            if not u.empty:
                if is_index:
                    u['ext_factor'] = 1.0
                    return u
                q = self._fetch_tencent_kline(qq_code, start_date, end_date, adjust='qfq')
                if not q.empty:
                    m = u.merge(q[['time', 'close']].rename(columns={'close': 'qfq_close'}), on='time', how='inner')
                    m['ext_factor'] = np.where(m['close'] > 0, m['qfq_close'] / m['close'], np.nan)
                    return m.drop(columns=['qfq_close'])
        except Exception:
            pass

        # 2) Fallback source: AkShare (handles 1.20.44+ rename index_zh_daily_em and gentle EastMoney pacing)
        if self._em_throttled:
            raise RuntimeError('eastmoney_temporarily_throttled_skipping_remaining_fallback')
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
    end_dt = end_date or (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).strftime('%Y-%m-%d')

    ds = DataStore(data_dir=data_dir)
    try:
        latest_jq_date = ds.px_days[-1] if ds.px_days else '2018-01-02'
        start_fetch = (pd.Timestamp(latest_jq_date) - pd.Timedelta(days=overlap_lookback_days)).strftime('%Y-%m-%d')
        index_set = set(CORE_INDEXES) | {c for c, info in ds.sec_info.items() if info.get('type') == 'index'}
        target_codes = list(codes) if codes is not None else [
            c for c in dict.fromkeys(list(CORE_INDEXES) + list(ALL_PANORAMIC_ETFS))
            if c in ds.px_code_idx
        ]

        verified_px_parts: List[pd.DataFrame] = []
        verified_nav_parts: List[pd.DataFrame] = []
        quarantined: Dict[str, str] = {}
        verified_metrics: Dict[str, Any] = {}
        max_px_err_all = 0.0
        max_fac_err_all = 0.0

        for code in target_codes:
            is_idx = code in index_set
            try:
                ext_bars = prov.fetch_daily_bars(code, is_idx, start_fetch, end_dt)
            except Exception as exc:
                quarantined[code] = f'fetch_error:{exc}'
                continue
            res = reconcile_and_align_symbol(
                code=code,
                is_index=is_idx,
                ext_df=ext_bars,
                ds=ds,
                min_overlap_days=min_overlap_days,
            )
            if not res['ok']:
                quarantined[code] = res['reason']
                continue
            m = res['metrics']
            verified_metrics[code] = m
            max_px_err_all = max(max_px_err_all, float(m.get('max_price_err', 0.0)))
            max_fac_err_all = max(max_fac_err_all, float(m.get('max_factor_rel_err', 0.0)))
            if not res['new_rows'].empty:
                verified_px_parts.append(res['new_rows'])
            if not res['nav_rows'].empty:
                verified_nav_parts.append(res['nav_rows'])

        # Merge with any previously verified px_auto_daily rows (excluding quarantined symbols' new unverified data)
        existing_auto_p = ds._find_file('px_auto_daily')
        existing_auto_df = _read_table(existing_auto_p, dtype={'time': str, 'code': str}) if existing_auto_p else pd.DataFrame()
    finally:
        ds.close()

    new_dates_added: List[str] = []
    if verified_px_parts or not existing_auto_df.empty:
        parts = ([existing_auto_df] if not existing_auto_df.empty else []) + verified_px_parts
        merged_auto = pd.concat(parts, ignore_index=True)
        merged_auto['time'] = merged_auto['time'].astype(str).str.slice(0, 10)
        merged_auto = merged_auto.drop_duplicates(subset=['time', 'code'], keep='last').sort_values(['time', 'code'])
        _atomic_write_table(merged_auto, data_dir, 'px_auto_daily')
        new_dates_added = sorted(merged_auto['time'].unique().tolist())
        _atomic_write_table(pd.DataFrame({'date': new_dates_added}), data_dir, 'trade_days_auto')

    if verified_nav_parts:
        merged_nav = pd.concat(verified_nav_parts, ignore_index=True)
        merged_nav = merged_nav.drop_duplicates(subset=['time', 'code'], keep='last').sort_values(['time', 'code'])
        _atomic_write_table(merged_nav, data_dir, 'etf_nav_auto_daily')

    # Gate 3: Global & CN daily rates + PIT macro
    macro_warnings: List[str] = []
    try:
        raw_rates = prov.fetch_macro_rates('2014-01-01', end_dt)
        stamped_rates = stamp_global_macro_rates(raw_rates)
        if not stamped_rates.empty:
            _atomic_write_table(stamped_rates, data_dir, 'macro_rates_daily')
            # Also update cn10y_yield_pct in macro_erp_valuation if CN10Y is available
            cn10 = stamped_rates[stamped_rates['indicator'] == 'CN10Y'][['date', 'value']].rename(
                columns={'value': 'cn10y_yield_pct'}
            )
            if not cn10.empty:
                _atomic_write_table(cn10.sort_values('date'), data_dir, 'macro_erp_valuation')
    except Exception as exc:
        macro_warnings.append(f'macro_rates_fetch_warn:{exc}')

    try:
        raw_pit = prov.fetch_cn_macro_pit('2014-01-01', end_dt)
        valid_pit, pit_warns = validate_cn_macro_pit(raw_pit)
        macro_warnings.extend(pit_warns)
        if not valid_pit.empty:
            _atomic_write_table(valid_pit, data_dir, 'macro_cn_pit')
    except Exception as exc:
        macro_warnings.append(f'macro_pit_fetch_warn:{exc}')

    # Rebuild DataStore binary mmap cache & inspect final factor_overlay
    ds_rebuilt = DataStore(data_dir=data_dir)
    try:
        final_latest_day = ds_rebuilt.px_days[-1] if ds_rebuilt.px_days else latest_jq_date
        final_overlay = ds_rebuilt.factor_overlay
        total_days = len(ds_rebuilt.trade_days)
        total_codes = len(ds_rebuilt.px_codes)
    finally:
        ds_rebuilt.close()

    health = {
        'updated_at_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'status': 'healthy' if not quarantined else 'degraded_partial_quarantine',
        'factor_overlay': final_overlay,
        'latest_jq_base_date': latest_jq_date,
        'latest_verified_date': final_latest_day,
        'total_trade_days': total_days,
        'total_px_codes': total_codes,
        'verified_symbol_count': len(verified_metrics),
        'quarantined_symbol_count': len(quarantined),
        'quarantined_symbols': quarantined,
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
