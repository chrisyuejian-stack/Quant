# -*- coding: utf-8 -*-
"""
Mac mini 自主回测执行器（不依赖任何 AI 在线）。
从 GitHub 监听分支拉取 jobs/<job_id>/spec.json，本地跑完回测与对账，
将 status.json / summary.json / reconcile.json / runs/index.csv 推回结果分支。

用法:
  python3 runner/mac_runner.py --once          # 单次扫描执行（适合 launchd 每60秒触发）
  python3 runner/mac_runner.py --loop 60       # 常驻轮询模式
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

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)


def run_cmd(cmd, cwd=REPO_ROOT, check=True):
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if check and p.returncode != 0:
        raise RuntimeError(f'Command failed ({p.returncode}): {" ".join(cmd)}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}')
    return p


def now_iso():
    return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def git_has_remote_branch(branch: str) -> bool:
    p = run_cmd(['git', 'ls-remote', '--heads', 'origin', branch], check=False)
    return p.returncode == 0 and bool(p.stdout.strip())


def ensure_runner_branch(watch_branch: str, results_branch: str):
    run_cmd(['git', 'fetch', 'origin', f'+refs/heads/{watch_branch}:refs/remotes/origin/{watch_branch}'])
    if results_branch == watch_branch:
        run_cmd(['git', 'checkout', watch_branch])
        run_cmd(['git', 'pull', '--ff-only', 'origin', watch_branch])
        return

    if git_has_remote_branch(results_branch):
        run_cmd(['git', 'fetch', 'origin', f'+refs/heads/{results_branch}:refs/remotes/origin/{results_branch}'])
        run_cmd(['git', 'checkout', '-B', results_branch, f'origin/{results_branch}'])
        # 把监听分支的新提交（包括新的 jobs/*/spec.json）合并进来
        run_cmd(['git', 'merge', '--no-edit', f'origin/{watch_branch}'])
    else:
        run_cmd(['git', 'checkout', '-B', results_branch, f'origin/{watch_branch}'])


def push_results(results_branch: str, paths_to_add, message: str):
    for p in paths_to_add:
        if os.path.exists(os.path.join(REPO_ROOT, p)):
            run_cmd(['git', 'add', p])
    st = run_cmd(['git', 'status', '--porcelain'])
    if not st.stdout.strip():
        return
    run_cmd(['git', 'commit', '-m', message])
    # 重试拉取合并（防止偶发并发推送）
    for attempt in range(3):
        p = run_cmd(['git', 'push', '-u', 'origin', results_branch], check=False)
        if p.returncode == 0:
            return
        run_cmd(['git', 'pull', '--rebase', 'origin', results_branch], check=False)
    run_cmd(['git', 'push', '-u', 'origin', results_branch])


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
                if st.get('status') == 'failed':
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


def execute_job(job_id: str, spec: dict, data_dir: str, results_branch: str):
    from engine.backtester import run_backtest
    from engine.reconcile import reconcile

    run_dir_rel = os.path.join('runs', job_id)
    run_dir_abs = os.path.join(REPO_ROOT, run_dir_rel)
    os.makedirs(run_dir_abs, exist_ok=True)

    code_sha = run_cmd(['git', 'rev-parse', '--short', 'HEAD']).stdout.strip()
    status_rel = os.path.join(run_dir_rel, 'status.json')
    status_abs = os.path.join(REPO_ROOT, status_rel)

    def write_status(state: str, extra: dict = None):
        payload = {
            'job_id': job_id,
            'status': state,
            'host': socket.gethostname(),
            'pid': os.getpid(),
            'code_sha': code_sha,
            'updated_at': now_iso(),
        }
        if extra:
            payload.update(extra)
        with open(status_abs, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    write_status('running', {'started_at': now_iso()})
    push_results(results_branch, [status_rel], f'[runner] 开始执行任务 {job_id}')

    try:
        strategy_rel = spec['strategy']
        strategy_abs = os.path.join(REPO_ROOT, strategy_rel)
        summary = run_backtest(
            strategy_path=strategy_abs,
            start_date=spec['start_date'],
            end_date=spec['end_date'],
            initial_cash=float(spec.get('initial_cash', 100000.0)),
            data_dir=data_dir,
            out_dir=run_dir_abs,
            params_override=spec.get('params_override') or {},
            price_mode=spec.get('price_mode', 'open'),
            benchmark_override=spec.get('benchmark'),
        )
        summary['job_id'] = job_id
        summary['code_sha'] = code_sha
        summary['author'] = spec.get('author', 'Runner')

        to_push = [status_rel, os.path.join(run_dir_rel, 'summary.json'), os.path.join('runs', 'index.csv')]

        ref_prefix = spec.get('reconcile_against')
        if ref_prefix:
            ref_abs = os.path.join(REPO_ROOT, ref_prefix)
            rep = reconcile(run_dir_abs, ref_abs)
            summary['reconcile'] = rep
            to_push.append(os.path.join(run_dir_rel, 'reconcile.json'))

        with open(os.path.join(run_dir_abs, 'summary.json'), 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

        append_runs_index(job_id, spec, summary, code_sha)
        write_status('done', {
            'finished_at': now_iso(),
            'elapsed_seconds': summary.get('elapsed_seconds'),
            'total_return_pct': summary.get('total_return_pct'),
            'max_drawdown_pct': summary.get('max_drawdown_pct'),
        })
        push_results(results_branch, to_push, f'[runner] 完成任务 {job_id}: 收益 {summary.get("total_return_pct")}% / 回撤 {summary.get("max_drawdown_pct")}%')
        print(f'[DONE] {job_id}: return={summary.get("total_return_pct")}% max_dd={summary.get("max_drawdown_pct")}%')
    except Exception as e:
        tb = traceback.format_exc()
        write_status('failed', {'finished_at': now_iso(), 'error': str(e), 'traceback': tb[-1500:]})
        push_results(results_branch, [status_rel], f'[runner] 任务失败 {job_id}: {e}')
        print(f'[FAILED] {job_id}: {e}')


def run_once(watch_branch: str, results_branch: str, data_dir: str):
    ensure_runner_branch(watch_branch, results_branch)
    jobs = find_pending_jobs()
    if not jobs:
        print(f'[{now_iso()}] 无待执行任务 (watch={watch_branch}, results={results_branch})')
        return
    for job_id, spec in jobs:
        print(f'[{now_iso()}] 发现待执行任务: {job_id}')
        execute_job(job_id, spec, data_dir, results_branch)


def main():
    ap = argparse.ArgumentParser(description='Mac mini autonomous backtest runner')
    ap.add_argument('--watch-branch', default=os.environ.get('RUNNER_WATCH_BRANCH', 'main'))
    ap.add_argument('--results-branch', default=os.environ.get('RUNNER_RESULTS_BRANCH', 'runner-results'))
    ap.add_argument('--data-dir', default=os.environ.get('JQ_DATA_DIR', os.path.expanduser('~/jqsim/data')))
    ap.add_argument('--lock-file', default=os.path.expanduser('~/jqsim/runner.lock'))
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--loop', type=int, default=0, help='Poll interval in seconds')
    args = ap.parse_args()

    os.makedirs(os.path.dirname(args.lock_file), exist_ok=True)
    lock_fp = open(args.lock_file, 'w')
    try:
        fcntl.flock(lock_fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('另一个 runner 实例正在运行，跳过本轮。')
        return

    # 确保 git 提交署名固定为 MacRunner
    run_cmd(['git', 'config', 'user.name', 'MacRunner'], check=False)

    if args.loop > 0 and not args.once:
        while True:
            try:
                run_once(args.watch_branch, args.results_branch, args.data_dir)
            except Exception as e:
                print(f'[ERROR] {e}')
            time.sleep(args.loop)
    else:
        run_once(args.watch_branch, args.results_branch, args.data_dir)


if __name__ == '__main__':
    main()
