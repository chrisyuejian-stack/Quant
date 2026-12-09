"""Equivalence, lookahead, and JoinQuant-cloud compatibility tests for frozen TriLeg ETF V1 (w11_e4)."""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from engine.backtester import run_backtest
from tools.factory_audit import prefix_truncation_audit, static_audit_file

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / 'data' / 'jq'
TRILEG_JQ = ROOT / 'track2_research' / 'ideas' / '006_trileg_etf_live' / 'trileg_etf_v1_jq_standalone.py'
TRILEG_V10 = ROOT / 'track2_research' / 'factory' / 'track_e_trileg_portfolio_v10.py'
W11_E4_SPEC = ROOT / 'jobs' / '2026-12-08_rf_w11_e4_trileg_d3_a104_c104_35_45_20' / 'spec.json'


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    fake_jq = SimpleNamespace(finance=SimpleNamespace(), bond=SimpleNamespace(), macro=SimpleNamespace())
    prev = sys.modules.get('jqdata')
    sys.modules['jqdata'] = fake_jq
    try:
        spec.loader.exec_module(mod)
    finally:
        if prev is None:
            sys.modules.pop('jqdata', None)
        else:
            sys.modules['jqdata'] = prev
    return mod


def test_trileg_v1_jq_zero_external_imports_and_static_audit():
    src = TRILEG_JQ.read_text(encoding='utf-8')
    assert 'from models.' not in src
    assert 'import models' not in src
    assert 'sum = _builtins.sum' in src
    errors = static_audit_file(TRILEG_JQ)
    assert not errors, f'Static audit failed: {errors}'


def test_trileg_v1_jq_inlined_operators_match_models_allocation():
    from models.allocation import (
        apply_no_trade_band,
        apply_qdii_premium_guard,
        ewma_cov,
        hierarchical_risk_parity_hrp,
        ledoit_wolf_cov,
        risk_parity_erc,
    )

    mod = _load_module(TRILEG_JQ, 'trileg_v1_jq_math_unit')
    rng = np.random.default_rng(2026)
    rets = rng.normal(0.0002, 0.011, size=(80, 7))

    cov_lw_ref = ledoit_wolf_cov(rets, annualize=244.0)
    cov_lw_new = mod._ledoit_wolf_cov(rets, annualize=244.0)
    np.testing.assert_allclose(cov_lw_new, cov_lw_ref, rtol=1e-12, atol=1e-12)

    cov_ew_ref = ewma_cov(rets, halflife=30.0, annualize=244.0)
    cov_ew_new = mod._ewma_cov(rets, halflife=30.0, annualize=244.0)
    np.testing.assert_allclose(cov_ew_new, cov_ew_ref, rtol=1e-12, atol=1e-12)

    cov_mix = 0.5 * cov_lw_ref + 0.5 * cov_ew_ref
    np.testing.assert_allclose(
        mod._hierarchical_risk_parity_hrp(cov_mix, is_cov=True),
        hierarchical_risk_parity_hrp(cov_mix, is_cov=True),
        rtol=1e-12,
        atol=1e-12,
    )

    budgets = [0.3, 0.2, 0.15, 0.1, 0.1, 0.1, 0.05]
    np.testing.assert_allclose(
        mod._risk_parity_erc(cov_lw_ref, risk_budget=budgets),
        risk_parity_erc(cov_lw_ref, risk_budget=budgets),
        rtol=1e-12,
        atol=1e-12,
    )

    cur_w = {'A': 0.40, 'B': 0.35, 'CASH': 0.25}
    tgt_w = {'A': 0.52, 'B': 0.28, 'CASH': 0.20}
    assert mod._apply_no_trade_band(cur_w, tgt_w, abs_band=0.05, rel_band=0.15) == apply_no_trade_band(
        cur_w, tgt_w, abs_band=0.05, rel_band=0.15
    )

    prem = {'513100.XSHG': 7.2, '513500.XSHG': 4.5, '518880.XSHG': 1.2}
    w_in = {'513100.XSHG': 0.20, '513500.XSHG': 0.20, '518880.XSHG': 0.20, '511260.XSHG': 0.40}
    assert mod._apply_qdii_premium_guard(w_in, prem, 3.0, 6.0, '511260.XSHG') == apply_qdii_premium_guard(
        w_in, prem, 3.0, 6.0, '511260.XSHG'
    )


def test_trileg_v1_jq_cloud_premium_fallback_t2_and_t1():
    mod = _load_module(TRILEG_JQ, 'trileg_v1_jq_prem_unit')
    recorded_end_dates = {}

    def fake_get_extras(info, codes, end_date=None, count=5, df=True):
        if info == 'premium_rate':
            raise ValueError('JoinQuant cloud does not support premium_rate')
        assert info == 'unit_net_value'
        c = codes[0]
        recorded_end_dates[c] = end_date
        idx = pd.to_datetime([end_date])
        return pd.DataFrame({c: [2.00]}, index=idx)

    def fake_get_price(code, end_date=None, count=1, fields=None, fq=None):
        assert fq is None
        px = 2.14 if code == '513100.XSHG' else 2.04
        return pd.DataFrame({'close': [px]})

    mod.get_extras = fake_get_extras
    mod.get_price = fake_get_price
    ctx = SimpleNamespace(previous_date=dt.date(2025, 1, 10))

    prem = mod._get_t2_premium_map(ctx, ['513100.XSHG', '518880.XSHG'])
    assert recorded_end_dates['513100.XSHG'] == dt.date(2025, 1, 8)  # T-2 for cross-TZ QDII
    assert recorded_end_dates['518880.XSHG'] == dt.date(2025, 1, 10)  # T-1 for domestic gold ETF
    assert prem['513100.XSHG'] == pytest.approx(7.0, abs=1e-6)
    assert prem['518880.XSHG'] == pytest.approx(2.0, abs=1e-6)


