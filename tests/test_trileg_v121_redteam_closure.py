# -*- coding: utf-8 -*-
"""End-to-end red-team regression suite closing EVERY P0/P1/P2 from Grok PR #131, DeepSeek PR #132, and GPT PR #133."""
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

SAFE_PATH = ROOT / 'track2_research' / 'ideas' / '006_trileg_etf_live' / 'trileg_etf_v1.2.1_safe_jq_standalone.py'
AGG_PATH = ROOT / 'track2_research' / 'ideas' / '006_trileg_etf_live' / 'trileg_etf_v1.2.1_agg_jq_standalone.py'


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_gpt_p1_01_hard_cap_never_swallows_full_exit_or_lower_target_and_checks_return():
    """GPT P1-01 exact counterexample: 40% Gold with 0% target MUST liquidate to 0 shares (not stop at 28%)."""
    for path, tag in ((SAFE_PATH, 'safe_p101'), (AGG_PATH, 'agg_p101')):
        m = _load(path, tag)
        m.g = N()
        m._init_params()
        m.g.core_targets, m.g.tsmom_targets, m.g.sector_targets = {}, {}, {}

        # Case A: 40% held, strategy target = 0% -> MUST exit to 0 shares in ONE call!
        p = N(value=40000.0, total_amount=4000, closeable_amount=4000)
        ctx = N(portfolio=N(total_value=100000.0, available_cash=0.0, positions={'518880.XSHG': p}))
        cur = {'518880.XSHG': N(paused=False, last_price=10.0, high_limit=11.0, low_limit=9.0)}
        orders = []

        def fill(c, n):
            orders.append((c, n))
            p.total_amount = n
            p.closeable_amount = n
            p.value = n * 10.0
            return N(status='held')

        m.order_target = fill
        m.order_target_value = lambda *a: orders.append(('value', *a))
        m.log = N(warn=lambda *a, **k: None, info=lambda *a, **k: None)
        m._sync_master_portfolio(ctx, cur)
        assert orders == [('518880.XSHG', 0)], f'Full exit swallowed: {orders}'
        assert p.total_amount == 0 and p.value == 0.0

        # Case B: 40% held, strategy target = 10% -> MUST trim straight to 1000 shares (10%), NOT 2800 (28%)!
        p2 = N(value=40000.0, total_amount=4000, closeable_amount=4000)
        ctx2 = N(portfolio=N(total_value=100000.0, available_cash=0.0, positions={'518880.XSHG': p2}))
        m.g.w_core, m.g.w_tsmom, m.g.w_sector = 1.0, 0.0, 0.0
        m.g.core_targets = {'518880.XSHG': 0.10}
        orders2 = []
        m.order_target = lambda c, n: (orders2.append((c, n)), setattr(p2, 'total_amount', n), setattr(p2, 'value', n * 10.0), N(status='held'))[-1]
        m._sync_master_portfolio(ctx2, cur)
        assert orders2 == [('518880.XSHG', 1000)]

        # Case C: Rejected order (returns None) MUST NOT mark forced_capped + T+1 odd-lot (<100) warns safely
        warns = []
        m.log = N(warn=lambda msg: warns.append(msg), info=lambda *a, **k: None)
        p3 = N(value=40000.0, total_amount=4000, closeable_amount=4000)
        ctx3 = N(portfolio=N(total_value=100000.0, available_cash=0.0, positions={'518880.XSHG': p3}))
        m.order_target = lambda c, n: None
        fc = m._enforce_hard_cap_sells(ctx3, cur, 0.28, combined={'518880.XSHG': 0.0})
        assert '518880.XSHG' not in fc
        assert any('HARD_CAP_ORDER_REJECTED' in w for w in warns)

        warns.clear()
        p4 = N(value=30000.0, total_amount=3000, closeable_amount=50)
        ctx4 = N(portfolio=N(total_value=100000.0, available_cash=0.0, positions={'518880.XSHG': p4}))
        m.order_target = lambda c, n: N(status='held')
        fc4 = m._enforce_hard_cap_sells(ctx4, cur, 0.28, combined={'518880.XSHG': 0.20})
        assert '518880.XSHG' not in fc4
        assert any('HARD_CAP_T1_ODDLOT' in w for w in warns)


