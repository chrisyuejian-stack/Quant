# -*- coding: utf-8 -*-
"""
回测产物预聚合器（PROTOCOL v1）：
将 result.csv / position.csv / transaction.csv / log.txt 预聚合成前端开箱即用的 4 个轻量 JSON：
- curve.json（含月度热力图与可选聚宽官方参考曲线）
- positions.json（6 大类资产堆叠占比 + 期末持仓快照）
- signals.json（Kernel 三路 raw/confirmed 序列 + 确认延迟卡档区间 + 熔断事件）
- transactions.json（汇总 + 单标的归因 + 逐笔明细）
"""
import json
import csv
import math
import os
import re
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

GROWTH_CODES = {
    '159915.XSHE', '512480.XSHG', '159995.XSHE', '515880.XSHG',
    '562500.XSHG', '159992.XSHE', '512660.XSHG', '510300.XSHG',
}
CATEGORIES = ['1000ETF', '主动小盘股', '成长ETF', '转债ETF', '红利', '现金']


def _safe_float(val: Any, default: float = 0.0, ndigits: Optional[int] = None) -> float:
    try:
        f = float(val)
        if not math.isfinite(f):
            return default
        return round(f, ndigits) if ndigits is not None else f
    except Exception:
        return default


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        s = str(val).replace('股', '').strip()
        return int(float(s))
    except Exception:
        return default


def _categorize(code: str) -> str:
    if code == '512100.XSHG':
        return '1000ETF'
    if code == '515080.XSHG':
        return '红利'
    if code == '511380.XSHG':
        return '转债ETF'
    if code in GROWTH_CODES:
        return '成长ETF'
    return '主动小盘股'


def _write_json(path: str, data: dict):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def _compute_rolling_window_stats(
    dates: List[str],
    eq: np.ndarray,
    window: int,
    include_histogram: bool = False,
) -> dict:
    n = len(eq)
    if n <= window:
        out: Dict[str, Any] = {
            'window_days': window,
            'count': 0,
            'win_rate_pct': None,
            'median_pct': None,
            'mean_pct': None,
            'p05_pct': None,
            'p25_pct': None,
            'p75_pct': None,
            'p95_pct': None,
            'min_pct': None,
            'min_start': None,
            'min_end': None,
            'max_pct': None,
            'max_start': None,
            'max_end': None,
        }
        if include_histogram:
            out['histogram'] = []
        return out

    denom = np.where(eq[:-window] > 1e-12, eq[:-window], np.nan)
    rets = (eq[window:] / denom - 1.0) * 100.0
    valid_mask = np.isfinite(rets)
    valid = rets[valid_mask]
    if len(valid) == 0:
        return _compute_rolling_window_stats(dates[:0], np.array([], dtype=float), window, include_histogram)

    valid_indices = np.nonzero(valid_mask)[0]
    min_pos = int(valid_indices[int(np.argmin(valid))])
    max_pos = int(valid_indices[int(np.argmax(valid))])

    out = {
        'window_days': window,
        'count': int(len(valid)),
        'win_rate_pct': _safe_float(float(np.mean(valid > 0.0) * 100.0), 0.0, 2),
        'median_pct': _safe_float(float(np.median(valid)), 0.0, 2),
        'mean_pct': _safe_float(float(np.mean(valid)), 0.0, 2),
        'p05_pct': _safe_float(float(np.percentile(valid, 5)), 0.0, 2),
        'p25_pct': _safe_float(float(np.percentile(valid, 25)), 0.0, 2),
        'p75_pct': _safe_float(float(np.percentile(valid, 75)), 0.0, 2),
        'p95_pct': _safe_float(float(np.percentile(valid, 95)), 0.0, 2),
        'min_pct': _safe_float(float(rets[min_pos]), 0.0, 2),
        'min_start': dates[min_pos],
        'min_end': dates[min_pos + window],
        'max_pct': _safe_float(float(rets[max_pos]), 0.0, 2),
        'max_start': dates[max_pos],
        'max_end': dates[max_pos + window],
    }
    if include_histogram:
        bins = [
            ('<-20%', -1e9, -20.0, True),
            ('-20~-10%', -20.0, -10.0, True),
            ('-10~0%', -10.0, 0.0, True),
            ('0~10%', 0.0, 10.0, False),
            ('10~20%', 10.0, 20.0, False),
            ('20~40%', 20.0, 40.0, False),
            ('>=40%', 40.0, 1e9, False),
        ]
        hist = []
        for label, lo, hi, neg in bins:
            if hi >= 1e8:
                cnt = int(np.sum(valid >= lo))
            else:
                cnt = int(np.sum((valid >= lo) & (valid < hi)))
            hist.append({'label': label, 'count': cnt, 'negative': neg})
        out['histogram'] = hist
    return out


