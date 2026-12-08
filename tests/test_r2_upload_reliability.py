"""Unit tests for gzip R2 artifact upload, fallback downgrade, and backfill_r2.py."""
from __future__ import annotations

import gzip
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading

from runner.backfill_r2 import backfill_missing_r2
from runner.cf_client import CFClient


def test_cf_client_gzip_upload_and_backfill_r2(tmp_path):
    received = {}
    r2_present = {'job_bf_1': ['curve.json']}
    reject_gzip_once = {'flag': False}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_GET(self):
            if self.path.startswith('/api/jobs'):
                body = json.dumps({
                    'items': [
                        {
                            'job': {'job_id': 'job_bf_1', 'status': 'done'},
                            'run': {
                                # Simulate stale D1 list polluted by old syncGitHub!
                                'artifact_files': ['curve.json', 'positions.json', 'log.txt'],
                                'error': '部分图表产物上传失败（缺失: positions.json）',
                            },
                        }
                    ]
                }).encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if self.path == '/api/runner/jobs/job_bf_1/artifacts':
                body = json.dumps({
                    'ok': True,
                    'job_id': 'job_bf_1',
                    'artifact_files': r2_present['job_bf_1'],
                }).encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            self.send_response(404)
            self.end_headers()

        def do_PUT(self):
            length = int(self.headers.get('Content-Length', '0'))
            raw = self.rfile.read(length)
            enc = (self.headers.get('X-Upload-Encoding') or '').lower()
            name = self.path.rsplit('/', 1)[-1]
            if reject_gzip_once['flag'] and enc == 'gzip':
                reject_gzip_once['flag'] = False
                self.send_response(415)
                self.end_headers()
                return
            decoded = gzip.decompress(raw) if enc == 'gzip' else raw
            received[name] = {
                'encoding': enc,
                'wire_len': len(raw),
                'raw_len': len(decoded),
                'body': decoded,
            }
            if name not in r2_present['job_bf_1']:
                r2_present['job_bf_1'].append(name)
            resp = json.dumps({'ok': True}).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

    srv = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    try:
        runs_dir = tmp_path / 'runs'
        run_dir = runs_dir / 'job_bf_1'
        run_dir.mkdir(parents=True)
        # Highly compressible realistic JSON + log files (>1024 bytes)
        (run_dir / 'curve.json').write_text(json.dumps({'dates': ['2024-01-02'] * 200}), encoding='utf-8')
        (run_dir / 'positions.json').write_text(json.dumps({'rows': [{'c': '511260'}] * 300}), encoding='utf-8')
        (run_dir / 'signals.json').write_text(json.dumps({'events': ['ok'] * 200}), encoding='utf-8')
        (run_dir / 'transactions.json').write_text(json.dumps({'rows': [{'p': 10.0}] * 200}), encoding='utf-8')
        (run_dir / 'log.txt').write_text(('2024-01-02 INFO rebalance ok\n') * 300, encoding='utf-8')

        cf = CFClient(api_base=f'http://127.0.0.1:{port}', runner_token='tok-test')

        # 1) Backfill uses real R2 list (only curve.json present, even though D1 had positions/log)
        stats = backfill_missing_r2(cf, str(runs_dir))
        assert stats['repaired_jobs'] == 1
        assert stats['failed_files'] == 0
        # positions.json, signals.json, transactions.json, log.txt uploaded; curve.json also re-checked due to partial err
        assert 'positions.json' in received
        assert 'log.txt' in received
        assert received['positions.json']['encoding'] == 'gzip'
        assert received['positions.json']['wire_len'] < received['positions.json']['raw_len'] / 5
        assert received['log.txt']['encoding'] == 'gzip'
        assert received['log.txt']['wire_len'] < received['log.txt']['raw_len'] / 10

        # 2) Verify graceful downgrade to raw upload if an older Worker returns HTTP 415
        reject_gzip_once['flag'] = True
        ok = cf.upload_artifact('job_bf_1', 'log.txt', str(run_dir / 'log.txt'))
        assert ok is True
        assert received['log.txt']['encoding'] == ''
    finally:
        srv.shutdown()
        srv.server_close()
