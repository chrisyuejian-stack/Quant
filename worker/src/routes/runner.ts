import { Hono } from 'hono';
import type { JobStatus } from '../../../docs/web_gui/protocol_types';
import type { AppEnv } from '../env';
import { apiError } from '../http';
import { runnerAuth } from '../middleware/auth';
import { ARTIFACT_NAMES, artifactKey, contentTypeFor, normalizeArtifactName } from '../services/artifacts';
import {
  ackCommand,
  canAdvanceStatus,
  clearRunnerJob,
  deleteLive,
  getCommand,
  getJobRow,
  getRunRow,
  hydrate,
  insertJob,
  mergeRun,
  noteRunnerJob,
  pendingCommands,
  rowToJob,
  setJobStatus,
  summaryToPatch,
  upsertLive,
  upsertRunner,
} from '../services/store';
import { isJobId, isRunnerId, parseLooseSpec } from '../services/validate';
import { asObject, finiteInt, finiteNumber, nowIso, readJson } from '../util';

export const runnerRoutes = new Hono<AppEnv>();

runnerRoutes.use('*', runnerAuth);

const ARTIFACT_SET = new Set<string>(ARTIFACT_NAMES);
const ARTIFACT_MAX = 32 * 1024 * 1024;

function requireNumber(obj: Record<string, unknown>, key: string): number | null {
  if (!(key in obj)) return null;
  return finiteNumber(obj[key]);
}

function requireInt(obj: Record<string, unknown>, key: string): number | null {
  if (!(key in obj)) return null;
  return finiteInt(obj[key]);
}

runnerRoutes.post('/heartbeat', async (c) => {
  const parsed = await readJson(c.req.raw);
  if (!parsed.ok) return apiError(c, parsed.status, 'BAD_REQUEST', parsed.message);
  const body = asObject(parsed.value);
  if (!body) return apiError(c, 400, 'BAD_REQUEST', '请求体必须是 JSON 对象');
  const runnerId = typeof body.runner_id === 'string' ? body.runner_id.trim() : '';
  if (!isRunnerId(runnerId)) return apiError(c, 400, 'BAD_REQUEST', 'runner_id 不合法');

  let current: string | null = null;
  if (body.current_job_id !== undefined && body.current_job_id !== null && body.current_job_id !== '') {
    if (typeof body.current_job_id !== 'string' || !isJobId(body.current_job_id)) {
      return apiError(c, 400, 'BAD_REQUEST', 'current_job_id 不合法');
    }
    current = body.current_job_id;
  }
  let status: 'idle' | 'running';
  if (body.status === undefined || body.status === null || body.status === '') {
    status = current ? 'running' : 'idle';
  } else if (body.status === 'idle' || body.status === 'running') {
    status = body.status;
  } else {
    return apiError(c, 400, 'BAD_REQUEST', 'status 只能是 idle 或 running');
  }
  const hostname = typeof body.hostname === 'string' ? body.hostname.slice(0, 128) : null;
  const codeSha = typeof body.code_sha === 'string' ? body.code_sha.slice(0, 64) : null;
  let dataSummary: Record<string, unknown> = {};
  if (body.data_summary !== undefined && body.data_summary !== null) {
    const obj = asObject(body.data_summary);
    if (!obj) return apiError(c, 400, 'BAD_REQUEST', 'data_summary 必须是 JSON 对象');
    dataSummary = obj;
  }
  await upsertRunner(c.env.DB, {
    runner_id: runnerId,
    hostname,
    status,
    current_job_id: current,
    code_sha: codeSha,
    data_summary: dataSummary,
  });
  const commands = await pendingCommands(c.env.DB);
  return c.json({ ok: true, server_time: nowIso(), commands });
});