def _compute_top_drawdowns(dates: List[str], eq: np.ndarray, top_n: int = 5) -> List[dict]:
    n = len(eq)
    if n < 2:
        return []
    episodes: List[dict] = []
    peak_idx = 0
    peak_val = float(eq[0])
    in_dd = False
    trough_idx = 0
    trough_dd = 0.0

    for i in range(1, n):
        v = float(eq[i])
        if v >= peak_val * (1.0 - 1e-9):
            if in_dd and trough_dd <= -1.0:
                episodes.append({
                    'peak_date': dates[peak_idx],
                    'trough_date': dates[trough_idx],
                    'recovery_date': dates[i],
                    'depth_pct': _safe_float(trough_dd, 0.0, 2),
                    'peak_to_trough_days': int(trough_idx - peak_idx),
                    'underwater_days': int(i - peak_idx),
                    'recovered': True,
                })
            peak_idx = i
            peak_val = v
            in_dd = False
            trough_idx = i
            trough_dd = 0.0
        else:
            dd = (v / peak_val - 1.0) * 100.0 if peak_val > 0 else 0.0
            if not in_dd:
                in_dd = True
                trough_idx = i
                trough_dd = dd
            elif dd < trough_dd:
                trough_idx = i
                trough_dd = dd

    if in_dd and trough_dd <= -1.0:
        episodes.append({
            'peak_date': dates[peak_idx],
            'trough_date': dates[trough_idx],
            'recovery_date': None,
            'depth_pct': _safe_float(trough_dd, 0.0, 2),
            'peak_to_trough_days': int(trough_idx - peak_idx),
            'underwater_days': int((n - 1) - peak_idx),
            'recovered': False,
        })

    episodes.sort(key=lambda x: x['depth_pct'])
    return episodes[:top_n]


def _compute_dynamic_regimes(
    dates: List[str],
    eq: np.ndarray,
    bench_eq: np.ndarray,
    threshold: float = 0.15,
) -> List[dict]:
    n = len(dates)
    if n < 2:
        return []

    # Zigzag pivot detection on benchmark equity using ±threshold reversal
    pivots: List[tuple] = []  # (idx, 'high'|'low')
    state = 0  # 0=unknown, 1=bull(looking for high), -1=bear(looking for low)
    hi_idx = 0
    lo_idx = 0
    hi_val = float(bench_eq[0])
    lo_val = float(bench_eq[0])

    for i in range(1, n):
        v = float(bench_eq[i])
        if not math.isfinite(v) or v <= 0:
            continue
        if state == 0:
            if v > hi_val:
                hi_val, hi_idx = v, i
            if v < lo_val:
                lo_val, lo_idx = v, i
            if lo_val > 0 and v / lo_val - 1.0 >= threshold:
                state = 1
                pivots.append((lo_idx, 'low'))
                hi_val, hi_idx = v, i
            elif hi_val > 0 and v / hi_val - 1.0 <= -threshold:
                state = -1
                pivots.append((hi_idx, 'high'))
                lo_val, lo_idx = v, i
        elif state == 1:
            if v >= hi_val:
                hi_val, hi_idx = v, i
            elif hi_val > 0 and v / hi_val - 1.0 <= -threshold:
                pivots.append((hi_idx, 'high'))
                state = -1
                lo_val, lo_idx = v, i
        else:
            if v <= lo_val:
                lo_val, lo_idx = v, i
            elif lo_val > 0 and v / lo_val - 1.0 >= threshold:
                pivots.append((lo_idx, 'low'))
                state = 1
                hi_val, hi_idx = v, i

    # Build contiguous segments spanning [0, n-1]
    cuts = [0]
    for p_idx, _ in pivots:
        if p_idx > cuts[-1] and p_idx < n - 1:
            cuts.append(p_idx)
    if cuts[-1] != n - 1:
        cuts.append(n - 1)

    raw_segs = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b <= a:
            continue
        b_ret = (float(bench_eq[b]) / float(bench_eq[a]) - 1.0) * 100.0 if bench_eq[a] > 0 else 0.0
        kind = 'bull' if b_ret >= 0 else 'bear'
        if raw_segs and raw_segs[-1][2] == kind:
            raw_segs[-1] = (raw_segs[-1][0], b, kind)
        else:
            raw_segs.append((a, b, kind))

    regimes = []
    for a, b, kind in raw_segs:
        s_ret = (float(eq[b]) / float(eq[a]) - 1.0) * 100.0 if eq[a] > 0 else 0.0
        b_ret = (float(bench_eq[b]) / float(bench_eq[a]) - 1.0) * 100.0 if bench_eq[a] > 0 else 0.0
        sub_eq = eq[a:b + 1]
        sub_peak = np.maximum.accumulate(sub_eq)
        sub_dd = float(np.min(sub_eq / np.where(sub_peak > 0, sub_peak, 1.0) - 1.0) * 100.0)
        regimes.append({
            'kind': kind,
            'start_date': dates[a],
            'end_date': dates[b],
            'trading_days': int(b - a + 1),
            'strategy_pct': _safe_float(s_ret, 0.0, 2),
            'benchmark_pct': _safe_float(b_ret, 0.0, 2),
            'excess_pct': _safe_float(s_ret - b_ret, 0.0, 2),
            'strategy_max_dd_pct': _safe_float(sub_dd, 0.0, 2),
        })
    return regimes


def _build_holding_experience(dates: List[str], eq: np.ndarray, bench_eq: np.ndarray) -> dict:
    return {
        'rolling_1y': _compute_rolling_window_stats(dates, eq, window=244, include_histogram=True),
        'rolling_6m': _compute_rolling_window_stats(dates, eq, window=122, include_histogram=False),
        'top_drawdowns': _compute_top_drawdowns(dates, eq, top_n=5),
        'regimes': _compute_dynamic_regimes(dates, eq, bench_eq, threshold=0.15),
    }


