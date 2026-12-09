"""CI Iron Gates for Quant Research Factory strategies & wave job specs.

Enforces:
1. Static AST lookahead & hygiene checks on every strategy in `track2_research/factory/*.py`.
2. Dynamic Prefix-Truncation Invariance (bit-for-bit Q1 vs Q1+Q2) on all factory strategies.
3. Sealed 2026 Vault guard: no `_rf_w` job spec may have `end_date > '2025-12-31'` unless job_id contains `vault`.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from tools.factory_audit import prefix_truncation_audit, static_audit_file

ROOT = Path(__file__).resolve().parents[1]
FACTORY_DIR = ROOT / 'track2_research' / 'factory'
JOBS_DIR = ROOT / 'jobs'
DATA_DIR = ROOT / 'data' / 'jq'


def _factory_strategies() -> list[Path]:
    if not FACTORY_DIR.exists():
        return []
    return sorted(p for p in FACTORY_DIR.glob('*.py') if not p.name.startswith('_'))


def _dynamic_audit_strategies() -> list[Path]:
    """Run heavy dynamic prefix-truncation backtests incrementally so CI stays O(1) as waves grow.

    Always audits:
      1. Any factory strategy added or modified relative to origin/main (or HEAD~1);
      2. The latest 2 versions per track (track_a..track_e) as a rolling regression safety net.
    Set env `RF_FULL_TRUNCATION_AUDIT=1` to audit every historical factory file.
    """
    all_strats = _factory_strategies()
    if os.environ.get('RF_FULL_TRUNCATION_AUDIT') == '1' or len(all_strats) <= 12:
        return all_strats

    selected: set[Path] = set()
    # 1. Latest 2 versions per track prefix (e.g. track_a_tsmom_cta, track_e_trileg_portfolio)
    by_prefix: dict[str, list[tuple[int, Path]]] = {}
    for p in all_strats:
        m = re.match(r'^(.+)_v(\d+)\.py$', p.name)
        if m:
            by_prefix.setdefault(m.group(1), []).append((int(m.group(2)), p))
        else:
            selected.add(p)
    for items in by_prefix.values():
        for _, p in sorted(items, key=lambda x: x[0])[-2:]:
            selected.add(p)

    # 2. Any file touched in current PR / working tree
    for diff_args in (
        ['git', 'diff', '--name-only', 'origin/main...HEAD'],
        ['git', 'diff', '--name-only', 'HEAD'],
        ['git', 'ls-files', '--others', '--exclude-standard', 'track2_research/factory'],
    ):
        try:
            out = subprocess.check_output(diff_args, cwd=str(ROOT), text=True, stderr=subprocess.DEVNULL)
            for rel in out.splitlines():
                rel = rel.strip()
                if rel.startswith('track2_research/factory/') and rel.endswith('.py'):
                    cand = ROOT / rel
                    if cand.is_file():
                        selected.add(cand)
        except Exception:
            continue

    return sorted(selected)


@pytest.mark.parametrize('strategy_path', _factory_strategies(), ids=lambda p: p.name)
def test_factory_static_lookahead_gate(strategy_path: Path):
    errors = static_audit_file(strategy_path)
    assert not errors, f'Static audit failed for {strategy_path.name}: {errors}'


@pytest.mark.parametrize('strategy_path', _dynamic_audit_strategies(), ids=lambda p: p.name)
def test_factory_prefix_truncation_invariance(strategy_path: Path):
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')
    errors = prefix_truncation_audit(strategy_path)
    assert not errors, f'Prefix-truncation lookahead audit failed for {strategy_path.name}: {errors}'


def test_factory_sealed_2026_vault_guard():
    violations = []
    for spec_path in sorted(JOBS_DIR.glob('*_rf_w*/spec.json')):
        spec = json.loads(spec_path.read_text(encoding='utf-8'))
        jid = str(spec.get('job_id', ''))
        end_d = str(spec.get('end_date', ''))
        if end_d > '2025-12-31' and 'vault' not in jid.lower():
            violations.append(f'{jid}: end_date={end_d} violates Sealed 2026 Vault!')
    assert not violations, f'Sealed 2026 Vault violations: {violations}'


def test_track_b_all_four_alpha_families_scoring():
    import importlib.util
    import numpy as np
    import pandas as pd

    p = FACTORY_DIR / 'track_b_ortho_alpha_v1.py'
    spec = importlib.util.spec_from_file_location('track_b_mod', str(p))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    rng = np.random.default_rng(42)
    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=65)
    rets = rng.normal(0.0005, 0.02, size=(65, len(codes) + 1))
    px = 10.0 * np.exp(np.cumsum(rets, axis=0))
    piv = pd.DataFrame(px, index=dates, columns=codes + ['000300.XSHG'])

    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(50, 300, len(codes)),
        'pe_ratio': rng.uniform(8, 35, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(6.0, 25.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'inc_revenue_year_on_year': rng.uniform(8.0, 45.0, len(codes)),
        'inc_net_profit_year_on_year': rng.uniform(12.0, 60.0, len(codes)),
        'debt_to_assets': rng.uniform(0.2, 0.7, len(codes)),
    })

    for fam in ('midcap_quality', 'pead_accel', 'low_ivol_bab', 'cashcow_lowvol'):
        scores = mod._score_from_frames(df, piv, fam)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()


def test_track_b_v2_alpha_families_scoring():
    import importlib.util
    import numpy as np
    import pandas as pd

    p = FACTORY_DIR / 'track_b_ortho_alpha_v2.py'
    spec = importlib.util.spec_from_file_location('track_b_v2_mod', str(p))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    rng = np.random.default_rng(7)
    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=65)
    rets = rng.normal(0.0005, 0.02, size=(65, len(codes) + 1))
    px = 10.0 * np.exp(np.cumsum(rets, axis=0))
    piv = pd.DataFrame(px, index=dates, columns=codes + ['000300.XSHG'])

    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(50, 300, len(codes)),
        'pe_ratio': rng.uniform(8, 35, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(6.0, 25.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'inc_revenue_year_on_year': rng.uniform(8.0, 45.0, len(codes)),
        'inc_net_profit_year_on_year': rng.uniform(12.0, 60.0, len(codes)),
        'debt_to_assets': rng.uniform(0.2, 0.7, len(codes)),
    })

    for fam in ('cashcow_rev_shield', 'lowivol_rev_shield', 'ind_neutral_qval'):
        scores = mod._score_from_frames(df, piv, fam)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()


def test_track_d_v2_qdii_guard_nonempty_prem_map():
    import importlib.util

    p = FACTORY_DIR / 'track_d_core_next_v2.py'
    spec = importlib.util.spec_from_file_location('track_d_v2_mod', str(p))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    tgt = {'513500.XSHG': 0.20, '513100.XSHG': 0.15, '511260.XSHG': 0.35, '518880.XSHG': 0.28}
    prem = {'513500.XSHG': 4.5, '513100.XSHG': 7.5, '518880.XSHG': 1.0}
    out = mod._apply_qdii_guard_safe(tgt, prem, soft_cap=3.0, hard_halt=6.0, safe_dest='511360.XSHG')
    assert isinstance(out, dict)
    assert '513100.XSHG' not in out  # hard halted at 7.5% >= 6.0%
    assert abs(out['513500.XSHG'] - 0.10) < 1e-6  # half tapered at 4.5%
    assert abs(out['511360.XSHG'] - 0.25) < 1e-6  # 0.15 + 0.10 routed to short-bond shield


def test_factory_wave_specs_integrity():
    from collections import defaultdict
    waves = defaultdict(list)
    for spec_path in sorted(JOBS_DIR.glob('*_rf_w*/spec.json')):
        spec = json.loads(spec_path.read_text(encoding='utf-8'))
        jid = str(spec.get('job_id', ''))
        strat_rel = str(spec.get('strategy', ''))
        assert (ROOT / strat_rel).is_file(), f'{jid}: missing strategy file {strat_rel}'
        for part in jid.split('_'):
            if part.startswith('w') and part[1:].isdigit():
                waves[part].append(jid)
                break
    for w, jids in sorted(waves.items()):
        assert 12 <= len(jids) <= 80, f'Wave {w} has {len(jids)} jobs (must be 12..80)'


def test_track_b_v3_alpha_families_scoring():
    import importlib.util
    import numpy as np
    import pandas as pd

    p = FACTORY_DIR / 'track_b_ortho_alpha_v3.py'
    spec = importlib.util.spec_from_file_location('track_b_v3_mod', str(p))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    rng = np.random.default_rng(99)
    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=135)
    rets = rng.normal(0.0005, 0.02, size=(135, len(codes) + 1))
    px = 10.0 * np.exp(np.cumsum(rets, axis=0))
    piv = pd.DataFrame(px, index=dates, columns=codes + ['000300.XSHG'])

    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(50, 300, len(codes)),
        'pe_ratio': rng.uniform(8, 35, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'pcf_ratio': rng.uniform(5.0, 30.0, len(codes)),
        'dividend_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(6.0, 25.0, len(codes)),
        'roa': rng.uniform(2.0, 15.0, len(codes)),
        'gross_profit_margin': rng.uniform(15.0, 60.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'debt_to_assets': rng.uniform(0.2, 0.7, len(codes)),
    })

    for fam in ('cashcow_pure', 'div_fcf_lowvol', 'novymarx_gpm_ivol', 'lowvol_div_mom120'):
        scores = mod._score_from_frames(df, piv, fam)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()


def test_track_d_v3_and_track_e_v2_true_hrp_is_cov_guard():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(12)
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets = pd.DataFrame(
        rng.normal(0.0, vols, size=(60, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )

    p_d = FACTORY_DIR / 'track_d_core_next_v3.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v3_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    w_d, _ = mod_d._compute_core_weights_from_rets(rets, risk_measure='variance', ew_alpha=0.0)
    # Bond (index 3) must strictly exceed equity (index 0) by >2.5x under true HRP (catches missing is_cov=True)
    assert w_d[3] > 2.5 * w_d[0], f'Track D v3 HRP degenerated to equal weight: {w_d}'

    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v2.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v2_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v2 HRP degenerated to equal weight: {w_e}'


def test_track_b_v4_alpha_families_scoring():
    import importlib.util
    import numpy as np
    import pandas as pd

    p = FACTORY_DIR / 'track_b_ortho_alpha_v4.py'
    spec = importlib.util.spec_from_file_location('track_b_v4_mod', str(p))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    rng = np.random.default_rng(123)
    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=135)
    rets = rng.normal(0.0005, 0.02, size=(135, len(codes) + 1))
    px = 10.0 * np.exp(np.cumsum(rets, axis=0))
    piv = pd.DataFrame(px, index=dates, columns=codes + ['000300.XSHG'])

    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(40, 350, len(codes)),
        'pe_ratio': rng.uniform(8, 35, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'pcf_ratio': rng.uniform(5.0, 30.0, len(codes)),
        'dividend_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(6.0, 25.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'debt_to_assets': rng.uniform(0.2, 0.7, len(codes)),
    })

    for fam in ('cashcow_pure', 'lowvol_div_mom', 'cashcow_div_mom', 'csi1000_quality_lowvol'):
        scores = mod._score_from_frames(df, piv, fam)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()


def test_track_d_v4_and_track_e_v3_true_hrp_is_cov_guard():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(42)
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets = pd.DataFrame(
        rng.normal(0.0, vols, size=(60, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )

    p_d = FACTORY_DIR / 'track_d_core_next_v4.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v4_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    for cm in ('lw', 'lw_ewma30'):
        w_d, _ = mod_d._compute_core_weights_from_rets(rets, cov_mode=cm, ew_alpha=0.0)
        assert w_d[3] > 2.5 * w_d[0], f'Track D v4 HRP ({cm}) degenerated: {w_d}'

    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v3.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v3_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets, ew_alpha=0.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v3 HRP degenerated: {w_e}'


def test_track_b_v5_alpha_families_and_invvol():
    import importlib.util
    import numpy as np
    import pandas as pd

    p = FACTORY_DIR / 'track_b_ortho_alpha_v5.py'
    spec = importlib.util.spec_from_file_location('track_b_v5_mod', str(p))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    rng = np.random.default_rng(2025)
    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=135)
    rets = rng.normal(0.0005, 0.02, size=(135, len(codes) + 1))
    px = 10.0 * np.exp(np.cumsum(rets, axis=0))
    piv = pd.DataFrame(px, index=dates, columns=codes + ['000300.XSHG'])

    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(50, 400, len(codes)),
        'pe_ratio': rng.uniform(8, 35, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'pcf_ratio': rng.uniform(5.0, 30.0, len(codes)),
        'dividend_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(6.0, 25.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'debt_to_assets': rng.uniform(0.2, 0.7, len(codes)),
    })

    for fam in ('cashcow_div_mom', 'cashcow_rev20'):
        scores = mod._score_from_frames(df, piv, fam)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()

    w_iv = mod._compute_stock_weights(codes[:10], piv, weight_mode='inv_vol', vol_win=60)
    assert len(w_iv) == 10
    assert abs(sum(w_iv.values()) - 1.0) < 1e-6


def test_track_a_v5_erc_and_track_c_v5_hrp_alloc():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(77)
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v5.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v5_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)

    rets_map = {
        '510300.XSHG': rng.normal(0.0, 0.015, size=60),
        '511260.XSHG': rng.normal(0.0, 0.002, size=60),
        '518880.XSHG': rng.normal(0.0, 0.009, size=60),
    }
    w_a = mod_a._solve_erc_cluster_weights(rets_map, {'510300.XSHG': 0.8, '511260.XSHG': 0.8, '518880.XSHG': 0.8}, 0.45, 0.40)
    assert w_a['511260.XSHG'] > w_a['510300.XSHG']

    p_c = FACTORY_DIR / 'track_c_sector_etf_v5.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v5_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)

    sec_rets = pd.DataFrame({
        '512480.XSHG': rng.normal(0.0, 0.025, size=60),
        '510880.XSHG': rng.normal(0.0, 0.008, size=60),
        '512800.XSHG': rng.normal(0.0, 0.012, size=60),
    })
    w_c = mod_c._solve_sector_hrp_weights(sec_rets)
    assert w_c['510880.XSHG'] > w_c['512480.XSHG']


def test_track_d_v5_and_track_e_v4_true_hrp_is_cov_guard():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(108)
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets = pd.DataFrame(
        rng.normal(0.0, vols, size=(60, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )

    p_d = FACTORY_DIR / 'track_d_core_next_v5.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v5_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    for rm in ('variance', 'cvar95'):
        w_d, _ = mod_d._compute_core_weights_from_rets(rets, ewma_weight=0.5, ewma_halflife=30.0, risk_measure=rm)
        assert w_d[3] > 2.5 * w_d[0], f'Track D v5 HRP ({rm}) degenerated: {w_d}'

    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v4.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v4_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v4 HRP degenerated: {w_e}'


def test_track_a_v6_downside_vol_and_track_b_v6_bab_qarp():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(2026)
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v6.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v6_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)

    # Positive-skew returns (occasional large +3% gains, small -0.5% drops): downside_ewma30 should be smaller than symmetric ewma30
    r_skew = pd.Series(np.where(np.arange(60) % 10 == 0, 0.04, -0.003))
    v_sym = mod_a._calc_vol_ann(r_skew, 60, 'ewma30')
    v_dn = mod_a._calc_vol_ann(r_skew, 60, 'downside_ewma30')
    assert v_dn < v_sym, f'downside_ewma30 ({v_dn}) should be < symmetric ({v_sym}) on positive skew'

    p_b = FACTORY_DIR / 'track_b_ortho_alpha_v6.py'
    spec_b = importlib.util.spec_from_file_location('track_b_v6_mod', str(p_b))
    mod_b = importlib.util.module_from_spec(spec_b)
    assert spec_b and spec_b.loader
    spec_b.loader.exec_module(mod_b)

    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=135)
    rets = rng.normal(0.0005, 0.02, size=(135, len(codes) + 1))
    px = 10.0 * np.exp(np.cumsum(rets, axis=0))
    piv = pd.DataFrame(px, index=dates, columns=codes + ['000300.XSHG'])

    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(50, 400, len(codes)),
        'pe_ratio': rng.uniform(8, 35, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'pcf_ratio': rng.uniform(5.0, 30.0, len(codes)),
        'dividend_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(6.0, 25.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'debt_to_assets': rng.uniform(0.2, 0.7, len(codes)),
    })

    for fam in ('cashcow_div_mom', 'bab_cashcow_ivol', 'qarp_cashcow'):
        scores = mod_b._score_from_frames(df, piv, fam)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()

    b_norm = mod_b._calc_equity_budget(codes[:8], {c: 0.125 for c in codes[:8]}, piv, 0.07, regime_scale_mode='none')
    b_smooth = mod_b._calc_equity_budget(codes[:8], {c: 0.125 for c in codes[:8]}, piv, 0.07, regime_scale_mode='smooth_300')
    assert 0.20 <= b_norm <= 0.985 and 0.20 <= b_smooth <= 0.985


def test_track_c_v6_d_v6_and_track_e_v5_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(314)
    p_c = FACTORY_DIR / 'track_c_sector_etf_v6.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v6_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)

    sec_rets = pd.DataFrame({
        '512480.XSHG': rng.normal(0.0, 0.025, size=60),
        '510880.XSHG': rng.normal(0.0, 0.008, size=60),
        '512800.XSHG': rng.normal(0.0, 0.012, size=60),
    })
    w_c = mod_c._solve_sector_hrp_weights(sec_rets)
    assert w_c['510880.XSHG'] > w_c['512480.XSHG']

    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets = pd.DataFrame(
        rng.normal(0.0, vols, size=(60, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )

    p_d = FACTORY_DIR / 'track_d_core_next_v6.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v6_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    w_d, _ = mod_d._compute_core_weights_from_rets(rets, ewma_weight=0.5, ewma_halflife=30.0, risk_measure='variance')
    assert w_d[3] > 2.5 * w_d[0], f'Track D v6 HRP degenerated: {w_d}'

    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v5.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v5_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v5 Core HRP degenerated: {w_e}'
    w_e_sec = mod_e._solve_sector_hrp_weights(sec_rets)
    assert w_e_sec['510880.XSHG'] > w_e_sec['512480.XSHG']
    w_e_erc = mod_e._solve_tsmom_erc_weights(
        {c: rets[c].values for c in ('510300.XSHG', '511260.XSHG', '518880.XSHG')},
        {'510300.XSHG': 0.8, '511260.XSHG': 0.8, '518880.XSHG': 0.8},
        0.45,
        0.35,
    )
    assert w_e_erc['511260.XSHG'] > w_e_erc['510300.XSHG']


def test_wave7_v7_and_track_e_v6_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(707)

    # Track A v7: dual_speed_agree + downside_ewma30 + erc_ortho
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v7.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v7_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)

    px_up = pd.Series(100.0 * np.exp(np.cumsum(np.full(260, 0.001))))
    sc_agree, _ = mod_a._calc_trend_score(px_up, [24, 60, 120, 240], 0.12, 'dual_speed_agree')
    sc_cont, _ = mod_a._calc_trend_score(px_up, [24, 60, 120, 240], 0.12, 'continuous_z')
    assert sc_agree >= sc_cont > 0.0

    # Track B v7: qarp_cashcow, ind_neutral_qarp, res_mom_qarp
    p_b = FACTORY_DIR / 'track_b_ortho_alpha_v7.py'
    spec_b = importlib.util.spec_from_file_location('track_b_v7_mod', str(p_b))
    mod_b = importlib.util.module_from_spec(spec_b)
    assert spec_b and spec_b.loader
    spec_b.loader.exec_module(mod_b)

    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=135)
    rets_b = rng.normal(0.0005, 0.02, size=(135, len(codes) + 1))
    piv = pd.DataFrame(10.0 * np.exp(np.cumsum(rets_b, axis=0)), index=dates, columns=codes + ['000300.XSHG'])
    ind_map = {c: f'SW_{i % 4}' for i, c in enumerate(codes)}
    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(50, 400, len(codes)),
        'pe_ratio': rng.uniform(8, 35, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'pcf_ratio': rng.uniform(5.0, 30.0, len(codes)),
        'dividend_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(6.0, 25.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'debt_to_assets': rng.uniform(0.2, 0.7, len(codes)),
    })
    for fam in ('qarp_cashcow', 'ind_neutral_qarp', 'res_mom_qarp'):
        scores = mod_b._score_from_frames(df, piv, fam, ind_map=ind_map)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()

    # Track C v7: lw_ewma20 HRP sector allocation
    p_c = FACTORY_DIR / 'track_c_sector_etf_v7.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v7_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    sec_rets = pd.DataFrame({
        '512480.XSHG': rng.normal(0.0, 0.025, size=60),
        '510880.XSHG': rng.normal(0.0, 0.008, size=60),
        '512800.XSHG': rng.normal(0.0, 0.012, size=60),
    })
    for hcm in ('lw', 'lw_ewma20'):
        w_c = mod_c._solve_sector_hrp_weights(sec_rets, hrp_cov_mode=hcm)
        assert w_c['510880.XSHG'] > w_c['512480.XSHG']

    # Track D v7: true HRP is_cov=True + downside_days correlation
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(
        rng.normal(0.0, vols, size=(60, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )
    p_d = FACTORY_DIR / 'track_d_core_next_v7.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v7_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    w_d, _ = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0, risk_measure='variance')
    assert w_d[3] > 2.5 * w_d[0], f'Track D v7 HRP degenerated: {w_d}'
    assert np.isfinite(mod_d._compute_avg_corr(rets_d, mode='downside_days'))

    # Track E v6: true Core HRP + Sector lw_ewma20 HRP + TSMOM downside_ewma30
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v6.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v6_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v6 Core HRP degenerated: {w_e}'
    w_e_sec = mod_e._solve_sector_hrp_weights(sec_rets, hrp_cov_mode='lw_ewma20')
    assert w_e_sec['510880.XSHG'] > w_e_sec['512480.XSHG']
    r_skew = pd.Series(np.where(np.arange(60) % 10 == 0, 0.04, -0.003))
    assert mod_e._calc_vol_ann(r_skew, 60, 'downside_ewma30') < mod_e._calc_vol_ann(r_skew, 60, 'ewma30')


def test_wave8_v8_and_track_e_v7_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(808)

    # Track A v8: single best bond selection from T-1 close series
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v8.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v8_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    dates_a = pd.bdate_range('2023-01-03', periods=200)
    b_map = {
        '511090.XSHG': pd.Series(100.0 * np.exp(np.cumsum(np.full(200, 0.0007))), index=dates_a),
        '511260.XSHG': pd.Series(100.0 * np.exp(np.cumsum(np.full(200, 0.0002))), index=dates_a),
        '511220.XSHG': pd.Series(100.0 * np.exp(np.cumsum(np.full(200, 0.0001))), index=dates_a),
    }
    assert mod_a._select_best_bond_from_series(b_map, [48, 96, 192], 60, 'ewma30', 'continuous_z') == '511090.XSHG'

    # Track B v8: qarp_cashcow, res_mom_qarp, defensive_bab_cf
    p_b = FACTORY_DIR / 'track_b_ortho_alpha_v8.py'
    spec_b = importlib.util.spec_from_file_location('track_b_v8_mod', str(p_b))
    mod_b = importlib.util.module_from_spec(spec_b)
    assert spec_b and spec_b.loader
    spec_b.loader.exec_module(mod_b)

    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=135)
    rets_b = rng.normal(0.0005, 0.02, size=(135, len(codes) + 1))
    piv = pd.DataFrame(10.0 * np.exp(np.cumsum(rets_b, axis=0)), index=dates, columns=codes + ['000300.XSHG'])
    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(50, 400, len(codes)),
        'pe_ratio': rng.uniform(8, 32, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'pcf_ratio': rng.uniform(5.0, 30.0, len(codes)),
        'dividend_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(7.0, 25.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'debt_to_assets': rng.uniform(20.0, 70.0, len(codes)),
    })
    for fam in ('qarp_cashcow', 'res_mom_qarp', 'defensive_bab_cf'):
        scores = mod_b._score_from_frames(df, piv, fam)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()

    # Track C v8: sqrt_slot gentler than double-damping & lw_ewma20 HRP
    p_c = FACTORY_DIR / 'track_c_sector_etf_v8.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v8_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    assert mod_c._calc_breadth_mult(1, 1, 19, 3, 'sqrt_slot') > mod_c._calc_breadth_mult(1, 1, 19, 3, 'double')
    sec_rets = pd.DataFrame({
        '512480.XSHG': rng.normal(0.0, 0.025, size=60),
        '510880.XSHG': rng.normal(0.0, 0.008, size=60),
        '512800.XSHG': rng.normal(0.0, 0.012, size=60),
    })
    w_c = mod_c._solve_sector_hrp_weights(sec_rets, hrp_cov_mode='lw_ewma20')
    assert w_c['510880.XSHG'] > w_c['512480.XSHG']

    # Track D v8: lw_downside_ewma30 HRP non-degenerate + commodity exclusion prevents dead corr trigger
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(
        rng.normal(0.0, vols, size=(60, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )
    p_d = FACTORY_DIR / 'track_d_core_next_v8.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v8_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    for cm in ('lw_ewma30', 'lw_downside_ewma30'):
        w_d, _ = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0, cov_mode=cm)
        assert w_d[3] > 2.5 * w_d[0], f'Track D v8 HRP ({cm}) degenerated: {w_d}'
    # High crisis correlation among base assets, diluted by uncorrelated commodity 159985
    shock = rng.normal(0.0, 0.015, size=60)
    crisis_df = pd.DataFrame({
        '510300.XSHG': shock + rng.normal(0.0, 0.004, size=60),
        '510500.XSHG': shock + rng.normal(0.0, 0.004, size=60),
        '510880.XSHG': shock + rng.normal(0.0, 0.004, size=60),
        '511260.XSHG': 0.5 * shock + rng.normal(0.0, 0.003, size=60),
        '518880.XSHG': 0.5 * shock + rng.normal(0.0, 0.004, size=60),
        '513500.XSHG': shock + rng.normal(0.0, 0.004, size=60),
        '159985.XSHE': -0.8 * shock + rng.normal(0.0, 0.012, size=60),
    })
    c_excl = mod_d._compute_avg_corr(crisis_df, mode='all_days', exclude_commodities=True)
    c_incl = mod_d._compute_avg_corr(crisis_df, mode='all_days', exclude_commodities=False)
    assert c_excl > c_incl

    # Track E v7: true Core HRP + Sector lw_ewma20 HRP + TSMOM ERC
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v7.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v7_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v7 Core HRP degenerated: {w_e}'
    w_e_sec = mod_e._solve_sector_hrp_weights(sec_rets, hrp_cov_mode='lw_ewma20')
    assert w_e_sec['510880.XSHG'] > w_e_sec['512480.XSHG']


def test_wave9_v9_and_track_e_v8_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(909)

    # Track A v9: max_bond_slots=2 caps bonds inside top-5 so commodities/gold keep >=3 slots
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v9.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v9_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    pos_cands = ['511260.XSHG', '511220.XSHG', '511090.XSHG', '511010.XSHG', '518880.XSHG', '159985.XSHE', '513500.XSHG']
    ranks = {c: 10.0 - i for i, c in enumerate(pos_cands)}
    picked = mod_a._pick_top_k_with_bond_cap(pos_cands, ranks, top_k=5, max_bond_slots=2)
    assert len(picked) == 5
    assert len(picked & mod_a.BOND_CODE_SET) == 2
    assert {'518880.XSHG', '159985.XSHE', '513500.XSHG'}.issubset(picked)

    # Track B v9: qarp_cashcow, qarp_skip20_qmj, qarp_growth_skip20
    p_b = FACTORY_DIR / 'track_b_ortho_alpha_v9.py'
    spec_b = importlib.util.spec_from_file_location('track_b_v9_mod', str(p_b))
    mod_b = importlib.util.module_from_spec(spec_b)
    assert spec_b and spec_b.loader
    spec_b.loader.exec_module(mod_b)

    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=160)
    rets_b = rng.normal(0.0005, 0.02, size=(160, len(codes) + 1))
    piv = pd.DataFrame(10.0 * np.exp(np.cumsum(rets_b, axis=0)), index=dates, columns=codes + ['000300.XSHG'])
    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(50, 400, len(codes)),
        'pe_ratio': rng.uniform(8, 32, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'pcf_ratio': rng.uniform(5.0, 30.0, len(codes)),
        'dividend_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(8.0, 25.0, len(codes)),
        'roa': rng.uniform(3.0, 15.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'debt_to_assets': rng.uniform(20.0, 70.0, len(codes)),
        'inc_net_profit_to_shareholders_year_on_year': rng.uniform(-10.0, 60.0, len(codes)),
    })
    for fam in ('qarp_cashcow', 'qarp_skip20_qmj', 'qarp_growth_skip20'):
        scores = mod_b._score_from_frames(df, piv, fam)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()

    # Track C v9: treasury_blend / allweather_blend idle cash splitters + sqrt_slot
    p_c = FACTORY_DIR / 'track_c_sector_etf_v9.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v9_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    t_w, g_w, s_w = mod_c._resolve_park_allocation(0.50, 'allweather_blend', True, True, True, True)
    assert abs(t_w - 0.20) < 1e-6 and abs(g_w - 0.10) < 1e-6 and abs(s_w - 0.20) < 1e-6
    assert mod_c._calc_breadth_mult(1, 3, 'sqrt_slot') < 1.0

    # Track D v9: separate rate/credit bond caps & true HRP non-degeneracy
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(
        rng.normal(0.0, vols, size=(60, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )
    p_d = FACTORY_DIR / 'track_d_core_next_v9.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v9_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    w_d, _ = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_d[3] > 2.5 * w_d[0], f'Track D v9 HRP degenerated: {w_d}'
    tw = {'511260.XSHG': 0.36, '511220.XSHG': 0.20, '510300.XSHG': 0.20}
    mod_d._cap_bond_sleeves(tw, max_rate=0.30, max_credit=0.16, max_total=0.38)
    assert tw['511260.XSHG'] + tw['511220.XSHG'] <= 0.38 + 1e-9

    # Track E v8: dual_speed_agree + best_bond_single + true Core/Sector HRP
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v8.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v8_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v8 Core HRP degenerated: {w_e}'
    px_up = pd.Series(100.0 * np.exp(np.cumsum(np.full(260, 0.001))))
    sc_agree, _ = mod_e._calc_trend_score(px_up, [24, 60, 120, 240], 0.12, 'dual_speed_agree')
    sc_cont, _ = mod_e._calc_trend_score(px_up, [24, 60, 120, 240], 0.12, 'continuous_z')
    assert sc_agree >= sc_cont > 0.0


def test_wave10_v10_and_track_e_v9_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(1010)

    # Track A v10: excess_short_bond hurdle drops bonds trailing cash proxy 511880
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v10.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v10_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    dates_a = pd.bdate_range('2023-01-03', periods=200)
    cash_s = pd.Series(100.0 * np.exp(np.cumsum(np.full(200, 0.0002))), index=dates_a)
    weak_bonds = {
        '511260.XSHG': pd.Series(100.0 * np.exp(np.cumsum(np.full(200, 0.00005))), index=dates_a),
        '511090.XSHG': pd.Series(100.0 * np.exp(np.cumsum(np.full(200, -0.0001))), index=dates_a),
    }
    assert mod_a._select_best_bond_from_series(weak_bonds, [24, 60, 120, 240], 60, 'ewma30', 'dual_speed_agree', cash_closes=cash_s, hurdle_mode='excess_short_bond') is None
    strong_bonds = dict(weak_bonds)
    strong_bonds['511220.XSHG'] = pd.Series(100.0 * np.exp(np.cumsum(np.full(200, 0.0005))), index=dates_a)
    assert mod_a._select_best_bond_from_series(strong_bonds, [24, 60, 120, 240], 60, 'ewma30', 'dual_speed_agree', cash_closes=cash_s, hurdle_mode='excess_short_bond') == '511220.XSHG'

    # Track B v10: qarp_cashcow, qarp_div_cf, rev20_lowturn_cashcow
    p_b = FACTORY_DIR / 'track_b_ortho_alpha_v10.py'
    spec_b = importlib.util.spec_from_file_location('track_b_v10_mod', str(p_b))
    mod_b = importlib.util.module_from_spec(spec_b)
    assert spec_b and spec_b.loader
    spec_b.loader.exec_module(mod_b)
    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=160)
    rets_b = rng.normal(0.0005, 0.02, size=(160, len(codes) + 1))
    piv = pd.DataFrame(10.0 * np.exp(np.cumsum(rets_b, axis=0)), index=dates, columns=codes + ['000300.XSHG'])
    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(45, 400, len(codes)),
        'pe_ratio': rng.uniform(8, 32, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'pcf_ratio': rng.uniform(5.0, 30.0, len(codes)),
        'dividend_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(8.0, 25.0, len(codes)),
        'roa': rng.uniform(3.0, 15.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'debt_to_assets': rng.uniform(20.0, 70.0, len(codes)),
    })
    for fam in ('qarp_cashcow', 'qarp_div_cf', 'rev20_lowturn_cashcow'):
        scores = mod_b._score_from_frames(df, piv, fam)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()

    # Track C v10: dynamic 10Y/30Y bond park picks strongest MA60+ trend and returns None in bear
    p_c = FACTORY_DIR / 'track_c_sector_etf_v10.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v10_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    dates_c = pd.bdate_range('2023-01-03', periods=70)
    bmap_c = {
        '511260.XSHG': pd.Series(100.0 * np.exp(np.cumsum(np.full(70, 0.0002))), index=dates_c),
        '511090.XSHG': pd.Series(100.0 * np.exp(np.cumsum(np.full(70, 0.0009))), index=dates_c),
    }
    assert mod_c._pick_bond_park_from_series(bmap_c) == '511090.XSHG'
    bmap_bear = {'511260.XSHG': pd.Series(np.linspace(105.0, 95.0, 70), index=dates_c)}
    assert mod_c._pick_bond_park_from_series(bmap_bear) is None

    # Track D v10: rate_credit_switch switches to 511220 below MA90 + true HRP guard
    p_d = FACTORY_DIR / 'track_d_core_next_v10.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v10_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(
        rng.normal(0.0, vols, size=(60, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )
    w_d, _ = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_d[3] > 2.5 * w_d[0], f'Track D v10 HRP degenerated: {w_d}'
    assert mod_d._select_bond_cands_by_trend(pd.Series(np.linspace(105.0, 95.0, 100)), switch_ma=90)[0] == '511220.XSHG'
    assert mod_d._select_bond_cands_by_trend(pd.Series(np.linspace(95.0, 105.0, 100)), switch_ma=90)[0] == '511260.XSHG'

    # Track E v9: true HRP + Sector lw_ewma20 HRP + allweather_blend idle park
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v9.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v9_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v9 Core HRP degenerated: {w_e}'
    tw, gw, sw = mod_e._resolve_sector_park(0.50, 'allweather_blend', True, True)
    assert abs(tw - 0.20) < 1e-6 and abs(gw - 0.10) < 1e-6 and abs(sw - 0.20) < 1e-6


def test_wave11_v11_and_track_e_v10_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(1111)

    # Track A v11: configurable hurdle_win + multi-bucket cash hurdle gate
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v11.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v11_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    dates_a = pd.bdate_range('2023-01-03', periods=100)
    cash_s = pd.Series(100.0 * np.exp(np.cumsum(np.full(100, 0.0003))), index=dates_a)
    weak_b = pd.Series(100.0 * np.exp(np.cumsum(np.full(100, 0.00005))), index=dates_a)
    strong_b = pd.Series(100.0 * np.exp(np.cumsum(np.full(100, 0.0008))), index=dates_a)
    assert not mod_a._passes_bond_cash_hurdle(weak_b, cash_s, hurdle_win=48)
    assert mod_a._passes_bond_cash_hurdle(strong_b, cash_s, hurdle_win=48)

    # Track B v11: lowbeta_div_fcf scoring + stock-level MA90 gate filtering
    p_b = FACTORY_DIR / 'track_b_ortho_alpha_v11.py'
    spec_b = importlib.util.spec_from_file_location('track_b_v11_mod', str(p_b))
    mod_b = importlib.util.module_from_spec(spec_b)
    assert spec_b and spec_b.loader
    spec_b.loader.exec_module(mod_b)
    codes = [f'{600000 + i:06d}.XSHG' for i in range(40)]
    dates = pd.bdate_range('2023-01-03', periods=160)
    rets_b = rng.normal(0.0005, 0.02, size=(160, len(codes) + 1))
    piv = pd.DataFrame(10.0 * np.exp(np.cumsum(rets_b, axis=0)), index=dates, columns=codes + ['000300.XSHG'])
    df = pd.DataFrame({
        'code': codes,
        'market_cap': rng.uniform(50, 400, len(codes)),
        'pe_ratio': rng.uniform(8, 30, len(codes)),
        'pb_ratio': rng.uniform(1.0, 5.0, len(codes)),
        'pcf_ratio': rng.uniform(5.0, 30.0, len(codes)),
        'dividend_ratio': rng.uniform(1.8, 6.0, len(codes)),
        'turnover_ratio': rng.uniform(0.5, 6.0, len(codes)),
        'roe': rng.uniform(8.0, 25.0, len(codes)),
        'roa': rng.uniform(3.0, 15.0, len(codes)),
        'ocf_to_revenue': rng.uniform(5.0, 30.0, len(codes)),
        'debt_to_assets': rng.uniform(20.0, 65.0, len(codes)),
    })
    for fam in ('qarp_cashcow', 'qarp_div_cf', 'lowbeta_div_fcf'):
        scores = mod_b._score_from_frames(df, piv, fam)
        assert len(scores) >= 20, f'{fam} returned too few scores: {len(scores)}'
        assert np.isfinite(scores.values).all()
    piv_gate = pd.DataFrame({
        'UP.XSHG': np.linspace(10.0, 15.0, 100),
        'DN.XSHG': np.linspace(15.0, 10.0, 100),
    })
    passed, ratio = mod_b._filter_stocks_by_ma_gate(['UP.XSHG', 'DN.XSHG'], piv_gate, gate_mode='ma90', gate_win=90)
    assert passed == ['UP.XSHG'] and abs(ratio - 0.5) < 1e-6

    # Track C v11: MA30 fast exit taper + responsive dyn-bond park
    p_c = FACTORY_DIR / 'track_c_sector_etf_v11.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v11_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    assert mod_c._calc_fast_exit_mult(pd.Series(np.linspace(12.0, 9.0, 40)), fast_ma_win=30) == 0.50
    assert mod_c._calc_fast_exit_mult(pd.Series(np.linspace(9.0, 12.0, 40)), fast_ma_win=30) == 1.0

    # Track D v11: true HRP + non-bond excess reinvestment + crisis corr shield + rate_credit_blend
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(
        rng.normal(0.0, vols, size=(60, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )
    p_d = FACTORY_DIR / 'track_d_core_next_v11.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v11_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    w_d, cov_d = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_d[3] > 2.5 * w_d[0], f'Track D v11 HRP degenerated: {w_d}'
    tw_d = {'510300.XSHG': 0.20, '518880.XSHG': 0.20, '511260.XSHG': 0.30}
    sh_norm = mod_d._reinvest_bond_excess(dict(tw_d), 0.20, reinvest_frac=0.50, corr_triggered=False)
    sh_cris = mod_d._reinvest_bond_excess(dict(tw_d), 0.20, reinvest_frac=0.50, corr_triggered=True)
    assert abs(sh_norm - 0.10) < 1e-6 and abs(sh_cris - 0.20) < 1e-6
    tw_rc = {'511260.XSHG': 0.30}
    mod_d._apply_rate_credit_blend(tw_rc, pd.Series(np.linspace(105.0, 95.0, 100)), switch_ma=90, credit_tradable=True)
    assert abs(tw_rc['511220.XSHG'] - 0.195) < 1e-6 and abs(tw_rc['511260.XSHG'] - 0.105) < 1e-6

    # Track E v10: true Core/Sector HRP + excess_short_bond + allweather_dyn_bond
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v10.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v10_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v10 Core HRP degenerated: {w_e}'
    assert mod_e._select_best_bond_from_series(
        {'511260.XSHG': weak_b, '511220.XSHG': strong_b},
        [24, 60], 30, 'ewma30', 'dual_speed_agree', cash_closes=cash_s, hurdle_mode='excess_short_bond', hurdle_win=48
    ) == '511220.XSHG'
    tw_e, gw_e, sw_e = mod_e._resolve_sector_park(0.50, 'allweather_dyn_bond', True, True)
    assert abs(tw_e - 0.20) < 1e-6 and abs(gw_e - 0.10) < 1e-6 and abs(sw_e - 0.20) < 1e-6


def test_wave12_v12_and_track_e_v11_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(1212)

    # Track A v12: cross-asset cluster slot caps prevent equity/commodity crowding inside top_k=5
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v12.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v12_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    cands = ['510300.XSHG', '510500.XSHG', '510880.XSHG', '515080.XSHG', '511090.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG']
    ranks = {c: 10.0 - i for i, c in enumerate(cands)}
    picked = mod_a._pick_top_k_with_cluster_caps(
        cands, ranks, top_k=5, max_bond_slots=1, max_cn_slots=2, max_comm_slots=2, max_fx_slots=2
    )
    assert len(picked) == 5
    assert len(picked & mod_a.CN_EQUITY_CODES) == 2
    assert len(picked & mod_a.BOND_CODE_SET) == 1
    assert '518880.XSHG' in picked and '513500.XSHG' in picked

    # Track B v12: target_vol_direct avoids double shrinkage vs double_shrink
    p_b = FACTORY_DIR / 'track_b_ortho_alpha_v12.py'
    spec_b = importlib.util.spec_from_file_location('track_b_v12_mod', str(p_b))
    mod_b = importlib.util.module_from_spec(spec_b)
    assert spec_b and spec_b.loader
    spec_b.loader.exec_module(mod_b)
    b_dbl = mod_b._resolve_gated_budget(0.40, 0.60, gate_mode='ma90', budget_mode='double_shrink')
    b_dir = mod_b._resolve_gated_budget(0.40, 0.60, gate_mode='ma90', budget_mode='target_vol_direct')
    assert abs(b_dbl - 0.24) < 1e-9 and abs(b_dir - 0.40) < 1e-9
    assert mod_b._resolve_gated_budget(0.40, 0.0, gate_mode='ma90', budget_mode='target_vol_direct') == 0.0

    # Track C v12: lw_downside20 HRP prefers positive-skew asset over equal-variance negative-skew asset
    p_c = FACTORY_DIR / 'track_c_sector_etf_v12.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v12_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    pos_skew = np.where(np.arange(60) % 10 == 0, 0.04, -0.004)
    neg_skew = -pos_skew
    skew_df = pd.DataFrame({'POS.XSHG': pos_skew, 'NEG.XSHG': neg_skew})
    w_skew = mod_c._solve_sector_hrp_weights(skew_df, hrp_cov_mode='lw_downside20')
    assert w_skew['POS.XSHG'] > w_skew['NEG.XSHG']

    # Track D v12: true HRP is_cov=True + gold/commodity sleeve cap
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(
        rng.normal(0.0, vols, size=(60, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )
    p_d = FACTORY_DIR / 'track_d_core_next_v12.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v12_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    w_d, _ = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_d[3] > 2.5 * w_d[0], f'Track D v12 HRP degenerated: {w_d}'
    tw_gc = {'518880.XSHG': 0.24, '159985.XSHE': 0.14, '510300.XSHG': 0.20}
    freed_gc = mod_d._cap_gold_comm_sleeve(tw_gc, max_gold_comm=0.28)
    assert abs(freed_gc - 0.10) < 1e-6
    assert abs(tw_gc['518880.XSHG'] + tw_gc['159985.XSHE'] - 0.28) < 1e-6

    # Track E v11: true Core HRP + core excess reinvest + fast MA30 taper
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v11.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v11_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets_d, ewma_weight=0.5, ewma_halflife=30.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v11 Core HRP degenerated: {w_e}'
    tw_e = {'510300.XSHG': 0.20, '518880.XSHG': 0.20, '511260.XSHG': 0.30}
    sh_norm = mod_e._reinvest_core_excess(dict(tw_e), 0.20, reinvest_frac=0.50, corr_triggered=False)
    sh_cris = mod_e._reinvest_core_excess(dict(tw_e), 0.20, reinvest_frac=0.50, corr_triggered=True)
    assert abs(sh_norm - 0.10) < 1e-6 and abs(sh_cris - 0.20) < 1e-6
    assert mod_e._calc_fast_exit_mult(pd.Series(np.linspace(12.0, 9.0, 40)), fast_ma_win=30) == 0.50
    assert mod_e._calc_fast_exit_mult(pd.Series(np.linspace(9.0, 12.0, 40)), fast_ma_win=30) == 1.0


def test_wave13_v13_and_track_e_v12_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(1313)

    # Track A v13: fast_break_guard penalizes negative 24d momentum + split EU/JP/CB universe contains 511380/513030/513520
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v13.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v13_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    up_then_dip = pd.Series(np.concatenate([np.linspace(100.0, 140.0, 235), np.linspace(140.0, 130.0, 25)]))
    sc_base, _ = mod_a._calc_trend_score(up_then_dip, [24, 60, 120, 240], 0.14, 'dual_speed_agree', fast_break_guard=False)
    sc_brake, _ = mod_a._calc_trend_score(up_then_dip, [24, 60, 120, 240], 0.14, 'dual_speed_agree', fast_break_guard=True, fast_break_mult=0.35)
    assert sc_base > 0.0 and abs(sc_brake - sc_base * 0.35) < 1e-9
    cb_eu_jp = {c for _, cands in mod_a.UNIVERSE_NON_BOND_SPLIT_CB for c in cands}
    assert {'511380.XSHG', '513030.XSHG', '513520.XSHG'}.issubset(cb_eu_jp)

    # Track C v13: causal vol-shock multiplier compresses acute spikes + excess_sortino prefers positive skew
    p_c = FACTORY_DIR / 'track_c_sector_etf_v13.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v13_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    quiet_r = rng.normal(0.0, 0.008, size=102)
    shock_r = rng.normal(0.0, 0.032, size=20)
    mkt_px = pd.Series(3500.0 * np.exp(np.cumsum(np.concatenate([quiet_r, shock_r]))))
    mult_shock = mod_c._calc_vol_shock_mult(mkt_px, mode='mkt_vol_ratio', thresh=1.35, floor=0.45)
    assert 0.45 <= mult_shock < 0.90
    calm_px = pd.Series(3500.0 * np.exp(np.cumsum(rng.normal(0.0, 0.008, size=125))))
    assert mod_c._calc_vol_shock_mult(calm_px, mode='mkt_vol_ratio', thresh=1.35, floor=0.45) == 1.0

    # Track D v13: true HRP non-degeneracy for both lw_ewma & lw_downside36 + bond-bear detection + crisis vol state
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(
        rng.normal(0.0, vols, size=(72, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )
    p_d = FACTORY_DIR / 'track_d_core_next_v13.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v13_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    for cm in ('lw_ewma', 'lw_downside36'):
        w_d, _ = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.60, ewma_halflife=36.0, cov_mode=cm)
        assert w_d[3] > 2.5 * w_d[0], f'Track D v13 HRP ({cm}) degenerated: {w_d}'
    assert mod_d._is_bond_bear(pd.Series(np.linspace(105.0, 95.0, 95)), switch_ma=90) is True
    assert mod_d._is_bond_bear(pd.Series(np.linspace(95.0, 105.0, 95)), switch_ma=90) is False
    crash_shocks = np.array([-0.045, 0.015, -0.050, 0.010, -0.040, -0.035, 0.020, -0.048, -0.030, -0.042])
    crash_px = pd.Series(3500.0 * np.exp(np.cumsum(np.concatenate([rng.normal(0.0005, 0.008, 112), crash_shocks]))))
    assert mod_d._detect_crisis_vol_state(crash_px, trigger_ratio=1.85, release_ratio=1.35, was_active=False) is True
    assert mod_d._detect_crisis_vol_state(calm_px, trigger_ratio=1.85, release_ratio=1.35, was_active=False) is False

    # Track E v12: true Core HRP + Sector lw_downside20 HRP non-degeneracy & skew preference
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v12.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v12_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets_d, ewma_weight=0.50, ewma_halflife=30.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v12 Core HRP degenerated: {w_e}'
    pos_skew = np.where(np.arange(60) % 10 == 0, 0.04, -0.004)
    neg_skew = -pos_skew
    skew_df = pd.DataFrame({'POS.XSHG': pos_skew, 'NEG.XSHG': neg_skew})
    w_skew = mod_e._solve_sector_hrp_weights(skew_df, hrp_cov_mode='lw_downside20')
    assert w_skew['POS.XSHG'] > w_skew['NEG.XSHG']


def test_wave14_v14_and_track_e_v13_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(1414)

    # Track A v14: hrp_budget HERC allocation + Moskowitz excess_cash trend subtraction + Phase3/split cluster caps
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v14.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v14_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    rets_a = {
        '510300.XSHG': rng.normal(0.0, 0.016, size=60),
        '511260.XSHG': rng.normal(0.0, 0.002, size=60),
        '518880.XSHG': rng.normal(0.0, 0.009, size=60),
    }
    w_herp = mod_a._solve_hrp_budget_weights(rets_a, {'510300.XSHG': 0.8, '511260.XSHG': 0.8, '518880.XSHG': 0.8}, 0.20, 0.26)
    assert w_herp['511260.XSHG'] > w_herp['510300.XSHG']
    px_flat = pd.Series(100.0 * np.exp(np.cumsum(np.full(260, 0.0001))))
    px_cash = pd.Series(100.0 * np.exp(np.cumsum(np.full(260, 0.0002))))
    sc_raw, _ = mod_a._calc_trend_score(px_flat, [24, 60, 120, 240], 0.06, 'dual_speed_agree', cash_closes=px_cash, trend_excess_mode='raw')
    sc_ex, _ = mod_a._calc_trend_score(px_flat, [24, 60, 120, 240], 0.06, 'dual_speed_agree', cash_closes=px_cash, trend_excess_mode='excess_cash')
    assert sc_raw > 0.0 and sc_ex == 0.0

    # Track C v14: asymmetric downside_vol_ratio ignores positive rally spikes & catches crash vol spikes
    p_c = FACTORY_DIR / 'track_c_sector_etf_v14.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v14_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    quiet = rng.normal(0.0, 0.008, size=102)
    upside_rally = np.array([0.04, 0.03, 0.035, 0.025, 0.02] * 4)
    downside_crash = -upside_rally
    px_rally = pd.Series(3500.0 * np.exp(np.cumsum(np.concatenate([quiet, upside_rally]))))
    px_crash = pd.Series(3500.0 * np.exp(np.cumsum(np.concatenate([quiet, downside_crash]))))
    assert mod_c._calc_vol_shock_mult(px_rally, mode='downside_vol_ratio', thresh=1.20, floor=0.45) == 1.0
    assert mod_c._calc_vol_shock_mult(px_crash, mode='downside_vol_ratio', thresh=1.20, floor=0.45) < 0.70
    assert {'512890.XSHG', '588000.XSHG', '513530.XSHG', '562500.XSHG'}.issubset(set(mod_c.SECTOR_POOL_PANORAMIC_EXTRA))

    # Track D v14: true HRP + hrp_cvar_tilt non-degeneracy + confirmed_ma120 bond-bear filter
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(
        rng.normal(0.0, vols, size=(72, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )
    p_d = FACTORY_DIR / 'track_d_core_next_v14.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v14_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    for am in ('hrp', 'hrp_cvar_tilt'):
        w_d, _ = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.60, ewma_halflife=36.0, alloc_mode=am)
        assert w_d[3] > 2.5 * w_d[0], f'Track D v14 HRP ({am}) degenerated: {w_d}'
    assert mod_d._is_confirmed_bond_bear(pd.Series(np.linspace(105.0, 95.0, 125)), switch_ma=120, r60_thresh=-0.005) is True
    assert mod_d._is_confirmed_bond_bear(pd.Series(np.linspace(95.0, 105.0, 125)), switch_ma=120, r60_thresh=-0.005) is False

    # Track E v13: true Core HRP + Sector lw_downside20 HRP non-degeneracy
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v13.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v13_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets_d, ewma_weight=0.60, ewma_halflife=36.0)
    assert w_e[3] > 2.5 * w_e[0], f'Track E v13 Core HRP degenerated: {w_e}'
    pos_skew = np.where(np.arange(60) % 10 == 0, 0.04, -0.004)
    skew_df = pd.DataFrame({'POS.XSHG': pos_skew, 'NEG.XSHG': -pos_skew})
    w_skew = mod_e._solve_sector_hrp_weights(skew_df, hrp_cov_mode='lw_downside20')
    assert w_skew['POS.XSHG'] > w_skew['NEG.XSHG']


def test_wave15_v15_and_track_e_v14_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(1515)

    # Track A v15: causal turnover crowding taper penalizes 5x turnover surge & Phase3 REIT universe defined
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v15.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v15_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    dates_a = pd.bdate_range('2022-01-03', periods=280)
    m_steady = pd.Series(rng.uniform(1e8, 1.2e8, size=280), index=dates_a)
    m_surge = pd.Series(np.concatenate([rng.uniform(1e8, 1.2e8, size=250), np.full(30, 6e8)]), index=dates_a)
    mults_a = mod_a._compute_causal_crowding_mults({'A.XSHG': m_steady, 'B.XSHG': m_surge}, hist_win=252, min_periods=60, pct_thresh=90.0, penalty=0.60)
    assert mults_a['A.XSHG'] == 1.0 and abs(mults_a['B.XSHG'] - 0.60) < 1e-9
    p3_codes = {c for _, cands in mod_a.UNIVERSE_NON_BOND_PHASE3_REIT for c in cands}
    assert {'508056.XSHG', '180101.XSHE', '164824.XSHE', '501018.XSHG'}.issubset(p3_codes)

    # Track C v15: causal crowding flags + absorption brake triggers when crisis correlation spikes
    p_c = FACTORY_DIR / 'track_c_sector_etf_v15.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v15_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    flags_c = mod_c._compute_sector_crowding_flags({'A.XSHG': m_steady, 'B.XSHG': m_surge}, hist_win=252, min_periods=60, pct_thresh=90.0)
    assert 'B.XSHG' in flags_c and 'A.XSHG' not in flags_c
    n_c = 340
    dates_c = pd.bdate_range('2022-01-03', periods=n_c)
    r_c = rng.normal(0.0002, 0.01, size=(n_c, 3))
    sh_c = rng.normal(-0.002, 0.025, size=65)
    r_c[-65:, :] = sh_c[:, None] + rng.normal(0.0, 0.002, size=(65, 3))
    px_c_map = {
        f'S{i}.XSHG': pd.Series(100.0 * np.exp(np.cumsum(r_c[:, i])), index=dates_c)
        for i in range(3)
    }
    assert mod_c._compute_sector_absorption_mult(px_c_map, corr_win=60, z_win=252, z_thresh=1.50, corr_thresh=0.70, cap_mult=0.75) == 0.75

    # Track D v15: true HRP + absorption spike detector
    p_d = FACTORY_DIR / 'track_d_core_next_v15.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v15_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(
        rng.normal(0.0, vols, size=(72, 6)),
        columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'],
    )
    w_d, _ = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.60, ewma_halflife=36.0, alloc_mode='hrp_cvar_tilt')
    assert w_d[3] > 2.5 * w_d[0], f'Track D v15 HRP degenerated: {w_d}'
    shock_df = pd.DataFrame(r_c, index=dates_c, columns=['510300.XSHG', '510500.XSHG', '513500.XSHG'])
    trig_d, ar_d, z_d = mod_d._check_absorption_spike(shock_df, corr_win=60, z_win=252, z_thresh=1.40, ar_floor=0.60, ar_hard_floor=0.78)
    assert trig_d is True and ar_d > 0.85 and z_d >= 1.40

    # Track E v14: Core/TSMOM HRP non-degeneracy + cross-leg cluster caps
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v14.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v14_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets_d, ewma_weight=0.60, ewma_halflife=36.0, alloc_mode='hrp_cvar_tilt')
    assert w_e[3] > 2.5 * w_e[0], f'Track E v14 Core HRP degenerated: {w_e}'
    w_ts = mod_e._solve_tsmom_hrp_weights(
        {c: rets_d[c].values for c in ('510300.XSHG', '511260.XSHG', '518880.XSHG')},
        {'510300.XSHG': 0.8, '511260.XSHG': 0.8, '518880.XSHG': 0.8},
        0.20,
        0.26,
    )
    assert w_ts['511260.XSHG'] > w_ts['510300.XSHG']


def test_wave16_v16_and_track_e_v15_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(1616)
    dates = pd.bdate_range('2022-01-03', periods=280)
    m_steady = pd.Series(rng.uniform(1e8, 1.1e8, size=280), index=dates)
    m_surge = pd.Series(np.concatenate([rng.uniform(1e8, 1.1e8, size=250), np.full(30, 8e8)]), index=dates)

    # Track A v16: linear_taper smoothly tapers surging asset and warehouse global universe includes 513080/513530
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v16.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v16_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    mults_a = mod_a._compute_causal_crowding_mults({'A.XSHG': m_steady, 'B.XSHG': m_surge}, mode='linear_taper', hist_win=252, min_periods=60, lo_pct=80.0, hi_pct=100.0, penalty=0.55)
    assert mults_a['A.XSHG'] > mults_a['B.XSHG'] and abs(mults_a['B.XSHG'] - 0.55) < 0.08
    wg_codes = {c for _, cands in mod_a.UNIVERSE_NON_BOND_WAREHOUSE_GLOBAL for c in cands}
    assert {'513080.XSHG', '513530.XSHG', '508056.XSHG'}.issubset(wg_codes)

    # Track C v16: linear_taper returns smooth multipliers and ortho_hk pool excludes 562500/588000
    p_c = FACTORY_DIR / 'track_c_sector_etf_v16.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v16_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    sc_m, wt_m = mod_c._compute_sector_crowding_mults({'A.XSHG': m_steady, 'B.XSHG': m_surge}, mode='linear_taper', hist_win=252, min_periods=60, lo_pct=80.0, hi_pct=100.0, score_floor=0.55, wt_floor=0.60)
    assert sc_m['B.XSHG'] < 0.65 and wt_m['B.XSHG'] < 0.70 and sc_m['A.XSHG'] > sc_m['B.XSHG']
    assert '562500.XSHG' not in mod_c.SECTOR_POOL_ORTHO_HK and '513530.XSHG' in mod_c.SECTOR_POOL_ORTHO_HK

    # Track D v16: hrp_cvar_ulcer_tilt & soft OR-gate absorption trim
    p_d = FACTORY_DIR / 'track_d_core_next_v16.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v16_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(rng.normal(0.0, vols, size=(86, 6)), columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'])
    w_d, _ = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.60, ewma_halflife=36.0, alloc_mode='hrp_cvar_ulcer_tilt', cvar_tilt_alpha=0.45)
    assert w_d[3] > 2.5 * w_d[0]

    # Track E v15: inv_corr_ar_tilt shifts weight toward less-correlated leg
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v15.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v15_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    d_leg = pd.bdate_range('2023-01-03', periods=80)
    f_common = rng.normal(0.0, 0.01, size=80)
    recs = [
        (dt_i, f_common[i] + rng.normal(0, 0.002), rng.normal(0, 0.008), f_common[i] + rng.normal(0, 0.002))
        for i, dt_i in enumerate(d_leg)
    ]
    wc, wt, ws = mod_e._compute_dynamic_leg_weights((0.35, 0.40, 0.25), recs, corr_win=60, mode='inv_corr_ar_tilt', strength=0.35, max_shift=0.10)
    assert abs(wc + wt + ws - 1.0) < 1e-9 and wt > 0.40


def test_wave17_v17_and_track_e_v16_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(1717)

    # Track A v17: clean REIT+India+HKDiv universe keeps 164824/508056/513690 and drops 501018/161226 crude/silver noise
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v17.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v17_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    clean_a = {c for _, cands in mod_a.UNIVERSE_NON_BOND_REIT_INDIA_CLEAN for c in cands}
    assert {'164824.XSHE', '508056.XSHG', '513690.XSHG'}.issubset(clean_a)
    assert '501018.XSHG' not in clean_a and '161226.XSHE' not in clean_a

    # Track C v17: clean div+REIT pool drops 513180/513050 & OR-gate absorption triggers on sustained high AR
    p_c = FACTORY_DIR / 'track_c_sector_etf_v17.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v17_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    assert '513180.XSHG' not in mod_c.SECTOR_POOL_DIV_REIT_CLEAN and '508056.XSHG' in mod_c.SECTOR_POOL_DIV_REIT_CLEAN
    n_c = 340
    dates_c = pd.bdate_range('2022-01-03', periods=n_c)
    common = rng.normal(0.0, 0.015, size=n_c)
    px_c = {
        f'S{i}.XSHG': pd.Series(100.0 * np.exp(np.cumsum(common + rng.normal(0.0, 0.002, size=n_c))), index=dates_c)
        for i in range(3)
    }
    assert mod_c._compute_sector_absorption_mult(px_c, corr_win=60, z_win=252, z_thresh=9.0, level_thresh=0.80, corr_thresh=0.72, cap_mult=0.75) == 0.75

    # Track D v17: Phase 3 bond ladder codes covered by bond sleeve caps & hrp_cvar_ulcer_tilt non-degenerate
    p_d = FACTORY_DIR / 'track_d_core_next_v17.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v17_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    assert {'511270.XSHG', '511060.XSHG', '511130.XSHG'}.issubset(mod_d.RATE_LONG_BOND_CODES)
    assert '511030.XSHG' in mod_d.CREDIT_BOND_CODES
    vols = np.array([0.22, 0.20, 0.15, 0.03, 0.12, 0.17]) / np.sqrt(252.0)
    rets_d = pd.DataFrame(rng.normal(0.0, vols, size=(86, 6)), columns=['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '518880.XSHG', '513500.XSHG'])
    w_d, _ = mod_d._compute_core_weights_from_rets(rets_d, ewma_weight=0.60, ewma_halflife=36.0, alloc_mode='hrp_cvar_ulcer_tilt', cvar_tilt_alpha=0.45)
    assert w_d[3] > 2.5 * w_d[0]

    # Track E v16: Core soft absorption trim triggers under sustained crowding & dual-tail HRP non-degenerate
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v16.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v16_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    w_e = mod_e._solve_core_hrp_from_rets(rets_d, ewma_weight=0.60, ewma_halflife=36.0, alloc_mode='hrp_cvar_ulcer_tilt', cvar_tilt_alpha=0.45)
    assert w_e[3] > 2.5 * w_e[0]
    shock_df = pd.DataFrame(
        {f'A{i}.XSHG': common + rng.normal(0.0, 0.002, size=n_c) for i in range(4)},
        index=dates_c,
    )
    trim_e, ar_e, _ = mod_e._compute_core_soft_absorption_trim(shock_df, corr_win=60, z_win=252, z_thresh=9.0, soft_floor=0.74, hard_floor=0.85)
    assert ar_e >= 0.85 and trim_e >= 0.30


def test_wave18_redteam_charter7_guards():
    import datetime
    import importlib.util

    # Track E v17: portfolio-level single-ETF hard cap parks excess into shield & preserves shield/cash exemption
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v17.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v17_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    assert abs(mod_e.LOT_BUFFER - 1.02) < 1e-9

    class _Unit:
        paused = False
        last_price = 100.0

    cur = {c: _Unit() for c in ('518880.XSHG', '511260.XSHG', '511360.XSHG', '511880.XSHG')}
    raw_comb = {'518880.XSHG': 0.36, '511260.XSHG': 0.32, '511360.XSHG': 0.30}
    capped = mod_e._apply_portfolio_single_cap(raw_comb, cur, max_single_etf=0.28)
    assert abs(capped['518880.XSHG'] - 0.28) < 1e-9
    assert abs(capped['511260.XSHG'] - 0.28) < 1e-9
    assert abs(capped['511360.XSHG'] - 0.42) < 1e-9
    assert abs(sum(capped.values()) - sum(raw_comb.values())) < 1e-9

    # Exact T-2 trade-date resolution helper falls back cleanly without raising
    t2 = mod_e._resolve_t2_trade_date(datetime.date(2025, 1, 10))
    assert t2 < datetime.date(2025, 1, 10)

    # Track D v18: unified LOT_BUFFER and exact T-2 helper present
    p_d = FACTORY_DIR / 'track_d_core_next_v18.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v18_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    assert abs(mod_d.LOT_BUFFER - 1.02) < 1e-9
    assert callable(mod_d.rebalance_core_v18)
    assert mod_d._resolve_t2_trade_date(datetime.date(2025, 1, 10)) < datetime.date(2025, 1, 10)


def test_wave19_v18_guards():
    import datetime
    import importlib.util

    # Track A v18: LOT_BUFFER=1.02 & exact T-2 date resolution helper
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v18.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v18_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    assert abs(mod_a.LOT_BUFFER - 1.02) < 1e-9
    assert mod_a._resolve_t2_trade_date(datetime.date(2025, 1, 10)) < datetime.date(2025, 1, 10)

    # Track C v18: REIT+FCF-only pool drops HK dividend QDII while keeping 508056/180101/159201 & PREMIUM_GUARD covers 513530/513690
    p_c = FACTORY_DIR / 'track_c_sector_etf_v18.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v18_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    assert abs(mod_c.LOT_BUFFER - 1.02) < 1e-9
    assert {'508056.XSHG', '180101.XSHE', '159201.XSHE'}.issubset(set(mod_c.SECTOR_POOL_REIT_FCF_ONLY))
    assert '513530.XSHG' not in mod_c.SECTOR_POOL_REIT_FCF_ONLY
    assert {'513530.XSHG', '513690.XSHG'}.issubset(mod_c.PREMIUM_GUARD_CODES)

    # Track E v18: clean4 bond pool isolation & portfolio single-ETF hard cap
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v18.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v18_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    assert len(mod_e.BOND_CANDIDATES_CLEAN4) == 4
    assert len(mod_e.BOND_CANDIDATES_LADDER8) == 8

    class _Unit:
        paused = False
        last_price = 100.0

    cur = {c: _Unit() for c in ('518880.XSHG', '511260.XSHG', '511360.XSHG', '511880.XSHG')}
    capped = mod_e._apply_portfolio_single_cap({'518880.XSHG': 0.34, '511360.XSHG': 0.20}, cur, max_single_etf=0.28)
    assert abs(capped['518880.XSHG'] - 0.28) < 1e-9
    assert abs(capped['511360.XSHG'] - 0.26) < 1e-9


def test_wave20_v19_guards():
    import importlib.util

    # Track A v19: Phase 3 global energy/silver/EM universe & QDII slot classification
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v19.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v19_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    a_codes = {c for _, cs in mod_a.UNIVERSE_NON_BOND_PHASE3_EM_ENERGY for c in cs}
    assert {'159518.XSHE', '501018.XSHG', '161226.XSHE', '513730.XSHG', '520830.XSHG', '513880.XSHG'}.issubset(a_codes)
    assert '513880.XSHG' in mod_a.FX_QDII_CODES
    assert '161129.XSHE' in mod_a.COMM_GOLD_CODES

    # Track C v19: Phase 3 EM/energy pool & complete T-2 cross-tz QDII premium coverage
    p_c = FACTORY_DIR / 'track_c_sector_etf_v19.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v19_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    em_set = set(mod_c.SECTOR_POOL_EM_ENERGY)
    assert {'164824.XSHE', '513880.XSHG', '159509.XSHE', '159518.XSHE', '161226.XSHE', '501018.XSHG'}.issubset(em_set)
    assert em_set.issubset(mod_c.PREMIUM_GUARD_CODES)
    for c in em_set:
        assert c.startswith(mod_c.CROSS_TZ_QDII_PREFIXES), f'{c} missing T-2 prefix guard'

    # Track D v19: causal turnover crowding monitor + unified LOT_BUFFER
    p_d = FACTORY_DIR / 'track_d_core_next_v19.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v19_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    assert abs(mod_d.LOT_BUFFER - 1.02) < 1e-9
    assert callable(mod_d.rebalance_core_v19)
    assert callable(mod_d.compute_turnover_crowding_pct)

    # Track E v19: Phase 3 EM/energy coverage, T-2 guard completeness, and portfolio single-ETF cap
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v19.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v19_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    assert {'513690.XSHG', '513880.XSHG', '159509.XSHE', '159518.XSHE', '164824.XSHE'}.issubset(mod_e.PREMIUM_GUARD_CODES)

    class _Unit:
        paused = False
        last_price = 100.0

    cur = {c: _Unit() for c in ('518880.XSHG', '511260.XSHG', '511360.XSHG', '511880.XSHG')}
    capped = mod_e._apply_portfolio_single_cap({'518880.XSHG': 0.35, '511360.XSHG': 0.15}, cur, max_single_etf=0.28)
    assert abs(capped['518880.XSHG'] - 0.28) < 1e-9
    assert abs(capped['511360.XSHG'] - 0.22) < 1e-9


def test_wave21_v20_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(2121)

    # Track A v20: clean Phase 3 universe excludes noisy crude/silver LOFs & soft_taper interpolates smoothly
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v20.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v20_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    clean_a = {c for _, cs in mod_a.UNIVERSE_NON_BOND_PHASE3_CLEAN for c in cs}
    assert {'159518.XSHE', '513730.XSHG', '520830.XSHG', '513880.XSHG'}.issubset(clean_a)
    assert '501018.XSHG' not in clean_a and '161226.XSHE' not in clean_a
    n_d = 340
    dates_a = pd.bdate_range('2022-01-03', periods=n_d)
    common = rng.normal(0.0, 0.012, size=n_d)
    hist_a = {f'A{i}.XSHG': pd.Series(100.0 * np.exp(np.cumsum(common + rng.normal(0.0, 0.002, size=n_d))), index=dates_a) for i in range(4)}
    sc_soft, ar_a, _ = mod_a._compute_causal_absorption_scale(hist_a, mode='soft_taper', ar_soft_lo=0.66, hard_ar=0.78, vol_scale=0.78)
    assert ar_a > 0.78 and abs(sc_soft - 0.78) < 1e-9

    # Track C v20: clean EM pool excludes 501018/161226 & retains T-2 premium coverage
    p_c = FACTORY_DIR / 'track_c_sector_etf_v20.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v20_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    em_c = set(mod_c.SECTOR_POOL_EM_CLEAN)
    assert em_c == {'164824.XSHE', '513880.XSHG', '159509.XSHE', '159518.XSHE'}
    assert em_c.issubset(mod_c.PREMIUM_GUARD_CODES)

    # Track D v20: extended Phase 3 T-2 guard & callable rebalance_core_v20
    p_d = FACTORY_DIR / 'track_d_core_next_v20.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v20_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    assert {'513880.XSHG', '159518.XSHE'}.issubset(mod_d.PREMIUM_GUARD_CODES)
    assert '159518' in mod_d.CROSS_TZ_QDII_PREFIXES
    assert callable(mod_d.rebalance_core_v20)

    # Track E v20: TSMOM_BUCKETS_PHASE3_CLEAN + Nikkei cluster + ar_defensive_shift shifts Sector -> Core
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v20.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v20_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    assert '513880.XSHG' in mod_e.FX_QDII_CODES
    clean_e = {c for _, cs in mod_e.TSMOM_BUCKETS_PHASE3_CLEAN for c in cs}
    assert {'159518.XSHE', '513730.XSHG', '520830.XSHG', '513880.XSHG'}.issubset(clean_e)
    assert '501018.XSHG' not in clean_e and '161226.XSHE' not in clean_e

    class _G:
        leg_ar_z_win = 252
        leg_corr_thresh = 0.65
        leg_ar_z_thresh = 1.35
        leg_ar_level_thresh = 0.85

    mod_e.g = _G()
    recs = [(dt, float(c + rng.normal(0.0, 0.001)), float(c + rng.normal(0.0, 0.001)), float(c + rng.normal(0.0, 0.001))) for dt, c in zip(dates_a[:90], common[:90])]
    wc, wt, ws = mod_e._compute_dynamic_leg_weights((0.35, 0.40, 0.25), recs, corr_win=60, mode='ar_defensive_shift', max_shift=0.07)
    assert abs(wc - 0.42) < 1e-9 and abs(wt - 0.40) < 1e-9 and abs(ws - 0.18) < 1e-9


def test_wave22_v21_guards():
    import importlib.util

    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v21.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v21_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)

    em_clean = set(mod_e.SECTOR_POOL_EM_CLEAN)
    assert em_clean == {'164824.XSHE', '513880.XSHG', '159509.XSHE', '159518.XSHE'}
    assert em_clean.issubset(mod_e.PREMIUM_GUARD_CODES)
    for c in em_clean:
        assert c.startswith(mod_e.CROSS_TZ_QDII_PREFIXES), f'{c} missing T-2 prefix guard'

    prev = {'510880.XSHG': 0.30, '512890.XSHG': 0.28, '511260.XSHG': 0.40}
    nxt = {'510880.XSHG': 0.34, '515100.XSHG': 0.24, '511260.XSHG': 0.38}
    out = mod_e._apply_sector_rebal_band(prev, nxt, band=0.08)
    assert '512890.XSHG' not in out  # exited tw=0 drops immediately without band delay
    assert abs(out['510880.XSHG'] - 0.30) < 1e-9  # |0.34 - 0.30| <= 0.08 holds previous weight
    assert abs(out['515100.XSHG'] - 0.24) < 1e-9  # new entry adopts target weight immediately
    assert abs(out['511260.XSHG'] - 0.40) < 1e-9  # |0.38 - 0.40| <= 0.08 holds previous weight


def test_wave24_v22_v23_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(2424)

    # Track A v22: UNIVERSE_NON_BOND_PHASE3_EM_SPLIT cleanly separates 513730 & 520830 without 517520
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v22.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v22_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    split_names = {b for b, _ in mod_a.UNIVERSE_NON_BOND_PHASE3_EM_SPLIT}
    split_codes = {c for _, cs in mod_a.UNIVERSE_NON_BOND_PHASE3_EM_SPLIT for c in cs}
    assert {'东盟科技', '沙特QDII', '标普油气', '亚太日经'}.issubset(split_names)
    assert '517520.XSHG' not in split_codes
    assert len(mod_a.BOND_CANDIDATES_BASE9) == 9

    # Track D v22: un-truncated AR computation retains full history even when a new Phase 3 ETF has leading NaNs
    p_d = FACTORY_DIR / 'track_d_core_next_v22.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v22_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    n_d = 340
    dates_d = pd.bdate_range('2022-01-03', periods=n_d)
    common = rng.normal(0.0, 0.01, size=n_d)
    rets_d = pd.DataFrame({
        '510300.XSHG': common + rng.normal(0.0, 0.002, size=n_d),
        '510500.XSHG': common + rng.normal(0.0, 0.002, size=n_d),
        '513500.XSHG': common + rng.normal(0.0, 0.002, size=n_d),
        '159518.XSHE': np.concatenate([np.full(260, np.nan), common[260:] + rng.normal(0.0, 0.003, size=80)]),
    }, index=dates_d)
    trim_d, ar_d, _ = mod_d._compute_soft_absorption_trim(rets_d, corr_win=60, z_win=252, soft_floor=0.74, hard_floor=0.85)
    assert ar_d > 0.85 and trim_d >= 0.34

    # Track E v23: _calc_sector_absorption_mult smoothly scales down high-correlation sector regimes
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v23.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v23_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    closes_e = {
        f'S{i}.XSHG': pd.Series(100.0 * np.exp(np.cumsum(common + rng.normal(0.0, 0.002, size=n_d))), index=dates_d)
        for i in range(4)
    }
    mult_e = mod_e._calc_sector_absorption_mult(closes_e, corr_win=60, z_win=252, mode='soft_taper', cap_mult=0.75)
    assert 0.749 <= mult_e <= 0.76


def test_wave25_v22_v23_v24_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(2525)

    # Track C v22: SECTOR_POOL_EM_SPLIT adds 513730/520830 without 517520 noise
    p_c = FACTORY_DIR / 'track_c_sector_etf_v22.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v22_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    assert {'513730.XSHG', '520830.XSHG'}.issubset(set(mod_c.SECTOR_POOL_EM_SPLIT))
    assert '517520.XSHG' not in set(mod_c.SECTOR_POOL_EM_SPLIT)

    # Track D v23: corr_gate prevents false-alarm Z-score trim when pairwise corr is low
    p_d = FACTORY_DIR / 'track_d_core_next_v23.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v23_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    n_d = 340
    dates_d = pd.bdate_range('2022-01-03', periods=n_d)
    indep = pd.DataFrame({
        f'A{i}.XSHG': rng.normal(0.0, 0.01, size=n_d) for i in range(4)
    }, index=dates_d)
    # Force low pairwise correlation at the end while checking corr_gate=0.35 blocks Z-score trim
    trim_gated, _, _ = mod_d._compute_soft_absorption_trim(
        indep, corr_win=60, z_win=252, z_thresh=-10.0, soft_floor=0.99, hard_floor=0.999, corr_gate=0.35
    )
    assert trim_gated == 0.0

    # Track E v24: TSMOM_BUCKETS_PHASE3_EM_SPLIT + SECTOR_POOL_EM_SPLIT + risk_on soft_taper
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v24.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v24_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    em_split_codes = {c for _, cs in mod_e.TSMOM_BUCKETS_PHASE3_EM_SPLIT for c in cs}
    assert {'513730.XSHG', '520830.XSHG', '159518.XSHE', '513880.XSHG'}.issubset(em_split_codes)
    assert '517520.XSHG' not in em_split_codes
    assert {'513730.XSHG', '520830.XSHG'}.issubset(set(mod_e.SECTOR_POOL_EM_SPLIT))
    common = rng.normal(0.0, 0.01, size=n_d)
    hist_e = {
        '511260.XSHG': pd.Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.002, size=n_d))), index=dates_d),
        '510300.XSHG': pd.Series(100.0 * np.exp(np.cumsum(common + rng.normal(0.0, 0.002, size=n_d))), index=dates_d),
        '510500.XSHG': pd.Series(100.0 * np.exp(np.cumsum(common + rng.normal(0.0, 0.002, size=n_d))), index=dates_d),
        '513500.XSHG': pd.Series(100.0 * np.exp(np.cumsum(common + rng.normal(0.0, 0.002, size=n_d))), index=dates_d),
    }
    sc_e, ar_e, _ = mod_e._compute_tsmom_causal_absorption_scale(
        hist_e, corr_win=60, z_win=252, hard_ar=0.64, ar_soft_lo=0.46, vol_scale=0.78, mode='soft_taper', ar_subset='risk_on'
    )
    assert ar_e > 0.80 and 0.77 <= sc_e <= 0.79


def test_wave26_v24_v25_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(2626)
    n_d = 340
    dates_d = pd.bdate_range('2022-01-03', periods=n_d)
    common = rng.normal(0.0, 0.012, size=n_d)
    rets_mix = pd.DataFrame({
        '510300.XSHG': common + rng.normal(0.0, 0.002, size=n_d),
        '510500.XSHG': common + rng.normal(0.0, 0.002, size=n_d),
        '513500.XSHG': common + rng.normal(0.0, 0.002, size=n_d),
        '511260.XSHG': -0.8 * common + rng.normal(0.0, 0.001, size=n_d),
        '511090.XSHG': -0.8 * common + rng.normal(0.0, 0.001, size=n_d),
        '518880.XSHG': -0.7 * common + rng.normal(0.0, 0.002, size=n_d),
    }, index=dates_d)

    p_d = FACTORY_DIR / 'track_d_core_next_v24.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v24_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    trim_all, _, _ = mod_d._compute_soft_absorption_trim(
        rets_mix, corr_win=60, z_win=252, z_thresh=-10.0, soft_floor=0.99, hard_floor=0.999, corr_gate=0.35, ar_subset='all'
    )
    trim_ro, ar_ro, _ = mod_d._compute_soft_absorption_trim(
        rets_mix, corr_win=60, z_win=252, z_thresh=-10.0, soft_floor=0.99, hard_floor=0.999, corr_gate=0.35, ar_subset='risk_on'
    )
    assert trim_all == 0.0
    assert ar_ro > 0.85 and trim_ro >= 0.25

    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v25.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v25_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    assert '511580.XSHG' in mod_e.RATE_BOND_CODES
    em_en_codes = {c for _, cs in mod_e.TSMOM_BUCKETS_PHASE3_EM_ENERGY for c in cs}
    assert {'501018.XSHG', '161129.XSHE', '161226.XSHE'}.issubset(em_en_codes)
    trim_e_all, _, _ = mod_e._compute_core_soft_absorption_trim(
        rets_mix, corr_win=60, z_win=252, z_thresh=-10.0, soft_floor=0.99, hard_floor=0.999, corr_gate=0.35, ar_subset='all'
    )
    trim_e_ro, ar_e_ro, _ = mod_e._compute_core_soft_absorption_trim(
        rets_mix, corr_win=60, z_win=252, z_thresh=-10.0, soft_floor=0.99, hard_floor=0.999, corr_gate=0.35, ar_subset='risk_on'
    )
    assert trim_e_all == 0.0
    assert ar_e_ro > 0.85 and trim_e_ro >= 0.25


def test_wave27_v23_v26_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    # Smooth continuous positive drift has negative ID (mult > 1.0), choppy spike has positive ID (mult < 1.0)
    smooth = pd.Series([0.002] * 45 + [-0.0005] * 15)
    choppy = pd.Series([-0.0015] * 48 + [0.015] * 12)

    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v23.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v23_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    m_smooth_a = mod_a._calc_info_discreteness_mult(smooth, win=60, strength=0.35)
    m_choppy_a = mod_a._calc_info_discreteness_mult(choppy, win=60, strength=0.35)
    assert m_smooth_a > 1.0 > m_choppy_a
    split_en_a = {c for _, cs in mod_a.UNIVERSE_NON_BOND_PHASE3_EM_SPLIT_ENERGY for c in cs}
    assert {'513730.XSHG', '520830.XSHG', '501018.XSHG', '161129.XSHE', '161226.XSHE'}.issubset(split_en_a)
    assert '517520.XSHG' not in split_en_a

    p_c = FACTORY_DIR / 'track_c_sector_etf_v23.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v23_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    assert mod_c._calc_info_discreteness_mult(smooth, win=60, strength=0.35) > 1.0 > mod_c._calc_info_discreteness_mult(choppy, win=60, strength=0.35)

    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v26.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v26_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    assert mod_e._calc_info_discreteness_mult(smooth, win=60, strength=0.35) > 1.0 > mod_e._calc_info_discreteness_mult(choppy, win=60, strength=0.35)
    split_en_e = {c for _, cs in mod_e.TSMOM_BUCKETS_PHASE3_EM_SPLIT_ENERGY for c in cs}
    assert {'513730.XSHG', '520830.XSHG', '501018.XSHG', '161129.XSHE', '161226.XSHE'}.issubset(split_en_e)
    assert '517520.XSHG' not in split_en_e


def test_wave28_v24_v25_v27_guards():
    import importlib.util
    import types
    import numpy as np
    import pandas as pd

    # 1. Track C v24: hrp_cvar_tilt shifts weight toward lower left-tail CVaR asset
    p_c = FACTORY_DIR / 'track_c_sector_etf_v24.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v24_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)

    rng = np.random.default_rng(7)
    steady = rng.normal(0.0005, 0.006, 60)
    fat_tail = np.concatenate([rng.normal(0.001, 0.006, 56), np.array([-0.045, -0.040, -0.038, -0.035])])
    rdf = pd.DataFrame({'A_STEADY': steady, 'B_FAT': fat_tail})
    w_hrp = mod_c._solve_sector_hrp_weights(rdf, hrp_cov_mode='lw_downside20', alloc_mode='hrp')
    w_cvar = mod_c._solve_sector_hrp_weights(rdf, hrp_cov_mode='lw_downside20', alloc_mode='hrp_cvar_tilt')
    assert w_cvar['A_STEADY'] > w_hrp['A_STEADY']
    assert abs(sum(w_cvar.values()) - 1.0) < 1e-9

    # 2. Track D v25: rate_cdb_unified switch exists & keeps RATE_LONG_BOND_CODES aligned
    p_d = FACTORY_DIR / 'track_d_core_next_v25.py'
    spec_d = importlib.util.spec_from_file_location('track_d_v25_mod', str(p_d))
    mod_d = importlib.util.module_from_spec(spec_d)
    assert spec_d and spec_d.loader
    spec_d.loader.exec_module(mod_d)
    assert {'511580.XSHG', '159649.XSHE', '511020.XSHG'}.issubset(mod_d.RATE_LONG_BOND_CODES)
    assert 'rate_cdb_unified' in p_d.read_text(encoding='utf-8')

    # 3. Track E v27: inv_corr_ar_combo tilts cleanly on calm regime and shifts Sector -> Core under AR spike
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v27.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v27_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    mod_e.g = types.SimpleNamespace(leg_ar_z_win=252, leg_corr_thresh=0.65, leg_ar_z_thresh=1.20, leg_ar_level_thresh=0.85)

    dates = pd.bdate_range('2020-01-02', periods=330)
    # Build calm uncorrelated prefix then extreme spike in last 60 days
    r_c = np.concatenate([rng.normal(0.0003, 0.003, 270), np.linspace(-0.02, 0.02, 60) * 0.4 + rng.normal(0, 0.001, 60)])
    r_t = np.concatenate([rng.normal(0.0004, 0.004, 270), np.linspace(-0.02, 0.02, 60) * 0.5 + rng.normal(0, 0.001, 60)])
    r_s = np.concatenate([rng.normal(0.0005, 0.010, 270), np.linspace(-0.02, 0.02, 60) * 1.2 + rng.normal(0, 0.001, 60)])
    recs = [(d.strftime('%Y-%m-%d'), float(c), float(t), float(s)) for d, c, t, s in zip(dates, r_c, r_t, r_s)]
    wt_inv = mod_e._compute_dynamic_leg_weights((0.35, 0.40, 0.25), recs, corr_win=60, mode='inv_corr_ar_tilt', strength=0.35, max_shift=0.10)
    wt_cmb = mod_e._compute_dynamic_leg_weights((0.35, 0.40, 0.25), recs, corr_win=60, mode='inv_corr_ar_combo', strength=0.35, max_shift=0.10)
    assert abs(sum(wt_cmb) - 1.0) < 1e-9
    assert wt_cmb[0] > wt_inv[0] and wt_cmb[2] < wt_inv[2]
    assert 'dyn3_cdb' in p_e.read_text(encoding='utf-8')


def test_wave29_v24_v25_v26_v28_guards():
    import importlib.util
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(19)
    steady = rng.normal(0.0006, 0.006, 60)
    fat_tail = np.concatenate([rng.normal(0.0010, 0.006, 56), np.array([-0.048, -0.042, -0.039, -0.036])])
    up_convex = np.concatenate([rng.normal(0.0003, 0.004, 56), np.array([0.045, 0.040, 0.038, 0.035])])

    # 1. Track A v24: hrp_downside_cvar shifts weight toward steady asset vs fat-tail & includes clean4_cdb
    p_a = FACTORY_DIR / 'track_a_tsmom_cta_v24.py'
    spec_a = importlib.util.spec_from_file_location('track_a_v24_mod', str(p_a))
    mod_a = importlib.util.module_from_spec(spec_a)
    assert spec_a and spec_a.loader
    spec_a.loader.exec_module(mod_a)
    assert {'511580.XSHG', '159649.XSHE'}.issubset(set(mod_a.BOND_CANDIDATES_CLEAN4_CDB))
    w_a_base = mod_a._solve_hrp_budget_weights({'A': steady, 'B': fat_tail}, {'A': 0.8, 'B': 0.8}, cn_tilt=1.0, max_single=0.90, downside_cvar=False)
    w_a_cvar = mod_a._solve_hrp_budget_weights({'A': steady, 'B': fat_tail}, {'A': 0.8, 'B': 0.8}, cn_tilt=1.0, max_single=0.90, downside_cvar=True)
    assert w_a_cvar['A'] > w_a_base['A']

    # 2. Track C v25: decorr_sortino does not penalize upward convex spikes vs symmetric std & EM split energy exists
    p_c = FACTORY_DIR / 'track_c_sector_etf_v25.py'
    spec_c = importlib.util.spec_from_file_location('track_c_v25_mod', str(p_c))
    mod_c = importlib.util.module_from_spec(spec_c)
    assert spec_c and spec_c.loader
    spec_c.loader.exec_module(mod_c)
    assert {'161226.XSHE', '501018.XSHG', '513730.XSHG', '520830.XSHG'}.issubset(set(mod_c.SECTOR_POOL_EM_SPLIT_ENERGY))
    px = pd.Series(100.0 * np.cumprod(np.concatenate([[1.0], 1.0 + up_convex])))
    rets = px.pct_change().dropna()
    s_sh = mod_c._calc_sector_excess_score(px, rets, 0.0, 0.0, 60, 0, mode='decorr_excess_sharpe')
    s_so = mod_c._calc_sector_excess_score(px, rets, 0.0, 0.0, 60, 0, mode='decorr_sortino')
    assert s_so > s_sh > 0.0

    # 3. Track D v26: linear_taper crowding mode exists
    p_d = FACTORY_DIR / 'track_d_core_next_v26.py'
    d_src = p_d.read_text(encoding='utf-8')
    assert "cmode == 'linear_taper'" in d_src
    assert 'rebalance_core_v26' in d_src

    # 4. Track E v28: both sector & tsmom hrp_cvar_tilt shift weight from left-tail asset to steady asset
    p_e = FACTORY_DIR / 'track_e_trileg_portfolio_v28.py'
    spec_e = importlib.util.spec_from_file_location('track_e_v28_mod', str(p_e))
    mod_e = importlib.util.module_from_spec(spec_e)
    assert spec_e and spec_e.loader
    spec_e.loader.exec_module(mod_e)
    rdf = pd.DataFrame({'A_STEADY': steady, 'B_FAT': fat_tail})
    ws_hrp = mod_e._solve_sector_hrp_weights(rdf, hrp_cov_mode='lw_downside20', alloc_mode='hrp')
    ws_cv = mod_e._solve_sector_hrp_weights(rdf, hrp_cov_mode='lw_downside20', alloc_mode='hrp_cvar_tilt')
    assert ws_cv['A_STEADY'] > ws_hrp['A_STEADY'] and abs(sum(ws_cv.values()) - 1.0) < 1e-9
    wt_hrp = mod_e._solve_tsmom_hrp_weights({'A': steady, 'B': fat_tail}, {'A': 0.8, 'B': 0.8}, cn_tilt=1.0, max_single=0.90, cvar_tilt=False)
    wt_cv = mod_e._solve_tsmom_hrp_weights({'A': steady, 'B': fat_tail}, {'A': 0.8, 'B': 0.8}, cn_tilt=1.0, max_single=0.90, cvar_tilt=True)
    assert wt_cv['A'] > wt_hrp['A']
    assert {'161226.XSHE', '501018.XSHG', '513730.XSHG', '520830.XSHG'}.issubset(set(mod_e.SECTOR_POOL_EM_SPLIT_ENERGY))


