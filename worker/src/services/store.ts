import type {
  JobLiveSnapshot,
  JobRecord,
  JobSpec,
  JobStatus,
  RunSummary,
} from '../../../docs/web_gui/protocol_types';
import type { JobWithRun } from '../env';
import { asObject, finiteInt, finiteNumber, nowIso, parseJsonObject, parseJsonValue } from '../util';

export interface JobRow {
  job_id: string;
  source: string;
  author: string;
  strategy: string;
  start_date: string;
  end_date: string;
  initial_cash: number;
  benchmark: string | null;
  price_mode: string | null;
  params_override: string | null;
  reconcile_against: string | null;
  notes: string | null;
  status: string;
  cancel_requested: number;
  github_path: string | null;
  github_commit_sha: string | null;
  created_at: string;
  updated_at: string;
}

export interface RunRow {
  job_id: string;
  status: string;
  host: string | null;
  pid: number | null;
  code_sha: string | null;
  started_at: string | null;
  finished_at: string | null;
  elapsed_seconds: number | null;
  total_return_pct: number | null;
  benchmark_return_pct: number | null;
  excess_return_pct: number | null;
  annualized_return_pct: number | null;
  max_drawdown_pct: number | null;
  max_drawdown_date: string | null;
  sharpe_rf0: number | null;
  sharpe_rf04: number | null;
  trade_count: number | null;
  error_count: number | null;
  annual_json: string | null;
  segments_json: string | null;
  trades_json: string | null;
  reconcile_json: string | null;
  summary_json: string | null;
  artifact_files_json: string | null;
  error: string | null;
  updated_at: string;
}

export interface LiveRow {
  job_id: string;
  seq: number;
  current_date: string | null;
  days_done: number;
  total_days: number;
  progress_pct: number;
  strategy_ret_pct: number;
  benchmark_ret_pct: number;
  max_dd_pct: number;
  trade_count: number;
  error_count: number;
  live_curve_json: string | null;
  log_tail: string | null;
  updated_at: string;
}

export interface RunnerRow {
  runner_id: string;
  hostname: string | null;
  status: string;
  current_job_id: string | null;
  code_sha: string | null;
  data_summary_json: string | null;
  last_seen_at: string;
}

const TERMINAL = new Set(['done', 'failed', 'cancelled']);
const RANK: Record<string, number> = {
  queued: 0,
  running: 1,
  uploading: 2,
  done: 3,
  failed: 3,
  cancelled: 3,
};

export function canAdvanceStatus(from: string, to: string): boolean {
  if (from === to) return true;
  if (TERMINAL.has(from)) return false;
  return (RANK[to] ?? 0) >= (RANK[from] ?? 0);
}

export function rowToJob(row: JobRow): JobRecord {
  const price = row.price_mode === 'mid' ? 'mid' : 'open';
  return {
    job_id: row.job_id,
    source: row.source === 'gui' ? 'gui' : 'github',
    author: row.author,
    strategy: row.strategy,
    start_date: row.start_date,
    end_date: row.end_date,
    initial_cash: row.initial_cash,
    benchmark: row.benchmark ?? '000852.XSHG',
    price_mode: price,
    params_override: parseJsonObject(row.params_override),
    reconcile_against: row.reconcile_against,
    notes: row.notes ?? '',
    status: row.status as JobStatus,
    cancel_requested: Number(row.cancel_requested) === 1,
    github_path: row.github_path,
    github_commit_sha: row.github_commit_sha,
    created_at: row.created_at,
    updated_at: row.updated_at,
  };
}

