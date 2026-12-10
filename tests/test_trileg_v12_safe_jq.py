# -*- coding: utf-8 -*-
"""Comprehensive regression, red-team & staggered-tranche tests for TriLeg ETF V1.2 Safe."""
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

V11_PATH = ROOT / 'track2_research' / 'ideas' / '006_trileg_etf_live' / 'trileg_etf_v1.1_jq_standalone.py'
V12_PATH = ROOT / 'track2_research' / 'ideas' / '006_trileg_etf_live' / 'trileg_etf_v1.2_safe_jq_standalone.py'


def _load_mod(path=V12_PATH, name='trileg_v12_safe'):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_zero_external_imports_pruned_corr_guard_and_exact_v11_pools():
    """Zero repo imports, no positional column_stack, pruned redundant corr_guard, exact V1.1 19-ETF Sector pool (0 REITs)."""
    src = V12_PATH.read_text(encoding='utf-8')
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith(('models', 'engine', 'tools', 'runner'))
        elif isinstance(node, ast.ImportFrom):
            assert not (node.module or '').startswith(('models', 'engine', 'tools', 'runner'))
        elif isinstance(node, ast.Attribute):
            assert node.attr not in ('column_stack', 'core_corr_guard_mode', 'core_equity_only_corr_guard', 'to_numpy')
        elif isinstance(node, ast.Name):
            assert node.id not in ('column_stack', 'core_corr_guard_mode')

    v11 = _load_mod(V11_PATH, 'trileg_v11_ref')
    v12 = _load_mod(V12_PATH, 'trileg_v12_chk')

    assert v12.SECTOR_POOL == v11.SECTOR_POOL
    assert len(v12.SECTOR_POOL) == 19
    assert not any(c.startswith(('508', '180')) for c in v12.SECTOR_POOL), 'Zero post-2021 public REITs allowed'
    assert v12.TSMOM_BUCKETS_NON_BOND == v11.TSMOM_BUCKETS_NON_BOND
    assert v12.BOND_CANDIDATES == v11.BOND_CANDIDATES
    assert v12.PREMIUM_GUARD_CODES == v11.PREMIUM_GUARD_CODES


def test_initialize_defaults_and_single_daily_dispatcher():
    mod = _load_mod()
    mod.g = N()
    mod.set_benchmark = lambda *a, **k: None
    mod.set_option = lambda *a, **k: None
    mod.set_slippage = lambda *a, **k: None
    mod.set_order_cost = lambda *a, **k: None
    mod.PriceRelatedSlippage = lambda x: x
    mod.OrderCost = lambda **k: k
    mod.log = N(set_level=lambda *a, **k: None, warn=lambda *a, **k: None, info=lambda *a, **k: None)
    sched = []
    mod.run_daily = lambda fn, time='09:30': sched.append((fn.__name__, time))
    mod.initialize(N())

    assert mod.g.w_core == 0.35
    assert mod.g.w_tsmom == 0.45
    assert mod.g.w_sector == 0.20
    assert mod.g.sector_schedule_mode == 'stagger_50_50'
    assert mod.g.portfolio_max_single_etf == 0.28
    assert mod.g.core_bond_bear_ma == 120
    assert not hasattr(mod.g, 'core_corr_guard_mode')
    assert sched == [('on_daily_open', '09:30'), ('on_daily_eod_audit', '14:55')]


