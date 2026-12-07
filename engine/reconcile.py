# -*- coding: utf-8 -*-
"""
本地回测与聚宽官方回测对账工具。
用法:
  python3 -m engine.reconcile --run runs/2026-12-02_001_v219_reconcile --ref track1_live/backtests/v2.19
"""
import argparse
import json
import os
import re
from typing import Dict, List

import numpy as np
import pandas as pd


def _parse_signals(log_path: str) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    cur = None
    pat_pos = re.compile(r'raw_position ([\d.]+)% \| confirmed ([\d.]+)%')
    pat_sc = re.compile(r'raw_smallcap ([\d.]+)% \| confirmed_smallcap ([\d.]+)%')
    pat_act = re.compile(r'raw_active ([\d.]+)% \| confirmed_active ([\d.]+)%')

    with open(log_path, 'r', encoding='utf-8') as f:
        for line in f:
            m_d = re.search(r'信号日 (\d{4}-\d\d-\d\d)', line)
            if m_d:
                cur = m_d.group(1)
                out.setdefault(cur, {})
                continue
            if cur is None:
                continue
            for key, pat in [('pos', pat_pos), ('sc', pat_sc), ('act', pat_act)]:
                m = pat.search(line)
                if m:
                    out[cur][f'raw_{key}'] = float(m.group(1))
                    out[cur][f'conf_{key}'] = float(m.group(2))
    return out


