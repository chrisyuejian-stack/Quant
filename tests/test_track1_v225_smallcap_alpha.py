"""Unit & bit-for-bit regression tests for Track 1 V2.25 smallcap alpha upgrade."""
from __future__ import annotations

import datetime
import importlib.util
from pathlib import Path

import pytest

from engine.backtester import run_backtest

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / 'data' / 'jq'
V224_PATH = ROOT / 'track1_live' / 'strategy' / 'adaptive_satellite_v2.24_ultrasat_jq.py'
V225_PATH = ROOT / 'track1_live' / 'strategy' / 'adaptive_satellite_v2.25.py'


def test_v225_earnings_guard_window_dates():
    spec = importlib.util.spec_from_file_location('v225_mod', str(V225_PATH))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    class _G:
        earnings_guard_mode = 'none'

    mod.g = _G()
    assert not mod._is_earnings_guard_window(datetime.date(2024, 4, 15))

    mod.g.earnings_guard_mode = 'april_only'
    assert mod._is_earnings_guard_window(datetime.date(2024, 4, 1))
    assert mod._is_earnings_guard_window(datetime.date(2024, 4, 30))
    assert not mod._is_earnings_guard_window(datetime.date(2024, 1, 20))
    assert not mod._is_earnings_guard_window(datetime.date(2024, 5, 6))

    mod.g.earnings_guard_mode = 'jan_apr'
    assert not mod._is_earnings_guard_window(datetime.date(2024, 1, 14))
    assert mod._is_earnings_guard_window(datetime.date(2024, 1, 15))
    assert mod._is_earnings_guard_window(datetime.date(2024, 4, 10))


def test_v225_default_matches_v224_bit_for_bit_and_switches_run(tmp_path):
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    s224 = run_backtest(
        strategy_path=str(V224_PATH),
        start_date='2023-01-03',
        end_date='2023-05-15',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v224'),
        params_override={},
    )
    s225 = run_backtest(
        strategy_path=str(V225_PATH),
        start_date='2023-01-03',
        end_date='2023-05-15',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v225_base'),
        params_override={},
    )
    assert s225['total_return_pct'] == pytest.approx(s224['total_return_pct'], abs=1e-6)
    assert s225['trades']['count'] == s224['trades']['count']

    for tag, ov in [
        ('delist', {'enable_delist_guard': True}),
        ('apr', {'earnings_guard_mode': 'april_only'}),
        ('qual', {'weight_quality': 0.25}),
        ('rev', {'weight_reversal': 0.20}),
        ('grow', {'weight_growth': 0.20}),
        ('turn', {'weight_turnover': 0.20}),
    ]:
        r = run_backtest(
            strategy_path=str(V225_PATH),
            start_date='2023-01-03',
            end_date='2023-05-15',
            initial_cash=250000.0,
            data_dir=str(DATA_DIR),
            out_dir=str(tmp_path / f'v225_{tag}'),
            params_override=ov,
        )
        assert r['trades']['error_count'] == 0
        assert r['trades']['count'] > 0
