"""Unit & parity tests for Topic 005 bond-bear duration & inflation study."""
from __future__ import annotations

from pathlib import Path
import importlib.util

import numpy as np
import pytest

from engine.backtester import run_backtest

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / 'data' / 'jq'
V4_PATH = ROOT / 'track2_research' / 'ideas' / '001_all_weather_risk_parity' / 'all_weather_erc_v4.py'
D3_PATH = ROOT / 'track2_research' / 'ideas' / '005_bond_bear_stress_and_duration' / 'all_weather_duration_v1.py'


def _load_mod():
    spec = importlib.util.spec_from_file_location('all_weather_duration_v1', str(D3_PATH))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_bond_vol_floor_preserves_correlation_and_raises_bond_var():
    mod = _load_mod()
    # 2 assets: equity vol=20%, bond vol=2%, corr=-0.30
    vols = np.array([0.20, 0.02])
    corr = np.array([[1.0, -0.30], [-0.30, 1.0]])
    cov = np.outer(vols, vols) * corr

    floored = mod._apply_bond_vol_floor_cov(cov, ['510300.XSHG', '511260.XSHG'], {'511260.XSHG'}, 0.05)
    new_vols = np.sqrt(np.diag(floored))
    new_corr = floored / np.outer(new_vols, new_vols)

    assert np.isclose(new_vols[0], 0.20, atol=1e-9)
    assert np.isclose(new_vols[1], 0.05, atol=1e-9)
    assert np.allclose(new_corr, corr, atol=1e-9)


def test_topic005_baseline_matches_hrp_v4_bit_for_bit_and_variants_run(tmp_path):
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    s_v4 = run_backtest(
        strategy_path=str(V4_PATH),
        start_date='2023-01-03',
        end_date='2023-06-30',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v4'),
        params_override={'allocator': 'hrp', 'cov_window': 60, 'abs_band': 0.05},
    )
    s_d3 = run_backtest(
        strategy_path=str(D3_PATH),
        start_date='2023-01-03',
        end_date='2023-06-30',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'd3_base'),
        params_override={},
    )
    assert s_d3['total_return_pct'] == pytest.approx(s_v4['total_return_pct'], abs=1e-6)
    assert s_d3['trades']['count'] == s_v4['trades']['count']

    for tag, ov in [
        ('volfloor', {'bond_vol_floor_ann': 0.05}),
        ('cap30', {'max_long_bond_weight': 0.30}),
        ('comm', {'commodity_mode': 'gold_soy_metal'}),
        ('eujp', {'qdii_mode': 'us_eu_jp'}),
    ]:
        res = run_backtest(
            strategy_path=str(D3_PATH),
            start_date='2023-01-03',
            end_date='2023-06-30',
            initial_cash=250000.0,
            data_dir=str(DATA_DIR),
            out_dir=str(tmp_path / f'd3_{tag}'),
            params_override=ov,
        )
        assert res['trades']['error_count'] == 0
        assert res['trades']['count'] > 0
