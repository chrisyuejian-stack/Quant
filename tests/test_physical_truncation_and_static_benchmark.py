"""Tests closing ALL GPT PR #101 counterexamples & engineering edge cases:
1. Dual-cutoff non-uniform physical perturbation catches:
   - Absolute post-cutoff price leak;
   - Intra-Q1 lookahead (Jan reading Feb, GPT counterexample #1);
   - Scale-invariant future return-ratio leak (close(05-12)/close(05-08), GPT counterexample #2);
   - Gzipped `.csv.gz`-only data_dir leak (GPT counterexample #3);
   - Strict output contract catches NaN returns & missing `transaction.csv` (GPT §2.4).
2. `trileg_etf_v1.1_audit_fix_ab.py` TSMOM unified alignment & target-vol scaling:
   - Uneven lengths (60 vs 68 vs 75) — never crashes with ValueError;
   - Disjoint dates (0 common dates) — never stacks positionally, degrades safely to diagonal/upper-bound;
   - Same-length shifted pause dates — verified exact date-aligned covariance input.
3. Static benchmark presets & fixed V1.1 A/B pass dual-cutoff physical perturbation.
"""
from __future__ import annotations

import gzip
import importlib.util
import os
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tools.factory_audit import (
    _compare_prefix_outputs,
    prefix_truncation_audit,
    static_audit_file,
)

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / 'data' / 'jq'
STATIC_STRAT = ROOT / 'track2_research' / 'factory' / 'benchmark_static_alloc_v1.py'
V11_FIX_STRAT = ROOT / 'track2_research' / 'ideas' / '006_trileg_etf_live' / 'trileg_etf_v1.1_audit_fix_ab.py'


