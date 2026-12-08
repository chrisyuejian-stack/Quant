"""Unit & smoke tests for Track 1 Adaptive Satellite V2.23 (Pure-Alpha Satellite)."""
from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from engine.backtester import run_backtest

ROOT = Path(__file__).resolve().parents[1]
V219_PATH = ROOT / 'track1_live' / 'strategy' / 'adaptive_satellite_v2.19.py'
V223_PATH = ROOT / 'track1_live' / 'strategy' / 'adaptive_satellite_v2.23.py'
DATA_DIR = ROOT / 'data' / 'jq'


def _load_v223_module():
    spec = importlib.util.spec_from_file_location('adaptive_satellite_v223_unit', str(V223_PATH))
    mod = importlib.util.module_from_spec(spec)
    fake_jq = SimpleNamespace(
        finance=SimpleNamespace(),
        bond=SimpleNamespace(),
        macro=SimpleNamespace(),
    )
    prev = {k: sys.modules.get(k) for k in ('jqdata', 'jqdata.finance', 'jqdata.bond', 'jqdata.macro')}
    sys.modules['jqdata'] = fake_jq
    try:
        spec.loader.exec_module(mod)
    finally:
        for k, v in prev.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return mod


def test_v223_default_zero_regression_matches_v219_2023q1(tmp_path):
    """V2.23 with all default parameters must match V2.19 identically on 2023Q1."""
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    s219 = run_backtest(
        strategy_path=str(V219_PATH),
        start_date='2023-01-03',
        end_date='2023-03-31',
        initial_cash=100000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v219'),
    )
    s223 = run_backtest(
        strategy_path=str(V223_PATH),
        start_date='2023-01-03',
        end_date='2023-03-31',
        initial_cash=100000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v223'),
        params_override={},
    )
    assert s223['total_return_pct'] == pytest.approx(s219['total_return_pct'], abs=1e-6)
    assert s223['max_drawdown_pct'] == pytest.approx(s219['max_drawdown_pct'], abs=1e-6)
    assert s223['trades']['count'] == s219['trades']['count']
    assert 'asset_groups' not in s223


def test_v223_cash_only_and_mmf_only_defensive_modes():
    """Verify cash_only drops dividend/conbond to pure cash and mmf_only routes >=1.02 lot to 511880."""
    mod = _load_v223_module()
    mod.log = SimpleNamespace(info=lambda *a: None, warning=lambda *a: None, error=lambda *a: None)
    mod.g = SimpleNamespace(
        enable_conbond_execution=True,
        cb_proxy_etf='511380.XSHG',
        value_etf='515080.XSHG',
        value_etf_legacy='510880.XSHG',
        defensive_bond_etf='511260.XSHG',
        defensive_bond_fallback='511010.XSHG',
        defensive_gold_etf='518880.XSHG',
        defensive_mmf_etf='511880.XSHG',
        defensive_qdii_etfs=['513100.XSHG', '513500.XSHG'],
    )
    mod._is_etf_tradable_on = lambda code, sig: True
    mod.get_latest_price = lambda code, sig: 100.5 if code == '511880.XSHG' else 1.5
    ctx = SimpleNamespace(portfolio=SimpleNamespace(total_value=100000.0))

    # cash_only must produce empty defensive targets and include old dividend/cb in managed list for liquidation
    t_cash, _, managed = mod._compute_defensive_etf_targets(
        ctx, dt.date(2024, 6, 3), 0.15, 0.35, 'cash_only', True
    )
    assert t_cash == {}
    assert '515080.XSHG' in managed
    assert '511380.XSHG' in managed
    assert '511880.XSHG' in managed

    # mmf_only >= 1.02 lot (~10,251) allocates cleanly to 511880.XSHG
    t_mmf_ok, _, _ = mod._compute_defensive_etf_targets(
        ctx, dt.date(2024, 6, 3), 0.0, 0.0, 'mmf_only', True, mmf_override_weight=0.30
    )
    assert t_mmf_ok == {'511880.XSHG': pytest.approx(0.30)}

    # mmf_only < 1.02 lot (~8,000) stays cleanly in cash to avoid rejected orders
    t_mmf_small, _, _ = mod._compute_defensive_etf_targets(
        ctx, dt.date(2024, 6, 3), 0.0, 0.0, 'mmf_only', True, mmf_override_weight=0.08
    )
    assert t_mmf_small == {}