export function rowToRun(row: RunRow): RunSummary {
  const summary = parseJsonObject(row.summary_json);
  const annual = parseJsonValue<RunSummary['annual']>(row.annual_json, undefined);
  const segments = parseJsonValue<RunSummary['segments']>(row.segments_json, undefined);
  const trades = parseJsonValue<RunSummary['trades']>(row.trades_json, undefined);
  const reconcile = row.reconcile_json
    ? parseJsonValue<RunSummary['reconcile']>(row.reconcile_json, null)
    : null;
  return {
    job_id: row.job_id,
    status: row.status as JobStatus,
    host: row.host,
    pid: row.pid,
    code_sha: row.code_sha,
    started_at: row.started_at,
    finished_at: row.finished_at,
    elapsed_seconds: row.elapsed_seconds ?? finiteNumber(summary.elapsed_seconds),
    total_return_pct: row.total_return_pct ?? finiteNumber(summary.total_return_pct),
    benchmark_return_pct: row.benchmark_return_pct ?? finiteNumber(summary.benchmark_return_pct),
    excess_return_pct: row.excess_return_pct ?? finiteNumber(summary.excess_return_pct),
    annualized_return_pct: row.annualized_return_pct ?? finiteNumber(summary.annualized_return_pct),
    max_drawdown_pct: row.max_drawdown_pct ?? finiteNumber(summary.max_drawdown_pct),
    max_drawdown_date: row.max_drawdown_date ?? (typeof summary.max_drawdown_date === 'string' ? summary.max_drawdown_date : null),
    sharpe_rf0: row.sharpe_rf0 ?? finiteNumber(summary.sharpe_rf0),
    sharpe_rf04: row.sharpe_rf04 ?? finiteNumber(summary.sharpe_rf04),
    final_value: finiteNumber(summary.final_value),
    trading_days: finiteInt(summary.trading_days),
    annual: annual ?? (asObject(summary.annual) as unknown as RunSummary['annual']),
    segments: segments ?? (asObject(summary.segments) as unknown as RunSummary['segments']),
    trades: trades ?? (asObject(summary.trades) as unknown as RunSummary['trades']),
    reconcile: reconcile ?? null,
    artifact_files: parseJsonValue<string[]>(row.artifact_files_json, []),
    error: row.error,
    updated_at: row.updated_at,
  };
}

export function rowToLive(row: LiveRow): JobLiveSnapshot {
  const curve = parseJsonValue<JobLiveSnapshot['live_curve']>(row.live_curve_json, []);
  return {
    job_id: row.job_id,
    seq: row.seq,
    current_date: row.current_date,
    days_done: row.days_done,
    total_days: row.total_days,
    progress_pct: row.progress_pct,
    strategy_ret_pct: row.strategy_ret_pct,
    benchmark_ret_pct: row.benchmark_ret_pct,
    max_dd_pct: row.max_dd_pct,
    trade_count: row.trade_count,
    error_count: row.error_count,
    live_curve: Array.isArray(curve) ? curve : [],
    log_tail: row.log_tail ?? '',
    updated_at: row.updated_at,
  };
}

export async function getJobRow(db: D1Database, jobId: string): Promise<JobRow | null> {
  return db.prepare('SELECT * FROM jobs WHERE job_id = ?').bind(jobId).first<JobRow>();
}

export async function getRunRow(db: D1Database, jobId: string): Promise<RunRow | null> {
  return db.prepare('SELECT * FROM runs WHERE job_id = ?').bind(jobId).first<RunRow>();
}

export async function getLiveRow(db: D1Database, jobId: string): Promise<LiveRow | null> {
  return db.prepare('SELECT * FROM job_live WHERE job_id = ?').bind(jobId).first<LiveRow>();
}

async function rowsByIds<T extends { job_id: string }>(db: D1Database, table: string, ids: string[]): Promise<Map<string, T>> {
  const map = new Map<string, T>();
  if (ids.length === 0) return map;
  const marks = ids.map(() => '?').join(',');
  const res = await db.prepare(`SELECT * FROM ${table} WHERE job_id IN (${marks})`).bind(...ids).all<T>();
  for (const row of res.results) map.set(row.job_id, row);
  return map;
}

export async function hydrate(db: D1Database, rows: JobRow[]): Promise<JobWithRun[]> {
  const ids = rows.map((r) => r.job_id);
  const [runs, lives] = await Promise.all([
    rowsByIds<RunRow>(db, 'runs', ids),
    rowsByIds<LiveRow>(db, 'job_live', ids),
  ]);
  return rows.map((row) => {
    const run = runs.get(row.job_id);
    const live = lives.get(row.job_id);
    return {
      job: rowToJob(row),
      run: run ? rowToRun(run) : null,
      live: live ? rowToLive(live) : null,
    };
  });
}

