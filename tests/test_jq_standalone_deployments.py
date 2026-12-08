"""Equivalence & JoinQuant-cloud compatibility tests for standalone deployment files."""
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
DATA_DIR = ROOT / 'data' / 'jq'
HRP_ORIG = ROOT / 'track2_research' / 'ideas' / '001_all_weather_risk_parity' / 'all_weather_erc_v4.py'
HRP_JQ = ROOT / 'track2_research' / 'ideas' / '001_all_weather_risk_parity' / 'all_weather_hrp_v4_jq_standalone.py'
V223_PATH = ROOT / 'track1_live' / 'strategy' / 'adaptive_satellite_v2.23.py'
V224_JQ = ROOT / 'track1_live' / 'strategy' / 'adaptive_satellite_v2.24_ultrasat_jq.py'


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    fake_jq = SimpleNamespace(finance=SimpleNamespace(), bond=SimpleNamespace(), macro=SimpleNamespace())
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


def test_hrp_standalone_has_zero_models_import_and_exact_math_parity():
    """Standalone HRP v4 must have zero repo imports and match models.allocation numerically."""
    src = HRP_JQ.read_text(encoding='utf-8')
    assert 'from models.' not in src
    assert 'import models' not in src

    from models.allocation import hierarchical_risk_parity_hrp, ledoit_wolf_cov

    mod = _load_module(HRP_JQ, 'hrp_standalone_unit')
    rng = np.random.default_rng(42)
    rets = rng.normal(0.0003, 0.012, size=(90, 6))
    cov_ref = ledoit_wolf_cov(rets, annualize=244.0)
    cov_new = mod._ledoit_wolf_cov(rets, annualize=244.0)
    np.testing.assert_allclose(cov_new, cov_ref, rtol=1e-12, atol=1e-12)

    w_ref = hierarchical_risk_parity_hrp(cov_ref, is_cov=True)
    w_new = mod._hierarchical_risk_parity_hrp(cov_new)
    np.testing.assert_allclose(w_new, w_ref, rtol=1e-12, atol=1e-12)


def test_hrp_standalone_jq_cloud_unit_net_value_premium_fallback():
    """When JoinQuant cloud rejects get_extras('premium_rate'), fallback computes exact premium via unit_net_value."""
    mod = _load_module(HRP_JQ, 'hrp_standalone_prem_unit')

    def fake_get_extras(info, codes, end_date=None, count=5, df=True):
        if info == 'premium_rate':
            raise ValueError('JoinQuant cloud does not support premium_rate directly')
        assert info == 'unit_net_value'
        return pd.DataFrame({'513100.XSHG': [1.00, 1.00], '513500.XSHG': [2.00, 2.00]})

    def fake_get_price(codes, end_date=None, count=5, fields=None, fq=None, panel=False):
        assert fq is None
        return pd.DataFrame({
            'code': ['513100.XSHG', '513500.XSHG'],
            'close': [1.07, 2.04],
        })

    mod.get_extras = fake_get_extras
    mod.get_price = fake_get_price
    mod.get_trade_days = lambda end_date, count: [dt.date(2025, 1, 2), dt.date(2025, 1, 3)]
    ctx = SimpleNamespace(previous_date=dt.date(2025, 1, 3))

    prem = mod._fetch_latest_premium_map(ctx, ['513100.XSHG', '513500.XSHG'])
    assert prem['513100.XSHG'] == pytest.approx(7.0, abs=1e-6)
    assert prem['513500.XSHG'] == pytest.approx(2.0, abs=1e-6)


def test_hrp_standalone_backtest_matches_v4_identically(tmp_path):
    """Standalone HRP v4 must reproduce all_weather_erc_v4(allocator='hrp', w60/b05) identically."""
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    s_orig = run_backtest(
        strategy_path=str(HRP_ORIG),
        start_date='2023-01-03',
        end_date='2023-06-30',
        initial_cash=100000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'hrp_orig'),
        params_override={'allocator': 'hrp', 'cov_window': 60, 'abs_band': 0.05},
    )
    s_jq = run_backtest(
        strategy_path=str(HRP_JQ),
        start_date='2023-01-03',
        end_date='2023-06-30',
        initial_cash=100000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'hrp_jq'),
        params_override={},
    )
    assert s_jq['total_return_pct'] == pytest.approx(s_orig['total_return_pct'], abs=1e-6)
    assert s_jq['max_drawdown_pct'] == pytest.approx(s_orig['max_drawdown_pct'], abs=1e-6)
    assert s_jq['trades']['count'] == s_orig['trades']['count']


def test_v224_ultrasat_jq_matches_v223_ultrasat_identically(tmp_path):
    """V2.24 UltraSat JQ defaults must match V2.23 with explicit UltraSat overrides bit-for-bit."""
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    ultrasat_params = {
        'enable_2018_compat': True,
        'cross_leg_sell_first': True,
        'defensive_mode': 'mmf_only',
        'conbond_fixed_weight': 0.0,
        'growth_vol_target_ann': 0.20,
        'active_min_allocation': 1.0,
    }
    s223 = run_backtest(
        strategy_path=str(V223_PATH),
        start_date='2023-01-03',
        end_date='2023-03-31',
        initial_cash=100000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v223'),
        params_override=ultrasat_params,
    )
    s224 = run_backtest(
        strategy_path=str(V224_JQ),
        start_date='2023-01-03',
        end_date='2023-03-31',
        initial_cash=100000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v224'),
        params_override={},
    )
    assert s224['total_return_pct'] == pytest.approx(s223['total_return_pct'], abs=1e-6)
    assert s224['max_drawdown_pct'] == pytest.approx(s223['max_drawdown_pct'], abs=1e-6)
    assert s224['trades']['count'] == s223['trades']['count']
