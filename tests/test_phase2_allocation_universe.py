# -*- coding: utf-8 -*-
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine.artifacts import build_artifacts
from engine.backtester import run_backtest
from engine.data_store import DataStore
from tools.jq_export.export_allocation_universe import ALL_ALLOC_CODES, ALLOCATION_UNIVERSE
from tools.jq_export.export_factor_supplement import ETFS as BASE_V219_ETFS


def test_allocation_universe_is_disjoint_from_base_etfs():
    # Supplemental allocation ETF list must not duplicate V2.19 base ETFs
    overlap = set(ALL_ALLOC_CODES) & set(BASE_V219_ETFS)
    assert overlap == set()
    assert len(ALL_ALLOC_CODES) == len(set(ALL_ALLOC_CODES))
    assert len(ALLOCATION_UNIVERSE) >= 6


def test_datastore_merges_alloc_etf_and_macro_erp(tmp_path):
    days = pd.bdate_range('2023-01-03', periods=90).strftime('%Y-%m-%d').tolist()
    pd.DataFrame({'date': days}).to_csv(tmp_path / 'trade_days.csv', index=False)
    pd.DataFrame([
        {'code': '000300.XSHG', 'display_name': '沪深300', 'name': 'HS300', 'start_date': '2005-01-01', 'end_date': '2200-01-01', 'type': 'index'},
        {'code': '510300.XSHG', 'display_name': '沪深300ETF', 'name': 'HS300ETF', 'start_date': '2012-05-28', 'end_date': '2200-01-01', 'type': 'etf'},
        {'code': '511260.XSHG', 'display_name': '十年国债ETF', 'name': 'BOND10Y', 'start_date': '2017-08-24', 'end_date': '2200-01-01', 'type': 'etf'},
        {'code': '518880.XSHG', 'display_name': '黄金ETF', 'name': 'GOLD', 'start_date': '2013-07-29', 'end_date': '2200-01-01', 'type': 'etf'},
    ]).to_csv(tmp_path / 'securities.csv', index=False)

    # Base index + ETF file
    base_rows = []
    for i, d in enumerate(days):
        px300 = 4.0 + 0.005 * i
        base_rows.append({'time': d, 'code': '000300.XSHG', 'open': 4000.0 + 2 * i, 'close': 4000.0 + 2 * i, 'volume': 1e7, 'money': 1e10, 'high_limit': 5000, 'low_limit': 3000, 'paused': 0, 'factor': 1.0})
        base_rows.append({'time': d, 'code': '510300.XSHG', 'open': px300, 'close': px300, 'volume': 1e7, 'money': 1e8, 'high_limit': px300 * 1.1, 'low_limit': px300 * 0.9, 'paused': 0, 'factor': 1.0})
    pd.DataFrame(base_rows).to_csv(tmp_path / 'px_index_etf.csv.gz', index=False, compression='gzip')
    pd.DataFrame([{'time': d, 'code': '510300.XSHG', 'factor': 0.95} for d in days]).to_csv(
        tmp_path / 'px_index_etf_factor.csv.gz', index=False, compression='gzip'
    )

    # Supplemental allocation universe file (bond + gold)
    alloc_rows = []
    alloc_fac = []
    for i, d in enumerate(days):
        pb = 120.0 + 0.05 * i
        pg = 4.5 + 0.01 * i + 0.03 * np.sin(i / 5.0)
        alloc_rows.append({'time': d, 'code': '511260.XSHG', 'open': pb, 'close': pb, 'volume': 1e6, 'money': 1e8, 'high_limit': pb * 1.1, 'low_limit': pb * 0.9, 'paused': 0, 'factor': 1.0})
        alloc_rows.append({'time': d, 'code': '518880.XSHG', 'open': pg, 'close': pg, 'volume': 1e6, 'money': 1e8, 'high_limit': pg * 1.1, 'low_limit': pg * 0.9, 'paused': 0, 'factor': 1.0})
        alloc_fac.append({'time': d, 'code': '511260.XSHG', 'factor': 1.0})
        alloc_fac.append({'time': d, 'code': '518880.XSHG', 'factor': 1.0})
    pd.DataFrame(alloc_rows).to_csv(tmp_path / 'px_alloc_etf.csv.gz', index=False, compression='gzip')
    pd.DataFrame(alloc_fac).to_csv(tmp_path / 'px_alloc_etf_factor.csv.gz', index=False, compression='gzip')

    # Macro ERP table
    pd.DataFrame([
        {'date': days[0], 'cn10y_yield_pct': 2.85},
        {'date': days[40], 'cn10y_yield_pct': 2.35},
    ]).to_csv(tmp_path / 'macro_erp_valuation.csv.gz', index=False, compression='gzip')

    ds = DataStore(data_dir=str(tmp_path))
    try:
        assert ds.factor_overlay == 'full'
        assert '511260.XSHG' in ds.px_code_idx
        assert '518880.XSHG' in ds.px_code_idx
        erp = ds.get_macro_erp(days[50])
        assert erp is not None and erp['cn10y_yield_pct'] == 2.35
    finally:
        ds.close()

    # End-to-end run of Track 2 All-Weather Risk Parity v1 on merged panoramic data
    out_dir = tmp_path / 'run_aw'
    strat_path = os.path.join(ROOT, 'track2_research', 'ideas', '001_all_weather_risk_parity', 'all_weather_rp_v1.py')
    summary = run_backtest(
        strategy_path=strat_path,
        start_date=days[25],
        end_date=days[-1],
        out_dir=str(out_dir),
        data_dir=str(tmp_path),
        initial_cash=100000.0,
        params_override={'vol_window': 20, 'trend_window': 20},
    )
    assert summary['factor_overlay'] == 'full'
    assert summary['trades']['count'] > 0
    assert 'asset_groups' in summary

    written = build_artifacts(str(out_dir), 'test_aw_rp', initial_cash=100000.0)
    assert {'curve.json', 'positions.json', 'signals.json', 'transactions.json'}.issubset(set(written))
    sig = json.loads((out_dir / 'signals.json').read_text(encoding='utf-8'))
    assert sig['mode'] == 'record'
    assert 'equity_weight' in sig['custom_series']
    pos = json.loads((out_dir / 'positions.json').read_text(encoding='utf-8'))
    assert pos['grouping_mode'] == 'custom_groups'
    assert 'risk_analytics' in pos