export interface JobListFilter {
  status?: string;
  author?: string;
  strategy?: string;
  q?: string;
  limit: number;
  offset: number;
}

export async function listJobs(db: D1Database, filter: JobListFilter): Promise<{ items: JobWithRun[]; total: number }> {
  const where: string[] = [];
  const binds: (string | number)[] = [];
  if (filter.status) {
    where.push('status = ?');
    binds.push(filter.status);
  }
  if (filter.author) {
    where.push('author = ?');
    binds.push(filter.author);
  }
  if (filter.strategy) {
    where.push('strategy = ?');
    binds.push(filter.strategy);
  }
  if (filter.q) {
    const like = `%${filter.q.replace(/[%_]/g, '')}%`;
    where.push("(job_id LIKE ? OR author LIKE ? OR strategy LIKE ? OR IFNULL(notes, '') LIKE ?)");
    binds.push(like, like, like, like);
  }
  const clause = where.length ? `WHERE ${where.join(' AND ')}` : '';
  const totalRow = await db.prepare(`SELECT COUNT(*) AS c FROM jobs ${clause}`).bind(...binds).first<{ c: number }>();
  const listed = await db.prepare(
    `SELECT * FROM jobs ${clause} ORDER BY created_at DESC LIMIT ? OFFSET ?`,
  ).bind(...binds, filter.limit, filter.offset).all<JobRow>();
  const items = await hydrate(db, listed.results);
  return { items, total: Number(totalRow?.c ?? 0) };
}

export async function nextSequence(db: D1Database, date: string): Promise<number> {
  const rows = await db.prepare('SELECT job_id FROM jobs WHERE job_id LIKE ?').bind(`${date}_%`).all<{ job_id: string }>();
  let max = 0;
  const prefix = `${date}_`;
  for (const row of rows.results) {
    const m = /^(\d+)/.exec(row.job_id.slice(prefix.length));
    if (m) max = Math.max(max, Number(m[1]));
  }
  return max + 1;
}

export interface NewJob extends JobSpec {
  source: 'gui' | 'github';
  status: JobStatus;
  github_path: string | null;
  github_commit_sha: string | null;
  cancel_requested?: boolean;
}

export async function insertJob(db: D1Database, job: NewJob, createdAt = nowIso()): Promise<void> {
  await db.prepare(`
    INSERT INTO jobs (
      job_id, source, author, strategy, start_date, end_date, initial_cash,
      benchmark, price_mode, params_override, reconcile_against, notes,
      status, cancel_requested, github_path, github_commit_sha, created_at, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  `).bind(
    job.job_id,
    job.source,
    job.author,
    job.strategy,
    job.start_date,
    job.end_date,
    job.initial_cash,
    job.benchmark ?? '000852.XSHG',
    job.price_mode ?? 'open',
    JSON.stringify(job.params_override ?? {}),
    job.reconcile_against ?? null,
    job.notes ?? '',
    job.status,
    job.cancel_requested ? 1 : 0,
    job.github_path,
    job.github_commit_sha,
    createdAt,
    createdAt,
  ).run();
}