def test_grok_p0_1_and_gpt_p1_04_bidirectional_tier_hot_migration():
    """Grok P0-1 + GPT P1-04: V1.1 -> V1.2.1 Agg AND V1.2.1 Agg -> V1.2.1 Safe MUST sync all 7 risk-budget fields & version."""
    agg = _load(AGG_PATH, 'agg_mig')
    existing_core = {'510300.XSHG': 0.15, '511260.XSHG': 0.25}
    existing_sec = {'512800.XSHG': 0.40, '511360.XSHG': 0.58}
    agg.g = N(
        version='TriLeg ETF V1.1 (Frozen w11_e4 JQ Sim-Clean Standalone)',
        w_core=0.35, w_tsmom=0.45, w_sector=0.20,
        tsmom_target_vol=0.075, tsmom_max_single_weight=0.26,
        sector_vol_cap=0.16, sector_port_vol_cap=0.08,
        core_targets=dict(existing_core),
        tsmom_targets={'518880.XSHG': 0.20},
        sector_targets=dict(existing_sec),
        _core_inited=True, _sector_inited=True,
    )
    agg.set_slippage = lambda *a, **k: None
    agg.set_order_cost = lambda *a, **k: None
    agg.PriceRelatedSlippage = lambda x: x
    agg.OrderCost = lambda **k: k
    agg.log = N(info=lambda *a, **k: None, warn=lambda *a, **k: None)
    agg.run_daily = lambda *a, **k: None

    agg.after_code_changed(N())
    assert agg.g.w_core == 0.10 and agg.g.w_tsmom == 0.60 and agg.g.w_sector == 0.30
    assert agg.g.tsmom_target_vol == 0.13 and agg.g.tsmom_max_single_weight == 0.30
    assert agg.g.sector_vol_cap == 0.22 and agg.g.sector_port_vol_cap == 0.12
    assert 'V1.2.1 Agg' in agg.g.version
    assert agg.g.core_targets == existing_core
    assert agg.g.sector_tranche_even == existing_sec and agg.g.sector_tranche_odd == existing_sec

    # Reverse migration: Agg -> Safe MUST restore 35/45/20!
    safe = _load(SAFE_PATH, 'safe_mig')
    safe.g = agg.g
    safe.set_slippage = lambda *a, **k: None
    safe.set_order_cost = lambda *a, **k: None
    safe.PriceRelatedSlippage = lambda x: x
    safe.OrderCost = lambda **k: k
    safe.log = N(info=lambda *a, **k: None, warn=lambda *a, **k: None)
    safe.run_daily = lambda *a, **k: None
    safe.after_code_changed(N())
    assert safe.g.w_core == 0.35 and safe.g.w_tsmom == 0.45 and safe.g.w_sector == 0.20
    assert safe.g.tsmom_target_vol == 0.075 and safe.g.tsmom_max_single_weight == 0.26
    assert safe.g.sector_vol_cap == 0.16 and safe.g.sector_port_vol_cap == 0.08
    assert 'V1.2.1 Safe' in safe.g.version


