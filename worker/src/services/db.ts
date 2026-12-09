import type {
  JobSpec,
  JobRecord,
  RunSummary,
  JobLiveSnapshot,
} from "../../../docs/web_gui/protocol_types";
import { type Row, now } from "../types";
export function jobRecord(r: Row): JobRecord {
  return {
    ...r,
    params_override: JSON.parse(r.params_override || "{}"),
    cancel_requested: !!r.cancel_requested,
  } as JobRecord;
}
export function liveRecord(r: Row | null): JobLiveSnapshot | null {
  if (!r) return null;
  const { live_curve_json, ...rest } = r;
  return {
    ...rest,
    live_curve: JSON.parse(live_curve_json || "[]"),
  } as JobLiveSnapshot;
}
export function runRecord(r: Row | null): RunSummary | null {
  if (!r) return null;
  const summary = JSON.parse(r.summary_json || "{}");
  const fields = [
    "job_id",
    "status",
    "host",
    "pid",
    "code_sha",
    "started_at",
    "finished_at",
    "elapsed_seconds",
    "total_return_pct",
    "benchmark_return_pct",
    "excess_return_pct",
    "annualized_return_pct",
    "max_drawdown_pct",
    "max_drawdown_date",
    "sharpe_rf0",
    "sharpe_rf04",
    "error",
    "updated_at",
  ];
  for (const key of fields)
    if (r[key] != null || summary[key] === undefined) summary[key] = r[key];
  for (const [key, col] of Object.entries({
    annual: "annual_json",
    segments: "segments_json",
    trades: "trades_json",
    reconcile: "reconcile_json",
    artifact_files: "artifact_files_json",
  }))
    if (r[col]) summary[key] = JSON.parse(r[col]);
  return summary;
}
export function insertJob(
  db: D1Database,
  s: JobSpec & { created_at?: string },
  source: "gui" | "github",
  sha: string | null = null,
  created = now(),
) {
  const effectiveCreated =
    typeof s.created_at === "string" && Number.isFinite(Date.parse(s.created_at))
      ? new Date(s.created_at).toISOString()
      : created;
  return db
    .prepare(
      `INSERT INTO jobs (job_id,source,author,strategy,start_date,end_date,initial_cash,benchmark,price_mode,params_override,reconcile_against,notes,github_path,github_commit_sha,created_at,updated_at)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(job_id) DO NOTHING`,
    )
    .bind(
      s.job_id,
      source,
      s.author,
      s.strategy,
      s.start_date,
      s.end_date,
      s.initial_cash,
      s.benchmark ?? "000852.XSHG",
      s.price_mode ?? "open",
      JSON.stringify(s.params_override ?? {}),
      s.reconcile_against ?? null,
      s.notes ?? "",
      `jobs/${s.job_id}/spec.json`,
      sha,
      effectiveCreated,
      effectiveCreated,
    );
}
export async function requireJob(db: D1Database, id: string) {
  return db.prepare("SELECT * FROM jobs WHERE job_id=?").bind(id).first<Row>();
}
export async function detail(db: D1Database, id: string) {
  const [j, r, l] = await Promise.all([
    requireJob(db, id),
    db.prepare("SELECT * FROM runs WHERE job_id=?").bind(id).first<Row>(),
    db.prepare("SELECT * FROM job_live WHERE job_id=?").bind(id).first<Row>(),
  ]);
  return j
    ? { job: jobRecord(j), run: runRecord(r), live: liveRecord(l) }
    : null;
}
export async function detailMany(db: D1Database, ids: string[]) {
  if (!ids.length) return [];
  const unique = Array.from(new Set(ids));
  const jobsMap = new Map<string, Row>();
  const runsMap = new Map<string, Row>();
  const liveMap = new Map<string, Row>();
  const CHUNK = 80;
  for (let i = 0; i < unique.length; i += CHUNK) {
    const slice = unique.slice(i, i + CHUNK);
    const ph = slice.map(() => "?").join(",");
    const [jr, rr, lr] = await Promise.all([
      db.prepare(`SELECT * FROM jobs WHERE job_id IN (${ph})`).bind(...slice).all<Row>(),
      db.prepare(`SELECT * FROM runs WHERE job_id IN (${ph})`).bind(...slice).all<Row>(),
      db.prepare(`SELECT * FROM job_live WHERE job_id IN (${ph})`).bind(...slice).all<Row>(),
    ]);
    for (const row of jr.results) jobsMap.set(String(row.job_id), row);
    for (const row of rr.results) runsMap.set(String(row.job_id), row);
    for (const row of lr.results) liveMap.set(String(row.job_id), row);
  }
  const out = [];
  for (const id of ids) {
    const j = jobsMap.get(id);
    if (!j) continue;
    out.push({
      job: jobRecord(j),
      run: runRecord(runsMap.get(id) ?? null),
      live: liveRecord(liveMap.get(id) ?? null),
    });
  }
  return out;
}
export function saveRun(db: D1Database, r: RunSummary, gateOnJob = false) {
  const fields: Row = {
    job_id: r.job_id,
    status: r.status,
    host: r.host,
    pid: r.pid,
    code_sha: r.code_sha,
    started_at: r.started_at,
    finished_at: r.finished_at,
    elapsed_seconds: r.elapsed_seconds,
    total_return_pct: r.total_return_pct,
    benchmark_return_pct: r.benchmark_return_pct,
    excess_return_pct: r.excess_return_pct,
    annualized_return_pct: r.annualized_return_pct,
    max_drawdown_pct: r.max_drawdown_pct,
    max_drawdown_date: r.max_drawdown_date,
    sharpe_rf0: r.sharpe_rf0,
    sharpe_rf04: r.sharpe_rf04,
    trade_count: r.trades?.count,
    error_count: r.trades?.error_count,
    annual_json: JSON.stringify(r.annual ?? {}),
    segments_json: JSON.stringify(r.segments ?? {}),
    trades_json: JSON.stringify(r.trades ?? {}),
    reconcile_json: JSON.stringify(r.reconcile ?? null),
    summary_json: JSON.stringify(r),
    artifact_files_json: JSON.stringify(r.artifact_files ?? []),
    error: r.error,
    updated_at: r.updated_at ?? now(),
  };
  const keys = Object.keys(fields);
  return db
    .prepare(
      `INSERT INTO runs (${keys.join(",")}) SELECT ${keys.map(() => "?").join(",")} ${gateOnJob ? "WHERE EXISTS (SELECT 1 FROM jobs WHERE job_id=? AND status=? AND updated_at=?)" : "WHERE 1"} ON CONFLICT(job_id) DO UPDATE SET ${keys
        .filter((k) => k !== "job_id")
        .map((k) => `${k}=excluded.${k}`)
        .join(",")} WHERE excluded.updated_at >= runs.updated_at`,
    )
    .bind(
      ...keys.map((k) => fields[k] ?? null),
      ...(gateOnJob ? [r.job_id, r.status, r.updated_at] : []),
    );
}
