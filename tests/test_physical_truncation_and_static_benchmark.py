"""Tests for GPT PR #99 audit upgrades:
1. True physical post-cutoff perturbation in `prefix_truncation_audit` catches a synthetic leaker.
2. Static investable benchmark presets (`benchmark_static_alloc_v1.py`) pass AST & physical truncation gates.
3. `trileg_etf_v1.1_audit_fix_ab.py` aligns TSMOM covariance strictly by date index when ETFs pause.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tools.factory_audit import prefix_truncation_audit, static_audit_file

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / 'data' / 'jq'
STATIC_STRAT = ROOT / 'track2_research' / 'factory' / 'benchmark_static_alloc_v1.py'
V11_FIX_STRAT = ROOT / 'track2_research' / 'ideas' / '006_trileg_etf_live' / 'trileg_etf_v1.1_audit_fix_ab.py'


def test_physical_perturbation_catches_synthetic_post_cutoff_leaker(tmp_path: Path):
    if not (DATA_DIR / 'trade_days.csv').exists():
        pytest.skip('repo sample data/jq not present')

    leaker = tmp_path / 'synthetic_leaker.py'
    leaker.write_text(
        """
from jqdata import *
def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', False)
    run_monthly(rebal, monthday=1, time='open')

def rebal(context):
    # Deliberately read a post-cutoff price (2023-05-10) during Q1!
    fut = get_price('515080.XSHG', start_date='2023-05-08', end_date='2023-05-12', fields=['close'])
    px = float(fut['close'].iloc[-1]) if fut is not None and not fut.empty else 0.0
    # Clean 515080 close in May 2023 is 1.541; perturbed pre-adjusted (x1.73/1.37) is 1.946!
    w = 0.80 if px > 1.75 else 0.20
    order_target_value('515080.XSHG', context.portfolio.total_value * w)
""",
        encoding='utf-8',
    )
    errors = prefix_truncation_audit(leaker)
    assert any('LOOKAHEAD DETECTED' in e or 'Trade mismatch' in e for e in errors), (
        f'Expected physical perturbation to catch synthetic post-cutoff leaker, got: {errors}'
    )


@pytest.mark.parametrize(
    'preset',
    ['same_vol_45_25_20_10', 'permanent_25x4', 'allweather_static', 'classic_60_40'],
)
def test_static_benchmark_presets_pass_static_and_physical_truncation(preset: str):
    assert static_audit_file(STATIC_STRAT) == []
    if not (DATA_DIR / 'trade_days.csv').exists():
        pytest.skip('repo sample data/jq not present')
    errors = prefix_truncation_audit(STATIC_STRAT, params_override={'preset': preset, 'rebal_every_months': 6})
    assert errors == [], f'Static benchmark {preset} failed physical truncation audit: {errors}'


def test_v11_audit_fix_ab_tsmom_date_alignment_and_physical_truncation():
    assert static_audit_file(V11_FIX_STRAT) == []
    spec = importlib.util.spec_from_file_location('v11_fix_ab', str(V11_FIX_STRAT))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    # Verify _solve_tsmom_erc_weights aligns Series by date index when one ETF misses paused dates
    dates = pd.bdate_range('2023-01-03', periods=70)
    rng = np.random.default_rng(123)
    s_a = pd.Series(rng.normal(0.0005, 0.01, len(dates)), index=dates)
    # Asset B is paused on 5 days; raw positional alignment would misalign every preceding day!
    s_b = (s_a * 0.9 + pd.Series(rng.normal(0.0, 0.002, len(dates)), index=dates)).drop(dates[[10, 20, 30, 40, 50]])
    w = mod._solve_tsmom_erc_weights({'510300.XSHG': s_a, '518880.XSHG': s_b}, {'510300.XSHG': 0.8, '518880.XSHG': 0.8}, 0.35, 0.26)
    assert set(w.keys()) == {'510300.XSHG', '518880.XSHG'}
    assert all(np.isfinite(v) and 0.0 < v <= 0.26 for v in w.values())

    if (DATA_DIR / 'trade_days.csv').exists():
        errors = prefix_truncation_audit(V11_FIX_STRAT)
        assert errors == [], f'V1.1 audit fix A/B failed physical truncation audit: {errors}'