def test_gpt_p1_02_core_bond_bear_shield_unconditionally_bypasses_no_trade_band():
    """GPT P1-02 exact counterexample: old Core 511260=19%, new HRP=15% (<16% so taper_excess=0) -> MUST NOT revert to 19%."""
    m = _load(SAFE_PATH, 'safe_p102')
    m.g = N()
    m._init_params()
    m.g._core_inited = True
    m.g.core_targets = {'511260.XSHG': 0.19, '518880.XSHG': 0.79}

    m.CORE_QUADRANTS = [('利率国债', 1, ['511260.XSHG']), ('黄金商品', 1, ['518880.XSHG'])]
    idx = pd.bdate_range('2023-01-02', periods=130)
    bond_df = pd.DataFrame({'close': np.linspace(110.0, 100.0, 130)}, index=idx)
    gold_df = pd.DataFrame({'close': np.linspace(100.0, 115.0, 130)}, index=idx)
    m._safe_attr_history = lambda code, cnt: bond_df if code == '511260.XSHG' else gold_df
    m._hierarchical_risk_parity_hrp = lambda cov, is_cov=True: np.array([0.15 / 0.98, 0.83 / 0.98])
    m._get_t2_premium_map = lambda ctx, codes: {'518880.XSHG': 0.0}
    u = N(paused=False, last_price=100.0, high_limit=110.0, low_limit=90.0)
    cur = {'511260.XSHG': u, '518880.XSHG': u, '511360.XSHG': u}

    m._compute_core_targets(N(previous_date=datetime.date(2023, 7, 15)), cur)
    assert m.g.core_targets['511260.XSHG'] <= 0.16 + 1e-6, f'Old 19% bond survived bond-bear shield: {m.g.core_targets}'
    assert np.isclose(m.g.core_targets['511260.XSHG'], 0.15, atol=1e-4)


def test_gpt_p1_03_and_grok_p1_3_p1_4_final_weight_premium_guard_across_all_legs():
    """GPT P1-03 + Grok P1-3/P1-4: missing premium ACTUALLY halves final TSMOM & Sector weights (26%->13%, 30%->15%)."""
    idx = pd.bdate_range('2023-01-02', periods=250)
    up_df = pd.DataFrame({'close': np.linspace(1.0, 2.0, 250)}, index=idx)
    u = N(paused=False, last_price=100.0, high_limit=110.0, low_limit=90.0)

    for path, exp_ok, exp_miss, tag in ((SAFE_PATH, 0.26, 0.13, 'safe_p103'), (AGG_PATH, 0.30, 0.15, 'agg_p103')):
        m = _load(path, tag)
        m.g = N()
        m._init_params()
        m.g.tsmom_target_vol = 0.0  # isolate cap vs missing_mult exactly as in GPT counterexample
        cur = {'513100.XSHG': u, '511360.XSHG': u}
        m._safe_attr_history = lambda c, cnt: up_df if c == '513100.XSHG' else None

        m._get_t2_premium_map = lambda ctx, codes: {'513100.XSHG': 0.0}
        m._compute_tsmom_targets(N(previous_date=datetime.date(2024, 1, 10)), cur)
        assert np.isclose(m.g.tsmom_targets['513100.XSHG'], exp_ok, atol=1e-4)

        m._get_t2_premium_map = lambda ctx, codes: {}
        m._compute_tsmom_targets(N(previous_date=datetime.date(2024, 1, 10)), cur)
        assert np.isclose(m.g.tsmom_targets['513100.XSHG'], exp_miss, atol=1e-4), f'Missing prem failed to halve weight: {m.g.tsmom_targets}'

    # Sector leg Gold park missing premium -> halved & excess moved to shield (Grok P1-3 + P1-4)
    ms = _load(SAFE_PATH, 'sec_prem')
    ms.g = N()
    ms._init_params()
    cur_s = {'518880.XSHG': u, '511360.XSHG': u}
    ms._safe_attr_history = lambda c, cnt: up_df if c == '518880.XSHG' else None
    ms._get_t2_premium_map = lambda ctx, codes: {}
    snap = ms._compute_single_sector_snapshot(N(previous_date=datetime.date(2024, 1, 10)), cur_s)
    # 0.98 rem -> gold 20% = 0.196 -> halved to 0.098 when missing premium!
    assert np.isclose(snap['518880.XSHG'], 0.98 * 0.20 * 0.50, atol=1e-4)

    # Stale obs rejects future dates & malformed strings (GPT §3.4 + Grok P2)
    assert ms._is_stale_obs(pd.Timestamp('2025-01-01'), datetime.date(2023, 1, 31)) is True
    assert ms._is_stale_obs('not-a-date', datetime.date(2023, 1, 31)) is True
    assert ms._is_stale_obs(pd.Timestamp('2023-01-25'), datetime.date(2023, 1, 31)) is False


