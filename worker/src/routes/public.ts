import { Hono } from 'hono';
import type { AppEnv } from '../env';
import { apiError } from '../http';
import { accessEmail, accessGate } from '../middleware/auth';
import { artifactKey, cacheControlFor, contentTypeFor, normalizeArtifactName } from '../services/artifacts';
import { alignCurves, paramDiff, readCurve } from '../services/compare';
import { GitHubError } from '../services/github';
import { createJob, requestCancel } from '../services/jobs';
import { getStrategies } from '../services/strategies';
import { syncFromGitHub } from '../services/sync';
import {
  activeJob,
  getJobRow,
  getLiveRow,
  hydrate,
  jobStats,
  latestRunner,
  listJobs,
  presentRunner,
  recentJobs,
  rowToLive,
} from '../services/store';
import { isJobId, parseCreateSpec } from '../services/validate';
import { readJson } from '../util';

export const publicRoutes = new Hono<AppEnv>();

publicRoutes.use('*', accessGate);

const JOB_STATUSES = new Set(['queued', 'running', 'uploading', 'done', 'failed', 'cancelled']);

function parseLimit(raw: string | undefined, fallback: number, max: number): number | null {
  if (raw === undefined || raw === '') return fallback;
  if (!/^\d+$/.test(raw)) return null;
  const n = Number(raw);
  if (n < 1 || n > max) return null;
  return n;
}

publicRoutes.get('/overview', async (c) => {
  const [runner, stats, active, recent] = await Promise.all([
    latestRunner(c.env.DB).then((row) => presentRunner(row)),
    jobStats(c.env.DB),
    activeJob(c.env.DB),
    recentJobs(c.env.DB, 20),
  ]);
  return c.json({ runner, stats, active_job: active, recent_jobs: recent });
});

publicRoutes.get('/jobs', async (c) => {
  const status = c.req.query('status');
  if (status && !JOB_STATUSES.has(status)) {
    return apiError(c, 400, 'BAD_REQUEST', 'status 不合法');
  }
  const author = c.req.query('author');
  const strategy = c.req.query('strategy');
  const q = c.req.query('q');
  if ((author && author.length > 80) || (strategy && strategy.length > 200) || (q && q.length > 100)) {
    return apiError(c, 400, 'BAD_REQUEST', '筛选条件过长');
  }
  const limit = parseLimit(c.req.query('limit'), 50, 200);
  if (limit === null) return apiError(c, 400, 'BAD_REQUEST', 'limit 不合法');
  const offsetRaw = c.req.query('offset');
  let offset = 0;
  if (offsetRaw !== undefined && offsetRaw !== '') {
    if (!/^\d+$/.test(offsetRaw) || Number(offsetRaw) > 100_000) {
      return apiError(c, 400, 'BAD_REQUEST', 'offset 不合法');
    }
    offset = Number(offsetRaw);
  }
  const page = await listJobs(c.env.DB, {
    status: status || undefined,
    author: author || undefined,
    strategy: strategy || undefined,
    q: q || undefined,
    limit,
    offset,
  });
  return c.json(page);
});

publicRoutes.get('/jobs/:id', async (c) => {
  const id = c.req.param('id');
  if (!isJobId(id)) return apiError(c, 400, 'BAD_REQUEST', 'job_id 不合法');
  const row = await getJobRow(c.env.DB, id);
  if (!row) return apiError(c, 404, 'NOT_FOUND', '任务不存在');
  const [item] = await hydrate(c.env.DB, [row]);
  return c.json(item);
});

publicRoutes.post('/jobs', async (c) => {
  const parsed = await readJson(c.req.raw);
  if (!parsed.ok) return apiError(c, parsed.status, 'BAD_REQUEST', parsed.message);
  const spec = parseCreateSpec(parsed.value, accessEmail(c));
  if (!spec.ok) return apiError(c, 400, 'BAD_REQUEST', spec.message);
  try {
    const created = await createJob(c.env, spec.spec);
    if (!created.ok) return apiError(c, created.status, created.code, created.message);
    return c.json({ job: created.job, github_commit_sha: created.github_commit_sha }, 201);
  } catch (err) {
    if (err instanceof GitHubError) return apiError(c, err.status === 503 ? 503 : 502, 'GITHUB_ERROR', err.message);
    throw err;
  }
});

