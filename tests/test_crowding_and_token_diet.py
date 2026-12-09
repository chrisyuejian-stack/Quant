# -*- coding: utf-8 -*-
"""Unit tests for strictly causal crowding/decay monitor and Token-Diet factory CLI."""
from __future__ import annotations

import argparse
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from engine.crowding_monitor import (
    analyze_strategy_decay,
    compute_cross_asset_absorption,
    compute_turnover_crowding_pct,
)
from tools import factory_audit as fa


class TestCrowdingAndTokenDiet(unittest.TestCase):
    def test_turnover_crowding_strict_causality_and_overheat_detection(self):
        rng = np.random.default_rng(42)
        n = 300
        dates = pd.bdate_range('2022-01-03', periods=n)
        # Asset A steady, Asset B surges 5x in the last 30 days -> should hit top decile (>= 90%)
        m_a = rng.uniform(1e8, 1.2e8, size=n)
        m_b = rng.uniform(1e8, 1.2e8, size=n)
        m_b[-30:] = 5.5e8
        df_full = pd.DataFrame({'A': m_a, 'B': m_b}, index=dates)

        p_full = compute_turnover_crowding_pct(df_full, short_win=20, hist_win=250, min_periods=120)
        self.assertGreaterEqual(float(p_full['B'].iloc[-1]), 90.0)
        self.assertLessEqual(float(p_full['A'].iloc[-1]), 15.0)

        # Prefix-truncation causality test: mutating future rows after cut=200 must NOT alter 0..200
        cut = 200
        df_mut = df_full.copy()
        df_mut.iloc[cut:] = df_mut.iloc[cut:] * 10.0
        p_mut = compute_turnover_crowding_pct(df_mut, short_win=20, hist_win=250, min_periods=120)
        pd.testing.assert_frame_equal(p_full.iloc[:cut], p_mut.iloc[:cut])

    def test_cross_asset_absorption_causality_and_correlation_spike(self):
        rng = np.random.default_rng(7)
        n = 420
        dates = pd.bdate_range('2022-01-03', periods=n)
        # First 350 days: 3 nearly independent legs; last 70 days: common crash factor dominates
        r = rng.normal(0.0003, 0.01, size=(n, 3))
        common_shock = rng.normal(-0.002, 0.025, size=70)
        r[-70:, :] = common_shock[:, None] + rng.normal(0.0, 0.003, size=(70, 3))
        df_ret = pd.DataFrame(r, index=dates, columns=['D', 'A', 'C'])

        ab = compute_cross_asset_absorption(df_ret, corr_win=60, z_win=252)
        # Before shock (day 320): low corr & AR ~ 0.35-0.45
        self.assertLess(float(ab['mean_pairwise_corr'].iloc[320]), 0.25)
        # After shock (last day): high corr & AR > 0.90 & elevated z-score
        self.assertGreater(float(ab['mean_pairwise_corr'].iloc[-1]), 0.85)
        self.assertGreater(float(ab['absorption_ratio'].iloc[-1]), 0.90)
        self.assertGreater(float(ab['absorption_zscore'].iloc[-1]), 1.5)

        # Causality check: changing tail must not alter prefix [0..320]
        df_mut = df_ret.copy()
        df_mut.iloc[330:] = -df_mut.iloc[330:] * 3.0
        ab_mut = compute_cross_asset_absorption(df_mut, corr_win=60, z_win=252)
        pd.testing.assert_frame_equal(ab.iloc[:325], ab_mut.iloc[:325])

    def test_analyze_strategy_decay_green_vs_red_traffic_light(self):
        rng = np.random.default_rng(123)
        dates = pd.bdate_range('2018-01-02', periods=1000)

        # Healthy consistent positive alpha stream -> GREEN
        good = pd.Series(rng.normal(0.00045, 0.0035, size=1000), index=dates)
        rep_good = analyze_strategy_decay(good)
        self.assertEqual(rep_good['traffic_light'], '🟢 GREEN')
        self.assertFalse(rep_good['cusum_alert'])
        self.assertGreater(rep_good['rolling_1y_sharpe'], 0.5)

        # Broken strategy: strong first 2 years, severe structural decay in last 2 years -> RED
        bad_arr = np.concatenate([
            rng.normal(0.0006, 0.004, size=500),
            rng.normal(-0.0007, 0.006, size=500),
        ])
        bad = pd.Series(bad_arr, index=dates)
        rep_bad = analyze_strategy_decay(bad, ref_max_dd_pct=-5.0)
        self.assertEqual(rep_bad['traffic_light'], '🔴 RED')
        self.assertTrue(rep_bad['cusum_alert'])
        self.assertLess(rep_bad['rolling_1y_sharpe'], 0.0)
        self.assertLess(rep_bad['decay_slope_per_yr'], -0.35)

    def test_gen_stress_matrix_and_vault_guard(self):
        strat_rel = 'track2_research/factory/track_e_trileg_portfolio_v12.py'
        self.assertTrue((fa.ROOT / strat_rel).is_file())

        # 1. Sealed Vault guard blocks end_date > 2025-12-31
        bad_args = argparse.Namespace(
            wave='w99', track='e', start_idx=1, strategy=strat_rel, slug_prefix='t',
            base_params='{}', grid=None, grid2=None, costs='1,2', cost_param='cost_mult',
            cashes=None, starts=None, start_date='2017-01-03', end_date='2026-06-30',
            initial_cash=250000.0, benchmark='000300.XSHG', author='Test', date='2026-12-09',
            notes_prefix='test', dry_run=True,
        )
        self.assertEqual(fa.cmd_gen_stress(bad_args), 1)

        # 2. Valid 2D grid (2x2=4) + 2 costs + 2 cashes + 2 starts = 10 dry-run specs
        ok_args = argparse.Namespace(
            wave='w99', track='e', start_idx=1, strategy=strat_rel, slug_prefix='e4',
            base_params='{"w_core": 0.35}', grid='w_cta=0.40,0.50', grid2='w_sat=0.15,0.25',
            costs='1.0,2.0', cost_param='cost_mult', cashes='100000,1000000',
            starts='2015-01-05,2018-01-02', start_date='2017-01-03', end_date='2025-12-31',
            initial_cash=250000.0, benchmark='000300.XSHG', author='Test', date='2026-12-09',
            notes_prefix='test', dry_run=True,
        )
        self.assertEqual(fa.cmd_gen_stress(ok_args), 0)

    def test_brief_exists_and_compact_budget(self):
        self.assertTrue(fa.BRIEF_PATH.is_file(), 'BRIEF.md should exist after harvest')
        size_bytes = fa.BRIEF_PATH.stat().st_size
        self.assertGreater(size_bytes, 500)
        self.assertLess(size_bytes, 10_000, f'BRIEF.md too large ({size_bytes} bytes); must stay compact!')

    def test_health_cli_reads_local_curve_json(self):
        with tempfile.TemporaryDirectory() as td:
            old_root = fa.ROOT
            try:
                tmp_root = Path(td)
                rdir = tmp_root / 'runs' / 'test_health_run'
                rdir.mkdir(parents=True)
                dates = [d.strftime('%Y-%m-%d') for d in pd.bdate_range('2022-01-03', periods=300)]
                navs = [250000.0 * (1.0004 ** i) for i in range(300)]
                (rdir / 'curve.json').write_text(
                    json.dumps({'dates': dates, 'total_value': navs}), encoding='utf-8'
                )
                fa.ROOT = tmp_root
                out_md = tmp_root / 'health.md'
                rc = fa.cmd_health(['test_health_run'], out_path=str(out_md))
                self.assertEqual(rc, 0)
                txt = out_md.read_text(encoding='utf-8')
                self.assertIn('🟢 GREEN', txt)
                self.assertIn('test_health_run', txt)
            finally:
                fa.ROOT = old_root

    def test_research_saturation_circuit_breaker_and_pause_resume(self):
        # Construct 5 synthetic waves: w01 baseline, w02 strong lift, w03/w04/w05 cosmetic micro-tweaks (3 dry waves!)
        def _row(wave: str, track: str, shp: float, cal: float, cagr: float, dshp: float = 0.10):
            return {
                'run_id': f'2026-12-09_rf_{wave}_{track.lower()}1',
                'wave': wave, 'track': track, 'verdict': '🔬 PLATEAU_PENDING',
                'end_date': '2025-12-31', 'cagr_pct': cagr, 'max_dd_pct': -4.5,
                'calmar': cal, 'sharpe_rf0': shp, 'blend_d_sharpe': dshp,
            }

        rows = [
            _row('w01', 'E', 1.80, 1.80, 8.0, 0.10),
            _row('w02', 'E', 1.95, 2.00, 9.0, 0.14),  # productive (+0.15 Sharpe)
            _row('w03', 'E', 1.96, 2.01, 9.1, 0.141),  # dry 1
            _row('w04', 'E', 1.94, 1.99, 9.0, 0.139),  # dry 2
        ]
        s2 = fa.evaluate_research_saturation(rows, state={'paused': False, 'unlock_after_wave': 0})
        self.assertFalse(s2['saturated'])
        self.assertEqual(s2['consecutive_dry_waves'], 2)
        self.assertEqual(s2['last_productive_wave'], 'w02')

        # Add 3rd consecutive dry wave -> triggers saturation circuit breaker!
        rows.append(_row('w05', 'E', 1.97, 2.02, 9.15, 0.142))
        s3 = fa.evaluate_research_saturation(rows, state={'paused': False, 'unlock_after_wave': 0})
        self.assertTrue(s3['saturated'])
        self.assertEqual(s3['consecutive_dry_waves'], 3)
        self.assertEqual(s3['dry_waves'], ['w03', 'w04', 'w05'])

        # Resuming after w05 resets dry streak to 0
        s_resumed = fa.evaluate_research_saturation(rows, state={'paused': False, 'unlock_after_wave': 5})
        self.assertFalse(s_resumed['saturated'])
        self.assertEqual(s_resumed['consecutive_dry_waves'], 0)

        # Pause / resume state file round-trip
        with tempfile.TemporaryDirectory() as td:
            old_state = fa.SATURATION_STATE_PATH
            try:
                fa.SATURATION_STATE_PATH = Path(td) / 'saturation_state.json'
                fa.cmd_pause('test saturation pause')
                st_p = fa._load_saturation_state()
                self.assertTrue(st_p['paused'])
                self.assertIn('test saturation pause', st_p['paused_reason'])

                fa.cmd_resume('phase 3 unlocked')
                st_r = fa._load_saturation_state()
                self.assertFalse(st_r['paused'])
                self.assertEqual(st_r['last_resume_reason'], 'phase 3 unlocked')
            finally:
                fa.SATURATION_STATE_PATH = old_state


if __name__ == '__main__':
    unittest.main()
