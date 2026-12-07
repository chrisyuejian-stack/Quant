# -*- coding: utf-8 -*-
import http.server
import json
import os
import shutil
import socketserver
import threading
import time
from pathlib import Path

from engine.artifacts import build_artifacts
from engine.backtester import run_backtest
from runner.cf_client import CFClient, HeartbeatDaemon, ProgressReporter, sanitize_runner_id

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_sanitize_runner_id_macos_hostname():
    assert sanitize_runner_id('chenyuejians-Mac-mini.local') == 'chenyuejians-Mac-mini-local'
    assert sanitize_runner_id('...bad') == 'bad'
    assert sanitize_runner_id('!!!') == 'mac-mini-main'


def test_build_artifacts_on_v219_export(tmp_path):
    run_dir = tmp_path / 'v219_run'
    run_dir.mkdir()
    bt = REPO_ROOT / 'track1_live' / 'backtests'
    shutil.copy(bt / 'v2.19_result.csv', run_dir / 'result.csv')
    shutil.copy(bt / 'v2.19_position.csv', run_dir / 'position.csv')
    shutil.copy(bt / 'v2.19_transaction.csv', run_dir / 'transaction.csv')
    shutil.copy(bt / 'v2.19_log.txt', run_dir / 'log.txt')

    written = build_artifacts(
        str(run_dir),
        job_id='test_v219',
        ref_prefix=str(bt / 'v2.19'),
        initial_cash=100000.0,
    )
    assert set(written) == {'curve.json', 'positions.json', 'signals.json', 'transactions.json'}

    curve = json.loads((run_dir / 'curve.json').read_text(encoding='utf-8'))
    assert len(curve['dates']) == 876
    assert len(curve['ref_strategy_ret']) == 876
    assert len(curve['monthly_returns']) >= 40

    pos = json.loads((run_dir / 'positions.json').read_text(encoding='utf-8'))
    assert pos['categories'] == ['1000ETF', '主动小盘股', '成长ETF', '转债ETF', '红利', '现金']
    assert len(pos['dates']) == 876
    # Check total weight sums to ~100%
    day0_sum = sum(pos['weights'][c][0] for c in pos['categories'])
    assert 99.0 <= day0_sum <= 101.0
    assert len(pos['latest_snapshot']) > 0

    sig = json.loads((run_dir / 'signals.json').read_text(encoding='utf-8'))
    assert len(sig['rebalance_dates']) == 176
    assert len(sig['stuck_spells']) == 7
    assert len(sig['breaker_events']) == 15
    assert sig['breaker_events'][0]['code'] == '159992.XSHE'

    tx = json.loads((run_dir / 'transactions.json').read_text(encoding='utf-8'))
    assert tx['summary']['total_count'] == 519
    assert len(tx['by_symbol']) > 0
    assert tx['by_symbol'][0]['name'] == '通信ETF'


def test_backtester_progress_and_cancel(tmp_path):
    events = []

    def on_prog(snap):
        events.append(snap)

    summary = run_backtest(
        strategy_path=str(REPO_ROOT / 'track1_live' / 'strategy' / 'adaptive_satellite_v2.19.py'),
        start_date='2023-01-03',
        end_date='2023-02-28',
        initial_cash=100000.0,
        data_dir=str(REPO_ROOT / 'data' / 'jq'),
        out_dir=str(tmp_path / 'run_cancel'),
        progress_cb=on_prog,
        progress_every=3,
        should_cancel=lambda: len(events) >= 2,
    )
    assert summary['cancelled'] is True
    assert len(events) == 2
    assert events[0]['days_done'] == 1
    assert len(events[0]['curve_point']) == 4
    assert (tmp_path / 'run_cancel' / 'result.csv').is_file()