publicRoutes.post('/jobs/:id/cancel', async (c) => {
  const id = c.req.param('id');
  if (!isJobId(id)) return apiError(c, 400, 'BAD_REQUEST', 'job_id 不合法');
  const result = await requestCancel(c.env, id);
  if (!result.ok) return apiError(c, result.status, result.code, result.message);
  return c.json({ ok: true, job: result.job, command: result.command });
});

publicRoutes.get('/jobs/:id/live', async (c) => {
  const id = c.req.param('id');
  if (!isJobId(id)) return apiError(c, 400, 'BAD_REQUEST', 'job_id 不合法');
  const sinceRaw = c.req.query('since_seq');
  let since: number | null = null;
  if (sinceRaw !== undefined) {
    if (!/^\d+$/.test(sinceRaw)) return apiError(c, 400, 'BAD_REQUEST', 'since_seq 必须是非负整数');
    since = Number(sinceRaw);
  }
  const row = await getLiveRow(c.env.DB, id);
  if (!row) return apiError(c, 404, 'NOT_FOUND', '暂无实时快照');
  const snap = rowToLive(row);
  if (since !== null && snap.seq <= since) return c.json({ ...snap, unchanged: true });
  return c.json(snap);
});

publicRoutes.get('/jobs/:id/artifacts/:name', async (c) => {
  const id = c.req.param('id');
  if (!isJobId(id)) return apiError(c, 400, 'BAD_REQUEST', 'job_id 不合法');
  const name = normalizeArtifactName(c.req.param('name'));
  if (!name) return apiError(c, 400, 'BAD_REQUEST', '产物文件名不在白名单内');
  const job = await getJobRow(c.env.DB, id);
  if (!job) return apiError(c, 404, 'NOT_FOUND', '任务不存在');
  const obj = await c.env.ARTIFACTS_BUCKET.get(artifactKey(id, name));
  if (!obj) return apiError(c, 404, 'NOT_FOUND', '产物不存在');
  const headers = new Headers();
  const stored = obj.httpMetadata?.contentType;
  headers.set('Content-Type', stored || contentTypeFor(name, null));
  headers.set('Cache-Control', cacheControlFor(job.status));
  headers.set('X-Content-Type-Options', 'nosniff');
  headers.set('Content-Disposition', `inline; filename="${name}"`);
  if (obj.httpEtag) headers.set('ETag', obj.httpEtag);
  return new Response(obj.body, { status: 200, headers });
});

publicRoutes.get('/compare', async (c) => {
  const raw = c.req.query('ids') ?? '';
  const ids = [...new Set(raw.split(',').map((id) => id.trim()).filter(Boolean))];
  if (ids.length < 1 || ids.length > 4) {
    return apiError(c, 400, 'BAD_REQUEST', 'ids 需要 1 到 4 个任务');
  }
  if (ids.some((id) => !isJobId(id))) return apiError(c, 400, 'BAD_REQUEST', 'ids 包含不合法的 job_id');
  const rows = await Promise.all(ids.map((id) => getJobRow(c.env.DB, id)));
  const missing = ids.filter((_id, i) => !rows[i]);
  if (missing.length) return apiError(c, 404, 'NOT_FOUND', `任务不存在: ${missing.join(', ')}`);
  const items = await hydrate(c.env.DB, rows.filter((row): row is NonNullable<typeof row> => Boolean(row)));
  const curves = await Promise.all(items.map(async (item) => ({
    job_id: item.job.job_id,
    curve: await readCurve(c.env.ARTIFACTS_BUCKET, item.job.job_id),
  })));
  return c.json({
    items: items.map((item, i) => ({ job: item.job, run: item.run, curve: curves[i]?.curve ?? null })),
    curves: alignCurves(curves),
    param_diff: paramDiff(items.map((item) => item.job)),
  });
});

publicRoutes.get('/strategies', async (c) => {
  try {
    return c.json(await getStrategies(c.env));
  } catch (err) {
    const message = err instanceof Error ? err.message : '读取策略列表失败';
    const status = err instanceof GitHubError && err.status === 503 ? 503 : 502;
    return apiError(c, status, 'GITHUB_ERROR', message);
  }
});

publicRoutes.post('/sync', async (c) => {
  try {
    const report = await syncFromGitHub(c.env);
    return c.json({ ok: true, ...report });
  } catch (err) {
    const message = err instanceof Error ? err.message : '同步失败';
    const status = err instanceof GitHubError && err.status === 503 ? 503 : 502;
    return apiError(c, status, 'SYNC_FAILED', message);
  }
});
