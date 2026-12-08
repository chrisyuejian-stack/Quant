# -*- coding: utf-8 -*-
"""
一键补传 Mac mini 本地已跑完但 Cloudflare R2 缺失的回测产物（gzip 压缩上传 + 自动清除告警）。

用法:
  python3 runner/backfill_r2.py                  # 自动扫描 Cloudflare 最近 200 条 done 任务并补传缺失文件
  python3 runner/backfill_r2.py --ui-only        # 仅补传 4 个图表 JSON（curve/positions/signals/transactions）
  python3 runner/backfill_r2.py --job <job_id>   # 指定单个任务强制补传全部本地产物
  python3 runner/backfill_r2.py --force-all      # 忽略 D1 记录，强制检查并重传全部本地 runs/<id>
"""
from __future__ import annotations

import argparse
import os
import sys
from typing import Dict, List, Optional, Set, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from runner.cf_client import CFClient

UI_JSON_ARTIFACTS = ('curve.json', 'positions.json', 'signals.json', 'transactions.json')
RAW_ARCHIVAL_ARTIFACTS = ('log.txt', 'result.csv', 'transaction.csv', 'position.csv')
ALL_ARTIFACTS = UI_JSON_ARTIFACTS + RAW_ARCHIVAL_ARTIFACTS


def _ensure_ui_jsons(run_dir: str, job_id: str) -> None:
    """If raw CSVs exist locally but any UI JSON is missing, rebuild them cleanly."""
    missing_ui = [f for f in UI_JSON_ARTIFACTS if not os.path.isfile(os.path.join(run_dir, f))]
    if not missing_ui:
        return
    if not os.path.isfile(os.path.join(run_dir, 'result.csv')):
        return
    try:
        from engine.artifacts import build_artifacts
        build_artifacts(run_dir, job_id)
    except Exception as e:
        print(f'[BACKFILL WARN] 重建图表 JSON 失败 ({job_id}): {e}', flush=True)


def _fetch_remote_jobs(cf: CFClient, limit: int = 200) -> Dict[str, dict]:
    resp = cf.get_json(f'/api/jobs?limit={int(limit)}', timeout=20.0, retries=3)
    items = resp.get('items', []) if isinstance(resp, dict) else []
    out: Dict[str, dict] = {}
    for item in items:
        job = item.get('job') or {}
        jid = str(job.get('job_id') or '').strip()
        if jid:
            out[jid] = item
    return out


def backfill_missing_r2(
    cf: CFClient,
    runs_dir: str,
    target_jobs: Optional[List[str]] = None,
    ui_only: bool = False,
    force_all: bool = False,
    limit: int = 200,
) -> Dict[str, int]:
    if not cf.enabled:
        raise RuntimeError('未配置 CF_API_BASE / RUNNER_TOKEN（请检查 ~/jqsim/secrets.env）')

    wanted_files = UI_JSON_ARTIFACTS if ui_only else ALL_ARTIFACTS
    remote_map = _fetch_remote_jobs(cf, limit=limit)
    if target_jobs:
        job_ids = list(dict.fromkeys(target_jobs))
    else:
        job_ids = list(remote_map.keys())

    stats = {'checked': 0, 'repaired_jobs': 0, 'uploaded_files': 0, 'failed_files': 0, 'skipped_no_local': 0}

    for jid in job_ids:
        item = remote_map.get(jid)
        if not item:
            print(f'[SKIP] {jid}: Cloudflare D1 中未找到该任务', flush=True)
            continue
        job = item.get('job') or {}
        run = item.get('run') or {}
        status = str(job.get('status') or '')
        if status not in ('done', 'uploading') and not target_jobs:
            continue

        stats['checked'] += 1
        run_dir = os.path.join(runs_dir, jid)
        if not os.path.isdir(run_dir):
            stats['skipped_no_local'] += 1
            continue

        _ensure_ui_jsons(run_dir, jid)
        uploaded_set: Set[str] = set(run.get('artifact_files') or [])
        # Prefer actual R2 bucket listing over D1 metadata (which old syncGitHub may have polluted)
        try:
            r2_resp = cf.get_json(f'/api/runner/jobs/{jid}/artifacts', timeout=15.0, retries=2)
            if isinstance(r2_resp, dict) and isinstance(r2_resp.get('artifact_files'), list):
                uploaded_set = set(str(x) for x in r2_resp['artifact_files'])
        except Exception:
            pass
        has_partial_err = '部分图表产物上传失败' in str(run.get('error') or '')

        to_upload: List[Tuple[str, str]] = []
        for fname in wanted_files:
            fpath = os.path.join(run_dir, fname)
            if not os.path.isfile(fpath):
                continue
            if force_all or target_jobs or (fname not in uploaded_set) or (has_partial_err and fname in UI_JSON_ARTIFACTS):
                to_upload.append((fname, fpath))

        if not to_upload:
            continue

        print(f'[BACKFILL] {jid}: 补传 {len(to_upload)} 个文件 -> {[n for n, _ in to_upload]}', flush=True)
        up, miss = cf.upload_artifacts_parallel(
            jid,
            to_upload,
            max_workers=2,
            timeout=45.0,
            retries=4,
            max_wall_sec=150.0,
        )
        stats['uploaded_files'] += len(up)
        stats['failed_files'] += len(miss)
        if up and not miss:
            stats['repaired_jobs'] += 1
            print(f'  [OK] {jid}: 全部补传成功 ({len(up)}/{len(to_upload)})', flush=True)
        else:
            print(f'  [PARTIAL] {jid}: 成功={up} 仍缺失={miss}', flush=True)

    return stats


def main():
    ap = argparse.ArgumentParser(description='补传本地已跑完但 Cloudflare R2 缺失的回测产物')
    ap.add_argument('--runs-dir', default=os.path.join(REPO_ROOT, 'runs'))
    ap.add_argument('--secrets-file', default=None)
    ap.add_argument('--job', action='append', default=[], help='指定补传某个 job_id（可重复指定）')
    ap.add_argument('--ui-only', action='store_true', help='仅补传 4 个图表 JSON')
    ap.add_argument('--force-all', action='store_true', help='忽略 D1 artifact_files 记录，强制重传全部本地文件')
    ap.add_argument('--limit', type=int, default=200)
    args = ap.parse_args()

    cf = CFClient(secrets_path=args.secrets_file)
    stats = backfill_missing_r2(
        cf=cf,
        runs_dir=args.runs_dir,
        target_jobs=args.job or None,
        ui_only=args.ui_only,
        force_all=args.force_all,
        limit=args.limit,
    )
    print(f'\n=== R2 补传完成 ===\n{stats}', flush=True)


if __name__ == '__main__':
    main()
