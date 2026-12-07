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

    # 2. 成交对账
    local_tx = pd.read_csv(os.path.join(run_dir, 'transaction.csv'))
    ref_tx = pd.read_csv(ref_prefix + '_transaction.csv')
    if 'code' not in local_tx.columns:
        local_tx['code'] = local_tx['标的'].str.extract(r'\(([^)]+)\)')
    ref_tx['code'] = ref_tx['标的'].str.extract(r'\(([^)]+)\)')

    local_keys = set(zip(local_tx['日期'], local_tx['code'], local_tx['交易类型'])) if not local_tx.empty else set()
    ref_keys = set(zip(ref_tx['日期'], ref_tx['code'], ref_tx['交易类型'])) if not ref_tx.empty else set()
    matched_keys = local_keys & ref_keys

    # 价格与数量偏差（针对匹配到的委托）
    px_diffs: List[float] = []
    if not local_tx.empty and not ref_tx.empty:
        l_grp = local_tx.groupby(['日期', 'code', '交易类型'])['成交价'].mean()
        r_grp = ref_tx.groupby(['日期', 'code', '交易类型'])['成交价'].mean()
        for k in matched_keys:
            lp = float(l_grp.loc[k])
            rp = float(r_grp.loc[k])
            if rp > 0:
                px_diffs.append(abs(lp / rp - 1.0) * 100.0)

    tx_stats = {
        'ref_tx_count': int(len(ref_tx)),
        'local_tx_count': int(len(local_tx)),
        'unique_ref_orders': int(len(ref_keys)),
        'unique_local_orders': int(len(local_keys)),
        'matched_orders': int(len(matched_keys)),
        'recall_pct': round(len(matched_keys) / max(1, len(ref_keys)) * 100.0, 2),
        'precision_pct': round(len(matched_keys) / max(1, len(local_keys)) * 100.0, 2),
        'mean_price_diff_pct': round(float(np.mean(px_diffs)), 3) if px_diffs else None,
        'median_price_diff_pct': round(float(np.median(px_diffs)), 3) if px_diffs else None,
    }

    # 3. 净值曲线对账
    lr = pd.read_csv(os.path.join(run_dir, 'result.csv'))
    rr = pd.read_csv(ref_prefix + '_result.csv')
    lr['d'] = lr['时间'].str.slice(0, 10)
    rr['d'] = rr['时间'].str.slice(0, 10)
    m = lr[['d', '策略收益', '基准收益']].merge(rr[['d', '策略收益', '基准收益']], on='d', suffixes=('_local', '_ref'))
    eq_l = 1.0 + m['策略收益_local'] / 100.0
    eq_r = 1.0 + m['策略收益_ref'] / 100.0
    dr_l = eq_l.pct_change().dropna()
    dr_r = eq_r.pct_change().dropna()

    curve_stats = {
        'common_days': int(len(m)),
        'local_total_return_pct': round(float(m['策略收益_local'].iloc[-1]), 2) if not m.empty else None,
        'ref_total_return_pct': round(float(m['策略收益_ref'].iloc[-1]), 2) if not m.empty else None,
        'return_diff_pp': round(float(m['策略收益_local'].iloc[-1] - m['策略收益_ref'].iloc[-1]), 2) if not m.empty else None,
        'daily_return_corr': round(float(dr_l.corr(dr_r)), 4) if len(dr_l) > 2 else None,
        'annualized_tracking_error_pct': round(float((dr_l - dr_r).std() * np.sqrt(244) * 100.0), 2) if len(dr_l) > 2 else None,
    }

    report = {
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