def _build_curve(run_dir: str, job_id: str, ref_prefix: Optional[str], initial_cash: float) -> dict:
    res_path = os.path.join(run_dir, 'result.csv')
    if not os.path.isfile(res_path) or os.path.getsize(res_path) == 0:
        return {
            'job_id': job_id,
            'dates': [],
            'strategy_ret': [],
            'benchmark_ret': [],
            'excess_ret': [],
            'drawdown': [],
            'total_value': [],
            'daily_buy': [],
            'daily_sell': [],
            'monthly_returns': [],
        }

    r = pd.read_csv(res_path)
    if r.empty:
        return {
            'job_id': job_id,
            'dates': [],
            'strategy_ret': [],
            'benchmark_ret': [],
            'excess_ret': [],
            'drawdown': [],
            'total_value': [],
            'daily_buy': [],
            'daily_sell': [],
            'monthly_returns': [],
        }

    r['date'] = r['时间'].astype(str).str.slice(0, 10)
    strat = r['策略收益'].astype(float)
    bench = r['基准收益'].astype(float)
    excess = r['超额收益(%)'].astype(float)
    eq = 1.0 + strat / 100.0
    bench_eq = 1.0 + bench / 100.0
    dd = (eq / eq.cummax().clip(lower=1.0) - 1.0) * 100.0

    dt_idx = pd.to_datetime(r['date'])
    eq_s = pd.Series(eq.values, index=dt_idx)
    monthly = []
    prev_val = 1.0
    for (y, m), grp in eq_s.groupby([eq_s.index.year, eq_s.index.month]):
        end_val = float(grp.iloc[-1])
        ret = (end_val / prev_val - 1.0) * 100.0 if prev_val > 0 else 0.0
        monthly.append({'year': int(y), 'month': int(m), 'ret_pct': _safe_float(ret, 0.0, 2)})
        prev_val = end_val

    dates = r['date'].tolist()
    out: Dict[str, Any] = {
        'job_id': job_id,
        'dates': dates,
        'strategy_ret': [_safe_float(x, 0.0, 2) for x in strat],
        'benchmark_ret': [_safe_float(x, 0.0, 2) for x in bench],
        'excess_ret': [_safe_float(x, 0.0, 2) for x in excess],
        'drawdown': [_safe_float(x, 0.0, 2) for x in dd],
        'total_value': [_safe_float(initial_cash * (1.0 + x / 100.0), initial_cash, 2) for x in strat],
        'daily_buy': [_safe_float(x, 0.0, 2) for x in r['当日买入']] if '当日买入' in r.columns else [0.0] * len(dates),
        'daily_sell': [_safe_float(x, 0.0, 2) for x in r['当日卖出']] if '当日卖出' in r.columns else [0.0] * len(dates),
        'monthly_returns': monthly,
        'experience': _build_holding_experience(dates, eq.to_numpy(dtype=float), bench_eq.to_numpy(dtype=float)),
    }

    if ref_prefix:
        ref_res = ref_prefix + '_result.csv'
        if os.path.isfile(ref_res):
            try:
                rr = pd.read_csv(ref_res)
                rr['date'] = rr['时间'].astype(str).str.slice(0, 10)
                ref_map = dict(zip(rr['date'], rr['策略收益'].astype(float)))
                out['ref_strategy_ret'] = [
                    _safe_float(ref_map[d], 0.0, 2) if d in ref_map else None for d in dates
                ]
            except Exception:
                pass

    return out


def _read_position_df(pos_path: str) -> pd.DataFrame:
    if not os.path.isfile(pos_path) or os.path.getsize(pos_path) == 0:
        return pd.DataFrame()
    with open(pos_path, 'r', encoding='utf-8', newline='') as handle:
        rows = list(csv.reader(handle))
    if not rows or not rows[0]:
        return pd.DataFrame()
    header, records = rows[0], rows[1:]
    if len(header) == 16 and '总资产' not in header:
        # Official security rows include total assets but Cash rows omit that field.
        header = header[:-1] + ['总资产', header[-1]]
        records = [row[:-1] + ['', row[-1]] if len(row) == 16 else row for row in records if row]
    return pd.DataFrame(records, columns=header)


def _load_run_summary(run_dir: str) -> dict:
    sum_path = os.path.join(run_dir, 'summary.json')
    if os.path.isfile(sum_path):
        try:
            with open(sum_path, 'r', encoding='utf-8') as f:
                obj = json.load(f)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {}


def _is_v219_run(run_dir: str, summary: dict, unique_codes: set) -> bool:
    strat = str(summary.get('strategy') or '')
    if 'adaptive_satellite' in strat:
        return True
    log_path = os.path.join(run_dir, 'log.txt')
    if os.path.isfile(log_path):
        try:
            with open(log_path, 'r', encoding='utf-8', errors='replace') as f:
                head = f.read(65536)
            if 'raw_position ' in head and 'confirmed_smallcap' in head:
                return True
        except Exception:
            pass
    if {'512100.XSHG', '515080.XSHG', '511380.XSHG'}.issubset(unique_codes) and len(unique_codes) > 8:
        return True
    return False


