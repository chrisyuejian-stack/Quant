import type { JobRecord, JobSpec } from '../../../docs/web_gui/protocol_types';
import type { Env } from '../env';
import { GitHubClient, GitHubConflictError, GitHubError, GitHubIncompleteError } from './github';
import {
  findOpenCancel,
  getJobRow,
  insertCancel,
  insertJob,
  nextSequence,
  rowToJob,
  setJobStatus,
} from './store';
import { buildSpecDocument, bumpJobId, makeJobId, type NormalizedSpec } from './validate';
import { nowIso } from '../util';

export type ApiFailure = { ok: false; status: number; code: string; message: string };

function gitHubFailure(err: unknown): ApiFailure {
  if (err instanceof GitHubConflictError) {
    return { ok: false, status: 409, code: 'CONFLICT', message: err.message };
  }
  if (err instanceof GitHubError && err.status === 503) {
    return { ok: false, status: 503, code: 'GITHUB_NOT_CONFIGURED', message: err.message };
  }
  const message = err instanceof Error ? err.message : 'GitHub 写入失败';
  return { ok: false, status: 502, code: 'GITHUB_ERROR', message };
}

/**
 * PROTOCOL 铁律：先在 main 创建 jobs/<id>/spec.json，成功后再写 D1。
 * GitHub 失败则整单失败；D1 失败则删除刚创建的 GitHub 文件。
 */
export async function createJob(env: Env, spec: NormalizedSpec): Promise<
  { ok: true; job: JobRecord; github_commit_sha: string } | ApiFailure
> {
  const gh = GitHubClient.fromEnv(env);
  let jobId = spec.job_id;
  if (jobId) {
    const existing = await getJobRow(env.DB, jobId);
    if (existing) return { ok: false, status: 409, code: 'CONFLICT', message: '任务已存在' };
  } else {
    const date = new Date().toISOString().slice(0, 10);
    jobId = makeJobId(date, await nextSequence(env.DB, date), spec.notes);
  }

  let created: { commitSha: string; blobSha: string } | null = null;
  let path = '';
  for (let attempt = 0; attempt < 3; attempt++) {
    path = `jobs/${jobId}/spec.json`;
    const document: JobSpec = {
      job_id: jobId,
      author: spec.author,
      strategy: spec.strategy,
      start_date: spec.start_date,
      end_date: spec.end_date,
      initial_cash: spec.initial_cash,
      benchmark: spec.benchmark,
      price_mode: spec.price_mode,
      params_override: spec.params_override,
      reconcile_against: spec.reconcile_against,
      notes: spec.notes,
    };
    try {
      created = await gh.createFile(path, buildSpecDocument(document), `[jobs] 创建任务 ${jobId}`);
      break;
    } catch (err) {
      if (err instanceof GitHubConflictError && spec.job_id === null) {
        const bumped = bumpJobId(jobId);
        if (bumped && attempt < 2) {
          jobId = bumped;
          continue;
        }
      }
      if (err instanceof GitHubIncompleteError && err.blobSha) {
        await gh.deleteFile(path, err.blobSha, `[jobs] 回滚不完整写入 ${jobId}`).catch(() => undefined);
      }
      return gitHubFailure(err);
    }
  }
  if (!created || !jobId) {
    return { ok: false, status: 409, code: 'CONFLICT', message: '无法分配唯一的 job_id' };
  }

  try {
    await insertJob(env.DB, {
      job_id: jobId,
      author: spec.author,
      strategy: spec.strategy,
      start_date: spec.start_date,
      end_date: spec.end_date,
      initial_cash: spec.initial_cash,
      benchmark: spec.benchmark,
      price_mode: spec.price_mode,
      params_override: spec.params_override,
      reconcile_against: spec.reconcile_against,
      notes: spec.notes,
      source: 'gui',
      status: 'queued',
      github_path: path,
      github_commit_sha: created.commitSha,
    });
  } catch (err) {
    await gh.deleteFile(path, created.blobSha, `[jobs] 回滚任务 ${jobId}`).catch((rollbackErr) => {
      console.error('github rollback failed', rollbackErr instanceof Error ? rollbackErr.message : rollbackErr);
    });
    console.error('d1 insert failed', err instanceof Error ? err.message : err);
    return { ok: false, status: 500, code: 'DB_ERROR', message: '写入数据库失败，已尝试回滚 GitHub 文件' };
  }

  const row = await getJobRow(env.DB, jobId);
  if (!row) return { ok: false, status: 500, code: 'DB_ERROR', message: '任务写入后读取失败' };
  return { ok: true, job: rowToJob(row), github_commit_sha: created.commitSha };
}

export async function requestCancel(env: Env, jobId: string): Promise<
  { ok: true; job: JobRecord; command: { id: number; job_id: string; type: 'cancel' } } | ApiFailure
> {
  const row = await getJobRow(env.DB, jobId);
  if (!row) return { ok: false, status: 404, code: 'NOT_FOUND', message: '任务不存在' };
  if (row.status === 'done' || row.status === 'failed') {
    return { ok: false, status: 409, code: 'CONFLICT', message: '任务已结束，不能取消' };
  }

  if (row.status === 'queued') {
    await setJobStatus(env.DB, jobId, 'cancelled', { cancel: true });
  } else if (Number(row.cancel_requested) !== 1) {
    await env.DB.prepare('UPDATE jobs SET cancel_requested = 1, updated_at = ? WHERE job_id = ?')
      .bind(nowIso(), jobId)
      .run();
  }

  const open = await findOpenCancel(env.DB, jobId);
  const commandId = open?.id ?? await insertCancel(env.DB, jobId);
  const updated = await getJobRow(env.DB, jobId);
  if (!updated) return { ok: false, status: 404, code: 'NOT_FOUND', message: '任务不存在' };
  return {
    ok: true,
    job: rowToJob(updated),
    command: { id: commandId, job_id: jobId, type: 'cancel' },
  };
}
