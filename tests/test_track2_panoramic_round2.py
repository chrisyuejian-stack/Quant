# -*- coding: utf-8 -*-
"""End-to-end tests for Track 2 Round 2 panoramic multi-asset strategies (v3 ERC/HRP & Global Dual Momentum)."""
import json
import os
import tempfile

import numpy as np
import pandas as pd

from engine.artifacts import build_artifacts
from engine.backtester import run_backtest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ERC_V3 = os.path.join(REPO_ROOT, 'track2_research', 'ideas', '001_all_weather_risk_parity', 'all_weather_erc_v3.py')
GDM_V1 = os.path.join(REPO_ROOT, 'track2_research', 'ideas', '002_global_dual_momentum', 'global_dual_mom_v1.py')


def _build_synthetic_panoramic_warehouse(root_dir: str):
    """Build a minimal 2018-style 6-quadrant ETF warehouse + etf_nav_daily premium spike."""
    dates = pd.bdate_range('2017-08-01', '2018-09-28')
    date_strs = [d.strftime('%Y-%m-%d') for d in dates]
    n = len(dates)

    pd.DataFrame({'date': date_strs}).to_csv(os.path.join(root_dir, 'trade_days.csv'), index=False)

    sec_specs = [
        ('000300.XSHG', '沪深300', 'index', 3800.0, 0.0001, 0.011),
        ('510300.XSHG', '沪深300ETF', 'etf', 4.0, -0.0004, 0.012),
        ('510500.XSHG', '中证500ETF', 'etf', 6.0, -0.0006, 0.014),
        ('159915.XSHE', '创业板ETF', 'etf', 1.8, -0.0005, 0.016),
        ('510880.XSHG', '红利ETF', 'etf', 3.0, 0.0001, 0.009),
        ('511260.XSHG', '十年国债ETF', 'etf', 100.0, 0.00025, 0.002),
        ('518880.XSHG', '黄金ETF', 'etf', 2.8, 0.00035, 0.007),
        ('513500.XSHG', '标普500ETF', 'etf', 1.6, 0.0006, 0.010),
        ('513100.XSHG', '纳指ETF', 'etf', 2.4, 0.0009, 0.013),
        ('159920.XSHE', '恒生ETF', 'etf', 1.5, -0.0002, 0.012),
        ('513030.XSHG', '德国DAX', 'etf', 1.2, 0.0001, 0.010),
        ('511880.XSHG', '银华日利', 'etf', 100.0, 0.0001, 0.0002),
    ]

    sec_rows = []
    px_rows = []
    nav_rows = []
    rng = np.random.default_rng(42)

    for code, name, stype, p0, drift, vol in sec_specs:
        sec_rows.append({
            'code': code,
            'display_name': name,
            'name': name,
            'start_date': '2013-01-01',
            'end_date': '2200-01-01',
            'type': stype,
        })
        rets = rng.normal(drift, vol, size=n)
        closes = p0 * np.cumprod(1.0 + rets)
        for i, ds in enumerate(date_strs):
            c = round(float(closes[i]), 4)
            px_rows.append({
                'time': ds,
                'code': code,
                'open': c,
                'high': round(c * 1.005, 4),
                'low': round(c * 0.995, 4),
                'close': c,
                'volume': 10_000_000,
                'money': round(c * 10_000_000, 2),
                'high_limit': round(c * 1.1, 4),
                'low_limit': round(c * 0.9, 4),
                'paused': 0,
                'factor': 1.0,
            })
            if stype == 'etf':
                # Simulate a severe +8.5% premium spike on 513100.XSHG starting 2018-06-01
                prem = 8.5 if (code == '513100.XSHG' and ds >= '2018-06-01') else 0.2
                nav_rows.append({
                    'time': ds,
                    'code': code,
                    'unit_nav': round(c / (1.0 + prem / 100.0), 4),
                    'acc_nav': round(c / (1.0 + prem / 100.0), 4),
                    'premium_rate_pct': prem,
                })

    pd.DataFrame(sec_rows).to_csv(os.path.join(root_dir, 'securities.csv'), index=False)
    pd.DataFrame(px_rows).to_csv(os.path.join(root_dir, 'px_index_etf.csv'), index=False)
    pd.DataFrame(nav_rows).to_csv(os.path.join(root_dir, 'etf_nav_daily.csv'), index=False)