def _classify_generic_asset(code: str, name: str, kind: str) -> str:
    nm = name.upper()
    if any(k in nm for k in ('纳指', '纳斯达克', '标普', '道琼斯', '日经', '恒生', '恒科', '港股', '德国', '美国', 'QDII', '海外')):
        return '海外QDII'
    if any(k in nm for k in ('黄金', '豆粕', '有色', '商品', '原油', '能源化工')):
        return '黄金·商品'
    if any(k in nm for k in ('转债', '国债', '政金债', '城投', '短融', '信用债', '债券')) or code.startswith(('11', '12', '511')):
        return '债券·转债'
    if any(k in nm for k in ('货币', '添益', '银华日利', '保证金')):
        return '货币·现金管理'
    if any(k in nm for k in ('红利', '低波', '高股息', '现金流', '价值')):
        return '红利·价值'
    if kind == '基金' or 'ETF' in nm or 'LOF' in nm or code.startswith(('51', '56', '58', '159')):
        return '宽基·行业ETF'
    return 'A股个股'


def _pairwise_corr_matrix(series_list: List[np.ndarray], mask: Optional[np.ndarray] = None, min_obs: int = 12) -> List[List[Optional[float]]]:
    k = len(series_list)
    mat: List[List[Optional[float]]] = [[None] * k for _ in range(k)]
    for i in range(k):
        mat[i][i] = 1.0
        for j in range(i + 1, k):
            a = series_list[i]
            b = series_list[j]
            valid = np.isfinite(a) & np.isfinite(b)
            if mask is not None:
                valid = valid & mask
            if int(np.sum(valid)) < min_obs:
                continue
            xa = a[valid]
            xb = b[valid]
            sa = float(np.std(xa, ddof=1))
            sb = float(np.std(xb, ddof=1))
            if sa <= 1e-10 or sb <= 1e-10:
                continue
            c = float(np.corrcoef(xa, xb)[0, 1])
            if math.isfinite(c):
                val = _safe_float(max(-1.0, min(1.0, c)), 0.0, 3)
                mat[i][j] = val
                mat[j][i] = val
    return mat


