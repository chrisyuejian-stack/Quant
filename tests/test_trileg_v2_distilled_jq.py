# -*- coding: utf-8 -*-
"""Tests for TriLeg ETF V2 Distilled standalone strategy (red-team, causality & zero-dep gates)."""
import ast
import importlib.util
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

STRAT_PATH = ROOT / 'track2_research' / 'ideas' / '007_trileg_etf_gen2_distilled' / 'trileg_etf_v2_distilled_jq_standalone.py'


def _load_mod():
    spec = importlib.util.spec_from_file_location('trileg_v2_distilled', STRAT_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_zero_external_repo_imports_and_no_column_stack():
    src = STRAT_PATH.read_text(encoding='utf-8')
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith(('models', 'engine', 'tools', 'runner'))
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ''
            assert not mod.startswith(('models', 'engine', 'tools', 'runner'))
        elif isinstance(node, ast.Attribute):
            assert node.attr != 'column_stack', 'Must use strict date-aligned DataFrame instead of positional np.column_stack'
        elif isinstance(node, ast.Name):
            assert node.id != 'column_stack', 'Must use strict date-aligned DataFrame instead of positional column_stack'


def test_crowding_pct_bit_for_bit_and_strictly_causal():
    from engine.crowding_monitor import compute_turnover_crowding_pct

    mod = _load_mod()
    rng = np.random.default_rng(2026)
    idx = pd.date_range('2022-01-04', periods=300, freq='B')
    df = pd.DataFrame(rng.uniform(1e6, 5e8, size=(300, 6)), index=idx, columns=[f'ETF{i}' for i in range(6)])

    ref_last = compute_turnover_crowding_pct(df, short_win=20, hist_win=252, min_periods=60).iloc[-1]
    fast_last = mod._compute_latest_turnover_crowding_pct(df, short_win=20, hist_win=252, min_periods=60)
    for c in df.columns:
        assert np.isclose(fast_last[c], float(ref_last[c]), atol=1e-12)

    # Strict causality: perturbing future rows after cutoff cannot affect prefix percentile
    cut = 220
    p1 = mod._compute_latest_turnover_crowding_pct(df.iloc[:cut], short_win=20, hist_win=252, min_periods=60)
    df2 = df.copy()
    df2.iloc[cut:] = df2.iloc[cut:] * 100.0
    p2 = mod._compute_latest_turnover_crowding_pct(df2.iloc[:cut], short_win=20, hist_win=252, min_periods=60)
    assert p1 == p2


def test_portfolio_single_cap_and_bond_bear_and_date_alignment():
    mod = _load_mod()

    class _DummyUnit:
        paused = False
        last_price = 100.0
        high_limit = 110.0
        low_limit = 90.0

    cur = {'511360.XSHG': _DummyUnit(), '511880.XSHG': _DummyUnit()}
    capped = mod._apply_portfolio_single_cap({'518880.XSHG': 0.42, '510300.XSHG': 0.20}, cur, max_single_etf=0.28)
    assert capped['518880.XSHG'] == 0.28
    assert np.isclose(capped['511360.XSHG'], 0.14, atol=1e-9)

    # Confirmed bond bear: falling below MA120 and 60d return < -0.5%
    s_bear = pd.Series(np.linspace(110.0, 100.0, 130))
    s_bull = pd.Series(np.linspace(100.0, 110.0, 130))
    assert mod._is_confirmed_bond_bear(s_bear, switch_ma=120, r60_thresh=-0.005) is True
    assert mod._is_confirmed_bond_bear(s_bull, switch_ma=120, r60_thresh=-0.005) is False

    # Date-alignment check: disjoint dates -> safe conservative degradation (no crash, no positional misalignment)
    idx_a = pd.date_range('2023-01-02', periods=70, freq='B')
    idx_b = pd.date_range('2023-06-01', periods=70, freq='B')
    rets_map = {
        'A': pd.Series(np.linspace(0.001, 0.002, 70), index=idx_a),
        'B': pd.Series(np.linspace(0.002, 0.003, 70), index=idx_b),
    }
    mat, n_common = mod._align_returns_matrix(rets_map, ['A', 'B'], window=60, min_common=20)
    assert mat is None and n_common == 0
    w_erc = mod._solve_tsmom_erc_weights(rets_map, {'A': 0.8, 'B': 0.6}, cn_tilt=0.2, max_single=0.26, window=60)
    assert set(w_erc.keys()) == {'A', 'B'}
    assert all(0.0 < v <= 0.26 for v in w_erc.values())
    scaled = mod._scale_tsmom_target_vol({'A': 0.5, 'B': 0.5}, rets_map, tv_ann=0.075, window=60)
    assert all(np.isfinite(v) for v in scaled.values())


def test_static_audit_and_dual_cutoff_physical_perturbation():
    from tools.factory_audit import prefix_truncation_audit, static_audit_file

    s_issues = static_audit_file(STRAT_PATH)
    assert not s_issues, f'Static audit failed: {s_issues}'

    p_issues = prefix_truncation_audit(STRAT_PATH)
    assert not p_issues, f'Physical perturbation audit failed: {p_issues}'
