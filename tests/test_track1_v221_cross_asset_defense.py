"""Unit & smoke tests for Track 1 Adaptive Satellite V2.21 upgrades."""
from __future__ import annotations

import datetime as dt
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from engine.backtester import run_backtest

ROOT = Path(__file__).resolve().parents[1]
V219_PATH = ROOT / 'track1_live' / 'strategy' / 'adaptive_satellite_v2.19.py'
V221_PATH = ROOT / 'track1_live' / 'strategy' / 'adaptive_satellite_v2.21.py'
DATA_DIR = ROOT / 'data' / 'jq'


def _load_v221_module():
    """Load V2.21 module with lightweight stubs for pure unit testing."""
    spec = importlib.util.spec_from_file_location('adaptive_satellite_v221_unit', str(V221_PATH))
    mod = importlib.util.module_from_spec(spec)
    # Provide minimal jqdata stubs so the strategy file imports cleanly outside engine
    import sys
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


def test_v221_default_zero_regression_matches_v219_2023q1(tmp_path):
    """V2.21 with all default parameters must match V2.19 identically on 2023Q1."""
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
    s221 = run_backtest(
        strategy_path=str(V221_PATH),
        start_date='2023-01-03',
        end_date='2023-03-31',
        initial_cash=100000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v221'),
        params_override={},
    )
    assert s221['total_return_pct'] == pytest.approx(s219['total_return_pct'], abs=1e-6)
    assert s221['max_drawdown_pct'] == pytest.approx(s219['max_drawdown_pct'], abs=1e-6)
    assert s221['trades']['count'] == s219['trades']['count']
    # Default mode must NOT inject custom asset_groups so v219_sleeves stays intact
    assert 'asset_groups' not in s221


def test_v221_policy_rate_2018_compat():
    """Verify 2018-2022 PBOC 7D reverse repo rates activate only under enable_2018_compat."""
    mod = _load_v221_module()
    mod.g = SimpleNamespace(enable_2018_compat=False)
    assert mod.get_policy_rate(dt.date(2018, 6, 1)) == pytest.approx(2.00)
    assert mod.get_policy_rate(dt.date(2023, 7, 1)) == pytest.approx(1.90)

    mod.g.enable_2018_compat = True
    assert mod.get_policy_rate(dt.date(2018, 1, 5)) == pytest.approx(2.50)
    assert mod.get_policy_rate(dt.date(2018, 6, 1)) == pytest.approx(2.55)
    assert mod.get_policy_rate(dt.date(2020, 4, 15)) == pytest.approx(2.20)
    assert mod.get_policy_rate(dt.date(2022, 2, 1)) == pytest.approx(2.10)
    # Post 2022-08-15 must remain 100% identical to V2.19
    assert mod.get_policy_rate(dt.date(2022, 8, 15)) == pytest.approx(2.00)
    assert mod.get_policy_rate(dt.date(2023, 7, 1)) == pytest.approx(1.90)
    assert mod.get_policy_rate(dt.date(2025, 6, 1)) == pytest.approx(1.40)


def test_v221_defensive_modes_qdii_premium_guard_and_legacy_value():
    """Verify bond_gold_cb, trinity_buffer, global_shield, QDII 6% halt, and 2018 510880 fallback."""
    mod = _load_v221_module()
    logs = []
    mod.log = SimpleNamespace(info=logs.append, warning=logs.append, error=logs.append)
    mod.g = SimpleNamespace(
        enable_conbond_execution=True,
        cb_proxy_etf='511380.XSHG',
        value_etf='515080.XSHG',
        value_etf_legacy='510880.XSHG',
        defensive_bond_etf='511260.XSHG',
        defensive_bond_fallback='511010.XSHG',
        defensive_gold_etf='518880.XSHG',
        defensive_qdii_etfs=['513100.XSHG', '513500.XSHG'],
        qdii_premium_hard_halt_pct=6.0,
        enable_2018_compat=True,
    )

    prices = {
        '510880.XSHG': 3.0,
        '515080.XSHG': 1.5,
        '511260.XSHG': 120.0,
        '518880.XSHG': 5.0,
        '513100.XSHG': 1.2,
        '513500.XSHG': 1.5,
        '511380.XSHG': 11.0,
    }
    start_dates = {
        '515080.XSHG': dt.date(2019, 12, 27),
        '510880.XSHG': dt.date(2007, 1, 18),
        '511260.XSHG': dt.date(2017, 8, 24),
        '518880.XSHG': dt.date(2013, 7, 29),
        '513100.XSHG': dt.date(2013, 5, 15),
        '513500.XSHG': dt.date(2014, 1, 15),
    }
    mod.get_security_info = lambda c: SimpleNamespace(
        start_date=start_dates.get(c, dt.date(2015, 1, 1)),
        end_date=dt.date(2099, 12, 31),
    )
    mod.get_latest_price = lambda c, d: prices.get(c, None)

    # 513100 has 8.5% premium (>= 6% halt), 513500 has 1.2% premium (allowed)
    def fake_get_extras(info, codes, end_date=None, count=5, df=True):
        data = {c: [8.5 if c == '513100.XSHG' else 1.2] for c in codes}
        return pd.DataFrame(data)

    mod.get_extras = fake_get_extras
    ctx_large = SimpleNamespace(portfolio=SimpleNamespace(total_value=500000.0))

    # 1) Pre-2020 global_shield: 515080 not listed -> 510880; 513100 halted -> rerouted to 511260
    targets, _, _ = mod._compute_defensive_etf_targets(
        ctx_large, dt.date(2019, 6, 3), conbond_weight=0.14,
        buffer_total_weight=0.30, defensive_mode='global_shield', compat_2018=True
    )
    assert '515080.XSHG' not in targets
    assert targets['510880.XSHG'] == pytest.approx(0.30 * 0.40)
    assert '513100.XSHG' not in targets
    assert targets['513500.XSHG'] == pytest.approx(0.30 * 0.10)
    # 511260 gets 0.5*0.14 (conbond) + 0.20*0.30 (buffer) + 0.10*0.30 (halted 513100) = 0.16
    assert targets['511260.XSHG'] == pytest.approx(0.16)
    # 518880 gets 0.5*0.14 + 0.20*0.30 = 0.13
    assert targets['518880.XSHG'] == pytest.approx(0.13)
    assert sum(targets.values()) == pytest.approx(0.44)

    # 2) Small 100k account lot-aware alignment for 10Y Treasury (1 lot = 12,000 RMB)
    ctx_100k = SimpleNamespace(portfolio=SimpleNamespace(total_value=100000.0))
    t_small, _, _ = mod._compute_defensive_etf_targets(
        ctx_100k, dt.date(2024, 6, 3), conbond_weight=0.1425,
        buffer_total_weight=0.0, defensive_mode='bond_gold_cb', compat_2018=False
    )
    # 0.07125 * 100k = 7,125 >= 0.55 * 12,000 (6,600), combined = 14,250 >= 12,240 -> snaps bond to 1 full lot!
    assert t_small['511260.XSHG'] * 100000.0 == pytest.approx(12000.0 * 1.02)
    assert sum(t_small.values()) == pytest.approx(0.1425)