def _build_sleeve_risk_analytics(
    p: pd.DataFrame,
    run_dir: str,
    all_dates: List[str],
    non_cash_cats: List[str],
    w_piv: pd.DataFrame,
    curve_total_value: Optional[List[float]],
) -> Optional[dict]:
    n = len(all_dates)
    if n < 5 or not non_cash_cats or not curve_total_value or len(curve_total_value) != n:
        return None
    if '市值/价值' not in p.columns:
        return None

    tv = np.asarray(curve_total_value, dtype=float)
    if not np.all(np.isfinite(tv)) or np.any(tv <= 0):
        return None

    p_mv = p[['日期', 'cat', '市值/价值']].copy()
    p_mv['mv'] = p_mv['市值/价值'].map(lambda x: _safe_float(x, 0.0))
    mv_piv = p_mv.pivot_table(index='日期', columns='cat', values='mv', aggfunc='sum').fillna(0.0)
    mv_piv = mv_piv.reindex(all_dates, fill_value=0.0)
    for c in non_cash_cats:
        if c not in mv_piv.columns:
            mv_piv[c] = 0.0

    # Map security codes to sleeve categories to aggregate daily net cash flows from transaction.csv
    code_to_cat = p.groupby('code')['cat'].last().to_dict()
    flow_piv = pd.DataFrame(0.0, index=all_dates, columns=non_cash_cats)
    tx_path = os.path.join(run_dir, 'transaction.csv')
    if os.path.isfile(tx_path) and os.path.getsize(tx_path) > 0:
        try:
            tx = pd.read_csv(tx_path)
            if not tx.empty:
                tx_dates = tx['日期'].astype(str).str.slice(0, 10)
                tx_codes = tx['code'] if 'code' in tx.columns else tx['标的'].astype(str).str.extract(r'\(([^)]+)\)')[0].fillna('')
                tx_side = tx['交易类型'].astype(str)
                tx_amt = tx['成交额'].map(lambda x: abs(_safe_float(x, 0.0)))
                tx_fee = tx['手续费'].map(lambda x: abs(_safe_float(x, 0.0))) if '手续费' in tx.columns else 0.0
                signed_flow = np.where(tx_side == '买', tx_amt + tx_fee, -tx_amt + tx_fee)
                tx_cat = tx_codes.map(lambda c: code_to_cat.get(str(c)))
                tx_df = pd.DataFrame({'日期': tx_dates, 'cat': tx_cat, 'flow': signed_flow})
                tx_df = tx_df[tx_df['cat'].isin(non_cash_cats)]
                if not tx_df.empty:
                    fp = tx_df.pivot_table(index='日期', columns='cat', values='flow', aggfunc='sum').fillna(0.0)
                    fp = fp.reindex(index=all_dates, columns=non_cash_cats, fill_value=0.0)
                    flow_piv = fp
        except Exception:
            pass

    port_r = tv[1:] / tv[:-1] - 1.0
    total_ret = float(tv[-1] / tv[0] - 1.0)
    var_p = float(np.var(port_r, ddof=1)) if len(port_r) > 1 else 0.0

    # Cariño logarithmic linking factors for exact multi-period return attribution
    def _carino(r: float) -> float:
        if abs(r) < 1e-8 or r <= -0.999999:
            return 1.0
        return math.log1p(r) / r

    k_total = _carino(total_ret)
    k_daily = np.array([_carino(float(r)) for r in port_r], dtype=float)

    # Locate main peak-to-trough max drawdown window on total_value
    peaks = np.maximum.accumulate(tv)
    dd_arr = tv / peaks - 1.0
    trough_idx = int(np.argmin(dd_arr))
    peak_idx = int(np.argmax(tv[:trough_idx + 1])) if trough_idx > 0 else 0
    peak_tv = float(tv[peak_idx]) if tv[peak_idx] > 0 else 1.0

    sleeves_out: List[dict] = []
    standalone_map: Dict[str, np.ndarray] = {}

    for c in non_cash_cats:
        mv_arr = mv_piv[c].to_numpy(dtype=float)
        fl_arr = flow_piv[c].to_numpy(dtype=float)
        w_arr = w_piv[c].to_numpy(dtype=float)

        pnl = mv_arr[1:] - mv_arr[:-1] - fl_arr[1:]
        contrib = pnl / tv[:-1]
        cap_base = mv_arr[:-1] + np.maximum(fl_arr[1:], 0.0)
        standalone = np.where(cap_base > 1.0, pnl / np.where(cap_base > 1.0, cap_base, 1.0), np.nan)
        standalone_map[c] = standalone

        active_days = int(np.sum(np.isfinite(standalone)))
        ret_contrib = float(np.sum(k_daily * contrib) / k_total * 100.0) if abs(k_total) > 1e-12 else float(np.sum(contrib) * 100.0)

        if var_p > 1e-12 and len(port_r) > 2:
            cov_cp = float(np.cov(contrib, port_r, ddof=1)[0, 1])
            rc_pct = (cov_cp / var_p) * 100.0
        else:
            rc_pct = 0.0

        dd_contrib = float(np.sum(pnl[peak_idx:trough_idx]) / peak_tv * 100.0) if trough_idx > peak_idx else 0.0
        valid_sa = standalone[np.isfinite(standalone)]
        ann_vol = float(np.std(valid_sa, ddof=1) * math.sqrt(244.0) * 100.0) if len(valid_sa) > 2 else 0.0

        sleeves_out.append({
            'name': c,
            'avg_weight_pct': _safe_float(float(np.mean(w_arr)), 0.0, 2),
            'max_weight_pct': _safe_float(float(np.max(w_arr)), 0.0, 2),
            'active_days': active_days,
            'return_contrib_pct': _safe_float(ret_contrib, 0.0, 2),
            'risk_contrib_pct': _safe_float(rc_pct, 0.0, 2),
            'dd_contrib_pct': _safe_float(dd_contrib, 0.0, 2),
            'standalone_ann_vol_pct': _safe_float(ann_vol, 0.0, 2),
        })

    # Conditional correlation matrix: normal vs downside crisis days (worst 20% portfolio days with r < 0)
    corr_labels = [s['name'] for s in sleeves_out if s['active_days'] >= 20]
    corr_block: Dict[str, Any] = {
        'labels': corr_labels,
        'normal': [],
        'crisis': [],
        'delta': [],
        'crisis_days': 0,
        'crisis_threshold_pct': None,
    }
    if len(corr_labels) >= 2:
        q20 = float(np.quantile(port_r, 0.20))
        thresh = min(q20, -1e-6)
        crisis_mask = port_r <= thresh
        series_list = [standalone_map[lbl] for lbl in corr_labels]
        normal_m = _pairwise_corr_matrix(series_list, mask=None, min_obs=15)
        crisis_m = _pairwise_corr_matrix(series_list, mask=crisis_mask, min_obs=12)
        k = len(corr_labels)
        delta_m: List[List[Optional[float]]] = [[None] * k for _ in range(k)]
        for i in range(k):
            delta_m[i][i] = 0.0
            for j in range(k):
                if i != j and normal_m[i][j] is not None and crisis_m[i][j] is not None:
                    delta_m[i][j] = _safe_float(crisis_m[i][j] - normal_m[i][j], 0.0, 3)
        corr_block = {
            'labels': corr_labels,
            'normal': normal_m,
            'crisis': crisis_m,
            'delta': delta_m,
            'crisis_days': int(np.sum(crisis_mask)),
            'crisis_threshold_pct': _safe_float(thresh * 100.0, 0.0, 2),
        }

    return {
        'max_dd_window': {
            'peak_date': all_dates[peak_idx],
            'trough_date': all_dates[trough_idx],
            'depth_pct': _safe_float(float(dd_arr[trough_idx] * 100.0), 0.0, 2),
        },
        'sleeves': sleeves_out,
        'correlation': corr_block,
    }


