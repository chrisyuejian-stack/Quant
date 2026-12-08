# -*- coding: utf-8 -*-
"""
Mac mini 自主回测执行器（不依赖任何 AI 在线）。
双通道协同：
1. GitHub 真相源：从 main 拉取 jobs/<job_id>/spec.json，完成后推轻摘要至 runner-results 分支；
2. Cloudflare 线上控制台（可选，配置 ~/jqsim/secrets.env 自动开启）：
   - 心跳上报（保持 quant.chrisyuejian.app 绿灯在线并接收 cancel 指令）
   - 回测中独立后台线程每 2 秒推实时进度/净值点/日志尾（超时丢弃，绝不阻断回测）
   - 完成后由 engine/artifacts.py 预聚合 4 个前端直出 JSON，连同 CSV/日志上传至 R2。

用法:
  python3 runner/mac_runner.py --once          # 单次扫描执行（适合 launchd 每30秒触发）
  python3 runner/mac_runner.py --loop 15       # 常驻轮询模式
"""
import argparse
import csv
import datetime as dt
import fcntl
import glob
import json
import os
import socket
import subprocess
import sys
import time
import traceback
from typing import Dict, List, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from runner.cf_client import CFClient, HeartbeatDaemon, ProgressReporter


def run_cmd(cmd, cwd=REPO_ROOT, check=True):
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if check and p.returncode != 0:
        raise RuntimeError(f'Command failed ({p.returncode}): {" ".join(cmd)}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}')
    return p


def run_git_network_retry(cmd, retries: int = 6, base_delay: float = 2.0, check: bool = True):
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
        wait_s = min(base_delay * attempt, 10.0)
        print(f'[GIT RETRY {attempt}/{retries}] 网络抖动，{wait_s:.0f}s 后重试: {" ".join(cmd)}', flush=True)
        time.sleep(wait_s)
    if check and last_p is not None and last_p.returncode != 0:
        raise RuntimeError(
            f'Command failed ({last_p.returncode}): {" ".join(cmd)}\nSTDOUT:\n{last_p.stdout}\nSTDERR:\n{last_p.stderr}'
        )
    return last_p


def now_iso():
    return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def git_has_remote_branch(branch: str) -> bool:
    p = run_git_network_retry(['git', 'ls-remote', '--heads', 'origin', branch], retries=4, check=False)
    if p is None or p.returncode != 0:
        # Fallback to already-fetched remote-tracking ref so a transient TLS failure never drops branch history
        chk = run_cmd(['git', 'rev-parse', '--verify', f'refs/remotes/origin/{branch}'], check=False)
        return chk.returncode == 0
    return bool(p.stdout.strip())


def ensure_runner_branch(watch_branch: str, results_branch: str):
    # Reset any leftover dirty tracked files under runs/ from an interrupted prior push
    run_cmd(['git', 'checkout', '--', 'runs/'], check=False)

    run_git_network_retry(
        ['git', 'fetch', 'origin', f'+refs/heads/{watch_branch}:refs/remotes/origin/{watch_branch}'],
        retries=6,
    )
    if results_branch == watch_branch:
        run_cmd(['git', 'checkout', '-f', watch_branch])
        run_cmd(['git', 'reset', '--hard', f'origin/{watch_branch}'])
        return

    # Fetch results branch directly (succeeds in 1 TLS handshake if it exists)
    res_fetch = run_git_network_retry(
        ['git', 'fetch', 'origin', f'+refs/heads/{results_branch}:refs/remotes/origin/{results_branch}'],
        retries=6,
        check=False,
    )
    has_remote_res = (
        res_fetch is not None and res_fetch.returncode == 0
    ) or (
        run_cmd(['git', 'rev-parse', '--verify', f'refs/remotes/origin/{results_branch}'], check=False).returncode == 0
    )

    if has_remote_res:
        run_cmd(['git', 'checkout', '-f', '-B', results_branch, f'origin/{results_branch}'])
        run_cmd(['git', 'merge', '--no-edit', f'origin/{watch_branch}'])
    else:
        run_cmd(['git', 'checkout', '-f', '-B', results_branch, f'origin/{watch_branch}'])