/** 镜像 GitHub spec。不回退 status，不覆盖已有的 commit sha。 */
export async function mirrorJobSpec(db: D1Database, spec: JobSpec, githubPath: string, commitSha: string | null): Promise<'inserted' | 'updated' | 'unchanged'> {
  const existing = await getJobRow(db, spec.job_id);
  if (!existing) {
    await insertJob(db, {
      ...spec,
      source: 'github',
      status: 'queued',
      github_path: githubPath,
      github_commit_sha: commitSha,
    });
    return 'inserted';
  }
  const params = JSON.stringify(spec.params_override ?? {});
  const same = existing.author === spec.author
    && existing.strategy === spec.strategy
    && existing.start_date === spec.start_date
    && existing.end_date === spec.end_date
    && Number(existing.initial_cash) === Number(spec.initial_cash)
    && (existing.benchmark ?? '') === (spec.benchmark ?? '')
    && (existing.price_mode ?? 'open') === (spec.price_mode ?? 'open')
    && (existing.params_override ?? '{}') === params
    && (existing.reconcile_against ?? null) === (spec.reconcile_against ?? null)
    && (existing.notes ?? '') === (spec.notes ?? '')
    && (existing.github_path ?? '') === githubPath
    && (commitSha == null || existing.github_commit_sha != null);
  if (same) return 'unchanged';
  await db.prepare(`
    UPDATE jobs SET
      author = ?, strategy = ?, start_date = ?, end_date = ?, initial_cash = ?,
      benchmark = ?, price_mode = ?, params_override = ?, reconcile_against = ?, notes = ?,
      github_path = ?, github_commit_sha = COALESCE(github_commit_sha, ?), updated_at = ?
    WHERE job_id = ?
  `).bind(
    spec.author,
    spec.strategy,
    spec.start_date,
    spec.end_date,
    spec.initial_cash,
    spec.benchmark ?? '000852.XSHG',
    spec.price_mode ?? 'open',
    params,
    spec.reconcile_against ?? null,
    spec.notes ?? '',
    githubPath,
    commitSha,
    nowIso(),
    spec.job_id,
  ).run();
  return 'updated';
}

export async function setJobStatus(db: D1Database, jobId: string, status: JobStatus, extra?: { cancel?: boolean }): Promise<void> {
  if (extra?.cancel) {
    await db.prepare(
      'UPDATE jobs SET status = ?, cancel_requested = 1, updated_at = ? WHERE job_id = ?',
    ).bind(status, nowIso(), jobId).run();
    return;
  }
  await db.prepare('UPDATE jobs SET status = ?, updated_at = ? WHERE job_id = ?').bind(status, nowIso(), jobId).run();
}

export interface RunPatch {
  status?: string;
  host?: string | null;
  pid?: number | null;
  code_sha?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  elapsed_seconds?: number | null;
  total_return_pct?: number | null;
  benchmark_return_pct?: number | null;
  excess_return_pct?: number | null;
  annualized_return_pct?: number | null;
  max_drawdown_pct?: number | null;
  max_drawdown_date?: string | null;
  sharpe_rf0?: number | null;
  sharpe_rf04?: number | null;
  trade_count?: number | null;
  error_count?: number | null;
  annual_json?: string | null;
  segments_json?: string | null;
  trades_json?: string | null;
  reconcile_json?: string | null;
  summary_json?: string | null;
  artifact_files_json?: string | null;
  error?: string | null;
}

