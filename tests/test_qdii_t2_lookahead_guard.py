# -*- coding: utf-8 -*-
"""Regression tests proving zero look-ahead on cross-timezone QDII NAV/premium_rate (T-2 guard)."""
import datetime as dt
import os

import numpy as np
import pandas as pd

from engine.backtester import run_backtest
from engine.data_store import DataStore
from engine.jq_compat import JQRuntime

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V222_PATH = os.path.join(REPO_ROOT, 'track1_live', 'strategy', 'adaptive_satellite_v2.22.py')
AW_V4_PATH = os.path.join(REPO_ROOT, 'track2_research', 'ideas', '001_all_weather_risk_parity', 'all_weather_erc_v4.py')
GDM_V2_PATH = os.path.join(REPO_ROOT, 'track2_research', 'ideas', '002_global_dual_momentum', 'global_dual_mom_v2.py')


def _make_mini_nav_dataset(root_dir: str):
    dates = ['2024-06-25', '2024-06-26', '2024-06-27', '2024-06-28', '2024-07-01', '2024-07-02', '2024-07-03']
    pd.DataFrame({'date': dates}).to_csv(os.path.join(root_dir, 'trade_days.csv'), index=False)
    pd.DataFrame([
        {'code': '000300.XSHG', 'display_name': '沪深300', 'name': 'HS300', 'start_date': '2012-01-01', 'end_date': '2200-01-01', 'type': 'index'},
        {'code': '513100.XSHG', 'display_name': '纳指ETF', 'name': 'NDX', 'start_date': '2013-01-01', 'end_date': '2200-01-01', 'type': 'etf'},
        {'code': '159941.XSHE', 'display_name': '纳指ETF广发', 'name': 'NDX2', 'start_date': '2015-01-01', 'end_date': '2200-01-01', 'type': 'etf'},
        {'code': '518880.XSHG', 'display_name': '黄金ETF', 'name': 'GOLD', 'start_date': '2013-01-01', 'end_date': '2200-01-01', 'type': 'etf'},
    ]).to_csv(os.path.join(root_dir, 'securities.csv'), index=False)

    px_rows = []
    nav_rows = []
    for ds in dates:
        for code, p in [('000300.XSHG', 3500.0), ('513100.XSHG', 1.5), ('159941.XSHE', 1.2), ('518880.XSHG', 5.4)]:
            px_rows.append({
                'time': ds, 'code': code, 'open': p, 'high': p, 'low': p, 'close': p,
                'volume': 1_000_000, 'money': p * 1_000_000,
                'high_limit': p * 1.1, 'low_limit': p * 0.9, 'paused': 0, 'factor': 1.0,
            })
        # Sudden +12.5% premium jump happens ONLY on 2024-07-01 (T-1 relative to 2024-07-02 10:30!)
        for code in ('513100.XSHG', '159941.XSHE', '518880.XSHG'):
            prem = 12.5 if ds >= '2024-07-01' else 0.4
            nav_rows.append({
                'time': ds, 'code': code, 'unit_nav': 1.0, 'acc_nav': 1.0, 'premium_rate_pct': prem,
            })
    pd.DataFrame(px_rows).to_csv(os.path.join(root_dir, 'px_index_etf.csv'), index=False)
    pd.DataFrame(nav_rows).to_csv(os.path.join(root_dir, 'etf_nav_daily.csv'), index=False)


def test_engine_get_extras_masks_qdii_t1_and_preserves_domestic_t1(tmp_path):
    _make_mini_nav_dataset(str(tmp_path))
    ds = DataStore(data_dir=str(tmp_path), fallback_dir=str(tmp_path))
    try:
        rt = JQRuntime(ds, starting_cash=100000.0, price_mode='open')
        rt.set_option('avoid_future_data', True)
        # On 2024-07-02 10:30 (T), T-1 = 2024-07-01, T-2 = 2024-06-28
        rt.context.current_dt = dt.datetime(2024, 7, 2, 10, 30)
        rt.context.previous_date = dt.date(2024, 7, 1)

        df = rt.get_extras(
            'premium_rate',
            ['513100.XSHG', '159941.XSHE', '518880.XSHG'],
            end_date=dt.date(2024, 7, 1),
            count=5,
            df=True,
        )
        # Domestic Gold ETF (518880) T-1 (2024-07-01) NAV is published on T-1 evening -> VISIBLE
        assert df.loc[pd.Timestamp('2024-07-01'), '518880.XSHG'] == 12.5
        # Cross-timezone QDII (513100, 159941) T-1 NAV is NOT published at T 10:30 -> MASKED to NaN
        assert np.isnan(df.loc[pd.Timestamp('2024-07-01'), '513100.XSHG'])
        assert np.isnan(df.loc[pd.Timestamp('2024-07-01'), '159941.XSHE'])
        # T-2 (2024-06-28) QDII NAV IS published -> VISIBLE (0.4%)
        assert df.loc[pd.Timestamp('2024-06-28'), '513100.XSHG'] == 0.4
        assert df.loc[pd.Timestamp('2024-06-28'), '159941.XSHE'] == 0.4
        # ffill().iloc[-1] sees ONLY 0.4% on T=2024-07-02 (no look-ahead into 12.5%!)
        assert float(df['513100.XSHG'].ffill().iloc[-1]) == 0.4

        # Next trading day T+1 = 2024-07-03 10:30 -> 2024-07-01 is now T-2 -> 12.5% becomes VISIBLE!
        rt.context.current_dt = dt.datetime(2024, 7, 3, 10, 30)
        rt.context.previous_date = dt.date(2024, 7, 2)
        df_next = rt.get_extras(
            'premium_rate',
            ['513100.XSHG'],
            end_date=dt.date(2024, 7, 2),
            count=5,
            df=True,
        )
        assert np.isnan(df_next.loc[pd.Timestamp('2024-07-02'), '513100.XSHG'])
        assert df_next.loc[pd.Timestamp('2024-07-01'), '513100.XSHG'] == 12.5
        assert float(df_next['513100.XSHG'].ffill().iloc[-1]) == 12.5

        # unit_net_value is protected identically
        unav = rt.get_extras('unit_net_value', ['513100.XSHG', '518880.XSHG'], end_date=dt.date(2024, 7, 2), count=3)
        assert np.isnan(unav.loc[pd.Timestamp('2024-07-02'), '513100.XSHG'])
        assert unav.loc[pd.Timestamp('2024-07-02'), '518880.XSHG'] == 1.0
    finally:
        ds.close()


def test_v222_aw_v4_gdm_v2_minimal_smoke(tmp_path):
    data_dir = os.path.join(REPO_ROOT, 'data', 'jq')
    if not os.path.isfile(os.path.join(data_dir, 'trade_days.csv')):
        return
    for name, spath, bm in [
        ('v222', V222_PATH, '000852.XSHG'),
        ('aw_v4', AW_V4_PATH, '000300.XSHG'),
        ('gdm_v2', GDM_V2_PATH, '000300.XSHG'),
    ]:
        res = run_backtest(
            strategy_path=spath,
            start_date='2023-01-03',
            end_date='2023-03-31',
            initial_cash=100000.0,
            benchmark_override=bm,
            data_dir=data_dir,
            out_dir=str(tmp_path / name),
        )
        assert res['trading_days'] >= 50
        assert res['trades']['count'] >= 1
