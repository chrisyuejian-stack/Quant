# -*- coding: utf-8 -*-
"""Tests for Local Hub self-updater (auto web rebuild + self hot-restart) & /api/paper/* endpoints."""
import json
import threading
import urllib.request
from unittest import mock

from runner import local_hub as lh


def test_local_hub_self_updater_rebuilds_web_and_restarts_on_source_change(tmp_path):
    repo = tmp_path / 'repo'
    web_dir = repo / 'web'
    (web_dir / 'node_modules').mkdir(parents=True)
    (web_dir / 'dist').mkdir(parents=True)
    (web_dir / 'dist' / 'index.html').write_text('<html>v1</html>', encoding='utf-8')
    state_file = tmp_path / 'state' / 'runner_state.json'

    fake_hub_py = tmp_path / 'local_hub_copy.py'
    fake_hub_py.write_text('x = 1\n', encoding='utf-8')

    restarted = []
    updater = lh.LocalHubSelfUpdater(
        repo_root=str(repo),
        state_file=str(state_file),
        interval_sec=5.0,
        on_restart_requested=lambda: restarted.append(True),
    )
    updater.hub_file = str(fake_hub_py)
    updater.startup_hub_sha = lh._file_sha256(str(fake_hub_py))

    sha_map = {
        'HEAD:web': 'web_v1',
        'HEAD:web/package-lock.json': 'lock_v1',
    }
    cmds = []

    def fake_run(cmd, **kw):
        cmds.append(list(cmd))
        m = mock.Mock()
        m.returncode = 0
        m.stdout = 'built'
        m.stderr = ''
        return m

    with mock.patch.object(lh, '_git_object_sha_hub', side_effect=lambda spec, _r: sha_map.get(spec, '')), \
         mock.patch.object(lh.shutil, 'which', return_value='/opt/homebrew/bin/npm'), \
         mock.patch.object(lh.subprocess, 'run', side_effect=fake_run):
        # 1. Initial web change triggers install (lock not stamped) + build
        r1 = updater.check_once()
        assert r1['web_rebuilt'] is True
        assert r1['hub_restart_needed'] is False
        assert any('build' in c for c in cmds)

        # 2. Second pass with unchanged SHAs is a 100% no-op
        cmds.clear()
        r2 = updater.check_once()
        assert r2['web_rebuilt'] is False
        assert r2['hub_restart_needed'] is False
        assert cmds == []

        # 3. Web updates (same lock) + local_hub.py updates -> rebuilds web (no install!) AND requests self-restart
        sha_map['HEAD:web'] = 'web_v2'
        fake_hub_py.write_text('x = 2\n', encoding='utf-8')
        r3 = updater.check_once()
        assert r3['web_rebuilt'] is True
        assert r3['hub_restart_needed'] is True
        assert updater.restart_requested is True
        assert restarted == [True]
        assert any('build' in c for c in cmds)
        assert not any('install' in c for c in cmds)


def test_local_hub_paper_endpoints_and_no_store_index_html(tmp_path):
    repo = tmp_path / 'repo'
    dist = repo / 'web' / 'dist'
    dist.mkdir(parents=True)
    (dist / 'index.html').write_text('<html>new_gui</html>', encoding='utf-8')

    paper_cache = tmp_path / 'paper_cache' / 'paper_v121_agg_100k'
    paper_cache.mkdir(parents=True)
    (paper_cache / 'latest_snapshot.json').write_text(
        json.dumps({
            'name': 'TriLeg V1.2.1 Agg (10万)',
            'strategy': 'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
            'last_trade_date': '2026-12-11',
            'total_value': 106050.16,
            'total_return_pct': 6.05,
        }),
        encoding='utf-8',
    )

    store = lh.LocalHubStore(
        repo_root=str(repo),
        data_dir=str(tmp_path / 'data'),
        state_file=str(tmp_path / 'runner_state.json'),
        local_queue_dir=str(tmp_path / 'queue'),
        web_dist_dir=str(dist),
    )
    store.paper_cache_dir = str(tmp_path / 'paper_cache')
    store.cf_api_base = ''  # Force offline local paper_cache fallback

    srv = lh.create_server(store, host='127.0.0.1', port=0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        # 1. index.html must be served with no-store so newly rebuilt GUI never gets stuck in browser cache
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/') as resp:
            assert resp.status == 200
            assert 'no-store' in (resp.headers.get('Cache-Control') or '')
            assert 'new_gui' in resp.read().decode('utf-8')

        # 2. Offline GET /api/paper/portfolios & detail fall back to paper_cache cleanly
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/paper/portfolios') as resp:
            data = json.loads(resp.read().decode('utf-8'))
            assert data['offline_fallback'] is True
            assert len(data['portfolios']) == 1
            assert data['portfolios'][0]['portfolio_id'] == 'paper_v121_agg_100k'
            assert data['portfolios'][0]['total_value'] == 106050.16

        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/paper/portfolios/paper_v121_agg_100k') as resp:
            det = json.loads(resp.read().decode('utf-8'))
            assert det['portfolio']['total_return_pct'] == 6.05

        # 3. PATCH & DELETE route cleanly through proxy_paper_api
        with mock.patch.object(store, 'proxy_paper_api', return_value=(200, {'ok': True, 'patched': True})) as m_proxy:
            req = urllib.request.Request(
                f'http://127.0.0.1:{port}/api/paper/portfolios/paper_v121_agg_100k',
                data=json.dumps({'initial_cash': 100000}).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='PATCH',
            )
            with urllib.request.urlopen(req) as resp:
                body = json.loads(resp.read().decode('utf-8'))
                assert body['patched'] is True
            m_proxy.assert_called_once_with('PATCH', '/api/paper/portfolios/paper_v121_agg_100k', {'initial_cash': 100000})

        with mock.patch.object(store, 'proxy_paper_api', return_value=(200, {'ok': True, 'deleted': 'p1'})) as m_del:
            req_d = urllib.request.Request(
                f'http://127.0.0.1:{port}/api/paper/portfolios/p1',
                method='DELETE',
            )
            with urllib.request.urlopen(req_d) as resp:
                assert json.loads(resp.read().decode('utf-8'))['deleted'] == 'p1'
            m_del.assert_called_once_with('DELETE', '/api/paper/portfolios/p1')
    finally:
        srv.shutdown()
        srv.server_close()