def test_stagger_50_50_tranche_symmetry_year_boundary_and_tick_cadence():
    """Zero-param overlapping 50/50 tranches update alternately, never glitch at 52-week year ends, and tick mode matches V1.1."""
    mod = _load_mod()
    mod.g = N()
    mod._ensure_state_defaults()

    snaps = [
        {'A': 0.80, '511360.XSHG': 0.18},  # Week 0 (cold start)
        {'B': 0.80, '511360.XSHG': 0.18},  # Week 1 (even parity=0)
        {'C': 0.80, '511360.XSHG': 0.18},  # Week 2 (odd parity=1)
    ]
    idx_call = {'i': 0}

    def fake_snap(ctx, cur):
        out = snaps[idx_call['i']]
        idx_call['i'] += 1
        return out

    mod._compute_single_sector_snapshot = fake_snap
    mod._compute_core_targets = lambda ctx, cur: setattr(mod.g, '_core_inited', True)
    mod._compute_tsmom_targets = lambda ctx, cur: None
    mod._sync_master_portfolio = lambda ctx, cur: None
    mod.get_current_data = lambda: {}

    # 2023-12-25 (Mon, 2023 W52 -> epoch_week=1251, parity=1)
    # 2024-01-02 (Tue, 2024 W01 -> epoch_week=1252, parity=0) — tests 52-week year boundary!
    # 2024-01-08 (Mon, 2024 W02 -> epoch_week=1253, parity=1)
    mod.on_daily_open(N(current_dt=datetime.datetime(2023, 12, 25, 9, 30)))
    assert mod.g.sector_tranche_even == snaps[0]
    assert mod.g.sector_tranche_odd == snaps[0]
    assert mod.g.sector_targets == snaps[0]

    mod.on_daily_open(N(current_dt=datetime.datetime(2024, 1, 2, 9, 30)))
    assert mod.g.sector_tranche_even == snaps[1]
    assert mod.g.sector_tranche_odd == snaps[0]
    assert np.isclose(mod.g.sector_targets['A'], 0.40)
    assert np.isclose(mod.g.sector_targets['B'], 0.40)

    mod.on_daily_open(N(current_dt=datetime.datetime(2024, 1, 8, 9, 30)))
    assert mod.g.sector_tranche_even == snaps[1]
    assert mod.g.sector_tranche_odd == snaps[2]
    assert 'A' not in mod.g.sector_targets
    assert np.isclose(mod.g.sector_targets['B'], 0.40)
    assert np.isclose(mod.g.sector_targets['C'], 0.40)

    # Verify tick mode matches V1.1 biweekly cadence: W1=True, W2=False, W3=True
    mod2 = _load_mod(name='trileg_v12_tick')
    mod2.g = N()
    mod2._ensure_state_defaults()
    mod2.g.sector_schedule_mode = 'tick'
    sector_runs = []
    mod2._compute_core_targets = lambda ctx, cur: setattr(mod2.g, '_core_inited', True)
    mod2._compute_tsmom_targets = lambda ctx, cur: None
    mod2._compute_single_sector_snapshot = lambda ctx, cur: (sector_runs.append(ctx.current_dt.date()), {'A': 0.98})[1]
    mod2._sync_master_portfolio = lambda ctx, cur: None
    mod2.get_current_data = lambda: {}
    for d in (datetime.date(2024, 1, 2), datetime.date(2024, 1, 8), datetime.date(2024, 1, 15)):
        mod2.on_daily_open(N(current_dt=datetime.datetime(d.year, d.month, d.day, 9, 30), portfolio=N(total_value=250000.0, positions={})))
    assert sector_runs == [datetime.date(2024, 1, 2), datetime.date(2024, 1, 15)]


def test_after_code_changed_migrates_v11_live_state_without_wiping_targets():
    """Simulates upgrading a running V1.1 sim/live account to V1.2 Safe via after_code_changed."""
    mod = _load_mod()
    existing_sector = {'512800.XSHG': 0.40, '511360.XSHG': 0.58}
    existing_core = {'510300.XSHG': 0.15, '511260.XSHG': 0.25}
    mod.g = N(
        w_core=0.35, w_tsmom=0.45, w_sector=0.20,
        core_targets=dict(existing_core),
        tsmom_targets={'518880.XSHG': 0.25},
        sector_targets=dict(existing_sector),
        _core_inited=True,
        _sector_inited=True,
    )
    mod.set_slippage = lambda *a, **k: None
    mod.set_order_cost = lambda *a, **k: None
    mod.PriceRelatedSlippage = lambda x: x
    mod.OrderCost = lambda **k: k
    mod.log = N(info=lambda *a, **k: None, warn=lambda *a, **k: None)
    sched = []
    mod.run_daily = lambda fn, time='09:30': sched.append((fn.__name__, time))

    mod.after_code_changed(N())
    assert mod.g.core_targets == existing_core
    assert mod.g.sector_targets == existing_sector
    assert mod.g.sector_tranche_even == existing_sector
    assert mod.g.sector_tranche_odd == existing_sector
    assert mod.g.portfolio_max_single_etf == 0.28
    assert mod.g.sector_schedule_mode == 'stagger_50_50'
    assert sched == [('on_daily_open', '09:30'), ('on_daily_eod_audit', '14:55')]


def test_real_position_28pct_hard_cap_and_eod_telemetry():
    """GPT P1-02 counterexample: 511260 @ ¥135 x 610 shares (32.94%) forced to 500 shares (27.00%) + halt telemetry."""
    mod = _load_mod()
    c = '511260.XSHG'
    leg = {c: 0.28, '511360.XSHG': 0.70}
    mod.g = N(
        w_core=0.35, w_tsmom=0.45, w_sector=0.20,
        core_targets=leg.copy(), tsmom_targets=leg.copy(), sector_targets=leg.copy(),
        portfolio_max_single_etf=0.28, last_target_combined={},
    )
    u = lambda px, paused=False: N(paused=paused, last_price=px, high_limit=px * 1.1, low_limit=px * 0.9)
    cur = {c: u(135.0), '511360.XSHG': u(100.0)}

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
    assert ('order_target', c, 500) in orders
    assert pos_c.value / 250000.0 == 0.27

    mod.on_daily_eod_audit(ctx)
    assert records[-1]['actual_max_single_wt'] == 27.0
    assert records[-1]['cap_breach_flag'] == 0.0

    # Paused unexecutable breach must log warning & report actual 32.94% + breach_flag=1.0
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


