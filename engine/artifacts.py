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


def _build_positions(run_dir: str, job_id: str, curve_dates: List[str]) -> dict:
    pos_path = os.path.join(run_dir, 'position.csv')
    p = _read_position_df(pos_path)
    if p.empty or '标的' not in p.columns:
        return {
            'job_id': job_id,
            'dates': curve_dates,
            'categories': CATEGORIES,
            'weights': {c: ([100.0] * len(curve_dates) if c == '现金' else [0.0] * len(curve_dates)) for c in CATEGORIES},
            'latest_snapshot': [],
        }

    p = p[p['标的'].astype(str) != 'Cash'].copy()
    if p.empty:
        return {
            'job_id': job_id,
            'dates': curve_dates,
            'categories': CATEGORIES,
            'weights': {c: ([100.0] * len(curve_dates) if c == '现金' else [0.0] * len(curve_dates)) for c in CATEGORIES},
            'latest_snapshot': [],
        }

    p['日期'] = p['日期'].astype(str).str.slice(0, 10)
    p['code'] = p['标的'].astype(str).str.extract(r'\(([^)]+)\)')[0].fillna(p['标的'].astype(str))
    p['name'] = p['标的'].astype(str).str.replace(r'\(.*\)', '', regex=True)
    p['w'] = p['仓位占比'].astype(str).str.rstrip('%').map(lambda x: _safe_float(x, 0.0))
    p['cat'] = p['code'].map(_categorize)

    piv = p.pivot_table(index='日期', columns='cat', values='w', aggfunc='sum').fillna(0.0)
    all_dates = curve_dates if curve_dates else sorted(piv.index.tolist())
    piv = piv.reindex(all_dates, fill_value=0.0)
    for c in CATEGORIES[:-1]:
        if c not in piv.columns:
            piv[c] = 0.0
    piv['现金'] = (100.0 - piv[CATEGORIES[:-1]].sum(axis=1)).clip(lower=0.0)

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

    return {
        'job_id': job_id,
        'dates': all_dates,
        'categories': CATEGORIES,
        'weights': {c: [_safe_float(x, 0.0, 2) for x in piv[c]] for c in CATEGORIES},
        'latest_snapshot': latest_snapshot,
    }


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
                if '熔断触发' in line or '触发熔断' in line or '熔断清仓' in line:
                    mc = pat_code.search(line)
                    breakers.append({
                        'date': line[:10],
                        'code': mc.group(1) if mc else 'ETF',
                        'reason': line.split(' - ')[-1].strip()[:120],
                    })

    stuck = (
        _find_stuck_spells('total_pos', rebal_dates, s_tot_r, s_tot_c)
        + _find_stuck_spells('smallcap', rebal_dates, s_sc_r, s_sc_c)
    )
    return {
        'job_id': job_id,
        'rebalance_dates': rebal_dates,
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
    positions = _build_positions(run_dir, job_id, curve_dates=curve['dates'])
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