def _build_positions(
    run_dir: str,
    job_id: str,
    curve_dates: List[str],
    curve_total_value: Optional[List[float]] = None,
) -> dict:
    pos_path = os.path.join(run_dir, 'position.csv')
    p = _read_position_df(pos_path)
    summary = _load_run_summary(run_dir)
    custom_groups = summary.get('asset_groups') if isinstance(summary.get('asset_groups'), dict) else None

    def _empty_positions(cats: List[str], mode: str) -> dict:
        return {
            'job_id': job_id,
            'grouping_mode': mode,
            'dates': curve_dates,
            'categories': cats,
            'weights': {c: ([100.0] * len(curve_dates) if c == '现金' else [0.0] * len(curve_dates)) for c in cats},
            'latest_snapshot': [],
        }

    default_empty_cats = (
        list(custom_groups.keys()) + ['现金']
        if custom_groups
        else (CATEGORIES if _is_v219_run(run_dir, summary, set()) else ['现金'])
    )
    default_empty_mode = 'custom_groups' if custom_groups else ('v219_sleeves' if len(default_empty_cats) > 1 else 'by_asset')

    if p.empty or '标的' not in p.columns:
        return _empty_positions(default_empty_cats, default_empty_mode)

    p = p[p['标的'].astype(str) != 'Cash'].copy()
    if p.empty:
        return _empty_positions(default_empty_cats, default_empty_mode)

    p['日期'] = p['日期'].astype(str).str.slice(0, 10)
    p['code'] = p['标的'].astype(str).str.extract(r'\(([^)]+)\)')[0].fillna(p['标的'].astype(str))
    p['name'] = p['标的'].astype(str).str.replace(r'\(.*\)', '', regex=True).str.strip()
    p['kind'] = p['品种'].astype(str) if '品种' in p.columns else ''
    p['w'] = p['仓位占比'].astype(str).str.rstrip('%').map(lambda x: _safe_float(x, 0.0))

    unique_codes = set(p['code'].dropna().unique().tolist())

    # 三级自适应持仓分类：L1 策略自声明 asset_groups > L2 V2.19 兼容 > L3A 少标的直出 (<=8) > L3B 资产大类聚合
    if custom_groups:
        grouping_mode = 'custom_groups'
        code_to_group: Dict[str, str] = {}
        ordered_sleeves: List[str] = []
        for g_name, codes in custom_groups.items():
            g_str = str(g_name)
            if g_str != '现金' and g_str not in ordered_sleeves:
                ordered_sleeves.append(g_str)
            if isinstance(codes, list):
                for c in codes:
                    code_to_group[str(c)] = g_str
        p['cat'] = p['code'].map(lambda c: code_to_group.get(c, '其他持仓'))
        if (p['cat'] == '其他持仓').any() and '其他持仓' not in ordered_sleeves:
            ordered_sleeves.append('其他持仓')
        categories = ordered_sleeves + ['现金']
    elif _is_v219_run(run_dir, summary, unique_codes):
        grouping_mode = 'v219_sleeves'
        p['cat'] = p['code'].map(_categorize)
        categories = list(CATEGORIES)
    elif len(unique_codes) <= 8:
        grouping_mode = 'by_asset'
        code_name_df = p.groupby('code', as_index=False).agg({'name': 'last', 'w': 'sum'}).sort_values('w', ascending=False)
        name_counts = code_name_df['name'].value_counts().to_dict()
        code_label_map: Dict[str, str] = {}
        ordered_assets: List[str] = []
        for _, r_cn in code_name_df.iterrows():
            c_val = str(r_cn['code'])
            n_val = str(r_cn['name']) or c_val
            lbl = f'{n_val}({c_val.split(".")[0]})' if name_counts.get(n_val, 0) > 1 or n_val == '现金' else n_val
            code_label_map[c_val] = lbl
            ordered_assets.append(lbl)
        p['cat'] = p['code'].map(code_label_map)
        categories = ordered_assets + ['现金']
    else:
        grouping_mode = 'by_asset_class'
        p['cat'] = [
            _classify_generic_asset(c, n, k)
            for c, n, k in zip(p['code'], p['name'], p['kind'])
        ]
        bucket_weights = p.groupby('cat')['w'].sum().sort_values(ascending=False)
        categories = [str(cat) for cat in bucket_weights.index if str(cat) != '现金'] + ['现金']

    non_cash_cats = [c for c in categories if c != '现金']
    piv = p.pivot_table(index='日期', columns='cat', values='w', aggfunc='sum').fillna(0.0)
    all_dates = curve_dates if curve_dates else sorted(piv.index.tolist())
    piv = piv.reindex(all_dates, fill_value=0.0)
    for c in non_cash_cats:
        if c not in piv.columns:
            piv[c] = 0.0
    piv['现金'] = (100.0 - piv[non_cash_cats].sum(axis=1)).clip(lower=0.0) if non_cash_cats else 100.0

    last_date = curve_dates[-1] if curve_dates else p['日期'].max()
    last_rows = p[p['日期'] == last_date]
    latest_snapshot = []
    for _, row in last_rows.iterrows():
        latest_snapshot.append({
            'date': str(row['日期']),
            'code': str(row['code']),
            'name': str(row['name']),
            'category': str(row['cat']),
            'shares': _safe_int(row.get('数量', 0)),
            'close': _safe_float(row.get('收盘价/结算价', 0.0), 0.0, 3),
            'market_value': _safe_float(row.get('市值/价值', 0.0), 0.0, 2),
            'avg_cost': _safe_float(row.get('开仓均价', 0.0), 0.0, 3),
            'float_pnl': _safe_float(row.get('盈亏/逐笔浮盈', 0.0), 0.0, 2),
            'weight_pct': _safe_float(row['w'], 0.0, 2),
        })
    latest_snapshot.sort(key=lambda x: x['weight_pct'], reverse=True)

    risk_analytics = _build_sleeve_risk_analytics(
        p=p,
        run_dir=run_dir,
        all_dates=all_dates,
        non_cash_cats=non_cash_cats,
        w_piv=piv,
        curve_total_value=curve_total_value,
    )

    out_pos: Dict[str, Any] = {
        'job_id': job_id,
        'grouping_mode': grouping_mode,
        'dates': all_dates,
        'categories': categories,
        'weights': {c: [_safe_float(x, 0.0, 2) for x in piv[c]] for c in categories},
        'latest_snapshot': latest_snapshot,
    }
    if risk_analytics is not None:
        out_pos['risk_analytics'] = risk_analytics
    return out_pos