def test_trileg_v1_jq_matches_w11_e4_bit_for_bit_and_prefix_invariant(tmp_path):
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    spec = json.loads(W11_E4_SPEC.read_text(encoding='utf-8'))
    s_orig = run_backtest(
        strategy_path=str(TRILEG_V10),
        start_date='2023-01-03',
        end_date='2023-06-30',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'w11_e4_orig'),
        params_override=spec['params_override'],
    )
    s_jq = run_backtest(
        strategy_path=str(TRILEG_JQ),
        start_date='2023-01-03',
        end_date='2023-06-30',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'trileg_v1_jq'),
        params_override={},
    )
    assert s_jq['trades']['error_count'] == 0
    assert s_jq['total_return_pct'] == pytest.approx(s_orig['total_return_pct'], abs=1e-6)
    assert s_jq['max_drawdown_pct'] == pytest.approx(s_orig['max_drawdown_pct'], abs=1e-6)
    assert s_jq['trades']['count'] == s_orig['trades']['count']

    trunc_errors = prefix_truncation_audit(TRILEG_JQ)
    assert not trunc_errors, f'Prefix-truncation lookahead detected: {trunc_errors}'


TRILEG_JQ_V11 = ROOT / 'track2_research' / 'ideas' / '006_trileg_etf_live' / 'trileg_etf_v1.1_jq_standalone.py'


def test_trileg_v11_jq_static_and_sublot_suppression():
    src = TRILEG_JQ_V11.read_text(encoding='utf-8')
    assert 'from models.' not in src
    assert 'import models' not in src
    assert 'sum = _builtins.sum' in src
    errors = static_audit_file(TRILEG_JQ_V11)
    assert not errors, f'Static audit failed for v1.1: {errors}'

    mod = _load_module(TRILEG_JQ_V11, 'trileg_v11_sublot_unit')
    mod.g = SimpleNamespace(
        w_core=0.35, w_tsmom=0.45, w_sector=0.20,
        core_targets={'511260.XSHG': 0.50, '518880.XSHG': 0.40},
        tsmom_targets={'511360.XSHG': 0.06},  # 0.45 * 0.06 * 250k = 6,750 (< 1 lot of 511360 @ 114 = 11,400)
        sector_targets={},
    )
    orders = []
    mod.order_target_value = lambda c, v: orders.append((c, round(v, 2)))
    mod.record = lambda **kw: None

    cur = {
        '511260.XSHG': SimpleNamespace(paused=False, last_price=135.0),
        '511360.XSHG': SimpleNamespace(paused=False, last_price=114.0),
        '518880.XSHG': SimpleNamespace(paused=False, last_price=8.0),
        '511880.XSHG': SimpleNamespace(paused=False, last_price=100.0),
        '510300.XSHG': SimpleNamespace(paused=False, last_price=5.0),
    }
    # 511260 target=0.35*0.50*250k=43750; cur=54000 (400 sh) -> partial sell diff=10250 < 13500 (1 lot) -> suppressed
    pos_511260 = SimpleNamespace(value=54000.0, total_amount=400)
    pos_exit = SimpleNamespace(value=1000.0, total_amount=200)
    ctx = SimpleNamespace(
        portfolio=SimpleNamespace(
            total_value=250000.0,
            available_cash=195000.0,
            positions={'511260.XSHG': pos_511260, '510300.XSHG': pos_exit},
        )
    )
    mod._sync_master_portfolio(ctx, cur)
    codes_ordered = [c for c, _ in orders]
    assert '510300.XSHG' in codes_ordered       # full exit executes
    assert '511260.XSHG' not in codes_ordered   # sub-lot partial sell suppressed
    assert '511360.XSHG' not in codes_ordered   # sub-lot buy suppressed
    assert '518880.XSHG' in codes_ordered       # normal >=100 share buy executes


def test_trileg_v11_jq_matches_v1_bit_for_bit_and_midweek_init(tmp_path):
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    s_v1 = run_backtest(
        strategy_path=str(TRILEG_JQ),
        start_date='2023-01-03',
        end_date='2023-06-30',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v1'),
        params_override={},
    )
    s_v11 = run_backtest(
        strategy_path=str(TRILEG_JQ_V11),
        start_date='2023-01-03',
        end_date='2023-06-30',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v11'),
        params_override={},
    )
    assert s_v11['trades']['error_count'] == 0
    assert s_v11['total_return_pct'] == pytest.approx(s_v1['total_return_pct'], abs=1e-6)
    assert s_v11['max_drawdown_pct'] == pytest.approx(s_v1['max_drawdown_pct'], abs=1e-6)
    assert s_v11['trades']['count'] == s_v1['trades']['count']

    # Mid-week start (Wednesday 2023-01-11): must build portfolio on Day 1 instead of staying in 0 trades
    s_mid = run_backtest(
        strategy_path=str(TRILEG_JQ_V11),
        start_date='2023-01-11',
        end_date='2023-01-13',
        initial_cash=250000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'v11_mid'),
        params_override={},
    )
    assert s_mid['trades']['error_count'] == 0
    assert s_mid['trades']['count'] > 0

    trunc_errors = prefix_truncation_audit(TRILEG_JQ_V11)
    assert not trunc_errors, f'Prefix-truncation lookahead detected in v1.1: {trunc_errors}'