export async function mergeRun(db: D1Database, jobId: string, patch: RunPatch): Promise<void> {
  const existing = await getRunRow(db, jobId);
  const status = existing && patch.status && !canAdvanceStatus(existing.status, patch.status)
    ? existing.status
    : (patch.status ?? existing?.status ?? 'running');
  const pick = <T>(next: T | undefined, prev: T | null | undefined): T | null => {
    if (next !== undefined) return next;
    return prev ?? null;
  };
  const now = nowIso();
  const values = {
    status,
    host: pick(patch.host, existing?.host),
    pid: pick(patch.pid, existing?.pid),
    code_sha: pick(patch.code_sha, existing?.code_sha),
    started_at: existing?.started_at ?? patch.started_at ?? null,
    finished_at: pick(patch.finished_at, existing?.finished_at),
    elapsed_seconds: pick(patch.elapsed_seconds, existing?.elapsed_seconds),
    total_return_pct: pick(patch.total_return_pct, existing?.total_return_pct),
    benchmark_return_pct: pick(patch.benchmark_return_pct, existing?.benchmark_return_pct),
    excess_return_pct: pick(patch.excess_return_pct, existing?.excess_return_pct),
    annualized_return_pct: pick(patch.annualized_return_pct, existing?.annualized_return_pct),
    max_drawdown_pct: pick(patch.max_drawdown_pct, existing?.max_drawdown_pct),
    max_drawdown_date: pick(patch.max_drawdown_date, existing?.max_drawdown_date),
    sharpe_rf0: pick(patch.sharpe_rf0, existing?.sharpe_rf0),
    sharpe_rf04: pick(patch.sharpe_rf04, existing?.sharpe_rf04),
    trade_count: pick(patch.trade_count, existing?.trade_count),
    error_count: pick(patch.error_count, existing?.error_count),
    annual_json: pick(patch.annual_json, existing?.annual_json),
    segments_json: pick(patch.segments_json, existing?.segments_json),
    trades_json: pick(patch.trades_json, existing?.trades_json),
    reconcile_json: pick(patch.reconcile_json, existing?.reconcile_json),
    summary_json: pick(patch.summary_json, existing?.summary_json),
    artifact_files_json: pick(patch.artifact_files_json, existing?.artifact_files_json ?? '[]'),
    error: pick(patch.error, existing?.error),
    updated_at: now,
  };
  await db.prepare(`
    INSERT INTO runs (
      job_id, status, host, pid, code_sha, started_at, finished_at, elapsed_seconds,
      total_return_pct, benchmark_return_pct, excess_return_pct, annualized_return_pct,
      max_drawdown_pct, max_drawdown_date, sharpe_rf0, sharpe_rf04, trade_count, error_count,
      annual_json, segments_json, trades_json, reconcile_json, summary_json, artifact_files_json,
      error, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(job_id) DO UPDATE SET
      status = excluded.status,
      host = excluded.host,
      pid = excluded.pid,
      code_sha = excluded.code_sha,
      started_at = excluded.started_at,
      finished_at = excluded.finished_at,
      elapsed_seconds = excluded.elapsed_seconds,
      total_return_pct = excluded.total_return_pct,
      benchmark_return_pct = excluded.benchmark_return_pct,
      excess_return_pct = excluded.excess_return_pct,
      annualized_return_pct = excluded.annualized_return_pct,
      max_drawdown_pct = excluded.max_drawdown_pct,
      max_drawdown_date = excluded.max_drawdown_date,
      sharpe_rf0 = excluded.sharpe_rf0,
      sharpe_rf04 = excluded.sharpe_rf04,
      trade_count = excluded.trade_count,
      error_count = excluded.error_count,
      annual_json = excluded.annual_json,
      segments_json = excluded.segments_json,
      trades_json = excluded.trades_json,
      reconcile_json = excluded.reconcile_json,
      summary_json = excluded.summary_json,
      artifact_files_json = excluded.artifact_files_json,
      error = excluded.error,
      updated_at = excluded.updated_at
  `).bind(
    jobId,
    values.status,
    values.host,
    values.pid,
    values.code_sha,
    values.started_at,
    values.finished_at,
    values.elapsed_seconds,
    values.total_return_pct,
    values.benchmark_return_pct,
    values.excess_return_pct,
    values.annualized_return_pct,
    values.max_drawdown_pct,
    values.max_drawdown_date,
    values.sharpe_rf0,
    values.sharpe_rf04,
    values.trade_count,
    values.error_count,
    values.annual_json,
    values.segments_json,
    values.trades_json,
    values.reconcile_json,
    values.summary_json,
    values.artifact_files_json,
    values.error,
    values.updated_at,
  ).run();
}

export function sanitizeSummary(summary: Record<string, unknown>): Record<string, unknown> {
  const copy: Record<string, unknown> = { ...summary };
  delete copy.data_dir;
  delete copy.traceback;
  if (typeof copy.strategy === 'string' && (copy.strategy.startsWith('/') || /^[A-Za-z]:\\/.test(copy.strategy))) {
    delete copy.strategy;
  }
  return copy;
}

