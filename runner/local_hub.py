# -*- coding: utf-8 -*-
"""
Mac mini 本地 5ms 零延迟量化研究工作台（Local Hub）。

核心作用：
- 直接托管同一套构建产物 `web/dist/`（纯 Python 标准库 ThreadingHTTPServer，零额外依赖）；
- 实现与 Cloudflare Worker 完全同协议的 `/api/*` 接口，直接读写 Mac mini 本地磁盘：
  - `GET /api/overview` / `/api/jobs` / `/api/jobs/:id` / `/api/jobs/:id/live` / `/api/jobs/:id/artifacts/:name`
  - `GET /api/strategies` / `/api/compare` / `/api/market/reference`
  - `POST /api/jobs` / `/api/sweeps` / `/api/jobs/:id/cancel` / `/api/sync`
- 在本机打开 `http://127.0.0.1:8787` 或同屋 Wi-Fi 手机/笔记本打开 `http://<Mac-mini局域网IP>:8787`：
  - 响应延迟 ~3~5ms（不绕跨境 Cloudflare / GitHub）；
  - 提交任务写入 `~/jqsim/local_queue/`，`mac_runner.py --loop 3` 1~3 秒内即刻开跑；
  - 跑完本地生成 JSON 后 0.3 秒直接出图，同时由 `mac_runner.py` 在后台静默同步到 Cloudflare / GitHub。
"""
import argparse
import datetime as dt
import glob
import http.server
import json
import mimetypes
import os
import re
import socket
import socketserver
import sys
import threading
import time
import urllib.parse
import uuid
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

SAFE_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')
ALLOWED_ARTIFACTS = {
    'curve.json': 'application/json; charset=utf-8',
    'positions.json': 'application/json; charset=utf-8',
    'signals.json': 'application/json; charset=utf-8',
    'transactions.json': 'application/json; charset=utf-8',
    'records.json': 'application/json; charset=utf-8',
    'log.txt': 'text/plain; charset=utf-8',
    'result.csv': 'text/csv; charset=utf-8',
    'transaction.csv': 'text/csv; charset=utf-8',
    'position.csv': 'text/csv; charset=utf-8',
}

REFERENCE_MAP = {
    'CSI300': ('沪深300', '000300.XSHG', 'CN', ['000300.XSHG', '510300.XSHG']),
    'CSI500': ('中证500', '000905.XSHG', 'CN', ['000905.XSHG', '510500.XSHG']),
    'CSI1000': ('中证1000', '000852.XSHG', 'CN', ['000852.XSHG', '512100.XSHG']),
    'SSE50': ('上证50', '000016.XSHG', 'CN', ['000016.XSHG', '510050.XSHG']),
    'SSEC': ('上证综指', '000001.XSHG', 'CN', ['000001.XSHG']),
    'CHINEXT': ('创业板指', '399006.XSHE', 'CN', ['399006.XSHE', '159915.XSHE']),
    'STAR50': ('科创50', '000688.XSHG', 'CN', ['000688.XSHG', '588000.XSHG']),
    'SPX': ('标普500 (ETF代理)', '513500.XSHG', 'GLOBAL', ['513500.XSHG']),
    'NDX': ('纳斯达克100 (ETF代理)', '513100.XSHG', 'GLOBAL', ['513100.XSHG']),
    'HSI': ('恒生指数 (ETF代理)', '159920.XSHE', 'GLOBAL', ['159920.XSHE']),
    'GOLD': ('黄金 (ETF代理)', '518880.XSHG', 'GLOBAL', ['518880.XSHG']),
}


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _is_safe_id(val: str) -> bool:
    return bool(val and SAFE_ID_RE.fullmatch(val) and '..' not in val)


def _is_allowed_strategy_path(p: str) -> bool:
    if not p or p.startswith('/') or '\\' in p or not p.endswith('.py'):
        return False
    segs = p.split('/')
    if any((not s) or s in ('.', '..') or s.startswith('.') or s.startswith('_') for s in segs):
        return False
    fname = segs[-1]
    if fname.startswith('_') or fname.lower().startswith('test_'):
        return False
    return bool(
        re.fullmatch(r'track1_live/strategy/[^/]+\.py', p)
        or re.fullmatch(r'track2_research/(?:[^/]+/)*[^/]+\.py', p)
    )


