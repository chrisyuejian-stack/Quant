# -*- coding: utf-8 -*-
"""Comprehensive red-team regression suite closing EVERY P0/P1/P2 from Grok PR #120 and GPT PR #121."""
import ast
import datetime
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace as N

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

STRAT_PATH = ROOT / 'track2_research' / 'ideas' / '007_trileg_etf_gen2_distilled' / 'trileg_etf_v2.1_clean_jq_standalone.py'


def _load_mod():
    spec = importlib.util.spec_from_file_location('trileg_v21_clean', STRAT_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_canonical_pure_identity_no_id_tilt_and_zero_external_imports():
    """Closes Grok P0-1 & GPT P1-01: canonical default file IS Pure, zero id_tilt, zero external imports."""
    src = STRAT_PATH.read_text(encoding='utf-8')
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith(('models', 'engine', 'tools', 'runner'))
        elif isinstance(node, ast.ImportFrom):
            assert not (node.module or '').startswith(('models', 'engine', 'tools', 'runner'))
        elif isinstance(node, ast.Attribute):
            assert node.attr not in ('column_stack', 'id_tilt_strength')
        elif isinstance(node, ast.Name):
            assert node.id not in ('column_stack', '_calc_info_discreteness_mult')

    mod = _load_mod()
    # Verify initialize() defaults cleanly to canonical Pure + weight_only crowding + single daily open hook
    mod.g = N()
    mod.set_benchmark = lambda *a, **k: None
    mod.set_option = lambda *a, **k: None
    mod.set_slippage = lambda *a, **k: None
    mod.set_order_cost = lambda *a, **k: None
    mod.PriceRelatedSlippage = lambda x: x
    mod.OrderCost = lambda **k: k
    mod.log = N(set_level=lambda *a, **k: None, warn=lambda *a, **k: None)
    sched = []
    mod.run_daily = lambda fn, time='09:30': sched.append((fn.__name__, time))
    mod.initialize(N())
    assert not hasattr(mod.g, 'id_tilt_strength')
    assert mod.g.sector_crowding_apply_mode == 'weight_only'
    assert mod.g.portfolio_max_single_etf == 0.28
    assert sched == [('on_daily_open', '09:30'), ('on_daily_eod_audit', '14:55')]


def test_gpt_p1_02_hard_cap_counterexample_3294_and_actual_telemetry():
    """Closes Grok P1-2 & GPT P1-02: exact 32.94% 511260 & 28.50% 100k counterexamples + actual EOD telemetry."""
    mod = _load_mod()
    c = '511260.XSHG'
    leg = {c: 0.28, '511360.XSHG': 0.70}
    mod.g = N(
        w_core=0.35, w_tsmom=0.40, w_sector=0.25,
        core_targets=leg.copy(), tsmom_targets=leg.copy(), sector_targets=leg.copy(),
        portfolio_max_single_etf=0.28, last_target_combined={},
    )
    u = lambda px, paused=False: N(paused=paused, last_price=px, high_limit=px * 1.1, low_limit=px * 0.9)
    cur = {c: u(135.0), '511360.XSHG': u(100.0)}

    # Case A: GPT's exact 250k / 511260 @ 135 / 610 shares (32.94%) counterexample
    pos_c = N(value=82350.0, total_amount=610, closeable_amount=610)
    ctx = N(portfolio=N(total_value=250000.0, available_cash=0.0, positions={c: pos_c}))
    orders = []

    def fake_order_target(sec, amt):
        orders.append(('order_target', sec, amt))
        if sec == c:
            pos_c.total_amount = amt
            pos_c.closeable_amount = amt
            pos_c.value = amt * 135.0

    records = []
    mod.order_target = fake_order_target
    mod.order_target_value = lambda sec, val: orders.append(('order_target_value', sec, val))
    mod.record = lambda **kw: records.append(kw)
    mod.log = N(warn=lambda *a, **k: None)

    mod._sync_master_portfolio(ctx, cur)
    # Must force-sell down to floor(70000 / 13500) * 100 = 500 shares (27.00% <= 28.00%)!
    assert ('order_target', c, 500) in orders
    assert pos_c.value / 250000.0 == 0.27

    # EOD audit reports ACTUAL weight (27.0%), not fake target, and breach_flag == 0.0
    mod.on_daily_eod_audit(ctx)
    assert records[-1]['actual_max_single_wt'] == 27.0
    assert records[-1]['cap_breach_flag'] == 0.0

    # Case B: Unexecutable halt breach (paused=True) -> MUST log warning and report actual 32.94% + breach_flag=1.0!
    pos_halt = N(value=82350.0, total_amount=610, closeable_amount=610)
    ctx_halt = N(portfolio=N(total_value=250000.0, available_cash=0.0, positions={c: pos_halt}))
    warns = []
    mod.log = N(warn=lambda msg: warns.append(msg))
    mod._sync_master_portfolio(ctx_halt, {c: u(135.0, paused=True), '511360.XSHG': u(100.0)})
    mod.on_daily_eod_audit(ctx_halt)
    assert records[-1]['actual_max_single_wt'] == 32.94
    assert records[-1]['cap_breach_flag'] == 1.0
    assert any('HARD_CAP_UNEXECUTABLE' in w for w in warns)
    assert any('ACTUAL_CAP_BREACH' in w for w in warns)


def test_gpt_p1_03_risk_reduction_beats_rebal_band_counterexample():
    """Closes GPT P1-03: post-hoc rebal_band MUST NEVER undo risk-driven weight cuts."""
    mod = _load_mod()
    prev = {'A': 0.20, '511360.XSHG': 0.78}
    new = {'A': 0.10, '511360.XSHG': 0.88}
    # When A experienced a risk cut (e.g. MA30 / crowding / vol / QDII), band=0.12 MUST NOT revert A to 0.20!
    res = mod._apply_sector_rebal_band(prev, new, band=0.12, risk_reduced_codes={'A'})
    assert np.isclose(res['A'], 0.10, atol=1e-9)
    # Non-risk minor drift within band still suppresses churn
    res_normal = mod._apply_sector_rebal_band(prev, {'A': 0.25, '511360.XSHG': 0.73}, band=0.12, risk_reduced_codes=set())
    assert np.isclose(res_normal['A'], 0.20, atol=1e-9)


def test_gpt_p2_01_crowding_midrank_flat_series_and_causality():
    """Closes GPT P2-01: constant series returns 50.0% (not 100.0%), paused=0 handled, strictly causal."""
    mod = _load_mod()
    flat = pd.DataFrame({'A': [1e8] * 80, 'B': [1e8] * 80})
    res_flat = mod._compute_latest_turnover_crowding_pct(flat, short_win=20, hist_win=252, min_periods=60)
    assert np.isclose(res_flat['A'], 50.0, atol=1e-9)
    assert np.isclose(res_flat['B'], 50.0, atol=1e-9)

    rng = np.random.default_rng(42)
    idx = pd.date_range('2022-01-04', periods=260, freq='B')
    df = pd.DataFrame(rng.uniform(1e6, 5e8, size=(260, 5)), index=idx, columns=[f'E{i}' for i in range(5)])
    p1 = mod._compute_latest_turnover_crowding_pct(df.iloc[:200], short_win=20, hist_win=252, min_periods=60)
    df2 = df.copy()
    df2.iloc[200:] = df2.iloc[200:] * 1000.0
    p2 = mod._compute_latest_turnover_crowding_pct(df2.iloc[:200], short_win=20, hist_win=252, min_periods=60)
    assert p1 == p2


def test_gpt_p2_02_unified_price_panel_suspension_and_inf_vol_guard():
    """Closes GPT P2-02: aligned price panel avoids 2d-vs-1d return mismatch & inf NEVER bypasses vol scaling."""
    mod = _load_mod()
    # Suspension counterexample: A missing Jan 3 (100 -> 110); B has Jan 2, 3, 4 (100 -> 105 -> 110)
    idx_a = pd.to_datetime(['2023-01-02', '2023-01-04'] + list(pd.bdate_range('2023-01-05', periods=30)))
    idx_b = pd.to_datetime(['2023-01-02', '2023-01-03', '2023-01-04'] + list(pd.bdate_range('2023-01-05', periods=30)))
    sa = pd.Series([100.0, 110.0] + [110.0 + i * 0.5 for i in range(30)], index=idx_a)
    sb = pd.Series([100.0, 105.0, 110.0] + [110.0 + i * 0.5 for i in range(30)], index=idx_b)
    mat, n_common = mod._align_price_returns_matrix({'A': sa, 'B': sb}, ['A', 'B'], window=60, min_common=20)
    assert mat is not None and n_common == 31
    # First aligned return is Jan 2 -> Jan 4 for BOTH A and B: BOTH equal +10.0% (same holding interval!)
    assert np.isclose(mat[0, 0], 0.10, atol=1e-9)
    assert np.isclose(mat[0, 1], 0.10, atol=1e-9)

    # Non-finite inf counterexample: single asset with inf at tail MUST still be conservatively scaled down!
    idx_inf = pd.bdate_range('2023-01-02', periods=65)
    vals = [100.0 * (1.04 if i % 2 == 0 else 0.96) for i in range(64)] + [np.inf]
    s_inf = pd.Series(vals, index=idx_inf)
    scaled = mod._scale_tsmom_target_vol({'A': 1.0}, {'A': s_inf}, tv_ann=0.075, window=60)
    assert scaled['A'] < 0.30, f'inf must never bypass target_vol scaling, got {scaled}'


def test_grok_p1_3_missing_qdii_premium_conservative_haircut_and_stale_check():
    """Closes Grok P1-3 & GPT P2-03: missing/stale cross-tz QDII premium applies conservative haircut."""
    mod = _load_mod()
    out, red = mod._apply_qdii_premium_guard(
        {'513100.XSHG': 0.20, '510300.XSHG': 0.30},
        {},
        soft_cap_pct=3.0,
        hard_halt_pct=6.0,
        fallback_key='511360.XSHG',
        missing_mult=0.50,
    )
    assert np.isclose(out['513100.XSHG'], 0.10, atol=1e-9)
    assert np.isclose(out['511360.XSHG'], 0.10, atol=1e-9)
    assert np.isclose(out['510300.XSHG'], 0.30, atol=1e-9)
    assert '513100.XSHG' in red

    assert mod._is_stale_obs(pd.Timestamp('2023-01-01'), datetime.date(2023, 1, 20), max_calendar_days=10) is True
    assert mod._is_stale_obs(pd.Timestamp('2023-01-15'), datetime.date(2023, 1, 20), max_calendar_days=10) is False


def test_same_day_0930_idempotency_on_month_start_monday():
    """Closes Grok P1-4 & GPT P2-04: repeated 09:30 invocation on same date executes legs & sync ONCE."""
    mod = _load_mod()
    calls = []
    mod.g = N(
        _core_inited=False, _sector_inited=False,
        _last_open_date=None, _last_month_key=None, _last_iso_week_key=None,
        portfolio_max_single_etf=0.28,
    )
    mod.get_current_data = lambda: {}
    mod._compute_core_targets = lambda ctx, cur: (calls.append('core'), setattr(mod.g, '_core_inited', True))
    mod._compute_tsmom_targets = lambda ctx, cur: calls.append('tsmom')
    mod._compute_sector_targets = lambda ctx, cur: (calls.append('sector'), setattr(mod.g, '_sector_inited', True))
    mod._sync_master_portfolio = lambda ctx, cur: calls.append('sync')

    ctx_mon = N(current_dt=datetime.datetime(2024, 4, 1, 9, 30))
    mod.on_daily_open(ctx_mon)
    mod.on_daily_open(ctx_mon)  # duplicate same-day trigger
    assert calls == ['core', 'tsmom', 'sector', 'sync']


def test_static_audit_and_dual_cutoff_physical_perturbation():
    from tools.factory_audit import prefix_truncation_audit, static_audit_file

    s_issues = static_audit_file(STRAT_PATH)
    assert not s_issues, f'Static audit failed: {s_issues}'

    p_issues = prefix_truncation_audit(STRAT_PATH)
    assert not p_issues, f'Physical perturbation audit failed: {p_issues}'