def test_cf_client_and_nonblocking_progress(tmp_path):
    received = {'auth_ok': True, 'heartbeat': 0, 'claim': 0, 'progress': [], 'uploads': {}, 'complete': None, 'acks': []}
    cancel_on_seq = {'val': 2}
    slow_mode = {'on': False}

    class MockHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _check_auth(self):
            if self.headers.get('Authorization') != 'Bearer secret-test-token':
                received['auth_ok'] = False
                self.send_response(401)
                self.end_headers()
                return False
            return True

        def _read_body(self):
            n = int(self.headers.get('Content-Length', '0'))
            return self.rfile.read(n) if n > 0 else b''

        def _send_json(self, code, obj):
            raw = json.dumps(obj).encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            if not self._check_auth():
                return
            raw = self._read_body()
            data = json.loads(raw.decode('utf-8')) if raw else {}
            if self.path == '/api/runner/heartbeat':
                received['heartbeat'] += 1
                self._send_json(200, {'ok': True, 'server_time': '2026-12-07T08:00:00Z', 'commands': [{'id': 7, 'job_id': 'other', 'type': 'cancel'}]})
            elif self.path.endswith('/claim'):
                received['claim'] += 1
                self._send_json(200, {'ok': True, 'cancel_requested': False})
            elif self.path.endswith('/progress'):
                if slow_mode['on']:
                    time.sleep(0.8)
                received['progress'].append(data)
                self._send_json(200, {'ok': True, 'cancel_requested': data.get('seq', 0) >= cancel_on_seq['val']})
            elif self.path.endswith('/complete'):
                received['complete'] = data
                self._send_json(200, {'ok': True})
            elif self.path.endswith('/ack'):
                received['acks'].append(self.path)
                self._send_json(200, {'ok': True})
            else:
                self._send_json(404, {'error': {'code': 'NOT_FOUND', 'message': self.path}})

        def do_PUT(self):
            if not self._check_auth():
                return
            raw = self._read_body()
            fname = self.path.rsplit('/', 1)[-1]
            received['uploads'][fname] = (self.headers.get('Content-Type'), len(raw))
            self._send_json(200, {'ok': True, 'key': f'runs/j1/{fname}'})

    server = socketserver.TCPServer(('127.0.0.1', 0), MockHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    try:
        # 1. Unconfigured client is silent no-op
        noop = CFClient(api_base='', runner_token='', secrets_path=str(tmp_path / 'missing.env'))
        assert not noop.enabled
        assert noop.heartbeat() == []

        # 2. Live mock roundtrip
        cf = CFClient(api_base=f'http://127.0.0.1:{port}', runner_token='secret-test-token', runner_id='mac.local')
        assert cf.enabled
        assert cf.runner_id == 'mac-local'

        cmds = cf.heartbeat(status='idle')
        assert len(cmds) == 1 and cmds[0]['id'] == 7
        assert cf.ack_command(7) is True

        spec = {
            'job_id': 'j1',
            'author': 'User',
            'strategy': 'track1_live/strategy/adaptive_satellite_v2.19.py',
            'start_date': '2023-01-03',
            'end_date': '2023-01-20',
            'initial_cash': 100000,
        }
        claim = cf.claim_job('j1', host='mac', pid=123, code_sha='abc123', spec=spec)
        assert claim['ok'] is True

        rep = ProgressReporter(cf, job_id='j1', code_sha='abc123', min_interval_sec=0.0, timeout_sec=0.3)
        rep.start()
        rep.emit({'current_date': '2023-01-03', 'days_done': 1, 'total_days': 10, 'progress_pct': 10.0, 'strategy_ret_pct': 0.1, 'benchmark_ret_pct': 0.2, 'max_dd_pct': 0.0, 'trade_count': 1, 'error_count': 0, 'curve_point': ['2023-01-03', 0.1, 0.2, 0.0], 'log_lines': ['line1']})
        rep.emit({'current_date': '2023-01-04', 'days_done': 2, 'total_days': 10, 'progress_pct': 20.0, 'strategy_ret_pct': 0.3, 'benchmark_ret_pct': 0.4, 'max_dd_pct': 0.0, 'trade_count': 2, 'error_count': 0, 'curve_point': ['2023-01-04', 0.3, 0.4, 0.0], 'log_lines': ['line2'], 'is_final': True})
        rep.stop(drain_timeout=3.0)

        assert [p['seq'] for p in received['progress']] == [1, 2]
        assert rep.cancel_requested is True

        # Non-blocking check under slow server
        slow_mode['on'] = True
        rep2 = ProgressReporter(cf, job_id='j1', code_sha='abc123', min_interval_sec=0.0, timeout_sec=0.15)
        rep2.start()
        t0 = time.monotonic()
        rep2.emit({'current_date': '2023-01-05', 'days_done': 3, 'total_days': 10, 'progress_pct': 30.0, 'strategy_ret_pct': 0.5, 'benchmark_ret_pct': 0.4, 'max_dd_pct': 0.0, 'trade_count': 2, 'error_count': 0, 'curve_point': None, 'log_lines': []})
        assert (time.monotonic() - t0) < 0.05
        rep2.stop(drain_timeout=1.0)
        slow_mode['on'] = False

        # Artifact upload + complete
        sample_json = tmp_path / 'curve.json'
        sample_json.write_text('{"dates":[]}', encoding='utf-8')
        assert cf.upload_artifact('j1', 'curve.json', str(sample_json)) is True
        assert 'curve.json' in received['uploads']
        assert received['uploads']['curve.json'][0] == 'application/json; charset=utf-8'

        assert cf.complete_job('j1', status='done', summary={'job_id': 'j1', 'total_return_pct': 1.2}, artifact_files=['curve.json']) is True
        assert received['complete']['status'] == 'done'
        assert received['auth_ok'] is True
    finally:
        server.shutdown()
        server.server_close()


def test_p0_3_heartbeat_daemon_latest_sample_and_upload_deadline(tmp_path):
    state = {'hb': 0, 'progress': [], 'cancelled': [], 'uploads': []}

    class Handler(http.server.BaseHTTPRequestHandler):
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
                cmds = [{'id': 9, 'job_id': 'j2', 'type': 'cancel'}] if state['hb'] >= 2 else []
                self._send(200, {'ok': True, 'commands': cmds})
            elif self.path.endswith('/progress'):
                state['progress'].append(body)
                self._send(200, {'ok': True, 'cancel_requested': False})
            else:
                self._send(200, {'ok': True})

        def do_PUT(self):
            n = int(self.headers.get('Content-Length', '0'))
            if n > 0:
                self.rfile.read(n)
            fname = self.path.rsplit('/', 1)[-1]
            # Simulate transactions.json failing with 502 while curve.json succeeds
            if fname == 'transactions.json':
                self._send(502, {'error': {'code': 'UPSTREAM', 'message': 'simulated R2 error'}})
                return
            state['uploads'].append(fname)
            self._send(200, {'ok': True})

    server = socketserver.TCPServer(('127.0.0.1', 0), Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()

    try:
        cf = CFClient(api_base=f'http://127.0.0.1:{port}', runner_token='tok', runner_id='mac')

        # 1. HeartbeatDaemon fires independently and delivers cancel callback
        hb = HeartbeatDaemon(cf, job_id='j2', code_sha='sha1', interval_sec=0.08, on_cancel=lambda c: state['cancelled'].append(c['id']))
        hb.start()
        time.sleep(0.28)
        hb.stop()
        assert state['hb'] >= 2
        assert 9 in state['cancelled']

        # 2. ProgressReporter retains LATEST sample inside throttle window and flushes on stop()
        rep = ProgressReporter(cf, job_id='j2', code_sha='sha1', min_interval_sec=5.0, timeout_sec=1.0)
        rep.start()
        rep.emit({'current_date': '2023-01-03', 'days_done': 1, 'total_days': 10, 'progress_pct': 10.0})
        rep.emit({'current_date': '2023-01-05', 'days_done': 5, 'total_days': 10, 'progress_pct': 50.0})
        rep.emit({'current_date': '2023-01-10', 'days_done': 9, 'total_days': 10, 'progress_pct': 90.0})
        rep.stop(drain_timeout=2.0)
        # First sample (10%) sent immediately, intermediate 50% overwritten by 90% and flushed on stop()
        assert [p['progress_pct'] for p in state['progress']] == [10.0, 90.0]

        # 3. Single artifact upload failure returns False quickly within wall deadline without blocking other files
        f_curve = tmp_path / 'curve.json'
        f_tx = tmp_path / 'transactions.json'
        f_curve.write_text('{}', encoding='utf-8')
        f_tx.write_text('{}', encoding='utf-8')
        t0 = time.monotonic()
        assert cf.upload_artifact('j2', 'curve.json', str(f_curve), timeout=1.0, retries=2, max_wall_sec=2.0) is True
        assert cf.upload_artifact('j2', 'transactions.json', str(f_tx), timeout=1.0, retries=2, max_wall_sec=1.5) is False
        assert (time.monotonic() - t0) < 3.0
        assert state['uploads'] == ['curve.json']
    finally:
        server.shutdown()
        server.server_close()


def test_p1_3_git_spec_cancel_requested_skips_when_cf_offline(tmp_path, monkeypatch):
    import runner.mac_runner as mr

    fake_repo = tmp_path / 'repo'
    fake_repo.mkdir()
    monkeypatch.setattr(mr, 'REPO_ROOT', str(fake_repo))
    monkeypatch.setattr(mr, 'run_cmd', lambda cmd, cwd=None, check=True: type('P', (), {'returncode': 0, 'stdout': 'abc1234\n', 'stderr': ''})())
    pushed = []
    monkeypatch.setattr(mr, 'safe_push_results', lambda br, paths, msg: (pushed.append((br, list(paths), msg)) or (True, None)))

    noop_cf = CFClient(api_base='', runner_token='', secrets_path=str(tmp_path / 'no.env'))
    assert not noop_cf.enabled

    cancelled_spec = {
        'job_id': 'job_git_cancelled',
        'author': 'User',
        'strategy': 'track1_live/strategy/adaptive_satellite_v2.19.py',
        'start_date': '2023-01-03',
        'end_date': '2023-01-20',
        'initial_cash': 100000,
        'cancel_requested': True,
    }
    mr.execute_job(
        job_id='job_git_cancelled',
        spec=cancelled_spec,
        data_dir=str(REPO_ROOT / 'data' / 'jq'),
        results_branch='runner-results',
        cf=noop_cf,
        pending_commands=[],
    )
    st_file = fake_repo / 'runs' / 'job_git_cancelled' / 'status.json'
    assert st_file.is_file()
    st = json.loads(st_file.read_text(encoding='utf-8'))
    assert st['status'] == 'cancelled'
    assert not (fake_repo / 'runs' / 'job_git_cancelled' / 'summary.json').exists()
    assert len(pushed) == 1