def push_results(results_branch: str, paths_to_add, message: str):
    for p in paths_to_add:
        if os.path.exists(os.path.join(REPO_ROOT, p)):
            run_cmd(['git', 'add', p])
    st = run_cmd(['git', 'status', '--porcelain'])
    if not st.stdout.strip():
        return
    run_cmd(['git', 'commit', '-m', message])
    for attempt in range(1, 7):
        p = run_cmd(['git', 'push', '-u', 'origin', results_branch], check=False)
        if p.returncode == 0:
            return
        err_l = (p.stderr or '').lower()
        if 'non-fast-forward' in err_l or 'rejected' in err_l:
            run_git_network_retry(['git', 'pull', '--rebase', 'origin', results_branch], retries=4, check=False)
        else:
            wait_s = min(2.0 * attempt, 10.0)
            print(f'[GIT PUSH RETRY {attempt}/6] 网络抖动，{wait_s:.0f}s 后重试 push', flush=True)
            time.sleep(wait_s)
    run_git_network_retry(['git', 'push', '-u', 'origin', results_branch], retries=3, check=True)


def safe_push_results(results_branch: str, paths_to_add, message: str) -> Tuple[bool, Optional[str]]:
    try:
        push_results(results_branch, paths_to_add, message)
        return True, None
    except Exception as e:
        err_msg = str(e)
        print(f'[GIT ERROR] push_results 失败: {err_msg}', flush=True)
        return False, err_msg


def find_pending_jobs():
    jobs = []
    for spec_path in sorted(glob.glob(os.path.join(REPO_ROOT, 'jobs', '*', 'spec.json'))):
        with open(spec_path, 'r', encoding='utf-8') as f:
            spec = json.load(f)
        job_id = spec.get('job_id') or os.path.basename(os.path.dirname(spec_path))
        status_path = os.path.join(REPO_ROOT, 'runs', job_id, 'status.json')
        summary_path = os.path.join(REPO_ROOT, 'runs', job_id, 'summary.json')
        if os.path.isfile(summary_path):
            continue
        if os.path.isfile(status_path):
            try:
                with open(status_path, 'r', encoding='utf-8') as sf:
                    st = json.load(sf)
                if st.get('status') in ('failed', 'cancelled', 'done'):
                    continue
            except Exception:
                pass
        jobs.append((job_id, spec))
    return jobs


def append_runs_index(job_id: str, spec: dict, summary: dict, code_sha: str):
    idx_path = os.path.join(REPO_ROOT, 'runs', 'index.csv')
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
            dt.date.today().strftime('%Y-%m-%d'),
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
        csvs = [f for f in os.listdir(data_dir) if f.endswith('.csv') or f.endswith('.csv.gz')]
        info['files_count'] = len(csvs)
        info['has_cache'] = os.path.isdir(os.path.join(data_dir, '.cache'))
    return info


def _ack_cancel_commands(cf: CFClient, commands: List[dict], job_id: str):
    for cmd in commands:
        if cmd.get('type') == 'cancel' and cmd.get('job_id') == job_id and cmd.get('id') is not None:
            cf.ack_command(int(cmd['id']))