def _write_leaker(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(
        f"""
from jqdata import *
def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', False)
    run_monthly(rebal, monthday=1, time='open')

def rebal(context):
{body}
""",
        encoding='utf-8',
    )
    return p


def test_catches_intra_prefix_jan_reads_feb_lookahead(tmp_path: Path):
    """GPT PR #101 counterexample #1: Jan reads Feb 10-15 inside Q1."""
    if not (DATA_DIR / 'trade_days.csv').exists():
        pytest.skip('repo sample data/jq not present')
    leaker = _write_leaker(
        tmp_path,
        'leaker_jan_reads_feb.py',
        """    fut = get_price('515080.XSHG', start_date='2023-02-10', end_date='2023-02-15', fields=['close'])
    px = float(fut['close'].iloc[-1]) if fut is not None and not fut.empty else 0.0
    # Use continuous weight directly driven by future price so any non-uniform perturbation alters shares
    w = min(0.85, max(0.15, (px % 1.0)))
    order_target_value('515080.XSHG', context.portfolio.total_value * w)
""",
    )
    errors = prefix_truncation_audit(leaker)
    assert any('cutoff=2023-01-31' in e and 'LOOKAHEAD DETECTED' in e for e in errors), (
        f'Expected dual-cutoff audit to catch intra-Q1 Jan->Feb leaker, got: {errors}'
    )


def test_catches_scale_invariant_future_return_ratio_leak(tmp_path: Path):
    """GPT PR #101 counterexample #2: scale-invariant future return ratio close(05-12)/close(05-08)."""
    if not (DATA_DIR / 'trade_days.csv').exists():
        pytest.skip('repo sample data/jq not present')
    leaker = _write_leaker(
        tmp_path,
        'leaker_return_ratio.py',
        """    fut = get_price('515080.XSHG', start_date='2023-05-08', end_date='2023-05-12', fields=['close'])
    r = float(fut['close'].iloc[-1] / fut['close'].iloc[0]) if fut is not None and len(fut) >= 2 else 1.0
    w = min(0.85, max(0.15, 0.50 + (r - 1.0) * 2.0))
    order_target_value('515080.XSHG', context.portfolio.total_value * w)
""",
    )
    errors = prefix_truncation_audit(leaker)
    assert any('cutoff=2023-03-31' in e and 'LOOKAHEAD DETECTED' in e for e in errors), (
        f'Expected non-uniform perturbation to catch return-ratio leaker, got: {errors}'
    )


def test_catches_leak_in_gzipped_only_data_dir(tmp_path: Path):
    """GPT PR #101 counterexample #3: data_dir containing only `.csv.gz` price table."""
    if not (DATA_DIR / 'px_index_etf.csv').exists():
        pytest.skip('repo sample data/jq not present')
    gz_dir = tmp_path / 'jq_gz'
    gz_dir.mkdir()
    for item in DATA_DIR.iterdir():
        if item.name == '.cache':
            continue
        if item.name == 'px_index_etf.csv':
            with item.open('rb') as fin, gzip.open(gz_dir / 'px_index_etf.csv.gz', 'wb') as fout:
                shutil.copyfileobj(fin, fout)
        else:
            os.symlink(item.resolve(), gz_dir / item.name)

    leaker = _write_leaker(
        tmp_path,
        'leaker_gz.py',
        """    fut = get_price('515080.XSHG', start_date='2023-05-08', end_date='2023-05-12', fields=['close'])
    px = float(fut['close'].iloc[-1]) if fut is not None and not fut.empty else 0.0
    w = min(0.85, max(0.15, (px % 1.0)))
    order_target_value('515080.XSHG', context.portfolio.total_value * w)
""",
    )
    errors = prefix_truncation_audit(leaker, data_dir=gz_dir)
    assert any('LOOKAHEAD DETECTED' in e for e in errors), (
        f'Expected .csv.gz perturbation to catch leaker, got: {errors}'
    )


def test_output_contract_rejects_nan_and_missing_transaction_csv(tmp_path: Path):
    """GPT PR #101 §2.4: NaN return and missing transaction.csv must never silently pass."""
    out_c = tmp_path / 'c'
    out_p = tmp_path / 'p'
    out_c.mkdir()
    out_p.mkdir()
    (out_c / 'result.csv').write_text('时间,策略收益\n2023-01-03 16:00:00,0.0\n', encoding='utf-8')
    (out_p / 'result.csv').write_text('时间,策略收益\n2023-01-03 16:00:00,nan\n', encoding='utf-8')
    res_c = {'trades': {'error_count': 0, 'count': 1}}
    res_p = {'trades': {'error_count': 0, 'count': 1}}
    errs = _compare_prefix_outputs(out_c, res_c, out_p, res_p, '2023-01-31', 'contract')
    assert any('non-finite' in e for e in errs), f'Expected NaN rejection, got: {errs}'
    assert any('transaction.csv is missing' in e for e in errs), f'Expected missing transaction.csv rejection, got: {errs}'


@pytest.mark.parametrize(
    'preset',
    ['same_vol_45_25_20_10', 'permanent_25x4', 'allweather_static', 'classic_60_40'],
)
def test_static_benchmark_presets_pass_dual_cutoff_audit(preset: str):
    assert static_audit_file(STATIC_STRAT) == []
    if not (DATA_DIR / 'trade_days.csv').exists():
        pytest.skip('repo sample data/jq not present')
    errors = prefix_truncation_audit(STATIC_STRAT, params_override={'preset': preset, 'rebal_every_months': 6})
    assert errors == [], f'Static benchmark {preset} failed audit: {errors}'


def test_v11_audit_fix_ab_edge_cases_and_dual_cutoff_audit():
    """Verify GPT PR #101 §4.1 edge cases: uneven 60/68/75 lengths, 0-overlap disjoint dates,
    shifted pause dates exact covariance alignment, and target-vol scaling safety."""
    assert static_audit_file(V11_FIX_STRAT) == []
    spec = importlib.util.spec_from_file_location('v11_fix_ab_edge', str(V11_FIX_STRAT))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    rng = np.random.default_rng(77)
    d75 = pd.bdate_range('2023-01-03', periods=75)
    s75 = pd.Series(rng.normal(0.0004, 0.012, 75), index=d75)
    s68 = pd.Series(rng.normal(0.0003, 0.015, 68), index=d75[-68:])
    s60 = pd.Series(rng.normal(0.0002, 0.010, 60), index=d75[-60:])

    # 1) Uneven lengths (75 vs 68 vs 60) -> aligned strictly to 60 common dates, NO ValueError!
    mat, n_common = mod._align_returns_matrix({'A': s75, 'B': s68, 'C': s60}, ['A', 'B', 'C'], window=60)
    assert mat is not None and mat.shape == (60, 3) and n_common == 60
    np.testing.assert_allclose(mat[:, 0], s75.loc[d75[-60:]].to_numpy())
    np.testing.assert_allclose(mat[:, 1], s68.loc[d75[-60:]].to_numpy())
    np.testing.assert_allclose(mat[:, 2], s60.loc[d75[-60:]].to_numpy())

    # Target-vol scaling must also handle uneven 75/68/60 lengths without crashing!
    scaled = mod._scale_tsmom_target_vol({'A': 0.35, 'B': 0.35, 'C': 0.30}, {'A': s75, 'B': s68, 'C': s60}, tv_ann=0.075)
    assert set(scaled.keys()) == {'A', 'B', 'C'}
    assert all(np.isfinite(v) and v > 0 for v in scaled.values())
    assert sum(scaled.values()) < 1.0  # vol scaling actually compressed gross weight

    # 2) Disjoint dates (0 common dates) -> MUST return (None, 0), never positional stack!
    d_early = pd.bdate_range('2022-01-03', periods=60)
    d_late = pd.bdate_range('2023-01-03', periods=60)
    s_e = pd.Series(rng.normal(0.0, 0.01, 60), index=d_early)
    s_l = pd.Series(rng.normal(0.0, 0.03, 60), index=d_late)
    mat_d, n_d = mod._align_returns_matrix({'E': s_e, 'L': s_l}, ['E', 'L'], window=60)
    assert mat_d is None and n_d == 0
    # ERC safely falls back to diagonal covariance (lower-vol E gets strictly higher weight than 3x-vol L)
    w_disj = mod._solve_tsmom_erc_weights({'E': s_e, 'L': s_l}, {'E': 0.5, 'L': 0.5}, cn_tilt=1.0, max_single=0.90)
    assert w_disj['E'] > w_disj['L'] * 2.0
    # Target-vol scaling safely falls back to conservative upper bound sum(w_i * sigma_i)
    sc_disj = mod._scale_tsmom_target_vol({'E': 0.5, 'L': 0.5}, {'E': s_e, 'L': s_l}, tv_ann=0.075)
    assert sum(sc_disj.values()) < 0.5

    # 3) Same length (60) but shifted pause dates -> intersection shrinks & aligns exact dates
    d65 = pd.bdate_range('2023-01-03', periods=65)
    base = pd.Series(rng.normal(0.0, 0.01, 65), index=d65)
    sa = base.iloc[:60]      # misses last 5 days
    sb = base.iloc[5:]       # misses first 5 days (55 common dates)
    mat_sh, n_sh = mod._align_returns_matrix({'A': sa, 'B': sb}, ['A', 'B'], window=60)
    assert mat_sh is not None and mat_sh.shape == (55, 2) and n_sh == 55
    np.testing.assert_allclose(mat_sh[:, 0], mat_sh[:, 1])  # exact same dates => correlation == 1.0!

    if (DATA_DIR / 'trade_days.csv').exists():
        errors = prefix_truncation_audit(V11_FIX_STRAT)
        assert errors == [], f'V1.1 audit fix A/B failed dual-cutoff audit: {errors}'
