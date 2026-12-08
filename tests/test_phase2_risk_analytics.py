# -*- coding: utf-8 -*-
import json
import math
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine.artifacts import (
    _build_holding_experience,
    build_artifacts,
)


def test_holding_experience_rolling_drawdowns_and_regimes():
    # Construct 320 trading days: bear (-25%) then strong bull (+70%), then minor pullback (-8%)
    dates = pd.bdate_range('2023-01-03', periods=320).strftime('%Y-%m-%d').tolist()
    n = len(dates)

    bench = np.ones(n, dtype=float)
    strat = np.ones(n, dtype=float)
    for i in range(1, n):
        if i <= 100:
            bench[i] = bench[i - 1] * (1.0 - 0.0029)  # ~ -25% bear
            strat[i] = strat[i - 1] * (1.0 - 0.0012)  # milder drawdown ~ -11%
        elif i <= 260:
            bench[i] = bench[i - 1] * (1.0 + 0.0033)  # ~ +69% bull
            strat[i] = strat[i - 1] * (1.0 + 0.0036)
        else:
            bench[i] = bench[i - 1] * (1.0 - 0.0010)
            strat[i] = strat[i - 1] * (1.0 - 0.0014)  # unrecovered ~ -8% pullback at end

    exp = _build_holding_experience(dates, strat, bench)
    r1y = exp['rolling_1y']
    r6m = exp['rolling_6m']

    assert r1y['count'] == n - 244
    assert r6m['count'] == n - 122
    assert r1y['win_rate_pct'] is not None and r1y['win_rate_pct'] > 80.0
    assert sum(b['count'] for b in r1y['histogram']) == r1y['count']
    assert r1y['min_start'] is not None and r1y['max_end'] is not None

    dds = exp['top_drawdowns']
    assert len(dds) >= 2
    assert dds[0]['depth_pct'] <= dds[1]['depth_pct']  # deepest first
    assert any(d['recovered'] is True for d in dds)
    assert any(d['recovered'] is False and d['recovery_date'] is None for d in dds)

    regimes = exp['regimes']
    assert len(regimes) >= 2
    assert regimes[0]['start_date'] == dates[0]
    assert regimes[-1]['end_date'] == dates[-1]
    assert any(r['kind'] == 'bear' for r in regimes)
    assert any(r['kind'] == 'bull' for r in regimes)


def test_sleeve_risk_contribution_and_crisis_correlation(tmp_path):
    rng = np.random.default_rng(42)
    n = 160
    dates = pd.bdate_range('2024-01-02', periods=n).strftime('%Y-%m-%d').tolist()

    # Two sleeves: Equity (high vol) + Bond (low vol, normally negatively correlated, flips positive on crisis days)
    r_eq = rng.normal(0.0008, 0.014, size=n - 1)
    r_bd = -0.55 * r_eq + rng.normal(0.0002, 0.003, size=n - 1)
    # Inject 25 crisis days where both drop together (fake diversification stress test)
    crisis_idx = np.arange(30, 55)
    r_eq[crisis_idx] = -0.025 + rng.normal(0.0, 0.004, size=len(crisis_idx))
    r_bd[crisis_idx] = -0.010 + 0.4 * (r_eq[crisis_idx] + 0.025) + rng.normal(0.0, 0.001, size=len(crisis_idx))

    mv_eq = np.zeros(n)
    mv_bd = np.zeros(n)
    mv_eq[0] = 60000.0
    mv_bd[0] = 40000.0
    for i in range(1, n):
        mv_eq[i] = mv_eq[i - 1] * (1.0 + r_eq[i - 1])
        mv_bd[i] = mv_bd[i - 1] * (1.0 + r_bd[i - 1])

    tv = mv_eq + mv_bd
    strat_ret = (tv / tv[0] - 1.0) * 100.0
    bench_ret = np.linspace(0.0, 12.0, n)

    res_df = pd.DataFrame({
        '时间': [f'{d} 16:00:00' for d in dates],
        '基准收益': np.round(bench_ret, 4),
        '策略收益': np.round(strat_ret, 4),
        '当日盈利': 0.0,
        '当日亏损': 0.0,
        '当日买入': 0.0,
        '当日卖出': 0.0,
        '超额收益(%)': np.round(strat_ret - bench_ret, 4),
    })
    res_df.to_csv(tmp_path / 'result.csv', index=False)

    pos_rows = []
    for i, d in enumerate(dates):
        pos_rows.append({
            '日期': d,
            '标的': '沪深300ETF(510300.XSHG)',
            '品种': '基金',
            '数量': 10000,
            '开仓均价': 6.0,
            '收盘价/结算价': round(mv_eq[i] / 10000.0, 4),
            '市值/价值': round(mv_eq[i], 2),
            '仓位占比': f'{mv_eq[i] / tv[i] * 100.0:.2f}%',
            '盈亏/逐笔浮盈': round(mv_eq[i] - 60000.0, 2),
        })
        pos_rows.append({
            '日期': d,
            '标的': '国债ETF(511010.XSHG)',
            '品种': '基金',
            '数量': 400,
            '开仓均价': 100.0,
            '收盘价/结算价': round(mv_bd[i] / 400.0, 4),
            '市值/价值': round(mv_bd[i], 2),
            '仓位占比': f'{mv_bd[i] / tv[i] * 100.0:.2f}%',
            '盈亏/逐笔浮盈': round(mv_bd[i] - 40000.0, 2),
        })
    pd.DataFrame(pos_rows).to_csv(tmp_path / 'position.csv', index=False)
    (tmp_path / 'summary.json').write_text(
        json.dumps({'asset_groups': {'权益核心': ['510300.XSHG'], '利率债防御': ['511010.XSHG']}}, ensure_ascii=False),
        encoding='utf-8',
    )

    written = build_artifacts(str(tmp_path), 'test_phase2_risk', initial_cash=100000.0)
    assert 'curve.json' in written and 'positions.json' in written

    curve = json.loads((tmp_path / 'curve.json').read_text(encoding='utf-8'))
    pos = json.loads((tmp_path / 'positions.json').read_text(encoding='utf-8'))

    assert 'experience' in curve
    assert 'risk_analytics' in pos
    ra = pos['risk_analytics']
    sleeves = {s['name']: s for s in ra['sleeves']}
    assert set(sleeves.keys()) == {'权益核心', '利率债防御'}

    # Euler Risk Contribution must sum to ~100%
    rc_sum = sleeves['权益核心']['risk_contrib_pct'] + sleeves['利率债防御']['risk_contrib_pct']
    assert math.isclose(rc_sum, 100.0, abs_tol=1.0)
    # High-vol equity sleeve dominates risk budget
    assert sleeves['权益核心']['risk_contrib_pct'] > 75.0

    # Cariño return attribution must sum closely to total return
    ret_sum = sleeves['权益核心']['return_contrib_pct'] + sleeves['利率债防御']['return_contrib_pct']
    assert math.isclose(ret_sum, float(strat_ret[-1]), abs_tol=1.5)

    # Conditional correlation must expose crisis spike (normal < crisis)
    corr = ra['correlation']
    assert len(corr['labels']) == 2
    assert corr['crisis_days'] >= 20
    norm_c = corr['normal'][0][1]
    cris_c = corr['crisis'][0][1]
    assert norm_c is not None and cris_c is not None
    assert cris_c > norm_c
    assert corr['delta'][0][1] > 0.0