def _read_json(path: str) -> Optional[Any]:
    if not os.path.isfile(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def _atomic_write_json(path: str, payload: dict):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f'{path}.tmp.{os.getpid()}.{threading.get_ident()}'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _mtime_iso(path: str) -> str:
    try:
        ts = os.path.getmtime(path)
        return dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    except OSError:
        return now_iso()


def _pid_alive(pid: Any) -> bool:
    try:
        p = int(pid)
        if p <= 0:
            return False
        os.kill(p, 0)
        return True
    except Exception:
        return False


class LocalHubStore:
    def __init__(
        self,
        repo_root: str = REPO_ROOT,
        data_dir: Optional[str] = None,
        state_file: Optional[str] = None,
        local_queue_dir: Optional[str] = None,
        web_dist_dir: Optional[str] = None,
    ):
        self.repo_root = os.path.abspath(repo_root)
        jq_home = os.path.expanduser('~/jqsim')
        self.data_dir = os.path.abspath(data_dir or os.environ.get('JQ_DATA_DIR') or os.path.join(jq_home, 'data'))
        self.state_file = os.path.abspath(state_file or os.environ.get('JQ_RUNNER_STATE_FILE') or os.path.join(jq_home, 'runner_state.json'))
        self.local_queue_dir = os.path.abspath(local_queue_dir or os.environ.get('JQ_LOCAL_QUEUE_DIR') or os.path.join(jq_home, 'local_queue'))
        self.web_dist_dir = os.path.abspath(web_dist_dir or os.path.join(self.repo_root, 'web', 'dist'))
        os.makedirs(self.local_queue_dir, exist_ok=True)
        self._ref_cache: Dict[str, dict] = {}
        self._ref_lock = threading.Lock()

    def get_runner_status(self) -> dict:
        st = _read_json(self.state_file)
        if isinstance(st, dict):
            last_seen = str(st.get('last_seen_at') or '')
            fresh = False
            try:
                ts = dt.datetime.fromisoformat(last_seen.replace('Z', '+00:00')).timestamp()
                fresh = (time.time() - ts) <= 90.0
            except Exception:
                fresh = False
            online = fresh or _pid_alive(st.get('pid'))
            return {
                'runner_id': str(st.get('runner_id') or socket.gethostname()),
                'hostname': st.get('hostname') or socket.gethostname(),
                'status': str(st.get('status') or 'idle') if online else 'offline',
                'online': bool(online),
                'current_job_id': st.get('current_job_id'),
                'code_sha': st.get('code_sha'),
                'data_summary': st.get('data_summary') or {},
                'last_seen_at': last_seen or now_iso(),
                'mode': 'local_hub',
            }
        return {
            'runner_id': socket.gethostname(),
            'hostname': socket.gethostname(),
            'status': 'offline',
            'online': False,
            'current_job_id': None,
            'code_sha': None,
            'data_summary': {},
            'last_seen_at': None,
            'mode': 'local_hub',
        }

    def _collect_job_specs(self) -> Dict[str, Tuple[dict, str, str]]:
        """Collect all known jobs from local_queue, jobs/, and runs/. Value: (spec, source, created_iso)."""
        found: Dict[str, Tuple[dict, str, str]] = {}

        # 1. GitHub-tracked jobs/<id>/spec.json
        for p in glob.glob(os.path.join(self.repo_root, 'jobs', '*', 'spec.json')):
            spec = _read_json(p)
            if not isinstance(spec, dict):
                continue
            jid = str(spec.get('job_id') or os.path.basename(os.path.dirname(p)))
            if not _is_safe_id(jid):
                continue
            found[jid] = (spec, 'github', str(spec.get('created_at') or _mtime_iso(p)))

        # 2. Runs directory runs/<id>/spec.json (or summary.json fallback)
        runs_root = os.path.join(self.repo_root, 'runs')
        if os.path.isdir(runs_root):
            for name in os.listdir(runs_root):
                if not _is_safe_id(name):
                    continue
                rdir = os.path.join(runs_root, name)
                if not os.path.isdir(rdir):
                    continue
                if name in found:
                    continue
                sp = _read_json(os.path.join(rdir, 'spec.json'))
                if isinstance(sp, dict):
                    found[name] = (sp, 'local', str(sp.get('created_at') or _mtime_iso(os.path.join(rdir, 'spec.json'))))
                    continue
                sm = _read_json(os.path.join(rdir, 'summary.json'))
                if isinstance(sm, dict):
                    synth = {
                        'job_id': name,
                        'author': sm.get('author', 'Runner'),
                        'strategy': sm.get('strategy', ''),
                        'start_date': sm.get('start_date', ''),
                        'end_date': sm.get('end_date', ''),
                        'initial_cash': sm.get('initial_cash', 100000),
                        'benchmark': sm.get('benchmark', '000300.XSHG'),
                        'price_mode': sm.get('price_mode', 'open'),
                        'params_override': sm.get('params_override') or {},
                        'reconcile_against': None,
                        'notes': sm.get('notes', ''),
                    }
                    found[name] = (synth, 'local', _mtime_iso(os.path.join(rdir, 'summary.json')))

        # 3. Local Hub queued specs (newest priority for queued local submissions)
        if os.path.isdir(self.local_queue_dir):
            for p in glob.glob(os.path.join(self.local_queue_dir, '*.json')):
                if p.endswith('.tmp'):
                    continue
                spec = _read_json(p)
                if not isinstance(spec, dict):
                    continue
                jid = str(spec.get('job_id') or os.path.basename(p).removesuffix('.json'))
                if not _is_safe_id(jid):
                    continue
                found[jid] = (spec, 'local', str(spec.get('created_at') or _mtime_iso(p)))

        return found

    def build_job_detail(self, job_id: str, spec_entry: Optional[Tuple[dict, str, str]] = None) -> Optional[dict]:
        if not _is_safe_id(job_id):
            return None
        if spec_entry is None:
            specs = self._collect_job_specs()
            spec_entry = specs.get(job_id)
            if spec_entry is None:
                return None

        spec, source, created_at = spec_entry
        rdir = os.path.join(self.repo_root, 'runs', job_id)
        status_obj = _read_json(os.path.join(rdir, 'status.json')) if os.path.isdir(rdir) else None
        summary_obj = _read_json(os.path.join(rdir, 'summary.json')) if os.path.isdir(rdir) else None
        reconcile_obj = _read_json(os.path.join(rdir, 'reconcile.json')) if os.path.isdir(rdir) else None
        live_obj = _read_json(os.path.join(rdir, '.live.json')) if os.path.isdir(rdir) else None

        # When spec.json lacks explicit created_at (e.g. git reset clobbered file mtime),
        # prefer authoritative run started_at / finished_at from status.json over bogus file mtime.
        has_explicit_created = bool(spec.get('created_at'))
        if not has_explicit_created and isinstance(status_obj, dict):
            run_ts = status_obj.get('started_at') or status_obj.get('finished_at') or status_obj.get('updated_at')
            if isinstance(run_ts, str) and run_ts.strip():
                created_at = run_ts.strip()

        cancel_flag = bool(spec.get('cancel_requested')) or os.path.isfile(
            os.path.join(self.local_queue_dir, f'{job_id}.cancel')
        )

        status = 'queued'
        updated_at = created_at
        if isinstance(status_obj, dict) and status_obj.get('status'):
            status = str(status_obj['status'])
            updated_at = str(status_obj.get('updated_at') or status_obj.get('finished_at') or updated_at)
        elif isinstance(summary_obj, dict):
            status = 'done'
            updated_at = _mtime_iso(os.path.join(rdir, 'summary.json'))

        if isinstance(live_obj, dict) and status == 'running':
            updated_at = str(live_obj.get('updated_at') or updated_at)

        artifact_files: List[str] = []
        if os.path.isdir(rdir):
            for fname in ALLOWED_ARTIFACTS:
                if os.path.isfile(os.path.join(rdir, fname)):
                    artifact_files.append(fname)

        run_obj: Optional[dict] = None
        if isinstance(summary_obj, dict) or isinstance(status_obj, dict):
            run_obj = {}
            if isinstance(summary_obj, dict):
                run_obj.update(summary_obj)
            if isinstance(status_obj, dict):
                for k in ('status', 'host', 'pid', 'code_sha', 'started_at', 'finished_at', 'elapsed_seconds', 'error', 'updated_at'):
                    if status_obj.get(k) is not None:
                        run_obj[k] = status_obj[k]
            run_obj['job_id'] = job_id
            run_obj.setdefault('status', status)
            if reconcile_obj is not None and 'reconcile' not in run_obj:
                run_obj['reconcile'] = reconcile_obj
            run_obj['artifact_files'] = artifact_files
            run_obj.setdefault('updated_at', updated_at)

        job_rec = {
            'job_id': job_id,
            'source': source,
            'author': str(spec.get('author') or 'User'),
            'strategy': str(spec.get('strategy') or ''),
            'start_date': str(spec.get('start_date') or ''),
            'end_date': str(spec.get('end_date') or ''),
            'initial_cash': float(spec.get('initial_cash') or 100000.0),
            'benchmark': str(spec.get('benchmark') or '000852.XSHG'),
            'price_mode': str(spec.get('price_mode') or 'open'),
            'params_override': spec.get('params_override') or {},
            'reconcile_against': spec.get('reconcile_against'),
            'notes': str(spec.get('notes') or ''),
            'status': status,
            'cancel_requested': cancel_flag,
            'github_path': f'jobs/{job_id}/spec.json',
            'created_at': created_at,
            'updated_at': updated_at,
        }
        return {
            'job': job_rec,
            'run': run_obj,
            'live': live_obj if status in ('running', 'uploading') else None,
        }

    def list_all_details(self) -> List[dict]:
        specs = self._collect_job_specs()
        items: List[dict] = []
        for jid, entry in specs.items():
            d = self.build_job_detail(jid, entry)
            if d:
                items.append(d)

        def _sort_key(x: dict):
            j = x['job']
            r = x.get('run') or {}
            st = j.get('status')
            # Running/uploading first (2), queued second (1), terminal third (0) when reverse=True
            prio = 2 if st in ('running', 'uploading') else (1 if st == 'queued' else 0)
            ts = str(r.get('started_at') or r.get('finished_at') or j.get('created_at') or '')
            return (prio, ts, str(j.get('created_at') or ''), str(j['job_id']))

        items.sort(key=_sort_key, reverse=True)
        return items

    def get_overview(self) -> dict:
        all_items = self.list_all_details()
        counts = {'total': len(all_items), 'queued': 0, 'running': 0, 'uploading': 0, 'done': 0, 'failed': 0, 'cancelled': 0}
        active = None
        for item in all_items:
            st = item['job']['status']
            if st in counts:
                counts[st] += 1
            if active is None and st in ('running', 'uploading'):
                active = item
        return {
            'runner': self.get_runner_status(),
            'stats': counts,
            'active_job': active,
            'recent_jobs': all_items[:10],
        }

    def query_jobs(
        self,
        status: Optional[str] = None,
        author: Optional[str] = None,
        strategy: Optional[str] = None,
        track: Optional[str] = None,
        q: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict:
        items = self.list_all_details()
        out = []
        ql = (q or '').strip().lower()
        for x in items:
            j = x['job']
            if status and j['status'] != status:
                continue
            if author and j['author'] != author:
                continue
            if strategy and j['strategy'] != strategy:
                continue
            if track == 'track1' and not j['strategy'].startswith('track1_live/'):
                continue
            if track == 'track2' and not j['strategy'].startswith('track2_research/'):
                continue
            is_factory = j['strategy'].startswith('track2_research/factory/') or ('_rf_w' in j['job_id'])
            if track == 'live_core' and is_factory:
                continue
            if track == 'factory' and not is_factory:
                continue
            if track == 'vault' and '_rf_vault_' not in j['job_id']:
                continue
            if ql:
                hay = f"{j['job_id']} {j['notes']} {j['strategy']} {j['author']}".lower()
                if ql not in hay:
                    continue
            out.append(x)
        return {
            'items': out[offset:offset + limit],
            'total': len(out),
        }

    def create_job(self, raw: dict) -> Tuple[int, dict]:
        strat = str(raw.get('strategy') or '').strip()
        if not _is_allowed_strategy_path(strat):
            return 400, {'error': {'code': 'INVALID_SPEC', 'message': 'Invalid strategy path'}}
        start_d = str(raw.get('start_date') or '')
        end_d = str(raw.get('end_date') or '')
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', start_d) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', end_d) or start_d > end_d:
            return 400, {'error': {'code': 'INVALID_SPEC', 'message': 'Invalid date range'}}
        job_id = str(raw.get('job_id') or '').strip()
        if not job_id:
            job_id = f"{now_iso()[:10]}_{uuid.uuid4().hex[:16]}_local"
        if not _is_safe_id(job_id):
            return 400, {'error': {'code': 'INVALID_ID', 'message': 'Invalid job_id'}}
        if self.build_job_detail(job_id) is not None:
            return 409, {'error': {'code': 'JOB_EXISTS', 'message': 'Job already exists'}}

        created = now_iso()
        spec = {
            'job_id': job_id,
            'author': str(raw.get('author') or 'User')[:100],
            'strategy': strat,
            'start_date': start_d,
            'end_date': end_d,
            'initial_cash': float(raw.get('initial_cash') or 100000.0),
            'benchmark': str(raw.get('benchmark') or '000852.XSHG'),
            'price_mode': str(raw.get('price_mode') or 'open'),
            'params_override': raw.get('params_override') or {},
            'reconcile_against': raw.get('reconcile_against'),
            'notes': str(raw.get('notes') or '')[:2000],
            'created_at': created,
        }
        _atomic_write_json(os.path.join(self.local_queue_dir, f'{job_id}.json'), spec)
        _atomic_write_json(os.path.join(self.repo_root, 'runs', job_id, 'spec.json'), spec)
        det = self.build_job_detail(job_id)
        return 201, {'job': det['job'] if det else spec, 'local_only': True}

    def create_sweep(self, raw: dict) -> Tuple[int, dict]:
        strat = str(raw.get('strategy') or '').strip()
        if not _is_allowed_strategy_path(strat):
            return 400, {'error': {'code': 'INVALID_SPEC', 'message': 'Invalid strategy path'}}
        start_d = str(raw.get('start_date') or '')
        end_d = str(raw.get('end_date') or '')
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', start_d) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', end_d) or start_d > end_d:
            return 400, {'error': {'code': 'INVALID_SPEC', 'message': 'Invalid date range'}}
        ax = raw.get('axis_x') or {}
        ay = raw.get('axis_y')
        x_key = str(ax.get('key') or '').strip()
        x_vals = list(ax.get('values') or [])
        y_key = str(ay.get('key') or '').strip() if isinstance(ay, dict) else ''
        y_vals = list(ay.get('values') or []) if isinstance(ay, dict) else [None]
        if not x_key or len(x_vals) < 2:
            return 400, {'error': {'code': 'INVALID_SWEEP', 'message': 'axis_x requires >= 2 values'}}
        if y_key and y_key == x_key:
            return 400, {'error': {'code': 'INVALID_SWEEP', 'message': 'axis_x and axis_y must differ'}}
        total = len(x_vals) * len(y_vals)
        if total < 2 or total > 25:
            return 400, {'error': {'code': 'INVALID_SWEEP', 'message': f'Sweep size must be 2..25 (got {total})'}}

        date_part = now_iso()[:10]
        rand_hex = uuid.uuid4().hex[:8]
        sweep_id = f"swp_{date_part.replace('-', '')}_{rand_hex}"
        clean_name = re.sub(r'[\[\]\r\n]', '', str(raw.get('sweep_name') or (f'{x_key}x{y_key}' if y_key else x_key)))[:60]
        base_params = dict(raw.get('base_params') or {})
        user_notes = str(raw.get('notes') or '').strip()
        job_ids: List[str] = []
        seq = 0
        for yv in y_vals:
            for xv in x_vals:
                jid = f'{date_part}_{rand_hex}_s{seq:02d}'
                seq += 1
                po = dict(base_params)
                po[x_key] = xv
                if y_key:
                    po[y_key] = yv
                tag = f"[SWEEP:{sweep_id} x={x_key}:{json.dumps(xv)}" + (f" y={y_key}:{json.dumps(yv)}" if y_key else '') + f" name={clean_name}]"
                code, resp = self.create_job({
                    'job_id': jid,
                    'author': raw.get('author') or 'User',
                    'strategy': strat,
                    'start_date': start_d,
                    'end_date': end_d,
                    'initial_cash': raw.get('initial_cash') or 100000.0,
                    'benchmark': raw.get('benchmark') or '000852.XSHG',
                    'price_mode': raw.get('price_mode') or 'open',
                    'params_override': po,
                    'reconcile_against': raw.get('reconcile_against'),
                    'notes': f'{tag} {user_notes}'.strip(),
                })
                if code != 201:
                    return code, resp
                job_ids.append(jid)
        return 201, {'sweep_id': sweep_id, 'count': len(job_ids), 'job_ids': job_ids}

    def cancel_job(self, job_id: str) -> Tuple[int, dict]:
        det = self.build_job_detail(job_id)
        if det is None:
            return 404, {'error': {'code': 'JOB_NOT_FOUND', 'message': 'Unknown job'}}
        if det['job']['status'] in ('done', 'failed', 'cancelled'):
            return 200, {'ok': True, 'cancel_requested': True}
        cancel_flag = os.path.join(self.local_queue_dir, f'{job_id}.cancel')
        with open(cancel_flag, 'w', encoding='utf-8') as f:
            f.write(now_iso())
        # If still queued locally, immediately mark cancelled
        if det['job']['status'] == 'queued':
            _atomic_write_json(
                os.path.join(self.repo_root, 'runs', job_id, 'status.json'),
                {'job_id': job_id, 'status': 'cancelled', 'finished_at': now_iso(), 'updated_at': now_iso()},
            )
            qpath = os.path.join(self.local_queue_dir, f'{job_id}.json')
            if os.path.isfile(qpath):
                try:
                    os.remove(qpath)
                except OSError:
                    pass
        return 200, {'ok': True, 'cancel_requested': True, 'github_updated': False}

    def list_strategies(self) -> dict:
        py_files: List[str] = []
        for pattern in (
            os.path.join(self.repo_root, 'track1_live', 'strategy', '*.py'),
            os.path.join(self.repo_root, 'track2_research', '**', '*.py'),
        ):
            for p in glob.glob(pattern, recursive=True):
                rel = os.path.relpath(p, self.repo_root).replace(os.sep, '/')
                if _is_allowed_strategy_path(rel):
                    py_files.append(rel)
        py_files = sorted(set(py_files))

        strategies_out: List[dict] = []
        presets_out: List[dict] = []
        for rel in py_files:
            track = 'track2' if rel.startswith('track2_research/') else 'track1'
            parts = rel.split('/')
            idea_group = parts[2] if (track == 'track2' and len(parts) >= 4 and parts[1] == 'ideas') else ('live' if track == 'track1' else 'general')
            stem = rel[:-3]
            parent = os.path.dirname(rel)
            meta = _read_json(os.path.join(self.repo_root, f'{stem}.meta.json')) or _read_json(os.path.join(self.repo_root, parent, 'quant_meta.json')) or {}
            is_v219 = rel == 'track1_live/strategy/adaptive_satellite_v2.19.py'
            default_bm = str(meta.get('benchmark') or ('000852.XSHG' if 'adaptive_satellite' in rel else '000300.XSHG'))
            raw_presets = meta.get('presets') if isinstance(meta.get('presets'), list) else []
            norm_presets = []
            for idx, pr in enumerate(raw_presets):
                if not isinstance(pr, dict):
                    continue
                sp = dict(pr.get('spec') or {})
                sp.setdefault('strategy', rel)
                sp.setdefault('start_date', '2023-01-03')
                sp.setdefault('end_date', '2026-08-14')
                sp.setdefault('initial_cash', 100000)
                sp.setdefault('benchmark', default_bm)
                sp.setdefault('price_mode', 'open')
                sp.setdefault('params_override', {})
                sp.setdefault('reconcile_against', None)
                item_p = {
                    'id': str(pr.get('id') or f'{os.path.basename(stem)}_{idx}'),
                    'name': str(pr.get('name') or f'预设 {idx + 1}'),
                    'description': str(pr.get('description') or ''),
                    'spec': sp,
                }
                norm_presets.append(item_p)
                presets_out.append(item_p)
            ver_m = re.search(r'v\d+(?:\.\d+)*', rel)
            label_str = str(meta.get('name') or os.path.basename(stem))
            strategies_out.append({
                'path': rel,
                'label': label_str,
                'name': label_str,
                'version': ver_m.group(0) if ver_m else None,
                'description': str(meta.get('description') or ''),
                'track': track,
                'idea_group': idea_group,
                'category': str(meta.get('category') or ('multi_asset_timing' if track == 'track1' else 'asset_allocation')),
                'benchmark': default_bm,
                'default_benchmark': default_bm,
                'price_mode': str(meta.get('price_mode') or 'open'),
                'reconcile_against': meta.get('reconcile_against') if 'reconcile_against' in meta else ('track1_live/backtests/v2.19' if is_v219 else None),
                'default_reconcile_against': meta.get('reconcile_against') if 'reconcile_against' in meta else ('track1_live/backtests/v2.19' if is_v219 else None),
                'params': meta.get('params') if isinstance(meta.get('params'), list) else [],
                'presets': norm_presets,
            })
        return {'strategies': strategies_out, 'presets': presets_out}

    def compare_jobs(self, ids: List[str]) -> Tuple[int, dict]:
        clean = [x.strip() for x in ids if x.strip()]
        if not clean or len(clean) > 4 or len(set(clean)) != len(clean) or not all(_is_safe_id(x) for x in clean):
            return 400, {'error': {'code': 'INVALID_COMPARE', 'message': 'Select one to four distinct jobs'}}
        items = []
        raw_curves = []
        for jid in clean:
            det = self.build_job_detail(jid)
            if det is None:
                return 404, {'error': {'code': 'JOB_NOT_FOUND', 'message': f'Unknown job {jid}'}}
            items.append(det)
            raw_curves.append(_read_json(os.path.join(self.repo_root, 'runs', jid, 'curve.json')))

        dates = sorted({d for c in raw_curves if isinstance(c, dict) for d in (c.get('dates') or [])})
        curves: Dict[str, Any] = {}
        for jid, curve in zip(clean, raw_curves):
            if not isinstance(curve, dict):
                curves[jid] = None
                continue
            lookup = {d: idx for idx, d in enumerate(curve.get('dates') or [])}
            aligned: Dict[str, Any] = {'job_id': jid, 'dates': dates}
            for key in ('strategy_ret', 'benchmark_ret', 'excess_ret', 'drawdown', 'total_value', 'daily_buy', 'daily_sell', 'ref_strategy_ret'):
                arr = curve.get(key)
                if isinstance(arr, list):
                    aligned[key] = [arr[lookup[d]] if d in lookup and lookup[d] < len(arr) else None for d in dates]
            if 'monthly_returns' in curve:
                aligned['monthly_returns'] = curve['monthly_returns']
            curves[jid] = aligned

        pkeys = sorted({k for it in items for k in (it['job'].get('params_override') or {}).keys()})
        params_diff = []
        for k in pkeys:
            vals = {it['job']['job_id']: (it['job'].get('params_override') or {}).get(k, None) for it in items}
            if len({json.dumps(v, sort_keys=True) for v in vals.values()}) > 1:
                params_diff.append({'key': k, 'values': vals})

        spec_diff = []
        for k in ('strategy', 'start_date', 'end_date', 'initial_cash', 'benchmark', 'price_mode'):
            vals = {it['job']['job_id']: it['job'].get(k) for it in items}
            if len({json.dumps(v, sort_keys=True) for v in vals.values()}) > 1:
                spec_diff.append({'key': k, 'values': vals})

        return 200, {'items': items, 'dates': dates, 'curves': curves, 'params_diff': params_diff, 'spec_diff': spec_diff}

    def get_reference_series(self, code: str) -> Tuple[int, dict]:
        key = (code or '').strip().upper()
        if not key:
            catalog = [{'code': k, 'name': v[0], 'ticker': v[1], 'group': v[2]} for k, v in REFERENCE_MAP.items()]
            return 200, {'indices': catalog}
        meta = REFERENCE_MAP.get(key)
        if not meta:
            return 400, {'error': {'code': 'INVALID_REFERENCE', 'message': f'Unknown reference index {key}'}}
        with self._ref_lock:
            if key in self._ref_cache:
                return 200, self._ref_cache[key]
        name, ticker, group, candidates = meta
        points: List[List[Any]] = []
        try:
            import pandas as pd
            src = None
            for base in (self.data_dir, os.path.join(self.repo_root, 'data', 'jq')):
                for sub in ('', os.path.join('warehouse', 'parquet')):
                    for ext in ('.parquet', '.csv.gz', '.csv'):
                        p = os.path.join(base, sub, 'px_index_etf' + ext) if sub else os.path.join(base, 'px_index_etf' + ext)
                        if os.path.isfile(p):
                            src = p
                            break
                    if src:
                        break
                if src:
                    break
            if src:
                df = pd.read_parquet(src, columns=['time', 'code', 'close']) if src.endswith('.parquet') else pd.read_csv(src, usecols=['time', 'code', 'close'])
                for cand in candidates:
                    sub_df = df[df['code'] == cand].sort_values('time')
                    if not sub_df.empty:
                        points = [[str(t)[:10], round(float(c), 4)] for t, c in zip(sub_df['time'], sub_df['close']) if pd.notna(c)]
                        ticker = cand
                        break
        except Exception:
            points = []
        payload = {'code': key, 'name': name, 'ticker': ticker, 'group': group, 'points': points}
        if points:
            with self._ref_lock:
                self._ref_cache[key] = payload
        return 200, payload


