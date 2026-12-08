"""Unit & smoke tests for unified Core+Satellite V1 JoinQuant standalone strategy."""
from __future__ import annotations

from pathlib import Path

import pytest

from engine.backtester import run_backtest

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / 'data' / 'jq'
CS_PATH = ROOT / 'track2_research' / 'ideas' / '004_core_satellite_live' / 'core_satellite_v1_jq_standalone.py'


def test_core_satellite_v1_has_zero_repo_imports():
    src = CS_PATH.read_text(encoding='utf-8')
    assert 'from models.' not in src
    assert 'import models' not in src
    assert 'sum = _builtins.sum' in src
    assert 'def rebalance_core_hrp(' in src
    assert 'def rebalance_satellite_daily(' in src
    assert 'unit_net_value' in src
    assert '__cb_convert_day_cache' in src


def test_core_satellite_v1_smoke_250k_and_100k_with_midmonth_start(tmp_path):
    """Run unified Core+Satellite at 250k (2023H1) and 100k (mid-month start) cleanly with zero errors."""
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    s250 = run_backtest(
        strategy_path=str(CS_PATH),
        start_date='2023-01-03',
        end_date='2023-04-28',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'cs_250k'),
        params_override={},
    )
    assert s250['trades']['count'] > 0
    assert abs(s250['total_return_pct']) < 50.0
    assert 'Core-A股宽基' in s250.get('asset_groups', {})
    assert 'Sat-成长轮动' in s250.get('asset_groups', {})

    # Mid-month start (2023-02-15) must auto-initialize Core on Day 1 instead of sitting in cash until March
    s100_mid = run_backtest(
        strategy_path=str(CS_PATH),
        start_date='2023-02-15',
        end_date='2023-03-31',
        initial_cash=100000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'cs_100k_mid'),
        params_override={},
    )
    assert s100_mid['trades']['count'] > 0
    assert abs(s100_mid['total_return_pct']) < 30.0