def test_v223_growth_vol_targeting_scales_down_high_vol_without_leaking_to_dividend():
    """Verify 20d realized vol scaling shrinks high-vol growth ETF without redirecting scaled excess."""
    mod = _load_v223_module()
    mod.log = SimpleNamespace(info=lambda *a: None, warning=lambda *a: None, error=lambda *a: None)
    mod.g = SimpleNamespace(
        growth_candidates={'512480.XSHG': '半导体', '159915.XSHE': '创业板'},
        growth_current_holdings={},
        growth_cycle_count=0,
        growth_rotation_periods=3,
        growth_force_rerank=False,
        growth_breaker_cooldown={},
        growth_breaker_cooldown_days=0,
        day_count=0,
        growth_min_score=0.0,
        growth_hold_num=2,
        growth_rank_weights=[0.65, 0.35],
        growth_single_max_share=1.0,
        growth_vol_target_ann=0.20,
        growth_vol_window=20,
        growth_vol_min_scale=0.25,
    )
    mod.rank_growth_candidates = lambda sig: [
        ('512480.XSHG', 0.12, 0.08, 0.15),
        ('159915.XSHE', 0.06, 0.04, 0.08),
    ]
    # Mock realized vol: 512480 at 40% (scale=0.50), 159915 at 15% (scale=1.00)
    mod._calc_etf_realized_vol = lambda code, sig, window=20: 0.40 if code == '512480.XSHG' else 0.15
    ctx = SimpleNamespace()

    targets, redirect, _ = mod._plan_growth_rotation_targets(ctx, dt.date(2025, 3, 10), 0.40)
    assert targets['512480.XSHG'] == pytest.approx(0.40 * 0.65 * 0.50)
    assert targets['159915.XSHE'] == pytest.approx(0.40 * 0.35 * 1.00)
    # Scaled-down excess must NOT be put into redirect_weight (stays cash/mmf, never dividend)
    assert redirect == pytest.approx(0.0)


def test_v223_active_min_allocation_and_pickle_cache_slimming():
    """Verify active_min_allocation soft floor and g.__ bounded pickle cache slimming."""
    mod = _load_v223_module()
    mod.g = SimpleNamespace(active_min_allocation=0.0)
    assert mod.map_active_allocation(-1) == pytest.approx(0.0)
    assert mod.map_active_allocation(0) == pytest.approx(0.5)
    assert mod.map_active_allocation(1) == pytest.approx(1.0)

    mod.g.active_min_allocation = 0.50
    assert mod.map_active_allocation(-1) == pytest.approx(0.50)
    assert mod.map_active_allocation(0) == pytest.approx(0.50)
    assert mod.map_active_allocation(1) == pytest.approx(1.0)

    mod.g.active_min_allocation = 1.0
    assert mod.map_active_allocation(-1) == pytest.approx(1.0)
    assert mod.map_active_allocation(0) == pytest.approx(1.0)

    # Pickle slimming: DataFrame cache must live on g.__*, leaving serialized g.cb_* empty/None
    mod.g.slim_pickle_caches = True
    mod.g.cb_basic_info_df = None
    mod.g.cb_convert_day_cache = {}
    sample_df = pd.DataFrame({'a': [1, 2]})
    mod._set_cb_basic_cache(sample_df)
    assert mod.g.cb_basic_info_df is None
    assert mod._get_cb_basic_cache() is sample_df
    conv_cache = mod._get_cb_convert_cache()
    assert mod.g.cb_convert_day_cache == {}
    assert conv_cache is getattr(mod.g, '__cb_convert_day_cache')