def execute_job(
    job_id: str,
    spec: dict,
    data_dir: str,
    results_branch: str,
    cf: CFClient,
    pending_commands: List[dict],
):
    from engine.artifacts import build_artifacts
    from engine.backtester import run_backtest
    from engine.reconcile import reconcile

    run_dir_rel = os.path.join('runs', job_id)
    run_dir_abs = os.path.join(REPO_ROOT, run_dir_rel)
    os.makedirs(run_dir_abs, exist_ok=True)

    code_sha = run_cmd(['git', 'rev-parse', '--short', 'HEAD']).stdout.strip()
    host = socket.gethostname()
    pid = os.getpid()
    status_rel = os.path.join(run_dir_rel, 'status.json')
    status_abs = os.path.join(REPO_ROOT, status_rel)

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
        with open(status_abs, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    # 1. 检查排队期是否已被取消（兼顾 Git spec.json 的 cancel_requested 与 Cloudflare D1 commands）
    pre_cancelled = bool(spec.get('cancel_requested')) or any(
        c.get('type') == 'cancel' and c.get('job_id') == job_id for c in pending_commands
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
        safe_push_results(results_branch, [status_rel], f'[runner] 跳过已取消任务 {job_id}')
        print(f'[CANCELLED] {job_id} (排队阶段已取消)', flush=True)
        return

    write_status('running', {'started_at': now_iso()})
    safe_push_results(results_branch, [status_rel], f'[runner] 开始执行任务 {job_id}')

    data_summary = _get_data_summary(data_dir)
    if cf.enabled:
        try:
            cf.heartbeat(status='running', current_job_id=job_id, code_sha=code_sha, data_summary=data_summary)
        except Exception:
            pass

    reporter = ProgressReporter(cf, job_id=job_id, code_sha=code_sha, min_interval_sec=2.0, timeout_sec=2.5)
    discovered_cancel_cmds: List[dict] = []

    def on_hb_cancel(cmd: dict):
        discovered_cancel_cmds.append(cmd)
        reporter.request_cancel()

    hb_daemon = HeartbeatDaemon(
        cf,
        job_id=job_id,
        code_sha=code_sha,
        data_summary=data_summary,
        interval_sec=15.0,
        on_cancel=on_hb_cancel,
    )
    hb_daemon.start()
    reporter.start()

    def on_progress(snap: dict):
        days_done = snap.get('days_done', 0)
        total_days = snap.get('total_days', 0)
        if days_done == 1 or days_done % 25 == 0 or snap.get('is_final'):
            print(
                f'[{job_id}] {snap.get("current_date")} ({days_done}/{total_days} {snap.get("progress_pct")}%) '
                f'ret={snap.get("strategy_ret_pct")}% dd={snap.get("max_dd_pct")}% trades={snap.get("trade_count")}',
                flush=True,
            )
        reporter.emit(snap)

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
            should_cancel=lambda: reporter.cancel_requested,
        )
        reporter.stop()

        if summary.get('cancelled'):
            fin = now_iso()
            write_status('cancelled', {'finished_at': fin, 'elapsed_seconds': summary.get('elapsed_seconds')})
            cf.complete_job(job_id, status='cancelled', summary=summary, finished_at=fin)
            _ack_cancel_commands(cf, pending_commands + discovered_cancel_cmds, job_id)
            if cf.enabled:
                try:
                    cmds = cf.heartbeat(status='idle', current_job_id=None, code_sha=code_sha, data_summary=data_summary)
                    _ack_cancel_commands(cf, cmds, job_id)
                except Exception:
                    pass
            safe_push_results(results_branch, [status_rel], f'[runner] 运行中已取消任务 {job_id}')
            print(f'[CANCELLED] {job_id}', flush=True)
            return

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

        with open(os.path.join(run_dir_abs, 'summary.json'), 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

        fin = now_iso()
        append_runs_index(job_id, spec, summary, code_sha)
        write_status('done', {
            'finished_at': fin,
            'elapsed_seconds': summary.get('elapsed_seconds'),
            'total_return_pct': summary.get('total_return_pct'),
            'max_drawdown_pct': summary.get('max_drawdown_pct'),
        })

        # 2. 先推送 GitHub runner-results 真相源，绝不被 R2 大文件上传阻塞
        git_ok, git_err = safe_push_results(
            results_branch,
            to_push,
            f'[runner] 完成任务 {job_id}: 收益 {summary.get("total_return_pct")}% / 回撤 {summary.get("max_drawdown_pct")}%',
        )
        if not git_ok:
            write_status('failed', {
                'finished_at': fin,
                'elapsed_seconds': summary.get('elapsed_seconds'),
                'error': f'Git runner-results 推送失败: {git_err}',
            })

        # 3. 预聚合前端直出 JSON 并带硬截止上传 R2（单文件失败记入缺失名单，绝不卡死队列）
        built_jsons = build_artifacts(run_dir_abs, job_id, ref_prefix=ref_abs, initial_cash=initial_cash)
        uploaded_files: List[str] = []
        missing_files: List[str] = []
        if cf.enabled:
            if not claimed_ok:
                try:
                    cf.claim_job(job_id, host=host, pid=pid, code_sha=code_sha, spec=spec)
                    claimed_ok = True
                except Exception as e:
                    print(f'[CF WARN] 上传前补 claim 失败 ({job_id}): {e}', flush=True)
            candidates = [
                fname for fname in (built_jsons + ['log.txt', 'result.csv', 'transaction.csv', 'position.csv'])
                if os.path.isfile(os.path.join(run_dir_abs, fname))
            ]
            for fname in candidates:
                fpath = os.path.join(run_dir_abs, fname)
                if cf.upload_artifact(job_id, fname, fpath):
                    uploaded_files.append(fname)
                else:
                    missing_files.append(fname)

        if not git_ok:
            git_fail_msg = f'Git runner-results 推送失败: {git_err}'
            if missing_files:
                git_fail_msg += f'；同时缺失 R2 产物: {", ".join(missing_files)}'
            cf.complete_job(
                job_id,
                status='failed',
                summary=summary,
                reconcile=rep,
                error=git_fail_msg,
                finished_at=fin,
                artifact_files=uploaded_files,
            )
            print(f'[FAILED] {job_id}: {git_fail_msg}', flush=True)
            return

        partial_warn = (
            f'部分 R2 产物上传失败（缺失: {", ".join(missing_files)}）'
            if missing_files
            else None
        )
        cf.complete_job(
            job_id,
            status='done',
            summary=summary,
            reconcile=rep,
            error=partial_warn,
            finished_at=fin,
            artifact_files=uploaded_files,
        )
        print(
            f'[DONE] {job_id}: return={summary.get("total_return_pct")}% '
            f'max_dd={summary.get("max_drawdown_pct")}% r2_files={len(uploaded_files)} missing={missing_files}',
            flush=True,
        )
    except Exception as e:
        reporter.stop()
        tb = traceback.format_exc()
        fin = now_iso()
        err_text = f'{e}\n{tb[-2500:]}'
        write_status('failed', {'finished_at': fin, 'error': str(e), 'traceback': tb[-1500:]})
        cf.complete_job(job_id, status='failed', error=err_text, finished_at=fin)
        safe_push_results(results_branch, [status_rel], f'[runner] 任务失败 {job_id}: {e}')
        print(f'[FAILED] {job_id}: {e}', flush=True)
    finally:
        hb_daemon.stop()
        if cf.enabled:
            try:
                cf.heartbeat(status='idle', current_job_id=None, code_sha=code_sha, data_summary=data_summary)
            except Exception:
                pass


def run_once(watch_branch: str, results_branch: str, data_dir: str, cf: CFClient):
    ensure_runner_branch(watch_branch, results_branch)
    code_sha = run_cmd(['git', 'rev-parse', '--short', 'HEAD']).stdout.strip()
    pending_commands: List[dict] = []
    if cf.enabled:
        try:
            pending_commands = cf.heartbeat(
                status='idle',
                current_job_id=None,
                code_sha=code_sha,
                data_summary=_get_data_summary(data_dir),
            )
        except Exception as e:
            print(f'[CF WARN] 心跳失败（继续纯 GitHub 模式）: {e}', flush=True)

    jobs = find_pending_jobs()
    if not jobs:
        print(f'[{now_iso()}] 无待执行任务 (watch={watch_branch}, results={results_branch}, cf={"on" if cf.enabled else "off"})', flush=True)
        return
    for job_id, spec in jobs:
        print(f'[{now_iso()}] 发现待执行任务: {job_id}', flush=True)
        execute_job(job_id, spec, data_dir, results_branch, cf, pending_commands)


def main():
    ap = argparse.ArgumentParser(description='Mac mini autonomous backtest runner')
    ap.add_argument('--watch-branch', default=os.environ.get('RUNNER_WATCH_BRANCH', 'main'))
    ap.add_argument('--results-branch', default=os.environ.get('RUNNER_RESULTS_BRANCH', 'runner-results'))
    ap.add_argument('--data-dir', default=os.environ.get('JQ_DATA_DIR', os.path.expanduser('~/jqsim/data')))
    ap.add_argument('--lock-file', default=os.path.expanduser('~/jqsim/runner.lock'))
    ap.add_argument('--secrets-file', default=None)
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--loop', type=int, default=0, help='Poll interval in seconds')
    args = ap.parse_args()

    os.makedirs(os.path.dirname(args.lock_file), exist_ok=True)
    lock_fp = open(args.lock_file, 'w')
    try:
        fcntl.flock(lock_fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('另一个 runner 实例正在运行，跳过本轮。', flush=True)
        return

    cf = CFClient(secrets_path=args.secrets_file)
    run_cmd(['git', 'config', 'user.name', 'MacRunner'], check=False)

    if args.loop > 0 and not args.once:
        while True:
            try:
                run_once(args.watch_branch, args.results_branch, args.data_dir, cf)
            except Exception as e:
                print(f'[ERROR] {e}', flush=True)
            time.sleep(args.loop)
    else:
        run_once(args.watch_branch, args.results_branch, args.data_dir, cf)


if __name__ == '__main__':
    main()
