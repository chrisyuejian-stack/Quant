# -*- coding: utf-8 -*-
"""
Mac mini 自主回测执行器（高速常驻 + 永不误离线 + 本地极速直连协同）。

三通道协同：
1. 本地极速队列（~/jqsim/local_queue/，供 Local Hub http://127.0.0.1:8787 5ms 直连）：
   - 1~2 秒内领任务开跑，写 runs/<job_id>/.live.json 实时净值与 ~/jqsim/runner_state.json；
2. Cloudflare 线上控制台（~/jqsim/secrets.env 自动开启）：
   - 进程启动即开独立 12 秒常驻心跳线程（与 GitHub 网络完全解耦，绝不因 GitHub 抖动误判离线）；
   - 心跳顺带拉取 D1 pending_jobs 快车道，PWA 远程提交 <= 5 秒直接领任务，无需傻等 git fetch；
   - 两段式并发上传 R2：4 线程并发传完前端 4 个轻量 JSON 后立刻 complete_job 变绿出图，
     原始 CSV / log 放后台线程异步补传，彻底消灭 uploading 卡顿；
3. GitHub 真相源（main -> jobs/<job_id>/spec.json；runner-results <- 轻摘要）：
   - 每 30 秒非阻塞增量 fetch，GitHub TLS 断流时静默重试，不阻断心跳、本地队列与 Cloudflare 任务；
   - 完成后本地提交 runner-results 并在批次末尾统一 push（若暂遇 TLS 抖动，下轮自动补推）。

用法:
  python3 runner/mac_runner.py --loop 3        # 常驻极速轮询模式（推荐，launchd KeepAlive）
  python3 runner/mac_runner.py --once          # 单次扫描执行（同步冲刷后退出，便于脚本与测试）
"""
import argparse
import csv
import datetime as dt
import fcntl
import glob
import json
import os
import py_compile
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from typing import Dict, List, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from runner.cf_client import CFClient, HeartbeatDaemon, ProgressReporter

UI_JSON_ARTIFACTS = ('curve.json', 'positions.json', 'signals.json', 'transactions.json')
RAW_ARCHIVAL_ARTIFACTS = ('log.txt', 'result.csv', 'transaction.csv', 'position.csv')

_LOCAL_HUB_REFRESH_LOCK = threading.Lock()
_LOCAL_HUB_WEB_BUILD_IN_FLIGHT = False
_LOCAL_HUB_FAILED_WEB_SHA = ''
_LOCAL_HUB_FAILED_WEB_AT = 0.0
_LOCAL_HUB_WEB_BUILD_THREAD: Optional[threading.Thread] = None


def run_cmd(cmd, cwd=REPO_ROOT, check=True):
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if check and p.returncode != 0:
        raise RuntimeError(f'Command failed ({p.returncode}): {" ".join(cmd)}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}')
    return p


def run_git_network_retry(cmd, retries: int = 5, base_delay: float = 1.5, check: bool = True):
    last_p = None
    for attempt in range(1, retries + 1):
        p = run_cmd(cmd, check=False)
        last_p = p
        if p.returncode == 0:
            return p
        err_l = (p.stderr or '').lower()
        transient = any(
            k in err_l
            for k in (
                'ssl_error_syscall',
                'ssl_connect',
                'unexpected_eof',
                'connection reset',
                'timed out',
                'unable to access',
                'could not resolve',
                'recv failure',
                'gnutls',
                'http2',
            )
        )
        if not transient or attempt == retries:
            break
        wait_s = min(base_delay * attempt, 8.0)
        print(f'[GIT RETRY {attempt}/{retries}] 网络抖动，{wait_s:.1f}s 后重试: {" ".join(cmd)}', flush=True)
        time.sleep(wait_s)
    if check and last_p is not None and last_p.returncode != 0:
        raise RuntimeError(
            f'Command failed ({last_p.returncode}): {" ".join(cmd)}\nSTDOUT:\n{last_p.stdout}\nSTDERR:\n{last_p.stderr}'
        )
    return last_p


def now_iso():
    return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _atomic_write_json(path: str, payload: dict):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f'{path}.tmp.{os.getpid()}.{threading.get_ident()}'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _current_code_sha() -> str:
    p = run_cmd(['git', 'rev-parse', '--short', 'HEAD'], check=False)
    return (p.stdout or '').strip() or 'local'


def _has_unpushed_commits(results_branch: str) -> bool:
    chk = run_cmd(['git', 'rev-parse', '--verify', f'refs/remotes/origin/{results_branch}'], check=False)
    if chk.returncode != 0:
        return True
    cnt = run_cmd(['git', 'rev-list', '--count', f'origin/{results_branch}..HEAD'], check=False)
    try:
        return int((cnt.stdout or '0').strip()) > 0
    except Exception:
        return False


def ensure_runner_branch(watch_branch: str, results_branch: str):
    """Sync origin/<watch_branch> & origin/<results_branch> while preserving any unpushed local commits."""
    run_cmd(['git', 'checkout', '--', 'runs/'], check=False)

    run_git_network_retry(
        ['git', 'fetch', 'origin', f'+refs/heads/{watch_branch}:refs/remotes/origin/{watch_branch}'],
        retries=4,
    )
    if results_branch == watch_branch:
        run_cmd(['git', 'checkout', '-f', watch_branch])
        run_cmd(['git', 'reset', '--hard', f'origin/{watch_branch}'])
        return

    res_fetch = run_git_network_retry(
        ['git', 'fetch', 'origin', f'+refs/heads/{results_branch}:refs/remotes/origin/{results_branch}'],
        retries=4,
        check=False,
    )
    has_remote_res = (
        res_fetch is not None and res_fetch.returncode == 0
    ) or (
        run_cmd(['git', 'rev-parse', '--verify', f'refs/remotes/origin/{results_branch}'], check=False).returncode == 0
    )

    cur_branch = (run_cmd(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], check=False).stdout or '').strip()
    if cur_branch == results_branch and _has_unpushed_commits(results_branch):
        # Preserve locally committed results that haven't pushed yet due to prior TLS hiccup
        if has_remote_res:
            run_cmd(['git', 'merge', '--no-edit', f'origin/{results_branch}'], check=False)
        run_cmd(['git', 'merge', '--no-edit', f'origin/{watch_branch}'], check=False)
        return

    if has_remote_res:
        run_cmd(['git', 'checkout', '-f', '-B', results_branch, f'origin/{results_branch}'])
        run_cmd(['git', 'merge', '--no-edit', f'origin/{watch_branch}'])
    else:
        run_cmd(['git', 'checkout', '-f', '-B', results_branch, f'origin/{watch_branch}'])


def commit_results_locally(paths_to_add: List[str], message: str, repo_root: str = REPO_ROOT) -> bool:
    added = False
    for p in paths_to_add:
        if os.path.exists(os.path.join(repo_root, p)):
            run_cmd(['git', 'add', p], cwd=repo_root, check=False)
            added = True
    if not added:
        return False
    st = run_cmd(['git', 'diff', '--cached', '--name-only'], cwd=repo_root, check=False)
    if not (st.stdout or '').strip():
        return False
    run_cmd(['git', 'commit', '-m', message], cwd=repo_root, check=True)
    return True


_RECONCILE_ALLOWED_FILES = ('status.json', 'summary.json', 'reconcile.json')