def test_panoramic_erc_hrp_trend_and_qdii_guard():
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = os.path.join(tmp, 'data')
        os.makedirs(data_dir, exist_ok=True)
        _build_synthetic_panoramic_warehouse(data_dir)

        for mode, extra in [
            ('erc', {'allocator': 'erc', 'target_vol': 0.0, 'trend_window': 0}),
            ('hrp', {'allocator': 'hrp', 'target_vol': 0.0, 'trend_window': 0}),
            ('erc_vol6', {'allocator': 'erc', 'target_vol': 0.06, 'trend_window': 0}),
            ('erc_trend', {'allocator': 'erc', 'target_vol': 0.0, 'trend_window': 60}),
        ]:
            out_dir = os.path.join(tmp, f'out_{mode}')
            res = run_backtest(
                strategy_path=ERC_V3,
                start_date='2018-01-02',
                end_date='2018-09-28',
                initial_cash=100000,
                benchmark_override='000300.XSHG',
                price_mode='open',
                data_dir=data_dir,
                out_dir=out_dir,
                params_override=extra,
            )
            assert res['trading_days'] > 120
            assert res['trades']['count'] >= 5
            build_artifacts(out_dir, job_id=f'test_{mode}')
            with open(os.path.join(out_dir, 'positions.json'), 'r', encoding='utf-8') as f:
                pos_art = json.load(f)
            assert 'risk_analytics' in pos_art
            assert len(pos_art['risk_analytics']['sleeves']) >= 3

        # Verify QDII premium guard zeroed out 513100.XSHG after its +8.5% premium spike on 2018-06-01
        pos_df = pd.read_csv(os.path.join(tmp, 'out_erc', 'position.csv'))
        late_ndx = pos_df[
            (pos_df['日期'].astype(str) >= '2018-07-05')
            & pos_df['标的'].astype(str).str.contains('513100.XSHG', regex=False)
        ]
        assert late_ndx.empty
        assert os.path.isfile(os.path.join(tmp, 'out_erc', 'records.json'))


def test_global_dual_momentum_and_safe_harbor():
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = os.path.join(tmp, 'data')
        os.makedirs(data_dir, exist_ok=True)
        _build_synthetic_panoramic_warehouse(data_dir)

        out_dir = os.path.join(tmp, 'out_gdm')
        res = run_backtest(
            strategy_path=GDM_V1,
            start_date='2018-01-02',
            end_date='2018-09-28',
            initial_cash=100000,
            benchmark_override='000300.XSHG',
            price_mode='open',
            data_dir=data_dir,
            out_dir=out_dir,
            params_override={'top_k': 3, 'short_win': 40, 'long_win': 80, 'weight_mode': 'inv_vol'},
        )
        assert res['trading_days'] > 120
        assert res['trades']['count'] >= 3
        build_artifacts(out_dir, job_id='test_gdm')

        # After 2018-06-01 spike (+8.5% premium), 513100.XSHG must be gated out by QDII premium guard
        pos_df = pd.read_csv(os.path.join(out_dir, 'position.csv'))
        late_ndx = pos_df[
            (pos_df['日期'].astype(str) >= '2018-07-05')
            & pos_df['标的'].astype(str).str.contains('513100.XSHG', regex=False)
        ]
        assert late_ndx.empty
        assert os.path.isfile(os.path.join(out_dir, 'records.json'))


def test_repo_minimal_data_fallback():
    """Both strategies must also run gracefully on minimal repo data/jq fixture without crashing."""
    data_dir = os.path.join(REPO_ROOT, 'data', 'jq')
    if not os.path.isfile(os.path.join(data_dir, 'trade_days.csv')):
        return
    with tempfile.TemporaryDirectory() as tmp:
        for name, spath in [('erc_v3', ERC_V3), ('gdm_v1', GDM_V1)]:
            res = run_backtest(
                strategy_path=spath,
                start_date='2023-01-03',
                end_date='2023-06-30',
                initial_cash=100000,
                benchmark_override='000300.XSHG',
                price_mode='open',
                data_dir=data_dir,
                out_dir=os.path.join(tmp, name),
            )
            assert res['trading_days'] > 100
            assert res['trades']['count'] >= 1