runnerRoutes.post('/jobs/:id/claim', async (c) => {
  const jobId = c.req.param('id');
  if (!isJobId(jobId)) return apiError(c, 400, 'BAD_REQUEST', 'job_id 不合法');
  const parsed = await readJson(c.req.raw);
  if (!parsed.ok) return apiError(c, parsed.status, 'BAD_REQUEST', parsed.message);
  const body = asObject(parsed.value);
  if (!body) return apiError(c, 400, 'BAD_REQUEST', '请求体必须是 JSON 对象');
  const runnerId = typeof body.runner_id === 'string' ? body.runner_id.trim() : '';
  if (!isRunnerId(runnerId)) return apiError(c, 400, 'BAD_REQUEST', 'runner_id 不合法');
  const host = typeof body.host === 'string' ? body.host.slice(0, 128) : null;
  if (body.pid !== undefined && body.pid !== null && finiteInt(body.pid) === null) {
    return apiError(c, 400, 'BAD_REQUEST', 'pid 必须是整数');
  }
  const pid = body.pid === undefined || body.pid === null ? null : finiteInt(body.pid);
  const codeSha = typeof body.code_sha === 'string' ? body.code_sha.slice(0, 64) : null;

  const existing = await getJobRow(c.env.DB, jobId);
  if (existing) {
    if (existing.status === 'cancelled' || Number(existing.cancel_requested) === 1) {
      return apiError(c, 409, 'CANCELLED', '任务已取消');
    }
    if (existing.status === 'done' || existing.status === 'failed' || existing.status === 'uploading') {
      return apiError(c, 409, 'CONFLICT', '任务当前状态不能认领');
    }
    await setJobStatus(c.env.DB, jobId, 'running');
  } else {
    const loose = parseLooseSpec(body.spec, jobId);
    if (!loose) return apiError(c, 400, 'BAD_REQUEST', 'D1 中没有该任务，claim 需要带上合法 spec');
    await insertJob(c.env.DB, {
      ...loose,
      source: 'github',
      status: 'running',
      github_path: `jobs/${jobId}/spec.json`,
      github_commit_sha: null,
    });
  }

  const prior = await getRunRow(c.env.DB, jobId);
  await mergeRun(c.env.DB, jobId, {
    status: 'running',
    host,
    pid,
    code_sha: codeSha,
    started_at: prior?.started_at ?? nowIso(),
  });
  await noteRunnerJob(c.env.DB, runnerId, jobId, host, codeSha);
  const row = await getJobRow(c.env.DB, jobId);
  if (!row) return apiError(c, 500, 'DB_ERROR', '认领后读取任务失败');
  const [item] = await hydrate(c.env.DB, [row]);
  return c.json({ ok: true, job: item.job, run: item.run });
});

runnerRoutes.post('/jobs/:id/progress', async (c) => {
  const jobId = c.req.param('id');
  if (!isJobId(jobId)) return apiError(c, 400, 'BAD_REQUEST', 'job_id 不合法');
  const parsed = await readJson(c.req.raw);
  if (!parsed.ok) return apiError(c, parsed.status, 'BAD_REQUEST', parsed.message);
  const body = asObject(parsed.value);
  if (!body) return apiError(c, 400, 'BAD_REQUEST', '请求体必须是 JSON 对象');
  const job = await getJobRow(c.env.DB, jobId);
  if (!job) return apiError(c, 404, 'NOT_FOUND', '任务不存在');
  const cancelRequested = Number(job.cancel_requested) === 1 || job.status === 'cancelled';
  if (job.status === 'done' || job.status === 'failed' || job.status === 'cancelled') {
    return c.json({ ok: true, cancel_requested: cancelRequested });
  }

  const seq = requireInt(body, 'seq');
  const daysDone = requireInt(body, 'days_done');
  const totalDays = requireInt(body, 'total_days');
  const progress = requireNumber(body, 'progress_pct');
  const strat = requireNumber(body, 'strategy_ret_pct');
  const bench = requireNumber(body, 'benchmark_ret_pct');
  const dd = requireNumber(body, 'max_dd_pct');
  const trades = requireInt(body, 'trade_count');
  const errors = requireInt(body, 'error_count');
  if ([seq, daysDone, totalDays, trades, errors].some((n) => n === null) || [progress, strat, bench, dd].some((n) => n === null)) {
    return apiError(c, 400, 'BAD_REQUEST', '进度字段缺失或不是数字');
  }
  if (seq! < 0 || daysDone! < 0 || totalDays! < 0 || trades! < 0 || errors! < 0) {
    return apiError(c, 400, 'BAD_REQUEST', '进度计数字段不能为负');
  }
  let currentDate: string | null = null;
  if (body.current_date !== undefined && body.current_date !== null) {
    if (typeof body.current_date !== 'string' || body.current_date.length > 40) {
      return apiError(c, 400, 'BAD_REQUEST', 'current_date 不合法');
    }
    currentDate = body.current_date;
  }
  await upsertLive(c.env.DB, jobId, seq!, {
    current_date: currentDate,
    days_done: daysDone!,
    total_days: totalDays!,
    progress_pct: progress!,
    strategy_ret_pct: strat!,
    benchmark_ret_pct: bench!,
    max_dd_pct: dd!,
    trade_count: trades!,
    error_count: errors!,
    curve_point: body.curve_point ?? null,
    log_lines: body.log_lines ?? null,
  });
  if (job.status === 'queued' && canAdvanceStatus(job.status, 'running')) {
    await setJobStatus(c.env.DB, jobId, 'running');
  } else {
    await c.env.DB.prepare('UPDATE jobs SET updated_at = ? WHERE job_id = ?').bind(nowIso(), jobId).run();
  }
  const fresh = await getJobRow(c.env.DB, jobId);
  return c.json({
    ok: true,
    cancel_requested: fresh ? Number(fresh.cancel_requested) === 1 || fresh.status === 'cancelled' : cancelRequested,
  });
});