def make_handler(store: LocalHubStore):
    class LocalHubHandler(http.server.BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, format, *args):
            return

        def _send_bytes(self, status: int, data: bytes, content_type: str, cache_control: str = 'no-store'):
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', cache_control)
            self.send_header('X-Quant-Mode', 'local-hub')
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, status: int, obj: Any, cache_control: str = 'no-store'):
            raw = json.dumps(obj, ensure_ascii=False).encode('utf-8')
            self._send_bytes(status, raw, 'application/json; charset=utf-8', cache_control=cache_control)

        def _read_json_body(self) -> Optional[dict]:
            try:
                n = int(self.headers.get('Content-Length', '0'))
                if n <= 0:
                    return {}
                raw = self.rfile.read(min(n, 4 * 1024 * 1024))
                obj = json.loads(raw.decode('utf-8'))
                return obj if isinstance(obj, dict) else None
            except Exception:
                return None

        def _serve_static(self, req_path: str):
            dist = store.web_dist_dir
            if not os.path.isdir(dist):
                html = (
                    '<html><body style="font-family:sans-serif;background:#0b1020;color:#e5e7eb;padding:32px">'
                    '<h2>Quant Local Hub API 运行中 (web/dist 尚未构建)</h2>'
                    '<p>请在终端运行: <code>cd ~/jqsim/Quant/web &amp;&amp; npm install &amp;&amp; npm run build</code>，然后刷新本页。</p>'
                    '<p>API 健康检查: <a style="color:#38bdf8" href="/api/overview">/api/overview</a></p>'
                    '</body></html>'
                ).encode('utf-8')
                self._send_bytes(200, html, 'text/html; charset=utf-8')
                return

            rel = urllib.parse.unquote(req_path.lstrip('/'))
            candidate = os.path.normpath(os.path.join(dist, rel)) if rel else os.path.join(dist, 'index.html')
            if not candidate.startswith(dist) or not os.path.isfile(candidate):
                candidate = os.path.join(dist, 'index.html')
            if not os.path.isfile(candidate):
                self._send_json(404, {'error': {'code': 'NOT_FOUND', 'message': 'Static asset not found'}})
                return
            ctype, _ = mimetypes.guess_type(candidate)
            ctype = ctype or 'application/octet-stream'
            if ctype.startswith('text/') or ctype in ('application/javascript', 'application/json'):
                ctype = f'{ctype}; charset=utf-8'
            cc = 'public, max-age=86400, immutable' if '/assets/' in candidate.replace(os.sep, '/') else 'no-cache'
            with open(candidate, 'rb') as f:
                self._send_bytes(200, f.read(), ctype, cache_control=cc)

        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if not path.startswith('/api/'):
                self._serve_static(path)
                return

            if path == '/api/overview':
                self._send_json(200, store.get_overview())
                return
            if path == '/api/jobs':
                def _q(k):
                    vals = qs.get(k)
                    return vals[0] if vals else None
                try:
                    limit = max(1, min(500, int(_q('limit') or 50)))
                    offset = max(0, int(_q('offset') or 0))
                except ValueError:
                    self._send_json(400, {'error': {'code': 'INVALID_QUERY', 'message': 'Bad limit/offset'}})
                    return
                res = store.query_jobs(
                    status=_q('status'),
                    author=_q('author'),
                    strategy=_q('strategy'),
                    track=_q('track'),
                    q=_q('q'),
                    limit=limit,
                    offset=offset,
                )
                self._send_json(200, res)
                return
            if path == '/api/strategies':
                self._send_json(200, store.list_strategies(), cache_control='public, max-age=5')
                return
            if path == '/api/compare':
                ids_raw = (qs.get('ids') or [''])[0]
                code, payload = store.compare_jobs(ids_raw.split(','))
                self._send_json(code, payload)
                return
            if path == '/api/market/reference':
                code_q = (qs.get('code') or [''])[0]
                code, payload = store.get_reference_series(code_q)
                self._send_json(code, payload, cache_control='public, max-age=300')
                return

            m_art = re.fullmatch(r'/api/jobs/([^/]+)/artifacts/([^/]+)', path)
            if m_art:
                jid = urllib.parse.unquote(m_art.group(1))
                fname = urllib.parse.unquote(m_art.group(2))
                if not _is_safe_id(jid) or fname not in ALLOWED_ARTIFACTS:
                    self._send_json(400, {'error': {'code': 'INVALID_ARTIFACT', 'message': 'Invalid artifact request'}})
                    return
                fpath = os.path.join(store.repo_root, 'runs', jid, fname)
                if not os.path.isfile(fpath):
                    self._send_json(404, {'error': {'code': 'ARTIFACT_NOT_FOUND', 'message': 'Artifact not found'}})
                    return
                with open(fpath, 'rb') as f:
                    self._send_bytes(200, f.read(), ALLOWED_ARTIFACTS[fname], cache_control='private, max-age=15')
                return

            m_live = re.fullmatch(r'/api/jobs/([^/]+)/live', path)
            if m_live:
                jid = urllib.parse.unquote(m_live.group(1))
                if not _is_safe_id(jid):
                    self._send_json(400, {'error': {'code': 'INVALID_ID', 'message': 'Invalid job id'}})
                    return
                live = _read_json(os.path.join(store.repo_root, 'runs', jid, '.live.json'))
                self._send_json(200, live)
                return

            m_job = re.fullmatch(r'/api/jobs/([^/]+)', path)
            if m_job:
                jid = urllib.parse.unquote(m_job.group(1))
                det = store.build_job_detail(jid)
                if det is None:
                    self._send_json(404, {'error': {'code': 'JOB_NOT_FOUND', 'message': 'Unknown job'}})
                    return
                self._send_json(200, det)
                return

            self._send_json(404, {'error': {'code': 'NOT_FOUND', 'message': f'Unknown endpoint {path}'}})

        def do_POST(self):
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path

            if path == '/api/jobs':
                body = self._read_json_body()
                if body is None:
                    self._send_json(400, {'error': {'code': 'INVALID_JSON', 'message': 'Invalid JSON body'}})
                    return
                code, payload = store.create_job(body)
                self._send_json(code, payload)
                return

            if path == '/api/sweeps':
                body = self._read_json_body()
                if body is None:
                    self._send_json(400, {'error': {'code': 'INVALID_JSON', 'message': 'Invalid JSON body'}})
                    return
                code, payload = store.create_sweep(body)
                self._send_json(code, payload)
                return

            if path == '/api/sync':
                self._send_json(200, {'ok': True, 'mode': 'local_hub', 'synced_at': now_iso()})
                return

            m_cancel = re.fullmatch(r'/api/jobs/([^/]+)/cancel', path)
            if m_cancel:
                jid = urllib.parse.unquote(m_cancel.group(1))
                code, payload = store.cancel_job(jid)
                self._send_json(code, payload)
                return

            self._send_json(404, {'error': {'code': 'NOT_FOUND', 'message': f'Unknown endpoint {path}'}})

    return LocalHubHandler


class ReusableThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _detect_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'


def create_server(store: LocalHubStore, host: str = '0.0.0.0', port: int = 8787) -> ReusableThreadingHTTPServer:
    return ReusableThreadingHTTPServer((host, port), make_handler(store))


def main():
    ap = argparse.ArgumentParser(description='Mac mini 5ms Local Quant Hub')
    ap.add_argument('--host', default=os.environ.get('LOCAL_HUB_HOST', '0.0.0.0'))
    ap.add_argument('--port', type=int, default=int(os.environ.get('LOCAL_HUB_PORT', '8787')))
    ap.add_argument('--repo-root', default=REPO_ROOT)
    ap.add_argument('--data-dir', default=os.environ.get('JQ_DATA_DIR', os.path.expanduser('~/jqsim/data')))
    ap.add_argument('--state-file', default=os.environ.get('JQ_RUNNER_STATE_FILE', os.path.expanduser('~/jqsim/runner_state.json')))
    ap.add_argument('--local-queue-dir', default=os.environ.get('JQ_LOCAL_QUEUE_DIR', os.path.expanduser('~/jqsim/local_queue')))
    args = ap.parse_args()

    store = LocalHubStore(
        repo_root=args.repo_root,
        data_dir=args.data_dir,
        state_file=args.state_file,
        local_queue_dir=args.local_queue_dir,
    )
    srv = create_server(store, host=args.host, port=args.port)
    lan_ip = _detect_lan_ip()
    print(
        f'[{now_iso()}] Quant Local Hub 已启动:\n'
        f'  本机极速入口: http://127.0.0.1:{args.port}\n'
        f'  局域网入口:   http://{lan_ip}:{args.port}\n'
        f'  静态目录:     {store.web_dist_dir}',
        flush=True,
    )
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == '__main__':
    main()
