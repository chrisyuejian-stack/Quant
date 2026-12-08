#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Topic 005 Analyzer: Real Backtest Comparison + Counterfactual Low-Rate Bond-Bear Stress Test.

Reads finished `2026-12-08_t2d3_*` summaries from `origin/runner-results` and fetches
`positions.json` / `curve.json` from `https://quant.chrisyuejian.app/api/jobs/<id>/artifacts/...`
to compute:
1. Full 12-year (`2015~2026`), 2016-2017 China bond bear, 2022 global rate-hike, and
   2020-2026 modern-instrument window performance tables.
2. Actual average & latest duration/quadrant exposure weights per variant.
3. Three synthetic low-rate bond-bear shock scenarios (S1 Moderate +80bp, S2 Fiscal
   Shock +130bp, S3 Stagflation 2022-Redux) on both Core-only and 78/22 Core+Satellite.
4. Low-Rate Coupon Compression Counterfactual (-1.5%/yr drag on long-duration bonds).
"""
from __future__ import annotations

import json
import subprocess
import urllib.request
from typing import Dict, List, Tuple

JOBS_12Y = [
    ('B0 基线 HRP v4', '2026-12-08_t2d3_0_base_12y'),
    ('B1 5Y+10Y阶梯', '2026-12-08_t2d3_1_ladder5y10y_12y'),
    ('B2 债波下限4.5%', '2026-12-08_t2d3_2_volfloor045_12y'),
    ('B3 债波下限5.5%', '2026-12-08_t2d3_3_volfloor055_12y'),
    ('B4 长债顶30%→短融', '2026-12-08_t2d3_4_cap30_short_12y'),
    ('B5 长债顶35%→短融', '2026-12-08_t2d3_5_cap35_short_12y'),
    ('B6 抗通胀商品扩容', '2026-12-08_t2d3_6_comm_infl_12y'),
    ('B7 非港发达QDII', '2026-12-08_t2d3_7_qdii_eujp_12y'),
]

JOBS_20_26 = [
    ('M0 现代窗基线', '2026-12-08_t2d3_8_base_20_26'),
    ('M1 长债顶30%→短融', '2026-12-08_t2d3_9_cap30_20_26'),
    ('M2 抗通胀商品扩容', '2026-12-08_t2d3_10_comm_20_26'),
    ('M3 非港发达QDII', '2026-12-08_t2d3_11_eujp_20_26'),
]

BUCKET_MAP = {
    '511260.XSHG': 'bond_10y',
    '511090.XSHG': 'bond_30y',
    '511010.XSHG': 'bond_5y',
    '511220.XSHG': 'bond_5y',
    '511360.XSHG': 'short_cash',
    '511880.XSHG': 'short_cash',
    '510300.XSHG': 'a_equity',
    '510500.XSHG': 'a_equity',
    '512100.XSHG': 'a_equity',
    '159915.XSHE': 'a_equity',
    '510880.XSHG': 'a_div',
    '515080.XSHG': 'a_div',
    '512890.XSHG': 'a_div',
    '518880.XSHG': 'gold',
    '159934.XSHE': 'gold',
    '159985.XSHE': 'comm_non_gold',
    '159980.XSHE': 'comm_non_gold',
    '159981.XSHE': 'comm_non_gold',
    '513500.XSHG': 'us_qdii',
    '513100.XSHG': 'us_qdii',
    '513030.XSHG': 'eujp_qdii',
    '513520.XSHG': 'eujp_qdii',
    '159920.XSHE': 'a_equity',
}

# Asset-level shocks (%) under 3 synthetic low-rate bond-bear regimes
SCENARIOS: Dict[str, Dict[str, float]] = {
    'S1_温和债熊(+80bp低票息)': {
        'bond_10y': -6.5, 'bond_30y': -14.0, 'bond_5y': -3.5, 'short_cash': +0.8,
        'a_equity': -3.0, 'a_div': -1.0, 'gold': +2.0, 'comm_non_gold': +4.0,
        'us_qdii': -2.0, 'eujp_qdii': -1.0,
    },
    'S2_财政强刺激(+130bp急杀)': {
        'bond_10y': -10.5, 'bond_30y': -22.0, 'bond_5y': -5.8, 'short_cash': +0.5,
        'a_equity': -12.0, 'a_div': -6.0, 'gold': +3.0, 'comm_non_gold': +8.0,
        'us_qdii': -10.0, 'eujp_qdii': -8.0,
    },
    'S3_全球滞胀双杀(2022重演)': {
        'bond_10y': -8.0, 'bond_30y': -18.0, 'bond_5y': -4.5, 'short_cash': +1.0,
        'a_equity': -20.0, 'a_div': -8.0, 'gold': +10.0, 'comm_non_gold': +18.0,
        'us_qdii': -20.0, 'eujp_qdii': -12.0,
    },
}


def load_summary(job_id: str) -> dict:
    raw = subprocess.check_output(
        ['git', 'show', f'origin/runner-results:runs/{job_id}/summary.json']
    ).decode('utf-8')
    return json.loads(raw)


def fetch_artifact(job_id: str, name: str) -> dict | None:
    url = f'https://quant.chrisyuejian.app/api/jobs/{job_id}/artifacts/{name}'
    req = urllib.request.Request(url, headers={'User-Agent': 'curl/8.5.0'})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception:
        return None


def compute_latest_buckets(pos_json: dict | None) -> Dict[str, float]:
    if not pos_json:
        return {}
    snap = pos_json.get('latest_snapshot') or []
    items = snap if isinstance(snap, list) else (snap.get('positions') or snap.get('holdings') or [])
    w: Dict[str, float] = {}
    used = 0.0
    for it in items:
        code = it.get('code') or it.get('security')
        wt = it.get('weight_pct')
        wf = float(wt) / 100.0 if wt is not None else float(it.get('weight', 0.0))
        if not code:
            continue
        b = BUCKET_MAP.get(code, 'short_cash')
        w[b] = w.get(b, 0.0) + wf
        used += wf
    if used < 1.0:
        w['short_cash'] = w.get('short_cash', 0.0) + (1.0 - used)
    return w


def compute_avg_long_bond_pct(sig_json: dict | None) -> float:
    if not sig_json:
        return float('nan')
    cs = sig_json.get('custom_series') or {}
    lb_obj = cs.get('long_bond_wt')
    lb_vals = lb_obj.get('values', []) if isinstance(lb_obj, dict) else (lb_obj or [])
    nums = [float(x) for x in lb_vals if x is not None]
    return sum(nums) / len(nums) if nums else float('nan')


def eval_scenario(weights: Dict[str, float], shock: Dict[str, float]) -> float:
    return sum(weights.get(k, 0.0) * shock.get(k, 0.0) for k in weights)


def main() -> None:
    print('=== [1] 12年全周期实证对照 (2015-01-05 ~ 2026-12-07, 25万) ===')
    hdr = f"{'变体':<18} {'总收益':>8} {'年化':>7} {'MaxDD':>7} {'Calmar':>7} {'Sharpe':>7} {'2017债熊':>8} {'2022加息':>8} {'2026YTD':>8} {'费用':>7}"
    print(hdr)
    print('-' * len(hdr))
    meta_cache: Dict[str, Tuple[dict, Dict[str, float], float]] = {}
    for label, jid in JOBS_12Y:
        s = load_summary(jid)
        ann = s.get('annual') or {}
        y17 = ann.get('2017', {}).get('strategy_pct', float('nan'))
        y22 = ann.get('2022', {}).get('strategy_pct', float('nan'))
        y26 = ann.get('2026', {}).get('strategy_pct', float('nan'))
        print(
            f"{label:<18} {s['total_return_pct']:>7.2f}% {s['annualized_return_pct']:>6.2f}% "
            f"{s['max_drawdown_pct']:>6.2f}% {s['calmar_ratio']:>7.3f} {s['sharpe_rf0']:>7.3f} "
            f"{y17:>7.2f}% {y22:>7.2f}% {y26:>7.2f}% {s['trades']['total_fee']:>7.0f}"
        )
        pos_json = fetch_artifact(jid, 'positions.json')
        sig_json = fetch_artifact(jid, 'signals.json')
        meta_cache[label] = (s, compute_latest_buckets(pos_json), compute_avg_long_bond_pct(sig_json))

    print('\n=== [2] 现代全品种公平窗 (2020-04-01 ~ 2026-12-07, 短融/豆粕/有色/日经全在场) ===')
    hdr2 = f"{'变体':<18} {'总收益':>8} {'年化':>7} {'MaxDD':>7} {'Calmar':>7} {'Sharpe':>7} {'2022加息':>8} {'2026YTD':>8}"
    print(hdr2)
    print('-' * len(hdr2))
    for label, jid in JOBS_20_26:
        s = load_summary(jid)
        ann = s.get('annual') or {}
        y22 = ann.get('2022', {}).get('strategy_pct', float('nan'))
        y26 = ann.get('2026', {}).get('strategy_pct', float('nan'))
        print(
            f"{label:<18} {s['total_return_pct']:>7.2f}% {s['annualized_return_pct']:>6.2f}% "
            f"{s['max_drawdown_pct']:>6.2f}% {s['calmar_ratio']:>7.3f} {s['sharpe_rf0']:>7.3f} "
            f"{y22:>7.2f}% {y26:>7.2f}%"
        )

    print('\n=== [3] 真实持仓权重与三大合成低利率债熊压力测试（期末低利率权重 + 降息1.5%年化反事实） ===')
    hdr3 = f"{'变体':<18} {'均长债':>6} {'末10Y':>6} {'末5Y':>5} {'末短现':>6} {'末A股':>6} {'末黄金':>6} {'末非金':>6} {'末QDII':>6} | {'S1温和':>7} {'S2急杀':>7} {'S3滞胀':>7} | {'低息年化':>7}"
    print(hdr3)
    print('-' * len(hdr3))
    for label, _ in JOBS_12Y:
        s, w, avg_lb = meta_cache[label]
        if not w:
            print(f"{label:<18} (positions.json unavailable)")
            continue
        s1 = eval_scenario(w, SCENARIOS['S1_温和债熊(+80bp低票息)'])
        s2 = eval_scenario(w, SCENARIOS['S2_财政强刺激(+130bp急杀)'])
        s3 = eval_scenario(w, SCENARIOS['S3_全球滞胀双杀(2022重演)'])
        adj_ann = s['annualized_return_pct'] - 1.5 * ((avg_lb / 100.0) if avg_lb == avg_lb else 0.45)
        print(
            f"{label:<18} {avg_lb:>5.1f}% {w.get('bond_10y',0)*100:>5.1f}% {w.get('bond_5y',0)*100:>4.1f}% "
            f"{w.get('short_cash',0)*100:>5.1f}% {(w.get('a_equity',0)+w.get('a_div',0))*100:>5.1f}% "
            f"{w.get('gold',0)*100:>5.1f}% {w.get('comm_non_gold',0)*100:>5.1f}% "
            f"{(w.get('us_qdii',0)+w.get('eujp_qdii',0))*100:>5.1f}% | "
            f"{s1:>6.2f}% {s2:>6.2f}% {s3:>6.2f}% | {adj_ann:>6.2f}%"
        )


if __name__ == '__main__':
    main()