export function summaryToPatch(summary: Record<string, unknown>, reconcile: unknown, artifactFiles: string[] | undefined, error: string | null): RunPatch {
  const clean = sanitizeSummary(summary);
  const trades = asObject(clean.trades);
  const rec = reconcile ?? clean.reconcile ?? null;
  return {
    elapsed_seconds: finiteNumber(clean.elapsed_seconds),
    total_return_pct: finiteNumber(clean.total_return_pct),
    benchmark_return_pct: finiteNumber(clean.benchmark_return_pct),
    excess_return_pct: finiteNumber(clean.excess_return_pct),
    annualized_return_pct: finiteNumber(clean.annualized_return_pct),
    max_drawdown_pct: finiteNumber(clean.max_drawdown_pct),
    max_drawdown_date: typeof clean.max_drawdown_date === 'string' ? clean.max_drawdown_date : null,
    sharpe_rf0: finiteNumber(clean.sharpe_rf0),
    sharpe_rf04: finiteNumber(clean.sharpe_rf04),
    trade_count: finiteInt(trades?.count),
    error_count: finiteInt(trades?.error_count),
    annual_json: asObject(clean.annual) ? JSON.stringify(clean.annual) : null,
    segments_json: asObject(clean.segments) ? JSON.stringify(clean.segments) : null,
    trades_json: trades ? JSON.stringify(trades) : null,
    reconcile_json: rec && typeof rec === 'object' ? JSON.stringify(rec) : null,
    summary_json: JSON.stringify(clean),
    artifact_files_json: artifactFiles ? JSON.stringify(artifactFiles) : undefined,
    error,
    code_sha: typeof clean.code_sha === 'string' ? clean.code_sha : undefined,
    finished_at: typeof clean.finished_at === 'string' ? clean.finished_at : undefined,
  };
}

const CURVE_CAP = 4000;

export function appendCurve(
  existing: JobLiveSnapshot['live_curve'],
  point: unknown,
): JobLiveSnapshot['live_curve'] {
  const tup = coerceCurvePoint(point);
  if (!tup) return existing;
  const next = existing.slice();
  const idx = next.findIndex((p) => p[0] === tup[0]);
  if (idx >= 0) next[idx] = tup;
  else next.push(tup);
  if (next.length > CURVE_CAP) return next.slice(next.length - CURVE_CAP);
  return next;
}

function coerceCurvePoint(point: unknown): JobLiveSnapshot['live_curve'][number] | null {
  if (Array.isArray(point) && point.length >= 4) {
    const strat = finiteNumber(point[1]);
    const bench = finiteNumber(point[2]);
    const dd = finiteNumber(point[3]);
    if (typeof point[0] !== 'string' || strat === null || bench === null || dd === null) return null;
    return [point[0], strat, bench, dd];
  }
  const obj = asObject(point);
  if (!obj || typeof obj.date !== 'string') return null;
  const strat = finiteNumber(obj.strategy_ret ?? obj.strategy_ret_pct);
  const bench = finiteNumber(obj.benchmark_ret ?? obj.benchmark_ret_pct);
  const dd = finiteNumber(obj.drawdown ?? obj.max_dd_pct);
  if (strat === null || bench === null || dd === null) return null;
  return [obj.date, strat, bench, dd];
}

export function appendLogs(existing: string, incoming: unknown): string {
  const extra: string[] = [];
  const pushLine = (line: string) => {
    const clean = line.replace(/\0/g, '').replace(/\r/g, '');
    extra.push(clean.length > 2000 ? clean.slice(0, 2000) : clean);
  };
  if (typeof incoming === 'string') {
    if (incoming.length === 0) return existing;
    for (const line of incoming.split('\n')) pushLine(line);
  } else if (Array.isArray(incoming)) {
    for (const item of incoming) {
      if (typeof item !== 'string') continue;
      for (const line of item.split('\n')) pushLine(line);
    }
  }
  if (extra.length === 0) return existing;
  const base = existing ? existing.split('\n') : [];
  return base.concat(extra).slice(-80).join('\n');
}