def _find_stuck_spells(series_name: str, dates: List[str], raws: List[Optional[float]], confs: List[Optional[float]], min_len: int = 4) -> List[dict]:
    spells = []
    run = []
    for d, rv, cv in zip(dates, raws, confs):
        if rv is not None and cv is not None and rv < cv:
            run.append((d, cv))
        else:
            if len(run) >= min_len:
                spells.append({
                    'series': series_name,
                    'start_date': run[0][0],
                    'end_date': run[-1][0],
                    'periods': len(run),
                    'confirmed_val': run[0][1],
                })
            run = []
    if len(run) >= min_len:
        spells.append({
            'series': series_name,
            'start_date': run[0][0],
            'end_date': run[-1][0],
            'periods': len(run),
            'confirmed_val': run[0][1],
        })
    return spells


def _build_signals(run_dir: str, job_id: str) -> dict:
    log_path = os.path.join(run_dir, 'log.txt')
    rec_path = os.path.join(run_dir, 'records.json')
    rebal_dates: List[str] = []
    s_tot_r: List[Optional[float]] = []
    s_tot_c: List[Optional[float]] = []
    s_sc_r: List[Optional[float]] = []
    s_sc_c: List[Optional[float]] = []
    s_ac_r: List[Optional[float]] = []
    s_ac_c: List[Optional[float]] = []
    breakers: List[dict] = []

    if os.path.isfile(log_path):
        pat_exec = re.compile(r'执行日 (\d{4}-\d\d-\d\d)')
        pat_pos = re.compile(r'raw_position ([\d.]+)% \| confirmed ([\d.]+)%')
        pat_sc = re.compile(r'raw_smallcap ([\d.]+)% \| confirmed_smallcap ([\d.]+)%')
        pat_act = re.compile(r'raw_active ([\d.]+)% \| confirmed_active ([\d.]+)%')
        pat_code = re.compile(r'(\d{6}\.XSH[GE])')

        with open(log_path, 'r', encoding='utf-8', errors='replace') as f:
            for line in f:
                md = pat_exec.search(line)
                if md:
                    rebal_dates.append(md.group(1))
                    s_tot_r.append(None)
                    s_tot_c.append(None)
                    s_sc_r.append(None)
                    s_sc_c.append(None)
                    s_ac_r.append(None)
                    s_ac_c.append(None)
                if rebal_dates:
                    m1 = pat_pos.search(line)
                    if m1:
                        s_tot_r[-1], s_tot_c[-1] = float(m1.group(1)), float(m1.group(2))
                    m2 = pat_sc.search(line)
                    if m2:
                        s_sc_r[-1], s_sc_c[-1] = float(m2.group(1)), float(m2.group(2))
                    m3 = pat_act.search(line)
                    if m3:
                        s_ac_r[-1], s_ac_c[-1] = float(m3.group(1)), float(m3.group(2))
                if '熔断触发' in line or '触发熔断' in line or '熔断清仓' in line or '[EVENT]' in line:
                    mc = pat_code.search(line)
                    breakers.append({
                        'date': line[:10],
                        'code': mc.group(1) if mc else 'SIGNAL',
                        'reason': line.split(' - ')[-1].strip()[:120],
                    })

    stuck = (
        _find_stuck_spells('total_pos', rebal_dates, s_tot_r, s_tot_c)
        + _find_stuck_spells('smallcap', rebal_dates, s_sc_r, s_sc_c)
    )

    custom_series: Dict[str, dict] = {}
    rec_dates: List[str] = []
    if os.path.isfile(rec_path):
        try:
            with open(rec_path, 'r', encoding='utf-8') as rf:
                rec_obj = json.load(rf)
            if isinstance(rec_obj, dict) and isinstance(rec_obj.get('dates'), list) and isinstance(rec_obj.get('series'), dict):
                rec_dates = [str(d) for d in rec_obj['dates']]
                labels_map = rec_obj.get('labels') if isinstance(rec_obj.get('labels'), dict) else {}
                for sk, svals in rec_obj['series'].items():
                    if isinstance(svals, list):
                        custom_series[str(sk)] = {
                            'label': str(labels_map.get(sk) or sk),
                            'values': [_safe_float(v, 0.0, 4) if v is not None else None for v in svals],
                        }
                if isinstance(rec_obj.get('events'), list):
                    for ev in rec_obj['events']:
                        if isinstance(ev, dict) and ev.get('date'):
                            breakers.append({
                                'date': str(ev['date'])[:10],
                                'code': str(ev.get('code') or 'RECORD'),
                                'reason': str(ev.get('reason') or '')[:120],
                            })
        except Exception:
            custom_series = {}
            rec_dates = []

    has_v219 = len(rebal_dates) > 0 and any(
        v is not None for arr in (s_tot_r, s_tot_c, s_sc_r, s_sc_c, s_ac_r, s_ac_c) for v in arr
    )
    if custom_series and rec_dates:
        mode = 'record'
        active_dates = rec_dates
    elif has_v219:
        mode = 'v219_kernel'
        active_dates = rebal_dates
    else:
        mode = 'empty'
        active_dates = rebal_dates

    return {
        'job_id': job_id,
        'mode': mode,
        'rebalance_dates': active_dates,
        'custom_series': custom_series,
        'series': {
            'total_pos': {'raw': s_tot_r, 'confirmed': s_tot_c},
            'smallcap': {'raw': s_sc_r, 'confirmed': s_sc_c},
            'active': {'raw': s_ac_r, 'confirmed': s_ac_c},
        },
        'stuck_spells': stuck,
        'breaker_events': breakers,
    }