def test_v221_sell_first_executes_all_sells_before_buys():
    """Cross-leg sell-first must submit ALL stock & ETF sells/trims before ANY buy order."""
    mod = _load_v221_module()
    events = []
    mod.log = SimpleNamespace(info=lambda *a: None, warning=lambda *a: None, error=lambda *a: None)
    mod.g = SimpleNamespace()
    mod.init_strategy_params(SimpleNamespace())
    mod.g.cross_leg_sell_first = True
    mod.g.defensive_mode = 'default'
    mod.g.enable_growth_rotation = False
    mod.g.enable_conbond_execution = True
    mod.g.enable_buffer_value = True

    # Account holds 50k of 515080 (to be sold) and 0 cash; now switches to attack mode buying stock + 512100 + 159915
    pos_map = {
        '515080.XSHG': SimpleNamespace(total_amount=30000, value=50000.0),
        '000001.XSHE': SimpleNamespace(total_amount=2000, value=20000.0),
    }
    ctx = SimpleNamespace(
        portfolio=SimpleNamespace(total_value=100000.0, positions=pos_map),
        previous_date=dt.date(2024, 9, 30),
    )

    cd_map = {
        '000001.XSHE': SimpleNamespace(paused=False, last_price=10.0, high_limit=11.0, low_limit=9.0, name='平安银行'),
        '000002.XSHE': SimpleNamespace(paused=False, last_price=10.0, high_limit=11.0, low_limit=9.0, name='万科A'),
    }
    mod.get_current_data = lambda: cd_map
    mod.get_latest_price = lambda c, d: 2.0
    mod.get_security_info = lambda c: SimpleNamespace(start_date=dt.date(2015, 1, 1), end_date=dt.date(2099, 12, 31))
    mod._select_smallcap_active_targets = lambda c, d, w: ['000002.XSHE']
    mod.order_target = lambda code, sh: events.append(('SELL' if sh == 0 else 'BUY', code, sh))
    mod.order_target_value = lambda code, val: events.append(('SELL' if val < mod.get_position_value(ctx, code) else 'BUY', code, val))

    allocation = {
        'total_position_coef': 0.95,
        'smallcap_active_final_actual': 0.15,
        'smallcap_passive_final_actual': 0.35,
        'growth_final_actual': 0.30,
        'conbond_final_actual': 0.15,
    }
    mod._run_v221_unified_rebalance(
        context=ctx,
        signal_date=dt.date(2024, 9, 30),
        allocation=allocation,
        market_state={},
        smallcap_active_weight=0.15,
        smallcap_passive_weight=0.35,
        defensive_mode='default',
        sell_first=True,
        compat_2018=False,
    )
    sides = [e[0] for e in events]
    assert 'SELL' in sides and 'BUY' in sides
    last_sell = max(i for i, s in enumerate(sides) if s == 'SELL')
    first_buy = min(i for i, s in enumerate(sides) if s == 'BUY')
    assert last_sell < first_buy, f'Expected all sells before buys, got {events}'


def test_v221_sell_first_smoke_runs_cleanly(tmp_path):
    """V2.21 cross_leg_sell_first=True smoke on 2023Q1 executes cleanly end-to-end."""
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    summary = run_backtest(
        strategy_path=str(V221_PATH),
        start_date='2023-01-03',
        end_date='2023-03-31',
        initial_cash=100000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v221_sf'),
        params_override={'cross_leg_sell_first': True},
    )
    assert np.isfinite(summary['total_return_pct'])
    assert summary['trades']['count'] > 0