export async function upsertLive(db: D1Database, jobId: string, seq: number, patch: {
  current_date: string | null;
  days_done: number;
  total_days: number;
  progress_pct: number;
  strategy_ret_pct: number;
  benchmark_ret_pct: number;
  max_dd_pct: number;
  trade_count: number;
  error_count: number;
  curve_point: unknown;
  log_lines: unknown;
}): Promise<void> {
  const existing = await getLiveRow(db, jobId);
  if (existing && seq < existing.seq) return;
  const curve = appendCurve(
    existing ? parseJsonValue(existing.live_curve_json, [] as JobLiveSnapshot['live_curve']) : [],
    patch.curve_point,
  );
  const logs = appendLogs(existing?.log_tail ?? '', patch.log_lines);
  const now = nowIso();
  await db.prepare(`
    INSERT INTO job_live (
      job_id, seq, current_date, days_done, total_days, progress_pct,
      strategy_ret_pct, benchmark_ret_pct, max_dd_pct, trade_count, error_count,
      live_curve_json, log_tail, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(job_id) DO UPDATE SET
      seq = excluded.seq,
      current_date = excluded.current_date,
      days_done = excluded.days_done,
      total_days = excluded.total_days,
      progress_pct = excluded.progress_pct,
      strategy_ret_pct = excluded.strategy_ret_pct,
      benchmark_ret_pct = excluded.benchmark_ret_pct,
      max_dd_pct = excluded.max_dd_pct,
      trade_count = excluded.trade_count,
      error_count = excluded.error_count,
      live_curve_json = excluded.live_curve_json,
      log_tail = excluded.log_tail,
      updated_at = excluded.updated_at
  `).bind(
    jobId,
    seq,
    patch.current_date,
    patch.days_done,
    patch.total_days,
    patch.progress_pct,
    patch.strategy_ret_pct,
    patch.benchmark_ret_pct,
    patch.max_dd_pct,
    patch.trade_count,
    patch.error_count,
    JSON.stringify(curve),
    logs,
    now,
  ).run();
}

export async function deleteLive(db: D1Database, jobId: string): Promise<void> {
  await db.prepare('DELETE FROM job_live WHERE job_id = ?').bind(jobId).run();
}

export async function upsertRunner(db: D1Database, body: {
  runner_id: string;
  hostname: string | null;
  status: 'idle' | 'running';
  current_job_id: string | null;
  code_sha: string | null;
  data_summary: Record<string, unknown>;
}): Promise<void> {
  const now = nowIso();
  await db.prepare(`
    INSERT INTO runners (runner_id, hostname, status, current_job_id, code_sha, data_summary_json, last_seen_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(runner_id) DO UPDATE SET
      hostname = excluded.hostname,
      status = excluded.status,
      current_job_id = excluded.current_job_id,
      code_sha = excluded.code_sha,
      data_summary_json = excluded.data_summary_json,
      last_seen_at = excluded.last_seen_at
  `).bind(
    body.runner_id,
    body.hostname,
    body.status,
    body.current_job_id,
    body.code_sha,
    JSON.stringify(body.data_summary),
    now,
  ).run();
}

/** 认领任务时记下执行器，保留心跳里已经上报的 data_summary。 */
export async function noteRunnerJob(
  db: D1Database,
  runnerId: string,
  jobId: string,
  host: string | null,
  codeSha: string | null,
): Promise<void> {
  const existing = await db.prepare('SELECT * FROM runners WHERE runner_id = ?').bind(runnerId).first<RunnerRow>();
  await upsertRunner(db, {
    runner_id: runnerId,
    hostname: host ?? existing?.hostname ?? null,
    status: 'running',
    current_job_id: jobId,
    code_sha: codeSha ?? existing?.code_sha ?? null,
    data_summary: parseJsonObject(existing?.data_summary_json),
  });
}

export async function latestRunner(db: D1Database): Promise<RunnerRow | null> {
  return db.prepare('SELECT * FROM runners ORDER BY last_seen_at DESC LIMIT 1').first<RunnerRow>();
}

export const RUNNER_ONLINE_MS = 90_000;

