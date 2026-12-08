"""Unit & smoke tests for unified Core+Satellite V2 JoinQuant standalone strategy."""
from __future__ import annotations

from pathlib import Path

import pytest

from engine.backtester import run_backtest

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / 'data' / 'jq'
CS_V2_PATH = ROOT / 'track2_research' / 'ideas' / '004_core_satellite_live' / 'core_satellite_v2_jq_standalone.py'


def test_core_satellite_v2_standalone_integrity():
    src = CS_V2_PATH.read_text(encoding='utf-8')
    assert 'from models.' not in src
    assert 'import models' not in src
    assert 'sum = _builtins.sum' in src
    assert 'core_max_long_bond_weight = 0.30' in src
    assert 'CORE_SHORT_BOND_SHIELD' in src
    assert 'weight_reversal = 0.15' in src
    assert 'weight_turnover = 0.15' in src
    assert 'unit_net_value' in src
    assert '__cb_convert_day_cache' in src


def test_core_satellite_v2_smoke_250k_zero_errors(tmp_path):
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    res = run_backtest(
        strategy_path=str(CS_V2_PATH),
        start_date='2023-01-03',
        end_date='2023-04-28',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'cs_v2_250k'),
        params_override={},
    )
    assert res['trades']['count'] > 0
    assert res['trades']['error_count'] == 0
    assert 'Core-短融盾牌' in res.get('asset_groups', {})
    assert 'Sat-成长轮动' in res.get('asset_groups', {})
