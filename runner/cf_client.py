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

    def heartbeat(
        self,
        status: str = 'idle',
        current_job_id: Optional[str] = None,
        code_sha: Optional[str] = None,
        data_summary: Optional[dict] = None,
        timeout: float = 5.0,
    ) -> List[dict]:
        if not self.enabled:
            return []
        payload = {
            'runner_id': self.runner_id,
            'hostname': self.hostname[:200],
            'status': status,
            'current_job_id': current_job_id,
            'code_sha': (code_sha or '')[:200] or None,
            'data_summary': data_summary or {},
        }
        resp = self._post_json('/api/runner/heartbeat', payload, timeout=timeout, retries=3)
        if isinstance(resp, dict) and isinstance(resp.get('commands'), list):
            return resp['commands']
        return []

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

    def upload_artifact(self, job_id: str, name: str, file_path: str, retries: int = 5) -> bool:
        if not self.enabled or name not in ARTIFACT_CONTENT_TYPES or not os.path.isfile(file_path):
            return False
        with open(file_path, 'rb') as f:
            raw = f.read()
        ct = ARTIFACT_CONTENT_TYPES[name]
        try:
            self._request(
                'PUT',
                f'/api/runner/jobs/{job_id}/artifacts/{name}',
                body_bytes=raw,
                content_type=ct,
                timeout=30.0,
                retries=retries,
            )
            return True
        except Exception as e:
            print(f'[CF WARN] 上传产物失败 {name}: {e}', flush=True)
            return False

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


class ProgressReporter:
    """
    独立后台线程 + 有界队列，每 >= min_interval_sec 发送一次实时进度，
    超时 1.5s 丢弃，失败只打警告绝不拖慢或中断回测。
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
        self._cancel_event = threading.Event()
        self._stop_event = threading.Event()
        self._seq = 0
        self._last_sent_ts = 0.0
        self._last_hb_ts = time.monotonic()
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

    def emit(self, snapshot: dict):
        if not self.client.enabled:
            return
        now_m = time.monotonic()
        is_final = bool(snapshot.get('is_final'))
        if not is_final and self._last_sent_ts > 0 and (now_m - self._last_sent_ts) < self.min_interval_sec:
            return
        self._last_sent_ts = now_m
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
        try:
            self._q.put_nowait(body)
        except queue.Full:
            # 丢弃最旧未发进度，保留最新状态
            try:
                self._q.get_nowait()
            except queue.Empty:
                pass
            try:
                self._q.put_nowait(body)
            except queue.Full:
                pass

    def _run(self):
        while not self._stop_event.is_set():
            try:
                item = self._q.get(timeout=0.5)
            except queue.Empty:
                self._maybe_heartbeat()
                continue
            if item is None:
                break
            try:
                resp = self.client.send_progress(self.job_id, item, timeout=self.timeout_sec)
                if resp.get('cancel_requested'):
                    self._cancel_event.set()
            except Exception as e:
                print(f'[CF WARN] 进度上报跳过 (seq={item.get("seq")}): {e}', flush=True)
            self._maybe_heartbeat()

    def _maybe_heartbeat(self):
        now_m = time.monotonic()
        if (now_m - self._last_hb_ts) >= 25.0:
            self._last_hb_ts = now_m
            try:
                cmds = self.client.heartbeat(status='running', current_job_id=self.job_id, code_sha=self.code_sha, timeout=self.timeout_sec)
                for cmd in cmds:
                    if cmd.get('type') == 'cancel' and cmd.get('job_id') == self.job_id:
                        self._cancel_event.set()
            except Exception:
                pass

    def stop(self, drain_timeout: float = 3.0):
        if self._thread is None:
            return
        try:
            self._q.put_nowait(None)
        except queue.Full:
            self._stop_event.set()
        self._thread.join(timeout=drain_timeout)
        self._stop_event.set()