export function presentRunner(row: RunnerRow | null, now = Date.now()) {
  if (!row) {
    return {
      runner_id: 'none',
      hostname: null,
      status: 'offline' as const,
      online: false,
      current_job_id: null,
      code_sha: null,
      data_summary: {},
      last_seen_at: null,
    };
  }
  const seen = Date.parse(row.last_seen_at);
  const online = Number.isFinite(seen) && now - seen <= RUNNER_ONLINE_MS;
  const stored = row.status === 'running' ? 'running' : 'idle';
  return {
    runner_id: row.runner_id,
    hostname: row.hostname,
    status: online ? stored : 'offline' as const,
    online,
    current_job_id: row.current_job_id,
    code_sha: row.code_sha,
    data_summary: parseJsonObject(row.data_summary_json),
    last_seen_at: row.last_seen_at,
  };
}

export async function jobStats(db: D1Database): Promise<{ total: number; queued: number; running: number; done: number; failed: number }> {
  const res = await db.prepare('SELECT status, COUNT(*) AS c FROM jobs GROUP BY status').all<{ status: string; c: number }>();
  const counts: Record<string, number> = {};
  let total = 0;
  for (const row of res.results) {
    const n = Number(row.c);
    counts[row.status] = n;
    total += n;
  }
  return {
    total,
    queued: counts.queued ?? 0,
    running: (counts.running ?? 0) + (counts.uploading ?? 0),
    done: counts.done ?? 0,
    failed: counts.failed ?? 0,
  };
}

export async function activeJob(db: D1Database): Promise<JobWithRun | null> {
  const row = await db.prepare(
    "SELECT * FROM jobs WHERE status IN ('running', 'uploading') ORDER BY updated_at DESC LIMIT 1",
  ).first<JobRow>();
  if (!row) return null;
  const [item] = await hydrate(db, [row]);
  return item ?? null;
}

export async function recentJobs(db: D1Database, limit = 20): Promise<JobWithRun[]> {
  const listed = await db.prepare('SELECT * FROM jobs ORDER BY updated_at DESC LIMIT ?').bind(limit).all<JobRow>();
  return hydrate(db, listed.results);
}

export interface CommandRow {
  id: number;
  job_id: string;
  type: string;
  created_at: string;
  acked_at: string | null;
}

export async function pendingCommands(db: D1Database): Promise<{ id: number; job_id: string; type: string }[]> {
  const res = await db.prepare(
    'SELECT id, job_id, type FROM commands WHERE acked_at IS NULL ORDER BY created_at ASC LIMIT 50',
  ).all<{ id: number; job_id: string; type: string }>();
  return res.results;
}

export async function findOpenCancel(db: D1Database, jobId: string): Promise<CommandRow | null> {
  return db.prepare(
    "SELECT * FROM commands WHERE job_id = ? AND type = 'cancel' AND acked_at IS NULL ORDER BY id DESC LIMIT 1",
  ).bind(jobId).first<CommandRow>();
}

export async function insertCancel(db: D1Database, jobId: string): Promise<number> {
  const now = nowIso();
  const result = await db.prepare(
    "INSERT INTO commands (job_id, type, created_at) VALUES (?, 'cancel', ?)",
  ).bind(jobId, now).run();
  const id = Number(result.meta.last_row_id);
  if (id) return id;
  const row = await findOpenCancel(db, jobId);
  return row?.id ?? 0;
}

export async function getCommand(db: D1Database, id: number): Promise<CommandRow | null> {
  return db.prepare('SELECT * FROM commands WHERE id = ?').bind(id).first<CommandRow>();
}

export async function ackCommand(db: D1Database, id: number): Promise<void> {
  await db.prepare(
    'UPDATE commands SET acked_at = ? WHERE id = ? AND acked_at IS NULL',
  ).bind(nowIso(), id).run();
}

export async function clearRunnerJob(db: D1Database, jobId: string): Promise<void> {
  await db.prepare(
    "UPDATE runners SET current_job_id = NULL, status = 'idle' WHERE current_job_id = ?",
  ).bind(jobId).run();
}