def test_grok_p1_2_empty_tranche_p1_1_cash_park_and_gpt_post_success_lock():
    """Grok P1-2 (empty {} vs None), Grok P1-1 (non-rebal cash park), GPT §3.4 (retry after exception)."""
    m = _load(SAFE_PATH, 'safe_misc')
    m.g = N()
    m._init_params()

    # Empty {} tranche blends to 50%, NOT 100%!
    assert m._blend_staggered_tranches({}, {'A': 0.80}) == {'A': 0.40}
    assert m._blend_staggered_tranches(None, {'A': 0.80}) == {'A': 0.80}

    # Non-rebalance hard-cap sell parks released cash into 511360 shield (Grok P1-1)
    u = N(paused=False, last_price=10.0, high_limit=11.0, low_limit=9.0)
    cur = {'518880.XSHG': u, '511360.XSHG': u}
    p_gold = N(value=32000.0, total_amount=3200, closeable_amount=3200)
    ctx = N(
        current_dt=datetime.datetime(2024, 4, 3, 9, 30),
        portfolio=N(total_value=100000.0, available_cash=5000.0, positions={'518880.XSHG': p_gold}),
    )
    m.g._core_inited = True
    m.g._sector_inited = True
    m.g._last_month_key = (2024, 4)
    m.g._last_iso_week_key = (datetime.date(2024, 4, 3) - datetime.date(2000, 1, 3)).days // 7
    m.get_current_data = lambda: cur
    ops = []
    m.order_target = lambda c, n: (ops.append(('sell', c, n)), setattr(ctx.portfolio, 'available_cash', ctx.portfolio.available_cash + (p_gold.total_amount - n) * 10.0), N(status='held'))[-1]
    m.order_target_value = lambda c, v: (ops.append(('buy', c, round(v, 2))), N(status='held'))[-1]
    m.log = N(warn=lambda *a, **k: None, info=lambda *a, **k: None)
    m.on_daily_open(ctx)
    assert ('sell', '518880.XSHG', 2800) in ops
    assert any(op[0] == 'buy' and op[1] == '511360.XSHG' for op in ops), f'Released cash not parked: {ops}'

    # Post-success lock: transient failure on get_current_data does NOT lock out same-day retry (GPT §3.4)
    m.g._last_open_date = None
    calls = {'n': 0}

    def flaky_cur():
        calls['n'] += 1
        if calls['n'] == 1:
            raise RuntimeError('transient market data glitch')
        return cur

    m.get_current_data = flaky_cur
    try:
        m.on_daily_open(ctx)
        assert False, 'Expected transient error'
    except RuntimeError:
        pass
    assert m.g._last_open_date is None
    m.on_daily_open(ctx)
    assert m.g._last_open_date == datetime.date(2024, 4, 3)


def test_v121_ast_pandas023_rate_bond_cleanup_and_dual_cutoff_audit():
    """DeepSeek P2 (511380 removed from RATE_BOND_CODES), zero .to_numpy, and dual-cutoff physical perturbation on both files."""
    from tools.factory_audit import prefix_truncation_audit, static_audit_file

    for path, tag in ((SAFE_PATH, 'safe_ast'), (AGG_PATH, 'agg_ast')):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(('models', 'engine', 'tools', 'runner'))
            elif isinstance(node, ast.ImportFrom):
                assert not (node.module or '').startswith(('models', 'engine', 'tools', 'runner'))
            elif isinstance(node, ast.Attribute):
                assert node.attr not in ('column_stack', 'to_numpy')
        mod = _load(path, tag)
        assert '511380.XSHG' not in mod.RATE_BOND_CODES
        assert not static_audit_file(path)
        assert not prefix_truncation_audit(path)