def test_unified_price_panel_inf_vol_qdii_haircut_bond_bear_and_idempotency():
    mod = _load_mod()

    # 1. Unified price panel suspension alignment (both Jan 2 -> Jan 4 = +10%)
    idx_a = pd.to_datetime(['2023-01-02', '2023-01-04'] + list(pd.bdate_range('2023-01-05', periods=30)))
    idx_b = pd.to_datetime(['2023-01-02', '2023-01-03', '2023-01-04'] + list(pd.bdate_range('2023-01-05', periods=30)))
    sa = pd.Series([100.0, 110.0] + [110.0 + i * 0.5 for i in range(30)], index=idx_a)
    sb = pd.Series([100.0, 105.0, 110.0] + [110.0 + i * 0.5 for i in range(30)], index=idx_b)
    mat, n_common = mod._align_price_returns_matrix({'A': sa, 'B': sb}, ['A', 'B'], window=60, min_common=20)
    assert mat is not None and n_common == 31
    assert np.isclose(mat[0, 0], 0.10, atol=1e-9)
    assert np.isclose(mat[0, 1], 0.10, atol=1e-9)

    # 2. Non-finite inf never bypasses target_vol scaling
    idx_inf = pd.bdate_range('2023-01-02', periods=65)
    vals = [100.0 * (1.04 if i % 2 == 0 else 0.96) for i in range(64)] + [np.inf]
    scaled = mod._scale_tsmom_target_vol({'A': 1.0}, {'A': pd.Series(vals, index=idx_inf)}, tv_ann=0.075, window=60)
    assert scaled['A'] < 0.30

    # 3. Missing/stale cross-tz QDII conservative 0.50x haircut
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
    assert '513100.XSHG' in red
    assert mod._is_stale_obs(pd.Timestamp('2023-01-01'), datetime.date(2023, 1, 20), max_calendar_days=10) is True
    assert mod._is_stale_obs(pd.Timestamp('2023-01-15'), datetime.date(2023, 1, 20), max_calendar_days=10) is False

    # 4. Core confirmed_ma120 bond-bear shield
    assert mod._is_confirmed_bond_bear(pd.Series(np.linspace(110.0, 100.0, 130)), switch_ma=120, r60_thresh=-0.005) is True
    assert mod._is_confirmed_bond_bear(pd.Series(np.linspace(100.0, 110.0, 130)), switch_ma=120, r60_thresh=-0.005) is False

    # 5. Same-day 09:30 idempotency
    calls = []
    mod.g = N()
    mod._ensure_state_defaults()
    mod.get_current_data = lambda: {}
    mod._compute_core_targets = lambda ctx, cur: (calls.append('core'), setattr(mod.g, '_core_inited', True))
    mod._compute_tsmom_targets = lambda ctx, cur: calls.append('tsmom')
    mod._update_sector_targets = lambda ctx, cur, iso_parity, is_cold_start=False: (calls.append('sector'), setattr(mod.g, '_sector_inited', True))
    mod._sync_master_portfolio = lambda ctx, cur: calls.append('sync')
    ctx_mon = N(current_dt=datetime.datetime(2024, 4, 1, 9, 30))
    mod.on_daily_open(ctx_mon)
    mod.on_daily_open(ctx_mon)
    assert calls == ['core', 'tsmom', 'sector', 'sync']


def test_static_audit_and_dual_cutoff_physical_perturbation():
    from tools.factory_audit import prefix_truncation_audit, static_audit_file

    s_issues = static_audit_file(V12_PATH)
    assert not s_issues, f'Static audit failed: {s_issues}'

    p_issues = prefix_truncation_audit(V12_PATH)
    assert not p_issues, f'Physical perturbation audit failed: {p_issues}'


def test_v12_agg_defaults_pool_parity_and_audit():
    """Verifies TriLeg ETF V1.2 Agg (10/60/30) shares exact V1.1 pools, 28% hard cap, zero repo imports, and passes dual-cutoff audit."""
    from tools.factory_audit import prefix_truncation_audit, static_audit_file

    agg_path = ROOT / 'track2_research' / 'ideas' / '006_trileg_etf_live' / 'trileg_etf_v1.2_agg_jq_standalone.py'
    for node in ast.walk(ast.parse(agg_path.read_text(encoding='utf-8'))):
        if isinstance(node, ast.Attribute):
            assert node.attr not in ('column_stack', 'to_numpy')
    v11 = _load_mod(V11_PATH, 'trileg_v11_agg_ref')
    agg = _load_mod(agg_path, 'trileg_v12_agg_chk')

    assert agg.SECTOR_POOL == v11.SECTOR_POOL
    assert agg.TSMOM_BUCKETS_NON_BOND == v11.TSMOM_BUCKETS_NON_BOND
    agg.g = N()
    agg._ensure_state_defaults()
    assert agg.g.w_core == 0.10
    assert agg.g.w_tsmom == 0.60
    assert agg.g.w_sector == 0.30
    assert agg.g.tsmom_target_vol == 0.13
    assert agg.g.tsmom_max_single_weight == 0.30
    assert agg.g.sector_port_vol_cap == 0.12
    assert agg.g.sector_vol_cap == 0.22
    assert agg.g.portfolio_max_single_etf == 0.28
    assert agg.g.sector_schedule_mode == 'stagger_50_50'

    assert not static_audit_file(agg_path)
    assert not prefix_truncation_audit(agg_path)