runnerRoutes.put('/jobs/:id/artifacts/:name', async (c) => {
  const jobId = c.req.param('id');
  if (!isJobId(jobId)) return apiError(c, 400, 'BAD_REQUEST', 'job_id 不合法');
  const name = normalizeArtifactName(c.req.param('name'));
  if (!name) return apiError(c, 400, 'BAD_REQUEST', '产物文件名不在白名单内');
  const declared = Number(c.req.header('content-length') || '0');
  if (Number.isFinite(declared) && declared > ARTIFACT_MAX) {
    return apiError(c, 413, 'PAYLOAD_TOO_LARGE', '产物超过 32MB');
  }
  const job = await getJobRow(c.env.DB, jobId);
  if (!job) return apiError(c, 404, 'NOT_FOUND', '任务不存在');
  const body = c.req.raw.body ?? new Uint8Array();
  const key = artifactKey(jobId, name);
  await c.env.ARTIFACTS_BUCKET.put(key, body, {
    httpMetadata: { contentType: contentTypeFor(name, c.req.header('content-type')) },
  });
  if (job.status === 'queued' || job.status === 'running') {
    await setJobStatus(c.env.DB, jobId, 'uploading');
  }
  return c.json({ ok: true, key, name });
});

runnerRoutes.post('/jobs/:id/complete', async (c) => {
  const jobId = c.req.param('id');
  if (!isJobId(jobId)) return apiError(c, 400, 'BAD_REQUEST', 'job_id 不合法');
  const parsed = await readJson(c.req.raw);
  if (!parsed.ok) return apiError(c, parsed.status, 'BAD_REQUEST', parsed.message);
  const body = asObject(parsed.value);
  if (!body) return apiError(c, 400, 'BAD_REQUEST', '请求体必须是 JSON 对象');
  const status = body.status;
  if (status !== 'done' && status !== 'failed' && status !== 'cancelled') {
    return apiError(c, 400, 'BAD_REQUEST', "status 只能是 done、failed 或 cancelled");
  }
  const job = await getJobRow(c.env.DB, jobId);
  if (!job) return apiError(c, 404, 'NOT_FOUND', '任务不存在');
  if (!canAdvanceStatus(job.status, status)) {
    return apiError(c, 409, 'CONFLICT', '任务状态不能回退');
  }
  const summary = asObject(body.summary) ?? {};
  const reconcile = body.reconcile === undefined ? summary.reconcile ?? null : body.reconcile;
  const error = typeof body.error === 'string' ? body.error.slice(0, 2000) : null;
  const finishedAt = typeof body.finished_at === 'string' && body.finished_at.length <= 40
    ? body.finished_at
    : nowIso();
  const artifactFiles = Array.isArray(body.artifact_files)
    ? body.artifact_files.filter((name): name is string => typeof name === 'string' && ARTIFACT_SET.has(name))
    : undefined;
  await setJobStatus(c.env.DB, jobId, status as JobStatus, { cancel: status === 'cancelled' || Number(job.cancel_requested) === 1 });
  const patch = summaryToPatch(summary, reconcile, artifactFiles, error);
  patch.status = status;
  patch.finished_at = finishedAt;
  await mergeRun(c.env.DB, jobId, patch);
  await deleteLive(c.env.DB, jobId);
  await clearRunnerJob(c.env.DB, jobId);
  const row = await getJobRow(c.env.DB, jobId);
  if (!row) return apiError(c, 500, 'DB_ERROR', '完成后读取任务失败');
  const [item] = await hydrate(c.env.DB, [row]);
  return c.json({ ok: true, job: rowToJob(row), run: item.run });
});

runnerRoutes.post('/commands/:cmd_id/ack', async (c) => {
  const raw = c.req.param('cmd_id');
  if (!/^\d+$/.test(raw)) return apiError(c, 400, 'BAD_REQUEST', 'cmd_id 不合法');
  const cmd = await getCommand(c.env.DB, Number(raw));
  if (!cmd) return apiError(c, 404, 'NOT_FOUND', '指令不存在');
  await ackCommand(c.env.DB, cmd.id);
  return c.json({ ok: true });
});