def _read_json_safe(path: str) -> Optional[dict]:
    if not os.path.isfile(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            obj = json.load(f)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def reconcile_uncommitted_runs(
    results_branch: str,
    repo_root: str = REPO_ROOT,
    push: bool = True,
) -> dict:
    """
    Self-heal orphaned locally completed/failed/cancelled runs that are on disk
    (e.g. after a mid-batch restart before RUNNER_GIT_BATCH_SIZE=20 flushed)
    but were never committed to runner-results.
    """
    p_oth = run_cmd(
        ['git', 'ls-files', '--others', '--exclude-standard', '--', 'runs/'],
        cwd=repo_root,
        check=False,
    )
    p_mod = run_cmd(
        ['git', 'ls-files', '--modified', '--', 'runs/'],
        cwd=repo_root,
        check=False,
    )
    raw_paths = []
    for out in ((p_oth.stdout or ''), (p_mod.stdout or '')):
        for line in out.splitlines():
            line = line.strip()
            if line:
                raw_paths.append(line)

    candidate_jobs = set()
    for rel in raw_paths:
        parts = rel.replace('\\', '/').split('/')
        if len(parts) == 3 and parts[0] == 'runs' and parts[2] in _RECONCILE_ALLOWED_FILES:
            candidate_jobs.add(parts[1])

    if not candidate_jobs:
        return {'reconciled_jobs': [], 'committed': False, 'pushed': False}

    head_sha = (run_cmd(['git', 'rev-parse', '--short', 'HEAD'], cwd=repo_root, check=False).stdout or '').strip() or 'local'
    reconciled_jobs: List[str] = []
    notes: List[str] = []
    paths_to_add: List[str] = []

    for job_id in sorted(candidate_jobs):
        rdir = os.path.join(repo_root, 'runs', job_id)
        summary = _read_json_safe(os.path.join(rdir, 'summary.json'))
        status = _read_json_safe(os.path.join(rdir, 'status.json'))
        st_val = str((status or {}).get('status') or '')
        is_terminal = isinstance(summary, dict) or st_val in ('done', 'failed', 'cancelled')
        if not is_terminal:
            continue

        if isinstance(summary, dict):
            spec = (
                _read_json_safe(os.path.join(repo_root, 'jobs', job_id, 'spec.json'))
                or _read_json_safe(os.path.join(rdir, 'spec.json'))
                or {}
            )
            sha = str((status or {}).get('code_sha') or '') or head_sha
            fin_ts = str((status or {}).get('finished_at') or (status or {}).get('updated_at') or '')
            run_date = fin_ts[:10] if len(fin_ts) >= 10 and fin_ts[4] == '-' and fin_ts[7] == '-' else None
            append_runs_index(job_id, spec, summary, sha, repo_root=repo_root, run_date=run_date)
            notes.append(
                f'{job_id} ({summary.get("total_return_pct")}% / {summary.get("max_drawdown_pct")}%)'
            )
        else:
            notes.append(f'{job_id} ({st_val})')

        for fn in _RECONCILE_ALLOWED_FILES:
            rel_f = os.path.join('runs', job_id, fn)
            if os.path.isfile(os.path.join(repo_root, rel_f)):
                paths_to_add.append(rel_f)
        reconciled_jobs.append(job_id)

    if not reconciled_jobs:
        return {'reconciled_jobs': [], 'committed': False, 'pushed': False}

    idx_rel = os.path.join('runs', 'index.csv')
    if os.path.isfile(os.path.join(repo_root, idx_rel)):
        paths_to_add.append(idx_rel)

    uniq_paths = list(dict.fromkeys(paths_to_add))
    n = len(notes)
    preview = ', '.join(notes[:3])
    suffix = f' 等 {n} 项' if n > 3 else ''
    msg = f'[runner] 自动补交 {n} 项本地已完成未入库任务: {preview}{suffix}'

    committed = False
    pushed = False
    try:
        committed = commit_results_locally(uniq_paths, msg, repo_root=repo_root)
        if committed:
            print(f'[GIT RECONCILE] ✅ 自动补交 {n} 项孤儿结果至 {results_branch}: {preview}{suffix}', flush=True)
            if push:
                pushed, _ = push_results_branch(results_branch)
    except Exception as e:
        print(f'[GIT WARN] 孤儿结果自动补交跳过 ({n} 项): {e}', flush=True)

    return {'reconciled_jobs': reconciled_jobs, 'committed': committed, 'pushed': pushed}


def push_results_branch(results_branch: str) -> Tuple[bool, Optional[str]]:
    if not _has_unpushed_commits(results_branch):
        return True, None
    try:
        for attempt in range(1, 5):
            p = run_cmd(['git', 'push', '-u', 'origin', results_branch], check=False)
            if p.returncode == 0:
                return True, None
            err_l = (p.stderr or '').lower()
            if 'non-fast-forward' in err_l or 'rejected' in err_l:
                run_git_network_retry(['git', 'pull', '--rebase', 'origin', results_branch], retries=3, check=False)
            else:
                wait_s = min(1.5 * attempt, 6.0)
                print(f'[GIT PUSH RETRY {attempt}/4] 网络抖动，{wait_s:.1f}s 后重试 push', flush=True)
                time.sleep(wait_s)
        run_git_network_retry(['git', 'push', '-u', 'origin', results_branch], retries=2, check=True)
        return True, None
    except Exception as e:
        err_msg = str(e)
        print(f'[GIT WARN] runner-results 推送暂缓（本地已提交，下轮自动补推）: {err_msg}', flush=True)
        return False, err_msg


def safe_push_results(results_branch: str, paths_to_add, message: str) -> Tuple[bool, Optional[str]]:
    try:
        commit_results_locally(paths_to_add, message)
        return push_results_branch(results_branch)
    except Exception as e:
        err_msg = str(e)
        print(f'[GIT ERROR] push_results 失败: {err_msg}', flush=True)
        return False, err_msg


def _is_job_terminal_locally(job_id: str) -> bool:
    summary_path = os.path.join(REPO_ROOT, 'runs', job_id, 'summary.json')
    if os.path.isfile(summary_path):
        return True
    status_path = os.path.join(REPO_ROOT, 'runs', job_id, 'status.json')
    if os.path.isfile(status_path):
        try:
            with open(status_path, 'r', encoding='utf-8') as sf:
                st = json.load(sf)
            if st.get('status') in ('failed', 'cancelled', 'done'):
                return True
        except Exception:
            pass
    return False


def _load_local_queue_jobs(local_queue_dir: str) -> List[Tuple[str, dict, str]]:
    """Read jobs submitted by Local Hub (http://127.0.0.1:8787)."""
    out: List[Tuple[str, dict, str]] = []
    if not local_queue_dir or not os.path.isdir(local_queue_dir):
        return out
    for p in sorted(glob.glob(os.path.join(local_queue_dir, '*.json'))):
        if p.endswith('.tmp'):
            continue
        try:
            with open(p, 'r', encoding='utf-8') as f:
                spec = json.load(f)
            job_id = str(spec.get('job_id') or os.path.basename(p).removesuffix('.json'))
            if _is_job_terminal_locally(job_id):
                try:
                    os.remove(p)
                except OSError:
                    pass
                continue
            out.append((job_id, spec, p))
        except Exception:
            continue
    return out


def _is_locally_cancelled(local_queue_dir: str, job_id: str) -> bool:
    if not local_queue_dir:
        return False
    return os.path.isfile(os.path.join(local_queue_dir, f'{job_id}.cancel'))


def find_pending_jobs(
    local_queue_dir: str = '',
    cf_pending_jobs: Optional[List[dict]] = None,
) -> List[Tuple[str, dict, str]]:
    """
    Merge pending jobs across all 3 channels (deduplicated by job_id):
      1. Local Hub queue (instant, ~1s latency)
      2. Cloudflare D1 heartbeat fast-lane (<=5s latency, no git fetch wait)
      3. GitHub jobs/*/spec.json (authoritative PR queue)
    Returns list of (job_id, spec, source_tag).
    """
    seen = set()
    jobs: List[Tuple[str, dict, str]] = []

    for job_id, spec, _qpath in _load_local_queue_jobs(local_queue_dir):
        if job_id in seen or _is_job_terminal_locally(job_id):
            continue
        seen.add(job_id)
        jobs.append((job_id, spec, 'local'))

    for spec in (cf_pending_jobs or []):
        job_id = str(spec.get('job_id') or '').strip()
        if not job_id or job_id in seen or _is_job_terminal_locally(job_id):
            continue
        seen.add(job_id)
        jobs.append((job_id, spec, 'cf'))

    for spec_path in sorted(glob.glob(os.path.join(REPO_ROOT, 'jobs', '*', 'spec.json'))):
        try:
            with open(spec_path, 'r', encoding='utf-8') as f:
                spec = json.load(f)
        except Exception:
            continue
        job_id = spec.get('job_id') or os.path.basename(os.path.dirname(spec_path))
        if job_id in seen or _is_job_terminal_locally(job_id):
            continue
        seen.add(job_id)
        jobs.append((job_id, spec, 'github'))

    return jobs


def append_runs_index(
    job_id: str,
    spec: dict,
    summary: dict,
    code_sha: str,
    repo_root: str = REPO_ROOT,
    run_date: Optional[str] = None,
):
    idx_path = os.path.join(repo_root, 'runs', 'index.csv')
    os.makedirs(os.path.dirname(idx_path), exist_ok=True)
    header = ['run_id', 'date', 'author', 'code_sha', 'params', 'data_version', 'segment', 'total_return', 'max_drawdown', 'notes']
    existing_ids = set()
    if os.path.isfile(idx_path):
        with open(idx_path, 'r', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                existing_ids.add(row.get('run_id', ''))
    else:
        with open(idx_path, 'w', encoding='utf-8', newline='') as f:
            csv.writer(f).writerow(header)

    if job_id in existing_ids:
        return

    with open(idx_path, 'a', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow([
            job_id,
            run_date or dt.date.today().strftime('%Y-%m-%d'),
            spec.get('author', 'Runner'),
            code_sha,
            json.dumps(spec.get('params_override', {}), ensure_ascii=False),
            'jq_local',
            f"{summary.get('start_date')}~{summary.get('end_date')}",
            f"{summary.get('total_return_pct')}%",
            f"{summary.get('max_drawdown_pct')}%",
            spec.get('notes', ''),
        ])


def _get_data_summary(data_dir: str) -> dict:
    info: Dict[str, object] = {}
    if os.path.isdir(data_dir):
        csvs = [f for f in os.listdir(data_dir) if f.endswith('.csv') or f.endswith('.csv.gz') or f.endswith('.parquet')]
        info['files_count'] = len(csvs)
        info['has_cache'] = os.path.isdir(os.path.join(data_dir, '.cache'))
    return info


def _ack_cancel_commands(cf: CFClient, commands: List[dict], job_id: str):
    for cmd in commands:
        if cmd.get('type') == 'cancel' and cmd.get('job_id') == job_id and cmd.get('id') is not None:
            cf.ack_command(int(cmd['id']))


def _write_runner_state(
    state_file: str,
    runner_id: str,
    status: str,
    current_job_id: Optional[str],
    code_sha: str,
    data_summary: dict,
):
    if not state_file:
        return
    try:
        _atomic_write_json(
            state_file,
            {
                'runner_id': runner_id,
                'hostname': socket.gethostname(),
                'pid': os.getpid(),
                'status': status,
                'current_job_id': current_job_id,
                'code_sha': code_sha,
                'data_summary': data_summary,
                'last_seen_at': now_iso(),
            },
        )
    except Exception:
        pass


def _cleanup_local_queue_entry(local_queue_dir: str, job_id: str):
    if not local_queue_dir:
        return
    for fname in (f'{job_id}.json', f'{job_id}.cancel'):
        p = os.path.join(local_queue_dir, fname)
        if os.path.isfile(p):
            try:
                os.remove(p)
            except OSError:
                pass


def _upload_raw_artifacts_bg(cf: CFClient, job_id: str, raw_pairs: List[Tuple[str, str]]):
    """Upload heavier raw CSV/log files asynchronously (gzip-compressed) after job is marked done."""
    if not cf.enabled or not raw_pairs:
        return
    try:
        up, miss = cf.upload_artifacts_parallel(
            job_id,
            raw_pairs,
            max_workers=2,
            timeout=45.0,
            retries=4,
            max_wall_sec=150.0,
        )
        if miss:
            print(f'[CF BG] 后台原始文件补传部分跳过 ({job_id}): uploaded={up} missing={miss}', flush=True)
    except Exception as e:
        print(f'[CF BG] 后台原始文件补传异常 ({job_id}): {e}', flush=True)


def execute_job(
    job_id: str,
    spec: dict,
    data_dir: str,
    results_branch: str,
    cf: CFClient,
    pending_commands: List[dict],
    hb_daemon: Optional[HeartbeatDaemon] = None,
    state_file: str = '',
    local_queue_dir: str = '',
    defer_git_push: bool = False,
    wait_bg_uploads: bool = False,
    batch_staged: Optional[List[str]] = None,
    batch_notes: Optional[List[str]] = None,
) -> bool:
    """Execute one backtest job. Returns True if local git commits were added and need pushing."""
    from engine.artifacts import build_artifacts
    from engine.backtester import run_backtest
    from engine.reconcile import reconcile

    run_dir_rel = os.path.join('runs', job_id)
    run_dir_abs = os.path.join(REPO_ROOT, run_dir_rel)
    os.makedirs(run_dir_abs, exist_ok=True)

    # Save spec copy inside runs/<job_id>/spec.json so Local Hub always has full metadata
    # without dirtying GitHub's jobs/ directory!
    spec_copy_abs = os.path.join(run_dir_abs, 'spec.json')
    if not os.path.isfile(spec_copy_abs):
        try:
            _atomic_write_json(spec_copy_abs, dict(spec, job_id=job_id))
        except Exception:
            pass

    code_sha = _current_code_sha()
    host = socket.gethostname()
    pid = os.getpid()
    status_rel = os.path.join(run_dir_rel, 'status.json')
    status_abs = os.path.join(REPO_ROOT, status_rel)
    live_abs = os.path.join(run_dir_abs, '.live.json')
    data_summary = _get_data_summary(data_dir)
    committed_git = False

    def write_status(state: str, extra: Optional[dict] = None):
        payload = {
            'job_id': job_id,
            'status': state,
            'host': host,
            'pid': pid,
            'code_sha': code_sha,
            'updated_at': now_iso(),
        }
        if extra:
            payload.update(extra)
        _atomic_write_json(status_abs, payload)

    # 1. Check cancellation before starting
    pre_cancelled = (
        bool(spec.get('cancel_requested'))
        or _is_locally_cancelled(local_queue_dir, job_id)
        or any(c.get('type') == 'cancel' and c.get('job_id') == job_id for c in pending_commands)
    )
    claimed_ok = False
    if cf.enabled and not pre_cancelled:
        try:
            claim_resp = cf.claim_job(job_id, host=host, pid=pid, code_sha=code_sha, spec=spec)
            claimed_ok = True
            if claim_resp.get('cancel_requested'):
                pre_cancelled = True
        except Exception as e:
            print(f'[CF WARN] claim_job 失败，继续本地运行 ({job_id}): {e}', flush=True)

    if pre_cancelled:
        fin = now_iso()
        write_status('cancelled', {'finished_at': fin})
        cf.complete_job(job_id, status='cancelled', finished_at=fin)
        _ack_cancel_commands(cf, pending_commands, job_id)
        _cleanup_local_queue_entry(local_queue_dir, job_id)
        if defer_git_push:
            committed_git = commit_results_locally([status_rel], f'[runner] 跳过已取消任务 {job_id}')
        else:
            safe_push_results(results_branch, [status_rel], f'[runner] 跳过已取消任务 {job_id}')
            committed_git = False
        print(f'[CANCELLED] {job_id} (排队阶段已取消)', flush=True)
        return committed_git

    write_status('running', {'started_at': now_iso()})
    _write_runner_state(state_file, cf.runner_id, 'running', job_id, code_sha, data_summary)

    # Only push initial 'running' commit to GitHub if Cloudflare is disabled (pure GitHub mode)
    if not cf.enabled and not defer_git_push:
        safe_push_results(results_branch, [status_rel], f'[runner] 开始执行任务 {job_id}')

    reporter = ProgressReporter(cf, job_id=job_id, code_sha=code_sha, min_interval_sec=2.0, timeout_sec=2.5)
    discovered_cancel_cmds: List[dict] = []

    def on_hb_cancel(cmd: dict):
        discovered_cancel_cmds.append(cmd)
        reporter.request_cancel()

    owned_hb = False
    if hb_daemon is not None:
        hb_daemon.update_state(job_id=job_id, code_sha=code_sha, data_summary=data_summary, on_cancel=on_hb_cancel)
    else:
        hb_daemon = HeartbeatDaemon(
            cf,
            job_id=job_id,
            code_sha=code_sha,
            data_summary=data_summary,
            interval_sec=12.0,
            on_cancel=on_hb_cancel,
        )
        hb_daemon.start()
        owned_hb = True

    reporter.start()

    live_curve_buf: List[list] = []
    live_logs_buf: List[str] = []
    live_seq = [0]
    last_live_disk_ts = [0.0]

    def on_progress(snap: dict):
        days_done = snap.get('days_done', 0)
        total_days = snap.get('total_days', 0)
        if days_done == 1 or days_done % 25 == 0 or snap.get('is_final'):
            print(
                f'[{job_id}] {snap.get("current_date")} ({days_done}/{total_days} {snap.get("progress_pct")}%) '
                f'ret={snap.get("strategy_ret_pct")}% dd={snap.get("max_dd_pct")}% trades={snap.get("trade_count")}',
                flush=True,
            )
        cp = snap.get('curve_point')
        if cp:
            live_curve_buf.append(cp)
            if len(live_curve_buf) > 5000:
                del live_curve_buf[:-5000]
        ll = snap.get('log_lines') or []
        if ll:
            live_logs_buf.extend(ll)
            if len(live_logs_buf) > 80:
                del live_logs_buf[:-80]

        now_m = time.monotonic()
        if snap.get('is_final') or (now_m - last_live_disk_ts[0]) >= 0.8:
            last_live_disk_ts[0] = now_m
            live_seq[0] += 1
            try:
                _atomic_write_json(
                    live_abs,
                    {
                        'job_id': job_id,
                        'seq': live_seq[0],
                        'current_date': snap.get('current_date'),
                        'days_done': int(days_done),
                        'total_days': int(total_days),
                        'progress_pct': float(snap.get('progress_pct', 0.0)),
                        'strategy_ret_pct': float(snap.get('strategy_ret_pct', 0.0)),
                        'benchmark_ret_pct': float(snap.get('benchmark_ret_pct', 0.0)),
                        'max_dd_pct': float(snap.get('max_dd_pct', 0.0)),
                        'trade_count': int(snap.get('trade_count', 0)),
                        'error_count': int(snap.get('error_count', 0)),
                        'live_curve': live_curve_buf[-5000:],
                        'log_tail': '\n'.join(live_logs_buf[-80:]),
                        'updated_at': now_iso(),
                    },
                )
            except Exception:
                pass
        if _is_locally_cancelled(local_queue_dir, job_id):
            reporter.request_cancel()
        reporter.emit(snap)

    bg_thread: Optional[threading.Thread] = None
    try:
        strategy_rel = spec['strategy']
        strategy_abs = os.path.join(REPO_ROOT, strategy_rel)
        initial_cash = float(spec.get('initial_cash', 100000.0))
        summary = run_backtest(
            strategy_path=strategy_abs,
            start_date=spec['start_date'],
            end_date=spec['end_date'],
            initial_cash=initial_cash,
            data_dir=data_dir,
            out_dir=run_dir_abs,
            params_override=spec.get('params_override') or {},
            price_mode=spec.get('price_mode', 'open'),
            benchmark_override=spec.get('benchmark'),
            progress_cb=on_progress,
            progress_every=5,
            should_cancel=lambda: reporter.cancel_requested or _is_locally_cancelled(local_queue_dir, job_id),
        )
        reporter.stop()

        if os.path.isfile(live_abs):
            try:
                os.remove(live_abs)
            except OSError:
                pass

        if summary.get('cancelled'):
            fin = now_iso()
            write_status('cancelled', {'finished_at': fin, 'elapsed_seconds': summary.get('elapsed_seconds')})
            cf.complete_job(job_id, status='cancelled', summary=summary, finished_at=fin)
            _ack_cancel_commands(cf, pending_commands + discovered_cancel_cmds, job_id)
            _cleanup_local_queue_entry(local_queue_dir, job_id)
            committed_git = commit_results_locally([status_rel], f'[runner] 运行中已取消任务 {job_id}')
            if committed_git and not defer_git_push:
                push_results_branch(results_branch)
            print(f'[CANCELLED] {job_id}', flush=True)
            return committed_git

        summary['job_id'] = job_id
        summary['code_sha'] = code_sha
        summary['author'] = spec.get('author', 'Runner')

        to_push = [status_rel, os.path.join(run_dir_rel, 'summary.json'), os.path.join('runs', 'index.csv')]

        ref_prefix = spec.get('reconcile_against')
        ref_abs = os.path.join(REPO_ROOT, ref_prefix) if ref_prefix else None
        rep = None
        if ref_abs:
            rep = reconcile(run_dir_abs, ref_abs)
            summary['reconcile'] = rep
            to_push.append(os.path.join(run_dir_rel, 'reconcile.json'))

        # 2. Build local UI JSON artifacts FIRST (takes ~0.15s) -> Local Hub immediately sees DONE + full charts!
        built_jsons = build_artifacts(run_dir_abs, job_id, ref_prefix=ref_abs, initial_cash=initial_cash)
        local_artifacts = [
            fname for fname in (list(built_jsons) + list(RAW_ARCHIVAL_ARTIFACTS))
            if os.path.isfile(os.path.join(run_dir_abs, fname))
        ]
        summary['artifact_files'] = local_artifacts

        _atomic_write_json(os.path.join(run_dir_abs, 'summary.json'), summary)

        fin = now_iso()
        append_runs_index(job_id, spec, summary, code_sha)
        write_status('done', {
            'finished_at': fin,
            'elapsed_seconds': summary.get('elapsed_seconds'),
            'total_return_pct': summary.get('total_return_pct'),
            'max_drawdown_pct': summary.get('max_drawdown_pct'),
        })
        _cleanup_local_queue_entry(local_queue_dir, job_id)

        # Commit locally to runner-results (batched per 20 jobs in loop mode to prevent GitHub commit/API bloat)
        if defer_git_push and batch_staged is not None:
            batch_staged.extend(to_push)
            if batch_notes is not None:
                batch_notes.append(
                    f'{job_id} ({summary.get("total_return_pct")}% / {summary.get("max_drawdown_pct")}%)'
                )
            committed_git = True
        else:
            try:
                committed_git = commit_results_locally(
                    to_push,
                    f'[runner] 完成任务 {job_id}: 收益 {summary.get("total_return_pct")}% / 回撤 {summary.get("max_drawdown_pct")}%',
                )
            except Exception as ge:
                print(f'[GIT WARN] 本地提交 runner-results 跳过 ({job_id}): {ge}', flush=True)

        # 3. Two-Stage Parallel R2 Upload:
        #    Stage 1 (blocking ~1-2s): 4 lightweight UI JSONs in parallel -> IMMEDIATELY call complete_job('done')!
        #    Stage 2 (background thread): heavier raw CSV/log files uploaded asynchronously!
        ui_uploaded: List[str] = []
        ui_missing: List[str] = []
        if cf.enabled:
            if not claimed_ok:
                try:
                    cf.claim_job(job_id, host=host, pid=pid, code_sha=code_sha, spec=spec)
                    claimed_ok = True
                except Exception as e:
                    print(f'[CF WARN] 上传前补 claim 失败 ({job_id}): {e}', flush=True)

            ui_pairs = [
                (fname, os.path.join(run_dir_abs, fname))
                for fname in built_jsons
                if fname in UI_JSON_ARTIFACTS and os.path.isfile(os.path.join(run_dir_abs, fname))
            ]
            ui_uploaded, ui_missing = cf.upload_artifacts_parallel(
                job_id,
                ui_pairs,
                max_workers=2,
                timeout=30.0,
                retries=4,
                max_wall_sec=90.0,
            )

            partial_warn = (
                f'部分图表产物上传失败（缺失: {", ".join(ui_missing)}）'
                if ui_missing
                else None
            )
            cf.complete_job(
                job_id,
                status='done',
                summary=summary,
                reconcile=rep,
                error=partial_warn,
                finished_at=fin,
                artifact_files=ui_uploaded,
            )

            # Stage 2: background upload of raw archival files (log.txt / *.csv)
            raw_pairs = [
                (fname, os.path.join(run_dir_abs, fname))
                for fname in RAW_ARCHIVAL_ARTIFACTS
                if os.path.isfile(os.path.join(run_dir_abs, fname))
            ]
            if raw_pairs:
                bg_thread = threading.Thread(
                    target=_upload_raw_artifacts_bg,
                    args=(cf, job_id, raw_pairs),
                    name=f'r2-bg-{job_id}',
                    daemon=True,
                )
                bg_thread.start()
                if wait_bg_uploads:
                    bg_thread.join(timeout=90.0)

        # 4. Push to GitHub runner-results (batched in loop mode; immediate in --once mode)
        if committed_git and not defer_git_push:
            push_results_branch(results_branch)

        print(
            f'[DONE] {job_id}: return={summary.get("total_return_pct")}% '
            f'max_dd={summary.get("max_drawdown_pct")}% elapsed={summary.get("elapsed_seconds")}s '
            f'ui_r2={len(ui_uploaded)} missing={ui_missing}',
            flush=True,
        )
        return committed_git
    except Exception as e:
        reporter.stop()
        if os.path.isfile(live_abs):
            try:
                os.remove(live_abs)
            except OSError:
                pass
        tb = traceback.format_exc()
        fin = now_iso()
        err_text = f'{e}\n{tb[-2500:]}'
        write_status('failed', {'finished_at': fin, 'error': str(e), 'traceback': tb[-1500:]})
        cf.complete_job(job_id, status='failed', error=err_text, finished_at=fin)
        _cleanup_local_queue_entry(local_queue_dir, job_id)
        try:
            committed_git = commit_results_locally([status_rel], f'[runner] 任务失败 {job_id}: {e}')
            if committed_git and not defer_git_push:
                push_results_branch(results_branch)
        except Exception:
            pass
        print(f'[FAILED] {job_id}: {e}', flush=True)
        return committed_git
    finally:
        if owned_hb and hb_daemon is not None:
            hb_daemon.stop()
        elif hb_daemon is not None:
            hb_daemon.update_state(clear_job=True, code_sha=code_sha, data_summary=data_summary)
        _write_runner_state(state_file, cf.runner_id, 'idle', None, code_sha, data_summary)


def _git_object_sha(spec: str, repo_root: str = REPO_ROOT) -> str:
    p = run_cmd(['git', 'rev-parse', '--verify', spec], cwd=repo_root, check=False)
    return (p.stdout or '').strip() if p.returncode == 0 else ''


def _read_stamp(path: str) -> dict:
    if not path or not os.path.isfile(path):
        return {}
    try:
        with open(path, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def _build_env_with_homebrew() -> dict:
    env = dict(os.environ)
    home = os.path.expanduser('~')
    candidates = [
        '/opt/homebrew/bin',
        '/usr/local/bin',
        '/opt/anaconda3/bin',
        os.path.join(home, 'anaconda3', 'bin'),
        os.path.join(home, 'miniconda3', 'bin'),
        os.path.join(home, '.volta', 'bin'),
        os.path.join(home, '.fnm', 'aliases', 'default', 'bin'),
        os.path.join(home, '.asdf', 'shims'),
        os.path.join(home, '.nodenv', 'shims'),
        os.path.join(home, '.local', 'bin'),
        '/usr/bin',
        '/bin',
    ]
    # Also scan ~/.nvm/versions/node/*/bin (newest version first)
    nvm_bins = sorted(glob.glob(os.path.join(home, '.nvm', 'versions', 'node', '*', 'bin')), reverse=True)
    extra = nvm_bins + candidates
    cur = env.get('PATH', '')
    parts = [p for p in cur.split(os.pathsep) if p]
    for p in reversed(extra):
        if p and os.path.isdir(p) and p not in parts:
            parts.insert(0, p)
    # Keep standard system dirs even on non-macOS test hosts
    for fallback in ('/opt/homebrew/bin', '/usr/local/bin', '/usr/bin', '/bin'):
        if fallback not in parts:
            parts.append(fallback)
    env['PATH'] = os.pathsep.join(parts)
    return env


def _rebuild_local_web_bg(
    repo_root: str,
    stamp_path: str,
    web_tree_sha: str,
    pkg_lock_sha: str,
    need_npm_install: bool,
):
    global _LOCAL_HUB_WEB_BUILD_IN_FLIGHT, _LOCAL_HUB_FAILED_WEB_SHA, _LOCAL_HUB_FAILED_WEB_AT
    web_dir = os.path.join(repo_root, 'web')
    env = _build_env_with_homebrew()
    npm_bin = shutil.which('npm', path=env.get('PATH', ''))
    lock_path = os.path.join(os.path.dirname(os.path.abspath(stamp_path)), 'web_build.lock')
    lock_fp = None
    try:
        if not npm_bin:
            print('[LOCAL HUB WARN] 未检测到 npm（已扫描 Homebrew/nvm/conda/volta），跳过 web/dist 自动重建。', flush=True)
            _LOCAL_HUB_FAILED_WEB_SHA = web_tree_sha
            _LOCAL_HUB_FAILED_WEB_AT = time.monotonic()
            return

        os.makedirs(os.path.dirname(lock_path), exist_ok=True)
        lock_fp = open(lock_path, 'w')
        try:
            fcntl.flock(lock_fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            # Another process (e.g. local_hub.py self-updater) is already building web/dist
            return

        # Re-check stamp after acquiring cross-process lock
        cur_st = _read_stamp(stamp_path)
        dist_index = os.path.join(web_dir, 'dist', 'index.html')
        if cur_st.get('web_tree_sha') == web_tree_sha and os.path.isfile(dist_index):
            return

        t0 = time.time()
        if need_npm_install:
            print('[LOCAL HUB] 检测到前端依赖变更，后台执行 npm install...', flush=True)
            p_inst = subprocess.run(
                [npm_bin, 'install', '--no-audit', '--no-fund'],
                cwd=web_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=300,
            )
            if p_inst.returncode != 0:
                print(
                    f'[LOCAL HUB WARN] npm install 失败 (rc={p_inst.returncode}): {(p_inst.stderr or p_inst.stdout)[-400:]}',
                    flush=True,
                )
                _LOCAL_HUB_FAILED_WEB_SHA = web_tree_sha
                _LOCAL_HUB_FAILED_WEB_AT = time.monotonic()
                return

        p_bld = subprocess.run(
            [npm_bin, 'run', 'build'],
            cwd=web_dir,
            env=env,
            capture_output=True,
            text=True,
            timeout=240,
        )
        if p_bld.returncode != 0:
            print(
                f'[LOCAL HUB WARN] web/dist 自动重建失败 (rc={p_bld.returncode}): {(p_bld.stderr or p_bld.stdout)[-400:]}',
                flush=True,
            )
            _LOCAL_HUB_FAILED_WEB_SHA = web_tree_sha
            _LOCAL_HUB_FAILED_WEB_AT = time.monotonic()
            return

        with _LOCAL_HUB_REFRESH_LOCK:
            st = _read_stamp(stamp_path)
            st['web_tree_sha'] = web_tree_sha
            st['pkg_lock_sha'] = pkg_lock_sha
            st['web_built_at'] = now_iso()
            _atomic_write_json(stamp_path, st)
            _LOCAL_HUB_FAILED_WEB_SHA = ''
            _LOCAL_HUB_FAILED_WEB_AT = 0.0
        print(
            f'[LOCAL HUB] ✅ web/dist 自动热重建完成 ({time.time() - t0:.1f}s, tree={web_tree_sha[:8]}) -> http://127.0.0.1:8787 刷新即生效',
            flush=True,
        )
    except Exception as e:
        print(f'[LOCAL HUB WARN] web/dist 自动重建异常: {e}', flush=True)
        _LOCAL_HUB_FAILED_WEB_SHA = web_tree_sha
        _LOCAL_HUB_FAILED_WEB_AT = time.monotonic()
    finally:
        if lock_fp is not None:
            try:
                fcntl.flock(lock_fp, fcntl.LOCK_UN)
                lock_fp.close()
            except Exception:
                pass
        with _LOCAL_HUB_REFRESH_LOCK:
            _LOCAL_HUB_WEB_BUILD_IN_FLIGHT = False


def maybe_auto_refresh_local_hub(
    state_file: str = '',
    repo_root: str = REPO_ROOT,
    wait: bool = False,
) -> dict:
    """Detect web/ or runner/local_hub.py updates on main and auto-rebuild web/dist + hot-restart Local Hub."""
    global _LOCAL_HUB_WEB_BUILD_IN_FLIGHT, _LOCAL_HUB_WEB_BUILD_THREAD
    if os.environ.get('RUNNER_AUTO_REBUILD_WEB', '1').strip() == '0':
        return {'web_triggered': False, 'hub_restarted': False}

    base_dir = os.path.dirname(os.path.abspath(state_file)) if state_file else os.path.expanduser('~/jqsim')
    stamp_path = os.path.join(base_dir, 'local_hub_build_stamp.json')
    web_dir = os.path.join(repo_root, 'web')
    dist_index = os.path.join(web_dir, 'dist', 'index.html')

    web_tree_sha = _git_object_sha('HEAD:web', repo_root=repo_root)
    pkg_lock_sha = _git_object_sha('HEAD:web/package-lock.json', repo_root=repo_root)
    hub_blob_sha = _git_object_sha('HEAD:runner/local_hub.py', repo_root=repo_root)

    web_triggered = False
    hub_restarted = False
    build_thread: Optional[threading.Thread] = None

    with _LOCAL_HUB_REFRESH_LOCK:
        st = _read_stamp(stamp_path)

        # 1. Hot-restart com.quant.jqsim-local-hub on macOS when runner/local_hub.py changes
        prev_hub = str(st.get('hub_blob_sha') or '')
        if hub_blob_sha and hub_blob_sha != prev_hub:
            if sys.platform == 'darwin' and prev_hub:
                label = f'gui/{os.getuid()}/com.quant.jqsim-local-hub'
                p_k = subprocess.run(['launchctl', 'kickstart', '-k', label], capture_output=True, text=True)
                if p_k.returncode == 0:
                    hub_restarted = True
                    print(f'[LOCAL HUB] 🔄 检测到 runner/local_hub.py 更新，已自动热重启 {label}', flush=True)
                else:
                    print(f'[LOCAL HUB WARN] 热重启 {label} 跳过: {(p_k.stderr or "").strip()}', flush=True)
            st['hub_blob_sha'] = hub_blob_sha
            st['hub_checked_at'] = now_iso()
            try:
                _atomic_write_json(stamp_path, st)
            except Exception:
                pass

        # 2. Non-blocking background rebuild of web/dist when web/ tree changes or dist/index.html missing
        prev_web = str(st.get('web_tree_sha') or '')
        prev_lock = str(st.get('pkg_lock_sha') or '')
        dist_missing = os.path.isdir(web_dir) and not os.path.isfile(dist_index)
        retry_ready = (
            web_tree_sha != _LOCAL_HUB_FAILED_WEB_SHA
            or (time.monotonic() - _LOCAL_HUB_FAILED_WEB_AT) >= 120.0
        )
        need_web = bool(
            web_tree_sha
            and os.path.isdir(web_dir)
            and (web_tree_sha != prev_web or dist_missing)
            and retry_ready
            and not _LOCAL_HUB_WEB_BUILD_IN_FLIGHT
        )
        if need_web:
            need_install = (not os.path.isdir(os.path.join(web_dir, 'node_modules'))) or (
                bool(pkg_lock_sha) and pkg_lock_sha != prev_lock
            )
            _LOCAL_HUB_WEB_BUILD_IN_FLIGHT = True
            web_triggered = True
            print(
                f'[LOCAL HUB] 检测到 web/ 更新 (tree={web_tree_sha[:8]})，启动后台非阻塞重建 web/dist...',
                flush=True,
            )
            build_thread = threading.Thread(
                target=_rebuild_local_web_bg,
                args=(repo_root, stamp_path, web_tree_sha, pkg_lock_sha, need_install),
                name='local-hub-web-rebuild',
                daemon=True,
            )
            _LOCAL_HUB_WEB_BUILD_THREAD = build_thread
            build_thread.start()

    if wait and build_thread is not None:
        build_thread.join(timeout=300.0)

    return {'web_triggered': web_triggered, 'hub_restarted': hub_restarted}


def run_once(
    watch_branch: str,
    results_branch: str,
    data_dir: str,
    cf: CFClient,
    hb_daemon: Optional[HeartbeatDaemon] = None,
    state_file: str = '',
    local_queue_dir: str = '',
    sync_github: bool = True,
    defer_git_push: bool = False,
    startup_fp: Optional[Tuple[str, ...]] = None,
):
    data_summary = _get_data_summary(data_dir)
    code_sha = _current_code_sha()
    _write_runner_state(state_file, cf.runner_id, 'idle', None, code_sha, data_summary)

    # 1. ALWAYS heartbeat Cloudflare FIRST (never let GitHub TLS block online status!)
    pending_commands: List[dict] = []
    cf_pending_jobs: List[dict] = []
    if cf.enabled:
        if hb_daemon is not None:
            pending_commands, cf_pending_jobs = hb_daemon.pulse_once()
        else:
            try:
                pending_commands, cf_pending_jobs = cf.heartbeat_ex(
                    status='idle',
                    current_job_id=None,
                    code_sha=code_sha,
                    data_summary=data_summary,
                )
            except Exception as e:
                print(f'[CF WARN] 心跳失败（继续本地/GitHub 模式）: {e}', flush=True)

    # 2. Fault-tolerant GitHub sync (when scheduled, or if a CF job references a strategy OR
    #    non-GUI GitHub job spec not yet merged on disk — prevents running stale modified strategy files!)
    need_strategy_sync = any(
        (not os.path.isfile(os.path.join(REPO_ROOT, str(s.get('strategy', '')))))
        or (
            not str(s.get('job_id', '')).endswith('_gui')
            and not os.path.isfile(os.path.join(REPO_ROOT, 'jobs', str(s.get('job_id', '')), 'spec.json'))
        )
        for s in cf_pending_jobs
    )
    if sync_github or need_strategy_sync:
        try:
            ensure_runner_branch(watch_branch, results_branch)
            # Self-heal any locally completed runs left uncommitted (e.g. mid-batch restart)
            reconcile_uncommitted_runs(results_branch, push=False)
            code_sha = _current_code_sha()
            if hb_daemon is not None:
                hb_daemon.update_state(code_sha=code_sha, data_summary=data_summary)
            # Auto-rebuild web/dist & hot-restart Local Hub whenever main updates web/ or local_hub.py
            maybe_auto_refresh_local_hub(state_file=state_file, repo_root=REPO_ROOT)
            # Flush any locally committed results from a prior transient GitHub outage or reconcile
            push_results_branch(results_branch)
            # CRITICAL: if engine/ or runner/ changed on main, return BEFORE executing queued jobs
            # so main() immediately os.execv()s and loads the fresh engine modules!
            if startup_fp is not None and os.environ.get('RUNNER_AUTO_SELF_RESTART', '1').strip() != '0':
                cur_fp = _runner_code_fingerprint()
                if any(startup_fp) and any(cur_fp) and cur_fp != startup_fp and _runner_sources_compile_ok():
                    print(
                        f'[{now_iso()}] 🔄 检测到 engine/runner 源码已更新，优先热重启后再执行新队列...',
                        flush=True,
                    )
                    return 'restart_required'
        except Exception as e:
            print(f'[GIT WARN] 本轮 GitHub 同步跳过（心跳与本地队列不受影响）: {e}', flush=True)

    # 2.5. On-demand shadow paper-trading sync (triggered by GUI create/refresh or first boot seed)
    if cf.enabled:
        pending_paper_ids = list(getattr(cf, 'last_pending_paper_ids', []) or [])
        need_boot_seed = not getattr(run_once, '_paper_boot_checked', False)
        if pending_paper_ids or need_boot_seed:
            try:
                from runner.paper_runner import sync_paper_portfolios

                if need_boot_seed:
                    setattr(run_once, '_paper_boot_checked', True)
                    existing_paper = cf.list_paper_portfolios()
                    if existing_paper == []:
                        sync_paper_portfolios(data_dir=data_dir, cf=cf, seed_defaults=True)
                        pending_paper_ids = []
                if pending_paper_ids:
                    sync_paper_portfolios(
                        data_dir=data_dir,
                        cf=cf,
                        target_ids=pending_paper_ids,
                        seed_defaults=False,
                    )
                    cf.last_pending_paper_ids = []
            except Exception as pe:
                print(f'[PAPER WARN] 影子模拟盘同步跳过: {pe}', flush=True)

    # 3. Discover jobs across Local Hub + Cloudflare fast-lane + GitHub PR queue
    jobs = find_pending_jobs(local_queue_dir=local_queue_dir, cf_pending_jobs=cf_pending_jobs)
    if not jobs:
        if sync_github:
            print(
                f'[{now_iso()}] 无待执行任务 (watch={watch_branch}, results={results_branch}, cf={"on" if cf.enabled else "off"})',
                flush=True,
            )
        return

    any_git_commits = False
    batch_staged: List[str] = []
    batch_notes: List[str] = []
    try:
        batch_limit = max(1, int(os.environ.get('RUNNER_GIT_BATCH_SIZE', '20')))
    except ValueError:
        batch_limit = 20

    def _flush_git_batch() -> bool:
        if not batch_staged:
            return False
        uniq_paths = list(dict.fromkeys(batch_staged))
        n_notes = len(batch_notes)
        if n_notes == 1:
            msg = f'[runner] 完成任务 {batch_notes[0]}'
        else:
            preview = ', '.join(batch_notes[:3])
            suffix = f' 等 {n_notes} 项' if n_notes > 3 else ''
            msg = f'[runner] 批次完成 {n_notes} 项任务: {preview}{suffix}'
        committed_now = False
        try:
            committed_now = commit_results_locally(uniq_paths, msg)
        except Exception as ge:
            print(f'[GIT WARN] 批次提交 runner-results 跳过（保留待补交列表，{n_notes} 项）: {ge}', flush=True)
            return False
        batch_staged.clear()
        batch_notes.clear()
        if committed_now:
            push_results_branch(results_branch)
        return committed_now

    for job_id, spec, src in jobs:
        print(f'[{now_iso()}] 发现待执行任务 ({src}): {job_id}', flush=True)
        # If strategy file missing locally, flush pending staged results before git sync
        strat_abs = os.path.join(REPO_ROOT, str(spec.get('strategy', '')))
        if not os.path.isfile(strat_abs):
            if defer_git_push and batch_staged:
                _flush_git_batch()
            try:
                ensure_runner_branch(watch_branch, results_branch)
            except Exception as e:
                print(f'[GIT WARN] 补拉策略文件失败 ({job_id}): {e}', flush=True)
        committed = execute_job(
            job_id,
            spec,
            data_dir,
            results_branch,
            cf,
            pending_commands,
            hb_daemon=hb_daemon,
            state_file=state_file,
            local_queue_dir=local_queue_dir,
            defer_git_push=defer_git_push,
            wait_bg_uploads=not defer_git_push,
            batch_staged=batch_staged if defer_git_push else None,
            batch_notes=batch_notes if defer_git_push else None,
        )
        any_git_commits = any_git_commits or committed
        if defer_git_push and len(batch_notes) >= batch_limit:
            _flush_git_batch()

    # Batch-commit and push remaining GitHub runner-results once after draining queue!
    if defer_git_push:
        flushed = _flush_git_batch()
        if any_git_commits and not flushed:
            push_results_branch(results_branch)

    # Immediate idle heartbeat right after batch finishes
    if cf.enabled and hb_daemon is not None:
        hb_daemon.update_state(clear_job=True, code_sha=_current_code_sha(), data_summary=data_summary)
        hb_daemon.pulse_once()


def _runner_code_fingerprint(repo_root: str = REPO_ROOT) -> Tuple[str, str, str]:
    return (
        _git_object_sha('HEAD:runner/mac_runner.py', repo_root=repo_root),
        _git_object_sha('HEAD:runner/cf_client.py', repo_root=repo_root),
        _git_object_sha('HEAD:engine', repo_root=repo_root),
    )


def _runner_sources_compile_ok(repo_root: str = REPO_ROOT) -> bool:
    for rel in (
        'runner/mac_runner.py',
        'runner/cf_client.py',
        'engine/data_store.py',
        'engine/jq_compat.py',
        'engine/backtester.py',
    ):
        full = os.path.join(repo_root, rel)
        if not os.path.isfile(full):
            return False
        try:
            py_compile.compile(full, doraise=True)
        except Exception as e:
            print(f'[RUNNER WARN] 检测到 {rel} 语法校验失败，跳过自重启: {e}', flush=True)
            return False
    return True


def main():
    ap = argparse.ArgumentParser(description='Mac mini autonomous backtest runner')
    ap.add_argument('--watch-branch', default=os.environ.get('RUNNER_WATCH_BRANCH', 'main'))
    ap.add_argument('--results-branch', default=os.environ.get('RUNNER_RESULTS_BRANCH', 'runner-results'))
    ap.add_argument('--data-dir', default=os.environ.get('JQ_DATA_DIR', os.path.expanduser('~/jqsim/data')))
    ap.add_argument('--lock-file', default=os.path.expanduser('~/jqsim/runner.lock'))
    ap.add_argument('--state-file', default=os.environ.get('JQ_RUNNER_STATE_FILE', ''))
    ap.add_argument('--local-queue-dir', default=os.environ.get('JQ_LOCAL_QUEUE_DIR', ''))
    ap.add_argument('--secrets-file', default=None)
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--loop', type=int, default=0, help='Fast poll interval in seconds (recommended: 3-5)')
    ap.add_argument('--git-sync-interval', type=int, default=30, help='GitHub fetch interval in seconds in loop mode')
    args = ap.parse_args()

    base_dir = os.path.dirname(os.path.abspath(args.lock_file))
    os.makedirs(base_dir, exist_ok=True)
    state_file = args.state_file or os.path.join(base_dir, 'runner_state.json')
    local_queue_dir = args.local_queue_dir or os.path.join(base_dir, 'local_queue')
    os.makedirs(local_queue_dir, exist_ok=True)

    lock_fp = open(args.lock_file, 'w')
    try:
        fcntl.flock(lock_fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('另一个 runner 实例正在运行，跳过本轮。', flush=True)
        return

    cf = CFClient(secrets_path=args.secrets_file)
    run_cmd(['git', 'config', 'user.name', 'MacRunner'], check=False)
    startup_fp = _runner_code_fingerprint()

    # Start ONE process-wide persistent heartbeat daemon BEFORE any GitHub network call!
    hb_daemon = HeartbeatDaemon(
        cf,
        job_id=None,
        code_sha=_current_code_sha(),
        data_summary=_get_data_summary(args.data_dir),
        interval_sec=12.0,
        timeout_sec=4.0,
        immediate=True,
    )
    hb_daemon.start()

    need_self_exec = False
    try:
        if args.loop > 0 and not args.once:
            last_git_sync = 0.0
            git_every = max(10, int(args.git_sync_interval))
            poll_every = max(1, int(args.loop))
            print(
                f'[{now_iso()}] Mac mini 常驻极速执行器启动: poll={poll_every}s git_sync={git_every}s '
                f'cf={"on" if cf.enabled else "off"} local_queue={local_queue_dir}',
                flush=True,
            )
            while True:
                now_m = time.monotonic()
                do_git = (now_m - last_git_sync) >= git_every
                try:
                    res = run_once(
                        args.watch_branch,
                        args.results_branch,
                        args.data_dir,
                        cf,
                        hb_daemon=hb_daemon,
                        state_file=state_file,
                        local_queue_dir=local_queue_dir,
                        sync_github=do_git,
                        defer_git_push=True,
                        startup_fp=startup_fp,
                    )
                    if do_git:
                        last_git_sync = time.monotonic()
                    if (do_git or res == 'restart_required') and os.environ.get('RUNNER_AUTO_SELF_RESTART', '1').strip() != '0':
                        cur_fp = _runner_code_fingerprint()
                        if any(startup_fp) and any(cur_fp) and cur_fp != startup_fp:
                            if _runner_sources_compile_ok():
                                print(
                                    f'[{now_iso()}] 🔄 检测到 runner/engine 源码更新 '
                                    f'(runner={startup_fp[0][:8]}->{cur_fp[0][:8]}, '
                                    f'engine={startup_fp[2][:8]}->{cur_fp[2][:8]})，热重启加载新版本...',
                                    flush=True,
                                )
                                need_self_exec = True
                                break
                except Exception as e:
                    print(f'[RUNNER ERROR] {e}\n{traceback.format_exc()}', flush=True)
                time.sleep(poll_every)
        else:
            run_once(
                args.watch_branch,
                args.results_branch,
                args.data_dir,
                cf,
                hb_daemon=hb_daemon,
                state_file=state_file,
                local_queue_dir=local_queue_dir,
                sync_github=True,
                defer_git_push=False,
            )
    finally:
        hb_daemon.stop()
        # CRITICAL: never kill an in-flight web/dist rebuild thread when hot-restarting runner!
        bt = _LOCAL_HUB_WEB_BUILD_THREAD
        if need_self_exec and bt is not None and bt.is_alive():
            print('[LOCAL HUB] 等待后台 web/dist 重建完成后再热重启 runner...', flush=True)
            bt.join(timeout=180.0)
        try:
            lock_fp.close()
        except Exception:
            pass

    if need_self_exec:
        sys.stdout.flush()
        sys.stderr.flush()
        os.execv(sys.executable, [sys.executable] + sys.argv)


if __name__ == '__main__':
    main()