def reconcile(run_dir: str, ref_prefix: str) -> dict:
    # 1. 信号对账
    local_log = os.path.join(run_dir, 'log.txt')
    ref_log = ref_prefix + '_log.txt'
    sig_local = _parse_signals(local_log)
    sig_ref = _parse_signals(ref_log)
    common_dates = sorted(set(sig_local) & set(sig_ref))

    sig_stats = {
        'ref_rebalance_days': len(sig_ref),
        'local_rebalance_days': len(sig_local),
        'common_rebalance_days': len(common_dates),
    }
    for fld in ['raw_pos', 'conf_pos', 'raw_sc', 'conf_sc', 'raw_act', 'conf_act']:
        mismatches = []
        for d in common_dates:
            lv = sig_local[d].get(fld)
            rv = sig_ref[d].get(fld)
            if lv != rv:
                mismatches.append({'date': d, 'local': lv, 'ref': rv})
        sig_stats[f'{fld}_match'] = f'{len(common_dates) - len(mismatches)}/{len(common_dates)}'
        sig_stats[f'{fld}_mismatches'] = mismatches[:10]

    expected_fields = ['raw_pos', 'conf_pos', 'raw_sc', 'conf_sc', 'raw_act', 'conf_act']
    signal_complete = bool(sig_ref) and set(sig_local) == set(sig_ref) and all(
        sig_local[d].get(f) is not None and sig_local[d].get(f) == sig_ref[d].get(f)
        for d in sig_ref for f in expected_fields)
    sig_stats['coverage_pct'] = round(len(common_dates) / max(1, len(sig_ref)) * 100, 2)
    sig_stats['passed'] = signal_complete

    # 2. Match direction separately; compare quantities, VWAP, cash amounts and fees.
    def read_tx(path):
        columns = ['日期','标的','交易类型','成交价','成交数量','成交额','手续费','委托时间']
        try:
            frame = pd.read_csv(path)
        except pd.errors.EmptyDataError:
            frame = pd.DataFrame(columns=columns)
        if frame.empty:
            frame = pd.DataFrame(columns=columns + ['code'])
        if 'code' not in frame:
            frame['code'] = frame['标的'].str.extract(r'\(([^)]+)\)')[0]
        for col in ('成交价','成交额','手续费'):
            frame[col] = pd.to_numeric(frame[col], errors='raise')
        frame['qty'] = pd.to_numeric(frame['成交数量'].astype(str).str.replace('股','',regex=False), errors='raise').abs()
        return frame

    local_tx = read_tx(os.path.join(run_dir, 'transaction.csv'))
    ref_tx = read_tx(ref_prefix + '_transaction.csv')
    def aggregate(frame):
        out = {}
        for key, group in frame.groupby(['日期','code','交易类型']):
            qty = float(group['qty'].sum())
            out[key] = (qty, float(group['成交额'].abs().sum()), float(group['手续费'].sum()),
                        float((group['成交价'] * group['qty']).sum() / qty) if qty else 0.0)
        return out
    lg, rg = aggregate(local_tx), aggregate(ref_tx)
    local_keys, ref_keys = set(lg), set(rg)
    matched_keys = local_keys & ref_keys
    diffs = [[abs(lg[k][i] - rg[k][i]) for k in matched_keys] for i in range(3)]
    px_diffs = [abs(lg[k][3] / rg[k][3] - 1) * 100 for k in matched_keys if rg[k][3] > 0]
    tx_stats = {
        'ref_tx_count': len(ref_tx), 'local_tx_count': len(local_tx),
        'unique_ref_orders': len(ref_keys), 'unique_local_orders': len(local_keys),
        'matched_orders': len(matched_keys),
        'recall_pct': round(len(matched_keys) / max(1, len(ref_keys)) * 100, 2),
        'precision_pct': round(len(matched_keys) / max(1, len(local_keys)) * 100, 2),
        'mean_price_diff_pct': round(float(np.mean(px_diffs)), 3) if px_diffs else None,
        'median_price_diff_pct': round(float(np.median(px_diffs)), 3) if px_diffs else None,
        'qty_match_rate': round(sum(d == 0 for d in diffs[0]) / max(1, len(ref_keys)) * 100, 2),
        'max_qty_diff': max(diffs[0], default=0),
        'max_amount_diff': round(max(diffs[1], default=0), 4),
        'max_fee_diff': round(max(diffs[2], default=0), 4),
    }
    def sequence(frame):
        return list(zip(frame['日期'],frame['code'],frame['交易类型']))
    tx_stats['order_sequence_match'] = sequence(local_tx) == sequence(ref_tx)
    tx_stats['passed'] = (local_keys == ref_keys and len(local_tx) == len(ref_tx)
                          and tx_stats['order_sequence_match']
                          and tx_stats['max_qty_diff'] == 0
                          and tx_stats['max_amount_diff'] <= 0.02
                          and tx_stats['max_fee_diff'] <= 0.02
                          and max(px_diffs, default=0) <= 0.001)

    # 3. Full calendar coverage is a prerequisite; intersection alone cannot pass.
    def read_result(path):
        try:
            result = pd.read_csv(path)
        except pd.errors.EmptyDataError:
            result = pd.DataFrame(columns=['时间','策略收益','基准收益'])
        result['d'] = result['时间'].astype(str).str.slice(0, 10)
        return result
    lr = read_result(os.path.join(run_dir, 'result.csv'))
    rr = read_result(ref_prefix + '_result.csv')
    calendar_ok = bool(len(rr)) and not lr['d'].duplicated().any() and not rr['d'].duplicated().any() and set(lr['d']) == set(rr['d'])
    m = lr[['d', '策略收益', '基准收益']].merge(rr[['d', '策略收益', '基准收益']], on='d', suffixes=('_local', '_ref')).sort_values('d')
    eq_l = 1.0 + m['策略收益_local'].astype(float) / 100.0
    eq_r = 1.0 + m['策略收益_ref'].astype(float) / 100.0
    dr_l = eq_l / eq_l.shift(1, fill_value=1.0) - 1
    dr_r = eq_r / eq_r.shift(1, fill_value=1.0) - 1
    curve_stats = {
        'common_days': len(m),
        'local_total_return_pct': round(float(m['策略收益_local'].iloc[-1]), 2) if not m.empty else None,
        'ref_total_return_pct': round(float(m['策略收益_ref'].iloc[-1]), 2) if not m.empty else None,
        'return_diff_pp': round(float(m['策略收益_local'].iloc[-1] - m['策略收益_ref'].iloc[-1]), 2) if not m.empty else None,
        'daily_return_corr': round(float(dr_l.corr(dr_r)), 4) if len(dr_l) > 2 else None,
        'annualized_tracking_error_pct': round(float((dr_l - dr_r).std() * np.sqrt(244) * 100), 2) if len(dr_l) > 2 else None,
        'calendar_coverage_pct': round(len(set(lr['d']) & set(rr['d'])) / max(1,len(rr)) * 100, 2),
        'calendar_match': calendar_ok,
        'max_return_diff_pp': float((m['策略收益_local'] - m['策略收益_ref']).abs().max()) if len(m) else None,
        'max_benchmark_diff_pp': float((m['基准收益_local'] - m['基准收益_ref']).abs().max()) if len(m) else None,
    }
    curve_stats['passed'] = calendar_ok and curve_stats['max_return_diff_pp'] <= 0.001 and curve_stats['max_benchmark_diff_pp'] <= 0.001
    passed = bool(signal_complete and tx_stats['passed'] and curve_stats['passed'])

    report = {
        'passed': passed,
        'verdict': 'passed' if passed else 'failed',
        'tolerances': {'amount': 0.02, 'fee': 0.02, 'price_pct': 0.001, 'return_pp': 0.001},
        'run_dir': run_dir,
        'ref_prefix': ref_prefix,
        'signals': sig_stats,
        'transactions': tx_stats,
        'curve': curve_stats,
    }
    with open(os.path.join(run_dir, 'reconcile.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return report


def main():
    ap = argparse.ArgumentParser(description='Reconcile local backtest against JoinQuant export')
    ap.add_argument('--run', required=True)
    ap.add_argument('--ref', default='track1_live/backtests/v2.19')
    args = ap.parse_args()
    rep = reconcile(args.run, args.ref)
    print(json.dumps(rep, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
