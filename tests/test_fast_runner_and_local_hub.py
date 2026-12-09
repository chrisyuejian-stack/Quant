# -*- coding: utf-8 -*-
"""Tests for Plan A (fast parallel R2 upload, heartbeat_ex pending_jobs, mutable HeartbeatDaemon) & Plan B (5ms Local Hub)."""
import http.server
import json
import os
import socketserver
import threading
import time
import urllib.error
import urllib.request

from runner.cf_client import CFClient, HeartbeatDaemon
from runner.local_hub import LocalHubStore, create_server
from runner.mac_runner import find_pending_jobs


def test_cf_heartbeat_ex_parallel_upload_and_persistent_daemon(tmp_path):
    state = {'hb': 0, 'uploads': [], 'status_seq': []}

    class MockHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _send(self, code, obj):
            raw = json.dumps(obj).encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            n = int(self.headers.get('Content-Length', '0'))
            body = json.loads(self.rfile.read(n).decode('utf-8')) if n > 0 else {}
            if self.path == '/api/runner/heartbeat':
                state['hb'] += 1
                state['status_seq'].append((body.get('status'), body.get('current_job_id')))
                self._send(200, {
                    'ok': True,
                    'commands': [{'id': 1, 'job_id': 'j_run', 'type': 'cancel'}] if state['hb'] >= 2 else [],
                    'pending_jobs': [{'job_id': 'j_fast_1', 'strategy': 'track2_research/ideas/001_all_weather_risk_parity/all_weather_erc_v3.py'}],
                })
                return
            self._send(200, {'ok': True})

        def do_PUT(self):
            n = int(self.headers.get('Content-Length', '0'))
            if n > 0:
                self.rfile.read(n)
            fname = self.path.rsplit('/', 1)[-1]
            state['uploads'].append(fname)
            self._send(200, {'ok': True})

    class ThreadedTCP(socketserver.ThreadingMixIn, socketserver.TCPServer):
        daemon_threads = True
        allow_reuse_address = True

    srv = ThreadedTCP(('127.0.0.1', 0), MockHandler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        cf = CFClient(api_base=f'http://127.0.0.1:{port}', runner_token='tok', runner_id='mac-mini')
        cmds, pending = cf.heartbeat_ex(status='idle')
        assert cmds == []
        assert len(pending) == 1 and pending[0]['job_id'] == 'j_fast_1'

        # Parallel upload 4 UI JSONs
        pairs = []
        for fn in ('curve.json', 'positions.json', 'signals.json', 'transactions.json'):
            p = tmp_path / fn
            p.write_text('{"ok":true}', encoding='utf-8')
            pairs.append((fn, str(p)))
        up, miss = cf.upload_artifacts_parallel('j_fast_1', pairs, max_workers=4)
        assert up == ['curve.json', 'positions.json', 'signals.json', 'transactions.json']
        assert miss == []

        # Persistent mutable HeartbeatDaemon fires immediately and invokes cancel callback
        cancelled = []
        hb = HeartbeatDaemon(cf, job_id='j_run', code_sha='abc', interval_sec=0.08, immediate=True, on_cancel=lambda c: cancelled.append(c))
        hb.start()
        time.sleep(0.22)
        hb.update_state(clear_job=True)
        time.sleep(0.12)
        hb.stop()
        assert len(cancelled) >= 1
        assert any(s == ('idle', None) for s in state['status_seq'])
    finally:
        srv.shutdown()
        srv.server_close()


def test_local_hub_full_api_roundtrip(tmp_path):
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # Create an isolated synthetic repo workspace for local hub mutations
    ws = tmp_path / 'ws'
    (ws / 'track2_research' / 'ideas' / '001_demo').mkdir(parents=True)
    (ws / 'track2_research' / 'ideas' / '001_demo' / 'demo_v1.py').write_text('# demo\n', encoding='utf-8')
    (ws / 'track2_research' / 'ideas' / '001_demo' / 'demo_v1.meta.json').write_text(
        json.dumps({'name': 'Demo Alloc', 'benchmark': '000300.XSHG', 'params': [], 'presets': []}),
        encoding='utf-8',
    )
    (ws / 'web' / 'dist').mkdir(parents=True)
    (ws / 'web' / 'dist' / 'index.html').write_text('<!doctype html><title>LocalQuant</title>', encoding='utf-8')

    # Seed one completed run with curve.json
    r1 = ws / 'runs' / '2026-12-08_demo_done'
    r1.mkdir(parents=True)
    (r1 / 'spec.json').write_text(json.dumps({
        'job_id': '2026-12-08_demo_done',
        'author': 'User',
        'strategy': 'track2_research/ideas/001_demo/demo_v1.py',
        'start_date': '2023-01-03',
        'end_date': '2023-06-30',
        'initial_cash': 100000,
        'benchmark': '000300.XSHG',
        'price_mode': 'open',
        'params_override': {'k': 2},
        'notes': 'done seed',
    }), encoding='utf-8')
    (r1 / 'summary.json').write_text(json.dumps({'job_id': '2026-12-08_demo_done', 'total_return_pct': 12.5, 'max_drawdown_pct': -3.2}), encoding='utf-8')
    (r1 / 'status.json').write_text(json.dumps({'job_id': '2026-12-08_demo_done', 'status': 'done', 'updated_at': '2026-12-08T08:00:00Z'}), encoding='utf-8')
    (r1 / 'curve.json').write_text(json.dumps({'dates': ['2023-01-03', '2023-01-04'], 'strategy_ret': [0.0, 1.2], 'benchmark_ret': [0.0, 0.5], 'drawdown': [0.0, 0.0]}), encoding='utf-8')

    state_file = tmp_path / 'runner_state.json'
    state_file.write_text(json.dumps({
        'runner_id': 'mac-local',
        'hostname': 'mac-mini',
        'pid': os.getpid(),
        'status': 'idle',
        'current_job_id': None,
        'code_sha': 'abc1234',
        'data_summary': {'files_count': 33},
        'last_seen_at': '2026-12-08T08:30:00Z',
    }), encoding='utf-8')
    qdir = tmp_path / 'local_queue'
    qdir.mkdir()

    store = LocalHubStore(
        repo_root=str(ws),
        data_dir=os.path.join(repo_root, 'data', 'jq'),
        state_file=str(state_file),
        local_queue_dir=str(qdir),
    )
    srv = create_server(store, host='127.0.0.1', port=0)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{port}'

    def _get(path):
        with urllib.request.urlopen(base + path, timeout=5) as r:
            return r.status, r.read().decode('utf-8')

    def _post(path, payload):
        req = urllib.request.Request(
            base + path,
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode('utf-8'))

    try:
        # Static SPA index.html
        st, html = _get('/')
        assert st == 200 and 'LocalQuant' in html

        # Overview + strategies
        st, raw = _get('/api/overview')
        ov = json.loads(raw)
        assert st == 200 and ov['runner']['online'] is True and ov['stats']['done'] == 1

        st, raw = _get('/api/strategies')
        strats = json.loads(raw)
        assert len(strats['strategies']) == 1 and strats['strategies'][0]['track'] == 'track2'

        # Submit a local job and verify find_pending_jobs sees it immediately
        st, created = _post('/api/jobs', {
            'strategy': 'track2_research/ideas/001_demo/demo_v1.py',
            'start_date': '2023-01-03',
            'end_date': '2023-06-30',
            'initial_cash': 100000,
            'benchmark': '000300.XSHG',
            'params_override': {'k': 3},
            'notes': 'local fast job',
        })
        assert st == 201
        jid = created['job']['job_id']
        pending = find_pending_jobs(local_queue_dir=str(qdir), cf_pending_jobs=[])
        assert any(p[0] == jid and p[2] == 'local' for p in pending)

        # Cancel local job
        st, canc = _post(f'/api/jobs/{jid}/cancel', {})
        assert st == 200 and canc['cancel_requested'] is True

        # Create 2x2 sweep
        st, swp = _post('/api/sweeps', {
            'strategy': 'track2_research/ideas/001_demo/demo_v1.py',
            'start_date': '2023-01-03',
            'end_date': '2023-06-30',
            'initial_cash': 100000,
            'benchmark': '000300.XSHG',
            'axis_x': {'key': 'k', 'values': [2, 3]},
            'axis_y': {'key': 'win', 'values': [60, 120]},
        })
        assert st == 201 and swp['count'] == 4

        # Artifact + Compare
        st, curve_raw = _get('/api/jobs/2026-12-08_demo_done/artifacts/curve.json')
        assert st == 200 and json.loads(curve_raw)['strategy_ret'] == [0.0, 1.2]
        st, cmp_raw = _get('/api/compare?ids=2026-12-08_demo_done')
        assert st == 200 and json.loads(cmp_raw)['dates'] == ['2023-01-03', '2023-01-04']

        # Path traversal rejected
        try:
            _get('/api/jobs/..%2Fetc/artifacts/curve.json')
            assert False, 'Expected 400'
        except urllib.error.HTTPError as e:
            assert e.code == 400
    finally:
        srv.shutdown()
        srv.server_close()


def test_reconcile_uncommitted_runs_self_heals_orphans(tmp_path):
    import csv
    import subprocess
    from runner.mac_runner import reconcile_uncommitted_runs

    repo = tmp_path / 'repo'
    repo.mkdir()
    subprocess.run(['git', 'init', '-b', 'runner-results'], cwd=repo, check=True, capture_output=True)
    subprocess.run(['git', 'config', 'user.name', 'TestRunner'], cwd=repo, check=True, capture_output=True)
    subprocess.run(['git', 'config', 'user.email', 'test@example.com'], cwd=repo, check=True, capture_output=True)

    # Mirror production .gitignore rules for runs/
    (repo / '.gitignore').write_text(
        'runs/*/*\n!runs/*/summary.json\n!runs/*/status.json\n!runs/*/reconcile.json\n',
        encoding='utf-8',
    )
    (repo / 'runs').mkdir()
    (repo / 'runs' / 'index.csv').write_text(
        'run_id,date,author,code_sha,params,data_version,segment,total_return,max_drawdown,notes\n',
        encoding='utf-8',
    )
    subprocess.run(['git', 'add', '.gitignore', 'runs/index.csv'], cwd=repo, check=True, capture_output=True)
    subprocess.run(['git', 'commit', '-m', 'init'], cwd=repo, check=True, capture_output=True)

    # 1. Orphaned completed run (has summary.json + ignored heavy files)
    j1 = '2026-12-09_rf_w17_a1_orphan'
    (repo / 'jobs' / j1).mkdir(parents=True)
    (repo / 'jobs' / j1 / 'spec.json').write_text(json.dumps({
        'job_id': j1,
        'author': 'Antigravity',
        'params_override': {'target_vol_ann': 0.065},
        'notes': 'orphan stress test',
    }), encoding='utf-8')
    (repo / 'runs' / j1).mkdir(parents=True)
    (repo / 'runs' / j1 / 'summary.json').write_text(json.dumps({
        'job_id': j1,
        'start_date': '2015-01-05',
        'end_date': '2025-12-31',
        'total_return_pct': 88.88,
        'max_drawdown_pct': -3.45,
    }), encoding='utf-8')
    (repo / 'runs' / j1 / 'status.json').write_text(json.dumps({
        'job_id': j1,
        'status': 'done',
        'code_sha': '560cccf',
        'finished_at': '2026-12-09T08:15:00Z',
    }), encoding='utf-8')
    (repo / 'runs' / j1 / 'curve.json').write_text('{"dates":[]}', encoding='utf-8')
    (repo / 'runs' / j1 / 'log.txt').write_text('heavy log', encoding='utf-8')

    # 2. Orphaned failed run (no summary.json, terminal status.json)
    j2 = '2026-12-09_rf_w17_a2_failed'
    (repo / 'runs' / j2).mkdir(parents=True)
    (repo / 'runs' / j2 / 'status.json').write_text(json.dumps({
        'job_id': j2,
        'status': 'failed',
        'error': 'boom',
    }), encoding='utf-8')

    # 3. Still-running job (must NOT be committed)
    j3 = '2026-12-09_rf_w17_a3_running'
    (repo / 'runs' / j3).mkdir(parents=True)
    (repo / 'runs' / j3 / 'status.json').write_text(json.dumps({
        'job_id': j3,
        'status': 'running',
    }), encoding='utf-8')

    res = reconcile_uncommitted_runs('runner-results', repo_root=str(repo), push=False)
    assert res['committed'] is True
    assert res['reconciled_jobs'] == [j1, j2]

    tracked = set(
        subprocess.check_output(['git', 'ls-files'], cwd=repo, text=True).splitlines()
    )
    assert f'runs/{j1}/summary.json' in tracked
    assert f'runs/{j1}/status.json' in tracked
    assert f'runs/{j2}/status.json' in tracked
    assert f'runs/{j3}/status.json' not in tracked
    assert f'runs/{j1}/curve.json' not in tracked
    assert f'runs/{j1}/log.txt' not in tracked

    # Verify runs/index.csv got backfilled accurately
    with open(repo / 'runs' / 'index.csv', 'r', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1
    assert rows[0]['run_id'] == j1
    assert rows[0]['date'] == '2026-12-09'
    assert rows[0]['author'] == 'Antigravity'
    assert rows[0]['code_sha'] == '560cccf'
    assert rows[0]['total_return'] == '88.88%'
    assert rows[0]['max_drawdown'] == '-3.45%'

    # Idempotent on second call
    res2 = reconcile_uncommitted_runs('runner-results', repo_root=str(repo), push=False)
    assert res2 == {'reconciled_jobs': [], 'committed': False, 'pushed': False}

