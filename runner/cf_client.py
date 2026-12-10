# -*- coding: utf-8 -*-
"""
Mac mini -> Cloudflare Worker HTTP 客户端与非阻塞实时进度上报器（零第三方依赖，仅用 Python 标准库）。
严格对齐 worker/src/routes/runner.ts 与 docs/web_gui/PROTOCOL.md。

特性：
- 自动读取 ~/jqsim/secrets.env（或环境变量 CF_API_BASE / RUNNER_TOKEN）
- 若未配置则静默降级为 No-Op，保证纯 GitHub 离线模式永不中断
- ProgressReporter 使用独立守护线程 + 有界队列 + 1.5s 超时丢弃，绝不阻塞回测主循环
- R2 产物上传支持 3 次指数退避重试
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
import gzip
import json
import os
import queue
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

ARTIFACT_CONTENT_TYPES = {
    'curve.json': 'application/json; charset=utf-8',
    'positions.json': 'application/json; charset=utf-8',
    'signals.json': 'application/json; charset=utf-8',
    'transactions.json': 'application/json; charset=utf-8',
    'log.txt': 'text/plain; charset=utf-8',
    'result.csv': 'text/csv; charset=utf-8',
    'transaction.csv': 'text/csv; charset=utf-8',
    'position.csv': 'text/csv; charset=utf-8',
}


def _build_ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    # OpenSSL 3.x (如 macOS Anaconda Python 3.13) 遇 Cloudflare/跨境链路提前断流时容忍意外 EOF
    ctx.options |= getattr(ssl, 'OP_IGNORE_UNEXPECTED_EOF', 0)
    return ctx


def sanitize_runner_id(raw: str) -> str:
    cleaned = re.sub(r'[^A-Za-z0-9_-]+', '-', str(raw or '')).strip('-_')
    if not cleaned or not cleaned[0].isalnum():
        return 'mac-mini-main'
    return cleaned[:120]


def load_secrets_env(path: Optional[str] = None) -> Dict[str, str]:
    p = path or os.environ.get('JQ_SECRETS_FILE') or os.path.expanduser('~/jqsim/secrets.env')
    loaded: Dict[str, str] = {}
    if not os.path.isfile(p):
        return loaded
    try:
        with open(p, 'r', encoding='utf-8') as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith('#') or '=' not in s:
                    continue
                k, v = s.split('=', 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and v:
                    loaded[k] = v
                    os.environ.setdefault(k, v)
    except Exception:
        pass
    return loaded


class CFClient:
    def __init__(
        self,
        api_base: Optional[str] = None,
        runner_token: Optional[str] = None,
        runner_id: Optional[str] = None,
        secrets_path: Optional[str] = None,
    ):
        load_secrets_env(secrets_path)
        self.api_base = (api_base or os.environ.get('CF_API_BASE') or '').rstrip('/')
        self.runner_token = (runner_token or os.environ.get('RUNNER_TOKEN') or '').strip()
        self.hostname = socket.gethostname()
        self.runner_id = sanitize_runner_id(
            runner_id or os.environ.get('RUNNER_ID') or self.hostname or 'mac-mini-main'
        )
        self._ssl_ctx = _build_ssl_context()
        self.last_pending_jobs: List[dict] = []
        self.last_commands: List[dict] = []
        self.last_pending_paper_ids: List[str] = []

    @property
    def enabled(self) -> bool:
        return bool(self.api_base and self.runner_token)

    def _request(
        self,
        method: str,
        path: str,
        body_bytes: Optional[bytes] = None,
        content_type: str = 'application/json; charset=utf-8',
        timeout: float = 10.0,
        retries: int = 1,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Optional[dict]]:
        if not self.enabled:
            return 0, None
        url = f'{self.api_base}{path}'
        headers = {
            'Authorization': f'Bearer {self.runner_token}',
            'User-Agent': 'QuantMacRunner/1.0',
            'Connection': 'close',
        }
        if body_bytes is not None:
            headers['Content-Type'] = content_type
        if extra_headers:
            headers.update(extra_headers)

        last_err: Optional[Exception] = None
        for attempt in range(max(1, int(retries))):
            req = urllib.request.Request(url, data=body_bytes, headers=headers, method=method)
            try:
                open_kwargs = {'timeout': timeout}
                if url.startswith('https://'):
                    open_kwargs['context'] = self._ssl_ctx
                with urllib.request.urlopen(req, **open_kwargs) as resp:
                    status = resp.getcode()
                    raw = resp.read()
                    if not raw:
                        return status, None
                    try:
                        return status, json.loads(raw.decode('utf-8'))
                    except Exception:
                        return status, None
            except urllib.error.HTTPError as e:
                err_body = ''
                try:
                    err_body = e.read().decode('utf-8', errors='replace')[:300]
                except Exception:
                    pass
                err = RuntimeError(f'CF HTTP {e.code} {method} {path}: {err_body}')
                # 4xx（除 408/429 外）为业务错误，不重试
                if 400 <= e.code < 500 and e.code not in (408, 429):
                    raise err from e
                last_err = err
            except Exception as e:
                last_err = RuntimeError(f'CF request error {method} {path}: {e}')
            if attempt + 1 < retries:
                time.sleep(min(4.0, 0.4 * (2 ** attempt)))
        assert last_err is not None
        raise last_err

    def _post_json(self, path: str, payload: dict, timeout: float = 10.0, retries: int = 3) -> Optional[dict]:
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
        _, resp = self._request('POST', path, body_bytes=data, timeout=timeout, retries=retries)
        return resp

    def get_json(self, path: str, timeout: float = 15.0, retries: int = 3) -> Optional[dict]:
        if not self.enabled:
            return None
        _, resp = self._request('GET', path, body_bytes=None, timeout=timeout, retries=retries)
        return resp

    def heartbeat_ex(
        self,
        status: str = 'idle',
        current_job_id: Optional[str] = None,
        code_sha: Optional[str] = None,
        data_summary: Optional[dict] = None,
        timeout: float = 5.0,
    ) -> Tuple[List[dict], List[dict]]:
        if not self.enabled:
            return [], []
        payload = {
            'runner_id': self.runner_id,
            'hostname': self.hostname[:200],
            'status': status,
            'current_job_id': current_job_id,
            'code_sha': (code_sha or '')[:200] or None,
            'data_summary': data_summary or {},
        }
        resp = self._post_json('/api/runner/heartbeat', payload, timeout=timeout, retries=3)
        cmds: List[dict] = []
        pending: List[dict] = []
        pending_paper: List[str] = []
        if isinstance(resp, dict):
            if isinstance(resp.get('commands'), list):
                cmds = resp['commands']
            if isinstance(resp.get('pending_jobs'), list):
                pending = resp['pending_jobs']
            if isinstance(resp.get('pending_paper_ids'), list):
                pending_paper = [str(x) for x in resp['pending_paper_ids'] if x]
        self.last_commands = cmds
        self.last_pending_jobs = pending
        self.last_pending_paper_ids = pending_paper
        return cmds, pending

    def heartbeat(
        self,
        status: str = 'idle',
        current_job_id: Optional[str] = None,
        code_sha: Optional[str] = None,
        data_summary: Optional[dict] = None,
        timeout: float = 5.0,
    ) -> List[dict]:
        cmds, _ = self.heartbeat_ex(
            status=status,
            current_job_id=current_job_id,
            code_sha=code_sha,
            data_summary=data_summary,
            timeout=timeout,
        )
        return cmds

    def claim_job(self, job_id: str, host: str, pid: int, code_sha: str, spec: dict) -> dict:
        if not self.enabled:
            return {'ok': True, 'cancel_requested': False}
        norm_spec = dict(spec)
        norm_spec['job_id'] = job_id
        norm_spec.setdefault('author', 'Runner')
        norm_spec.setdefault('initial_cash', 100000.0)
        norm_spec.setdefault('price_mode', 'open')
        norm_spec.setdefault('params_override', {})
        norm_spec.setdefault('notes', '')
        payload = {
            'runner_id': self.runner_id,
            'host': host[:200],
            'pid': int(pid),
            'code_sha': code_sha[:200],
            'spec': norm_spec,
        }
        resp = self._post_json(f'/api/runner/jobs/{job_id}/claim', payload, timeout=10.0, retries=4)
        return resp if isinstance(resp, dict) else {'ok': True, 'cancel_requested': False}

    def send_progress(self, job_id: str, payload: dict, timeout: float = 2.5) -> dict:
        if not self.enabled:
            return {'ok': True, 'cancel_requested': False}
        resp = self._post_json(f'/api/runner/jobs/{job_id}/progress', payload, timeout=timeout, retries=2)
        return resp if isinstance(resp, dict) else {'ok': True, 'cancel_requested': False}

    def upload_artifact(
        self,
        job_id: str,
        name: str,
        file_path: str,
        timeout: float = 30.0,
        retries: int = 4,
        max_wall_sec: float = 90.0,
        compress: bool = True,
    ) -> bool:
        if not self.enabled or name not in ARTIFACT_CONTENT_TYPES or not os.path.isfile(file_path):
            return False
        with open(file_path, 'rb') as f:
            raw = f.read()
        ct = ARTIFACT_CONTENT_TYPES[name]
        payload = raw
        extra_headers: Optional[Dict[str, str]] = None
        if compress and len(raw) >= 1024:
            gz = gzip.compress(raw, compresslevel=6)
            if len(gz) < len(raw):
                payload = gz
                extra_headers = {'X-Upload-Encoding': 'gzip'}

        deadline = time.monotonic() + max(1.0, float(max_wall_sec))
        attempts = max(1, int(retries))
        for attempt in range(attempts):
            remaining = deadline - time.monotonic()
            if remaining <= 0.2:
                print(f'[CF WARN] 上传产物超时截止 {name} (>{max_wall_sec}s)', flush=True)
                return False
            per_req_timeout = min(float(timeout), max(0.5, remaining))
            try:
                self._request(
                    'PUT',
                    f'/api/runner/jobs/{job_id}/artifacts/{name}',
                    body_bytes=payload,
                    content_type=ct,
                    timeout=per_req_timeout,
                    retries=1,
                    extra_headers=extra_headers,
                )
                return True
            except Exception as e:
                err_str = str(e)
                # Graceful downgrade if an older Worker rejects X-Upload-Encoding
                if extra_headers is not None and (
                    'HTTP 415' in err_str or 'UNSUPPORTED_ENCODING' in err_str or 'INVALID_GZIP' in err_str
                ):
                    payload = raw
                    extra_headers = None
                    continue
                if attempt + 1 >= attempts or (deadline - time.monotonic()) <= 0.6:
                    print(f'[CF WARN] 上传产物失败 {name} (raw={len(raw)}B wire={len(payload)}B): {e}', flush=True)
                    return False
                time.sleep(min(2.5, 0.6 * (2 ** attempt), max(0.0, deadline - time.monotonic() - 0.2)))
        return False

    def upload_artifacts_parallel(
        self,
        job_id: str,
        items: List[Tuple[str, str]],
        max_workers: int = 2,
        timeout: float = 30.0,
        retries: int = 4,
        max_wall_sec: float = 90.0,
    ) -> Tuple[List[str], List[str]]:
        """Upload multiple artifacts concurrently (2 workers + gzip by default); preserves caller order."""
        if not self.enabled or not items:
            return [], [name for name, _ in items]
        workers = max(1, min(int(max_workers), len(items)))
        results: Dict[str, bool] = {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {
                pool.submit(
                    self.upload_artifact,
                    job_id,
                    name,
                    fpath,
                    timeout,
                    retries,
                    max_wall_sec,
                ): name
                for name, fpath in items
            }
            for fut in as_completed(futs):
                name = futs[fut]
                try:
                    results[name] = bool(fut.result())
                except Exception:
                    results[name] = False
        uploaded = [name for name, _ in items if results.get(name)]
        missing = [name for name, _ in items if not results.get(name)]
        return uploaded, missing

    def complete_job(
        self,
        job_id: str,
        status: str,
        summary: Optional[dict] = None,
        reconcile: Optional[dict] = None,
        error: Optional[str] = None,
        finished_at: Optional[str] = None,
        artifact_files: Optional[List[str]] = None,
    ) -> bool:
        if not self.enabled:
            return False
        payload: Dict[str, Any] = {
            'status': status,
            'summary': summary,
            'reconcile': reconcile,
            'error': error[:20000] if error else None,
            'artifact_files': (artifact_files or [])[:8],
        }
        if finished_at:
            payload['finished_at'] = finished_at
        try:
            self._post_json(f'/api/runner/jobs/{job_id}/complete', payload, timeout=15.0, retries=4)
            return True
        except Exception as e:
            print(f'[CF WARN] complete 上报失败 ({job_id}): {e}', flush=True)
            return False

    def ack_command(self, cmd_id: int) -> bool:
        if not self.enabled:
            return False
        try:
            self._post_json(f'/api/runner/commands/{int(cmd_id)}/ack', {}, timeout=5.0, retries=3)
            return True
        except Exception as e:
            print(f'[CF WARN] ack_command 失败 ({cmd_id}): {e}', flush=True)
            return False

    def list_paper_portfolios(self, timeout: float = 10.0) -> Optional[List[dict]]:
        if not self.enabled:
            return None
        resp = self.get_json('/api/runner/paper/portfolios', timeout=timeout, retries=3)
        if isinstance(resp, dict) and isinstance(resp.get('portfolios'), list):
            return resp['portfolios']
        return None

    def upload_paper_snapshot(self, portfolio_id: str, payload: dict, timeout: float = 15.0) -> bool:
        if not self.enabled:
            return False
        try:
            self._post_json(
                f'/api/runner/paper/portfolios/{portfolio_id}/snapshot',
                payload,
                timeout=timeout,
                retries=3,
            )
            return True
        except Exception as e:
            print(f'[CF WARN] upload_paper_snapshot 失败 ({portfolio_id}): {e}', flush=True)
            return False


class HeartbeatDaemon:
    """
    独立定时心跳守护线程，与 GitHub 同步完全解耦，覆盖空闲待命、回测执行、Git 推送与 R2 上传全过程，
    保证 Mac mini 永不因 GitHub 网络抖动误判离线，并实时拉取 Cloudflare 待执行队列与取消指令。
    """

    def __init__(
        self,
        client: CFClient,
        job_id: Optional[str],
        code_sha: str,
        data_summary: Optional[dict] = None,
        interval_sec: float = 15.0,
        timeout_sec: float = 4.0,
        on_cancel=None,
        immediate: bool = False,
    ):
        self.client = client
        self._lock = threading.Lock()
        self.job_id = job_id
        self.code_sha = code_sha
        self.data_summary = data_summary or {}
        self.interval_sec = max(0.05, float(interval_sec))
        self.timeout_sec = float(timeout_sec)
        self.on_cancel = on_cancel
        self.immediate = bool(immediate)
        self.last_commands: List[dict] = []
        self.last_pending_jobs: List[dict] = []
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def update_state(
        self,
        job_id: Optional[str] = None,
        code_sha: Optional[str] = None,
        data_summary: Optional[dict] = None,
        on_cancel=None,
        clear_job: bool = False,
    ):
        with self._lock:
            if clear_job:
                self.job_id = None
                self.on_cancel = None
            elif job_id is not None:
                self.job_id = job_id
            if code_sha is not None:
                self.code_sha = code_sha
            if data_summary is not None:
                self.data_summary = dict(data_summary)
            if on_cancel is not None:
                self.on_cancel = on_cancel

    def get_snapshot(self) -> Tuple[List[dict], List[dict]]:
        with self._lock:
            return list(self.last_commands), list(self.last_pending_jobs)

    def pulse_once(self) -> Tuple[List[dict], List[dict]]:
        with self._lock:
            jid = self.job_id
            sha = self.code_sha
            ds = dict(self.data_summary)
            cb = self.on_cancel
        try:
            cmds, pending = self.client.heartbeat_ex(
                status='running' if jid else 'idle',
                current_job_id=jid,
                code_sha=sha,
                data_summary=ds,
                timeout=self.timeout_sec,
            )
            with self._lock:
                self.last_commands = cmds
                self.last_pending_jobs = pending
            if jid and cb:
                for cmd in cmds:
                    if cmd.get('type') == 'cancel' and cmd.get('job_id') == jid:
                        cb(cmd)
            return cmds, pending
        except Exception:
            return [], []

    def start(self):
        if not self.client.enabled:
            return
        self._thread = threading.Thread(
            target=self._run,
            name=f'cf-heartbeat-{self.job_id or "daemon"}',
            daemon=True,
        )
        self._thread.start()

    def _run(self):
        if self.immediate and not self._stop_event.is_set():
            self.pulse_once()
        while not self._stop_event.wait(self.interval_sec):
            self.pulse_once()

    def stop(self, join_timeout: float = 2.0):
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=join_timeout)


class ProgressReporter:
    """
    独立后台线程 + 有界队列，每 >= min_interval_sec 发送一次实时进度。
    节流窗口内始终保留最新样本（而非丢弃后到样本），并在 stop() 时确保终态快照必达。
    """

    def __init__(
        self,
        client: CFClient,
        job_id: str,
        code_sha: str,
        min_interval_sec: float = 2.0,
        timeout_sec: float = 1.5,
    ):
        self.client = client
        self.job_id = job_id
        self.code_sha = code_sha
        self.min_interval_sec = float(min_interval_sec)
        self.timeout_sec = float(timeout_sec)

        self._q: 'queue.Queue[Optional[dict]]' = queue.Queue(maxsize=32)
        self._lock = threading.Lock()
        self._cancel_event = threading.Event()
        self._stop_event = threading.Event()
        self._seq = 0
        self._last_sent_seq = 0
        self._last_enqueued_ts = 0.0
        self._pending_latest: Optional[dict] = None
        self._last_body: Optional[dict] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def cancel_requested(self) -> bool:
        return self._cancel_event.is_set()

    def request_cancel(self):
        self._cancel_event.set()

    def start(self):
        if not self.client.enabled:
            return
        self._thread = threading.Thread(target=self._run, name=f'cf-progress-{self.job_id}', daemon=True)
        self._thread.start()

    def _build_body_locked(self, snapshot: dict) -> dict:
        self._seq += 1
        body = {
            'seq': self._seq,
            'current_date': snapshot.get('current_date'),
            'days_done': int(snapshot.get('days_done', 0)),
            'total_days': int(snapshot.get('total_days', 0)),
            'progress_pct': float(snapshot.get('progress_pct', 0.0)),
            'strategy_ret_pct': float(snapshot.get('strategy_ret_pct', 0.0)),
            'benchmark_ret_pct': float(snapshot.get('benchmark_ret_pct', 0.0)),
            'max_dd_pct': float(snapshot.get('max_dd_pct', 0.0)),
            'trade_count': int(snapshot.get('trade_count', 0)),
            'error_count': int(snapshot.get('error_count', 0)),
            'curve_point': snapshot.get('curve_point'),
            'log_lines': list(snapshot.get('log_lines') or [])[-80:],
        }
        self._last_body = body
        return body

    def _enqueue_nowait(self, item: Optional[dict]):
        try:
            self._q.put_nowait(item)
        except queue.Full:
            try:
                self._q.get_nowait()
            except queue.Empty:
                pass
            try:
                self._q.put_nowait(item)
            except queue.Full:
                pass

    def emit(self, snapshot: dict):
        if not self.client.enabled:
            return
        now_m = time.monotonic()
        is_final = bool(snapshot.get('is_final'))
        with self._lock:
            if not is_final and self._last_enqueued_ts > 0 and (now_m - self._last_enqueued_ts) < self.min_interval_sec:
                # 窗口内保留最新样本，待窗口到期或 stop() 时发出
                self._pending_latest = dict(snapshot)
                return
            self._pending_latest = None
            self._last_enqueued_ts = now_m
            body = self._build_body_locked(snapshot)
        self._enqueue_nowait(body)

    def _deliver(self, item: dict):
        try:
            resp = self.client.send_progress(self.job_id, item, timeout=self.timeout_sec)
            with self._lock:
                self._last_sent_seq = max(self._last_sent_seq, int(item.get('seq', 0)))
            if resp.get('cancel_requested'):
                self._cancel_event.set()
        except Exception as e:
            print(f'[CF WARN] 进度上报跳过 (seq={item.get("seq")}): {e}', flush=True)

    def _run(self):
        poll_sec = min(0.25, max(0.05, self.min_interval_sec / 2.0)) if self.min_interval_sec > 0 else 0.1
        while not self._stop_event.is_set():
            try:
                item = self._q.get(timeout=poll_sec)
            except queue.Empty:
                pending_body = None
                with self._lock:
                    if self._pending_latest is not None and (
                        time.monotonic() - self._last_enqueued_ts
                    ) >= self.min_interval_sec:
                        self._last_enqueued_ts = time.monotonic()
                        pending_body = self._build_body_locked(self._pending_latest)
                        self._pending_latest = None
                if pending_body is not None:
                    self._deliver(pending_body)
                continue
            if item is None:
                break
            self._deliver(item)

    def stop(self, drain_timeout: float = 3.0):
        if self._thread is None:
            return
        with self._lock:
            if self._pending_latest is not None:
                body = self._build_body_locked(self._pending_latest)
                self._pending_latest = None
                self._enqueue_nowait(body)
        self._enqueue_nowait(None)
        self._thread.join(timeout=drain_timeout)
        self._stop_event.set()
        # 兜底：若终态快照因队列排空超时未送达，同步补发最后一条
        final_to_send = None
        with self._lock:
            if self._last_body is not None and self._last_sent_seq < int(self._last_body.get('seq', 0)):
                final_to_send = self._last_body
        if final_to_send is not None:
            self._deliver(final_to_send)
