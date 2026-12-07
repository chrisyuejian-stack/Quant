import type { Env, SyncReport } from '../env';
import { GitHubClient, type GitTreeEntry } from './github';
import {
  canAdvanceStatus,
  getJobRow,
  mergeRun,
  mirrorJobSpec,
  setJobStatus,
  summaryToPatch,
  type RunPatch,
} from './store';
import { isJobId, parseLooseSpec } from './validate';
import { asObject, finiteInt, finiteNumber } from '../util';
import type { JobStatus } from '../../../docs/web_gui/protocol_types';

const STATUSES = new Set<JobStatus>(['queued', 'running', 'uploading', 'done', 'failed', 'cancelled']);

function normalizeStatus(value: unknown): JobStatus | null {
  if (typeof value !== 'string') return null;
  return STATUSES.has(value as JobStatus) ? value as JobStatus : null;
}

async function mapPool<T>(items: T[], limit: number, fn: (item: T) => Promise<void>): Promise<void> {
  if (items.length === 0) return;
  let cursor = 0;
  const width = Math.min(limit, items.length);
  await Promise.all(Array.from({ length: width }, async () => {
    while (cursor < items.length) {
      const idx = cursor;
      cursor += 1;
      await fn(items[idx]);
    }
  }));
}

interface RunFiles {
  status?: GitTreeEntry;
  summary?: GitTreeEntry;
  reconcile?: GitTreeEntry;
}

async function readJsonBlob(gh: GitHubClient, entry: GitTreeEntry | undefined): Promise<Record<string, unknown> | null> {
  if (!entry) return null;
  const text = await gh.getBlobText(entry.sha);
  const value = JSON.parse(text) as unknown;
  return asObject(value);
}

async function applyRemoteRun(env: Env, gh: GitHubClient, jobId: string, files: RunFiles): Promise<boolean> {
  const [statusObj, summaryObj, reconcileObj] = await Promise.all([
    readJsonBlob(gh, files.status),
    readJsonBlob(gh, files.summary),
    readJsonBlob(gh, files.reconcile),
  ]);
  if (!statusObj && !summaryObj && !reconcileObj) return false;

  const job = await getJobRow(env.DB, jobId);
  if (!job) {
    throw new Error('D1 中没有对应任务（main/jobs 尚未出现该 spec）');
  }

  const remoteStatus = normalizeStatus(statusObj?.status) ?? (summaryObj ? 'done' : null);
  if (remoteStatus && canAdvanceStatus(job.status, remoteStatus)) {
    await setJobStatus(env.DB, jobId, remoteStatus, { cancel: remoteStatus === 'cancelled' });
  }

  const errorText = typeof statusObj?.error === 'string' ? statusObj.error.slice(0, 2000) : null;
  const reconcile = reconcileObj ?? summaryObj?.reconcile ?? null;
  const patch: RunPatch = summaryObj
    ? summaryToPatch(summaryObj, reconcile, undefined, errorText)
    : {};
  if (!summaryObj && errorText) patch.error = errorText;
  if (remoteStatus) patch.status = remoteStatus;
  if (statusObj) {
    if (typeof statusObj.host === 'string') patch.host = statusObj.host.slice(0, 128);
    const pid = finiteInt(statusObj.pid);
    if (pid !== null) patch.pid = pid;
    if (typeof statusObj.code_sha === 'string') patch.code_sha = statusObj.code_sha.slice(0, 64);
    if (typeof statusObj.started_at === 'string') patch.started_at = statusObj.started_at;
    if (typeof statusObj.finished_at === 'string') patch.finished_at = statusObj.finished_at;
    const elapsed = finiteNumber(statusObj.elapsed_seconds);
    if (elapsed !== null && patch.elapsed_seconds == null) patch.elapsed_seconds = elapsed;
    if (errorText) patch.error = errorText;
  }
  await mergeRun(env.DB, jobId, patch);
  return true;
}

/** Cron 与 POST /api/sync、webhook 共用。GitHub 是 jobs/runs 的真相源，D1 只做镜像。 */
export async function syncFromGitHub(env: Env): Promise<SyncReport> {
  const report: SyncReport = {
    jobs_seen: 0,
    jobs_upserted: 0,
    runs_seen: 0,
    runs_upserted: 0,
    errors: [],
  };
  const gh = GitHubClient.fromEnv(env);
  const mainSha = await gh.getBranchSha('main');
  const mainTree = await gh.getTree('main');
  if (!mainTree) {
    report.errors.push('main 分支不存在');
    return report;
  }
  if (mainTree.truncated) report.errors.push('main tree 被截断，同步可能不完整');

  const specs = mainTree.entries.filter((entry) => /^jobs\/[^/]+\/spec\.json$/.test(entry.path));
  await mapPool(specs, 4, async (entry) => {
    const dirId = entry.path.split('/')[1] ?? '';
    try {
      const text = await gh.getBlobText(entry.sha);
      const spec = parseLooseSpec(JSON.parse(text) as unknown, dirId);
      if (!spec) {
        report.errors.push(`${entry.path}: spec 无法解析`);
        return;
      }
      report.jobs_seen += 1;
      const result = await mirrorJobSpec(env.DB, spec, entry.path, mainSha);
      if (result !== 'unchanged') report.jobs_upserted += 1;
    } catch (err) {
      report.errors.push(`${entry.path}: ${err instanceof Error ? err.message : '读取失败'}`);
    }
  });

  const results = await gh.getTree('runner-results');
  if (!results) {
    report.errors.push('runner-results 分支不存在，跳过运行结果');
    return report;
  }
  if (results.truncated) report.errors.push('runner-results tree 被截断，同步可能不完整');

  const grouped = new Map<string, RunFiles>();
  for (const entry of results.entries) {
    const matched = entry.path.match(/^runs\/([^/]+)\/(status|summary|reconcile)\.json$/);
    if (!matched) continue;
    const jobId = matched[1];
    if (!isJobId(jobId)) continue;
    const slot = grouped.get(jobId) ?? {};
    const kind = matched[2];
    if (kind === 'status' || kind === 'summary' || kind === 'reconcile') slot[kind] = entry;
    grouped.set(jobId, slot);
  }

  await mapPool([...grouped.entries()], 4, async ([jobId, files]) => {
    report.runs_seen += 1;
    try {
      const wrote = await applyRemoteRun(env, gh, jobId, files);
      if (wrote) report.runs_upserted += 1;
    } catch (err) {
      report.errors.push(`runs/${jobId}: ${err instanceof Error ? err.message : '同步失败'}`);
    }
  });
  return report;
}