def _build_transactions(run_dir: str, job_id: str) -> dict:
    tx_path = os.path.join(run_dir, 'transaction.csv')
    empty = {
        'job_id': job_id,
        'summary': {
            'total_count': 0,
            'buy_count': 0,
            'sell_count': 0,
            'total_fee': 0.0,
            'total_realized_pnl': 0.0,
        },
        'by_symbol': [],
        'items': [],
    }
    if not os.path.isfile(tx_path) or os.path.getsize(tx_path) == 0:
        return empty

    try:
        tx = pd.read_csv(tx_path)
    except pd.errors.EmptyDataError:
        return empty
    if tx.empty:
        return empty

    tx['code'] = tx['code'] if 'code' in tx.columns else tx['标的'].astype(str).str.extract(r'\(([^)]+)\)')[0].fillna('')
    tx['name'] = tx['标的'].astype(str).str.replace(r'\(.*\)', '', regex=True)
    tx['shares_i'] = tx['成交数量'].map(_safe_int)
    tx['price_f'] = tx['成交价'].map(lambda x: _safe_float(x, 0.0, 3))
    tx['amt_f'] = tx['成交额'].map(lambda x: _safe_float(x, 0.0, 2))
    tx['pnl_f'] = tx['平仓盈亏'].map(lambda x: _safe_float(x, 0.0, 2))
    tx['fee_f'] = tx['手续费'].map(lambda x: _safe_float(x, 0.0, 2))

    by_symbol = []
    for (code, name, atype), grp in tx.groupby(['code', 'name', '品种']):
        sg = grp[grp['交易类型'] == '卖']
        if len(sg) == 0:
            continue
        by_symbol.append({
            'code': str(code),
            'name': str(name),
            'asset_type': str(atype),
            'sell_count': int(len(sg)),
            'realized_pnl': _safe_float(sg['pnl_f'].sum(), 0.0, 2),
            'win_rate': _safe_float((sg['pnl_f'] > 0).mean(), 0.0, 3),
            'total_fee': _safe_float(grp['fee_f'].sum(), 0.0, 2),
        })
    by_symbol.sort(key=lambda x: x['realized_pnl'], reverse=True)

    items = []
    for _, row in tx.iloc[::-1].iterrows():
        items.append({
            'date': str(row['日期'])[:10],
            'time': str(row.get('委托时间', '10:30:00')),
            'asset_type': str(row.get('品种', '')),
            'code': str(row['code']),
            'name': str(row['name']),
            'side': str(row.get('交易类型', '')),
            'shares': int(row['shares_i']),
            'price': float(row['price_f']),
            'amount': float(row['amt_f']),
            'realized_pnl': float(row['pnl_f']),
            'fee': float(row['fee_f']),
        })

    return {
        'job_id': job_id,
        'summary': {
            'total_count': int(len(tx)),
            'buy_count': int((tx['交易类型'] == '买').sum()),
            'sell_count': int((tx['交易类型'] == '卖').sum()),
            'total_fee': _safe_float(tx['fee_f'].sum(), 0.0, 2),
            'total_realized_pnl': _safe_float(tx['pnl_f'].sum(), 0.0, 2),
        },
        'by_symbol': by_symbol,
        'items': items,
    }


def build_artifacts(
    run_dir: str,
    job_id: str,
    ref_prefix: Optional[str] = None,
    initial_cash: float = 100000.0,
) -> List[str]:
    os.makedirs(run_dir, exist_ok=True)
    curve = _build_curve(run_dir, job_id, ref_prefix=ref_prefix, initial_cash=initial_cash)
    positions = _build_positions(
        run_dir,
        job_id,
        curve_dates=curve['dates'],
        curve_total_value=curve.get('total_value'),
    )
    signals = _build_signals(run_dir, job_id)
    transactions = _build_transactions(run_dir, job_id)

    outputs = [
        ('curve.json', curve),
        ('positions.json', positions),
        ('signals.json', signals),
        ('transactions.json', transactions),
    ]
    written = []
    for fname, obj in outputs:
        _write_json(os.path.join(run_dir, fname), obj)
        written.append(fname)
    return written
