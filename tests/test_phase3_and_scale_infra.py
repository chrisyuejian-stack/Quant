# -*- coding: utf-8 -*-
"""Tests for Phase 3 orthogonal data exporter, DataStore plug-and-play loader,
LocalHubStore workspace partition filters, and incremental Research Factory gate.
"""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

from engine.data_store import DataStore
from runner.local_hub import LocalHubStore
from tests import test_research_factory_gates as rf_gates
from tools.jq_export import export_phase3_orthogonal as p3


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        h.update(f.read())
    return h.hexdigest()


class TestPhase3AndScaleInfra(unittest.TestCase):
    def test_phase3_exporter_reit_discovery_and_curated_codes(self):
        # Verify curated codes are well-formed JQ symbols and non-empty
        all_codes = [c for codes in p3.PHASE3_CURATED_UNIVERSE.values() for c in codes]
        self.assertGreaterEqual(len(all_codes), 40)
        for c in all_codes:
            self.assertTrue(c.endswith('.XSHG') or c.endswith('.XSHE'), f'Bad JQ symbol: {c}')

        # Verify REIT auto-discovery scans both 5080xx.XSHG and 180xxx.XSHE
        fake_reits = pd.DataFrame(index=['508001.XSHG', '180101.XSHE', '510300.XSHG', '180501.XSHE'])
        fake_funds = pd.DataFrame(index=['508056.XSHG', '511260.XSHG'])

        def fake_get_all(types=None):
            if types == ['reits']:
                return fake_reits
            if types == ['fund']:
                return fake_funds
            return pd.DataFrame()

        discovered = p3._discover_all_reits(fake_get_all)
        self.assertEqual(discovered, ['180101.XSHE', '180501.XSHE', '508001.XSHG', '508056.XSHG'])

    def test_datastore_plug_and_play_phase3_loading(self):
        with tempfile.TemporaryDirectory() as td:
            jq_dir = Path(td) / 'jq'
            jq_dir.mkdir(parents=True)

            # Minimal base warehouse files
            pd.DataFrame({'date': ['2024-01-02', '2024-01-03']}).to_csv(
                jq_dir / 'trade_days.csv.gz', index=False, compression='gzip'
            )
            pd.DataFrame([
                {'code': '510300.XSHG', 'display_name': '沪深300ETF', 'name': 'HS300',
                 'start_date': '2012-05-28', 'end_date': '2200-01-01', 'type': 'etf'},
            ]).to_csv(jq_dir / 'securities.csv.gz', index=False, compression='gzip')
            base_px = pd.DataFrame([
                {'time': '2024-01-02', 'code': '510300.XSHG', 'open': 3.5, 'high': 3.6, 'low': 3.4,
                 'close': 3.55, 'volume': 1e7, 'money': 3.5e7, 'high_limit': 3.9, 'low_limit': 3.2,
                 'paused': 0.0, 'factor': 1.0},
                {'time': '2024-01-03', 'code': '510300.XSHG', 'open': 3.56, 'high': 3.62, 'low': 3.5,
                 'close': 3.60, 'volume': 1e7, 'money': 3.6e7, 'high_limit': 3.91, 'low_limit': 3.21,
                 'paused': 0.0, 'factor': 1.0},
            ])
            base_px.to_csv(jq_dir / 'px_index_etf.csv.gz', index=False, compression='gzip')

            # Phase 3 orthogonal drop-in files (REIT + India LOF)
            sec3 = pd.DataFrame([
                {'code': '508001.XSHG', 'display_name': '浙商沪杭甬REIT', 'name': 'ZSHHY',
                 'start_date': '2021-06-21', 'end_date': '2200-01-01', 'type': 'reits'},
                {'code': '164824.XSHE', 'display_name': '印度基金LOF', 'name': 'YDJJ',
                 'start_date': '2018-07-02', 'end_date': '2200-01-01', 'type': 'lof'},
            ])
            sec3.to_csv(jq_dir / 'securities_phase3.csv.gz', index=False, compression='gzip')

            px3 = pd.DataFrame([
                {'time': '2024-01-02', 'code': '508001.XSHG', 'open': 7.8, 'high': 7.9, 'low': 7.7,
                 'close': 7.85, 'volume': 5e5, 'money': 3.9e6, 'high_limit': 8.58, 'low_limit': 7.02,
                 'paused': 0.0, 'factor': 0.92},
                {'time': '2024-01-03', 'code': '508001.XSHG', 'open': 7.86, 'high': 8.0, 'low': 7.8,
                 'close': 7.95, 'volume': 6e5, 'money': 4.7e6, 'high_limit': 8.64, 'low_limit': 7.07,
                 'paused': 0.0, 'factor': 0.92},
                {'time': '2024-01-02', 'code': '164824.XSHE', 'open': 1.40, 'high': 1.45, 'low': 1.38,
                 'close': 1.44, 'volume': 2e6, 'money': 2.8e6, 'high_limit': 1.54, 'low_limit': 1.26,
                 'paused': 0.0, 'factor': 1.0},
                {'time': '2024-01-03', 'code': '164824.XSHE', 'open': 1.44, 'high': 1.48, 'low': 1.43,
                 'close': 1.46, 'volume': 2e6, 'money': 2.9e6, 'high_limit': 1.58, 'low_limit': 1.30,
                 'paused': 0.0, 'factor': 1.0},
            ])
            px3_path = jq_dir / 'px_phase3_etf.csv.gz'
            px3.to_csv(px3_path, index=False, compression='gzip')

            nav3 = pd.DataFrame([
                {'time': '2024-01-02', 'code': '164824.XSHE', 'unit_nav': 1.35, 'acc_nav': 1.35, 'premium_rate_pct': 6.67},
                {'time': '2024-01-03', 'code': '164824.XSHE', 'unit_nav': 1.36, 'acc_nav': 1.36, 'premium_rate_pct': 7.35},
            ])
            nav3.to_csv(jq_dir / 'etf_phase3_nav_daily.csv.gz', index=False, compression='gzip')

            # Certified manifests for both base and phase3
            (jq_dir / 'warehouse_manifest.json').write_text(json.dumps({
                'schema_version': 2,
                'files': {'px_index_etf.csv.gz': {'sha256': _sha256(jq_dir / 'px_index_etf.csv.gz')}},
            }), encoding='utf-8')
            (jq_dir / 'phase3_manifest.json').write_text(json.dumps({
                'schema_version': 2,
                'files': {'px_phase3_etf.csv.gz': {'sha256': _sha256(px3_path)}},
            }), encoding='utf-8')

            ds = DataStore(str(jq_dir), fallback_dir=str(jq_dir))
            try:
                self.assertEqual(ds.factor_overlay, 'full')
                self.assertIn('508001.XSHG', ds.securities_df.index)
                self.assertIn('164824.XSHE', ds.securities_df.index)
                self.assertAlmostEqual(float(ds.get_px_scalar('508001.XSHG', '2024-01-03', 'factor')), 0.92, places=4)
                nav_row = ds.get_etf_nav('164824.XSHE', '2024-01-02')
                self.assertIsNotNone(nav_row)
                self.assertAlmostEqual(float(nav_row['premium_rate_pct']), 6.67, places=2)
            finally:
                ds.close()

    def test_local_hub_workspace_partition_filters(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / 'repo'
            jobs_dir = repo / 'jobs'
            qdir = Path(td) / 'queue'
            qdir.mkdir(parents=True)
            for jid, strat in [
                ('2026-12-09_trileg_v1_live', 'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py'),
                ('2026-12-09_rf_w13_e1', 'track2_research/factory/track_e_v12.py'),
                ('2026-12-09_rf_vault_04_w11_e4', 'track2_research/factory/track_e_v10.py'),
                ('2026-12-08_t1_v219', 'track1_live/strategy/adaptive_satellite_v2.19.py'),
            ]:
                d = jobs_dir / jid
                d.mkdir(parents=True)
                (d / 'spec.json').write_text(json.dumps({
                    'job_id': jid,
                    'strategy': strat,
                    'start_date': '2023-01-03',
                    'end_date': '2025-12-31',
                    'created_at': '2026-12-09T00:00:00Z',
                }), encoding='utf-8')

            store = LocalHubStore(repo_root=str(repo), data_dir=td, state_file='', local_queue_dir=str(qdir))

            live_ids = {x['job']['job_id'] for x in store.query_jobs(track='live_core', limit=500)['items']}
            self.assertEqual(live_ids, {'2026-12-09_trileg_v1_live', '2026-12-08_t1_v219'})

            fac_ids = {x['job']['job_id'] for x in store.query_jobs(track='factory', limit=500)['items']}
            self.assertEqual(fac_ids, {'2026-12-09_rf_w13_e1', '2026-12-09_rf_vault_04_w11_e4'})

            vault_ids = {x['job']['job_id'] for x in store.query_jobs(track='vault', limit=500)['items']}
            self.assertEqual(vault_ids, {'2026-12-09_rf_vault_04_w11_e4'})

            # Verify chronological order & status.json timestamp derivation (git reset mtime clobber protection)
            r_old = repo / 'runs' / '2026-12-08_t1_v219'
            r_old.mkdir(parents=True)
            (r_old / 'status.json').write_text(json.dumps({
                'status': 'done', 'started_at': '2026-12-08T10:00:00Z', 'finished_at': '2026-12-08T10:00:05Z',
            }), encoding='utf-8')
            r_new = repo / 'runs' / '2026-12-09_rf_w13_e1'
            r_new.mkdir(parents=True)
            (r_new / 'status.json').write_text(json.dumps({
                'status': 'done', 'started_at': '2026-12-09T09:00:00Z', 'finished_at': '2026-12-09T09:00:05Z',
            }), encoding='utf-8')
            # Remove created_at from spec to simulate legacy git-reset file
            p_old = jobs_dir / '2026-12-08_t1_v219' / 'spec.json'
            sp_old = json.loads(p_old.read_text(encoding='utf-8'))
            sp_old.pop('created_at', None)
            p_old.write_text(json.dumps(sp_old), encoding='utf-8')

            ordered = [x['job']['job_id'] for x in store.query_jobs(limit=500)['items']]
            # Queued jobs come before done jobs; among done jobs, newer started_at (w13_e1) precedes older (t1_v219)
            self.assertLess(ordered.index('2026-12-09_rf_w13_e1'), ordered.index('2026-12-08_t1_v219'))
            t1_det = store.build_job_detail('2026-12-08_t1_v219')
            self.assertEqual(t1_det['job']['created_at'], '2026-12-08T10:00:00Z')

    def test_incremental_factory_dynamic_gate_selects_subset_by_default(self):
        all_files = sorted((Path(rf_gates.FACTORY_DIR)).glob('*.py'))
        with mock.patch.dict(os.environ, {'RF_FULL_TRUNCATION_AUDIT': '0'}, clear=False):
            selected = rf_gates._dynamic_audit_strategies()
        self.assertGreater(len(selected), 0)
        # Incremental mode should audit far fewer files than the full 59+ archive
        if len(all_files) > 20:
            self.assertLess(len(selected), len(all_files))
            self.assertLessEqual(len(selected), 25)

    def test_local_hub_auto_rebuild_and_hot_restart_hook(self):
        from runner import mac_runner as mr

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / 'repo'
            web_dir = repo / 'web'
            (web_dir / 'node_modules').mkdir(parents=True)
            (web_dir / 'dist').mkdir(parents=True)
            (web_dir / 'dist' / 'index.html').write_text('<html>old</html>', encoding='utf-8')
            state_file = str(Path(td) / 'state' / 'runner_state.json')

            sha_map = {
                'HEAD:web': 'web_sha_v1',
                'HEAD:web/package-lock.json': 'lock_sha_v1',
                'HEAD:runner/local_hub.py': 'hub_sha_v1',
            }
            calls: list[list[str]] = []

            def fake_subproc(cmd, **kwargs):
                calls.append(list(cmd))
                res = mock.Mock()
                res.returncode = 0
                res.stdout = 'ok'
                res.stderr = ''
                return res

            mr._LOCAL_HUB_FAILED_WEB_SHA = ''
            with mock.patch.object(mr, '_git_object_sha', side_effect=lambda spec, repo_root='': sha_map.get(spec, '')), \
                 mock.patch.object(mr.shutil, 'which', return_value='/opt/homebrew/bin/npm'), \
                 mock.patch.object(mr.subprocess, 'run', side_effect=fake_subproc), \
                 mock.patch.object(mr.sys, 'platform', 'darwin'):
                # 1. First run: web/ tree changed -> runs npm install + npm run build (since lock not yet stamped)
                r1 = mr.maybe_auto_refresh_local_hub(state_file=state_file, repo_root=str(repo), wait=True)
                self.assertTrue(r1['web_triggered'])
                self.assertFalse(r1['hub_restarted'])
                self.assertEqual(len(calls), 2)
                self.assertIn('install', calls[0])
                self.assertIn('build', calls[1])

                # 2. Second run with same SHAs: 100% no-op
                calls.clear()
                r2 = mr.maybe_auto_refresh_local_hub(state_file=state_file, repo_root=str(repo), wait=True)
                self.assertFalse(r2['web_triggered'])
                self.assertFalse(r2['hub_restarted'])
                self.assertEqual(calls, [])

                # 3. Third run: web/ changed (same lock!) + local_hub.py changed -> skips npm install, runs build + kickstarts hub
                sha_map['HEAD:web'] = 'web_sha_v2'
                sha_map['HEAD:runner/local_hub.py'] = 'hub_sha_v2'
                r3 = mr.maybe_auto_refresh_local_hub(state_file=state_file, repo_root=str(repo), wait=True)
                self.assertTrue(r3['web_triggered'])
                self.assertTrue(r3['hub_restarted'])
                self.assertTrue(any('kickstart' in c for c in calls))
                self.assertTrue(any('build' in c for c in calls))
                self.assertFalse(any('install' in c for c in calls))


if __name__ == '__main__':
    unittest.main()
