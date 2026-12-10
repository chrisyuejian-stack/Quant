import { Hono, type Context } from "hono";
import { z } from "zod";
import { runnerAuth } from "../middleware/auth";
import {
  body,
  id,
  idSchema,
  specSchema,
  fail,
  artifactName,
} from "../validation";
import { artifacts, type Env, type Row, now, terminal } from "../types";
import { insertJob, requireJob, saveRun, runRecord } from "../services/db";
import { paperRecord } from "../services/paper";
import type { RunSummary } from "../../../docs/web_gui/protocol_types";
const text = z.string().max(200);
const jsonObject = z.record(z.string(), z.unknown());
const finite = z.number();
const count = z.number().int().nonnegative();
const heartbeat = z.object({
  runner_id: idSchema,
  hostname: text.nullable().optional(),
  status: z.enum(["idle", "running"]),
  current_job_id: idSchema.nullable().optional(),
  code_sha: text.nullable().optional(),
  data_summary: jsonObject.optional(),
});
const claim = z.object({
  runner_id: idSchema,
  host: text,
  pid: count,
  code_sha: text,
  spec: specSchema,
});
const progress = z
  .object({
    seq: count,
    current_date: z.iso.date().nullable(),
    days_done: count,
    total_days: count,
    progress_pct: finite.min(0).max(100),
    strategy_ret_pct: finite,
    benchmark_ret_pct: finite,
    max_dd_pct: finite,
    trade_count: count,
    error_count: count,
    curve_point: z
      .tuple([z.iso.date(), finite, finite, finite])
      .nullable()
      .optional(),
    log_lines: z.array(z.string().max(4000)).max(80).default([]),
  })
  .refine((x) => x.days_done <= x.total_days);
const complete = z.object({
  status: z.enum(["done", "failed", "cancelled"]),
  summary: jsonObject.nullable().optional(),
  reconcile: jsonObject.nullable().optional(),
  error: z.string().max(20000).nullable().optional(),
  finished_at: z.iso.datetime({ offset: true }).optional(),
  artifact_files: z.array(z.string()).max(8).optional(),
});
export const runner = new Hono<Env>();
runner.use("*", runnerAuth);
async function getJob(c: Context<Env>, jobId: string) {
  const j = await requireJob(c.env.DB, jobId);
  if (!j) fail(404, "JOB_NOT_FOUND", "Unknown job");
  return j;
}
runner.post("/heartbeat", async (c) => {
  const b = await body(c, heartbeat),
    t = now();
  await c.env.DB.prepare(
    `INSERT INTO runners (runner_id,hostname,status,current_job_id,code_sha,data_summary_json,last_seen_at) VALUES (?,?,?,?,?,?,?) ON CONFLICT(runner_id) DO UPDATE SET hostname=excluded.hostname,status=excluded.status,current_job_id=excluded.current_job_id,code_sha=excluded.code_sha,data_summary_json=excluded.data_summary_json,last_seen_at=excluded.last_seen_at`,
  )
    .bind(
      b.runner_id,
      b.hostname ?? null,
      b.status,
      b.current_job_id ?? null,
      b.code_sha ?? null,
      JSON.stringify(b.data_summary ?? {}),
      t,
    )
    .run();
  const [commands, queued, pendingPaper] = await Promise.all([
    c.env.DB.prepare(
      "SELECT id,job_id,type FROM commands WHERE acked_at IS NULL ORDER BY id LIMIT 100",
    ).all(),
    c.env.DB.prepare(
      "SELECT job_id,author,strategy,start_date,end_date,initial_cash,benchmark,price_mode,params_override,reconcile_against,notes,cancel_requested FROM jobs WHERE status='queued' AND cancel_requested=0 ORDER BY created_at ASC,job_id ASC LIMIT 20",
    ).all<Row>(),
    c.env.DB.prepare(
      `SELECT portfolio_id FROM paper_portfolios WHERE enabled=1 AND (last_trade_date IS NULL OR instr(meta_json, '"refresh_requested":true') > 0) ORDER BY updated_at ASC LIMIT 10`,
    )
      .all<Row>()
      .catch(() => ({ results: [] as Row[] })),
  ]);
  const pending_jobs = queued.results.map((r) => {
    let paramsOverride: Record<string, unknown> = {};
    try {
      paramsOverride = JSON.parse(String(r.params_override || "{}"));
    } catch {
      paramsOverride = {};
    }
    return {
      job_id: String(r.job_id),
      author: String(r.author || "User"),
      strategy: String(r.strategy),
      start_date: String(r.start_date),
      end_date: String(r.end_date),
      initial_cash: Number(r.initial_cash),
      benchmark: String(r.benchmark || "000852.XSHG"),
      price_mode: String(r.price_mode || "open"),
      params_override: paramsOverride,
      reconcile_against: r.reconcile_against ?? null,
      notes: String(r.notes || ""),
      cancel_requested: !!r.cancel_requested,
    };
  });
  return c.json({
    ok: true,
    server_time: t,
    commands: commands.results,
    pending_jobs,
    pending_paper_ids: pendingPaper.results.map((r) => String(r.portfolio_id)),
  });
});
runner.post("/jobs/:id/claim", async (c) => {
  const jobId = id(c.req.param("id")),
    b = await body(c, claim),
    t = now();
  if (b.spec.job_id !== jobId)
    fail(400, "JOB_ID_MISMATCH", "Path and spec job_id differ");
  await insertJob(c.env.DB, b.spec, "github").run();
  const j = await getJob(c, jobId);
  if (j.cancel_requested || j.status === "cancelled")
    return c.json({ ok: true, cancel_requested: true });
  if (terminal(j.status)) fail(409, "JOB_FINISHED", "Job is already terminal");
  const existing = await c.env.DB.prepare("SELECT * FROM runs WHERE job_id=?")
    .bind(jobId)
    .first<Row>();
  if (
    existing &&
    (existing.host !== b.host ||
      existing.pid !== b.pid ||
      existing.code_sha !== b.code_sha)
  ) {
    // Allow same host to seamlessly reclaim an in-progress run after process restart / git pull
    if (existing.host === b.host && !terminal(j.status)) {
      await c.env.DB.batch([
        c.env.DB.prepare(
          `UPDATE runs SET pid=?, code_sha=?, status='running', updated_at=? WHERE job_id=?`,
        ).bind(b.pid, b.code_sha, t, jobId),
        c.env.DB.prepare(
          `UPDATE jobs SET status='running', updated_at=? WHERE job_id=? AND cancel_requested=0 AND status NOT IN ('done','failed','cancelled')`,
        ).bind(t, jobId),
      ]);
      return c.json({
        ok: true,
        cancel_requested: !!(await getJob(c, jobId)).cancel_requested,
      });
    }
    fail(409, "ALREADY_CLAIMED", "Job is owned by another run");
  }
  const r: RunSummary = {
    job_id: jobId,
    status: "running",
    host: b.host,
    pid: b.pid,
    code_sha: b.code_sha,
    started_at: existing?.started_at ?? t,
    updated_at: t,
  };
  // INSERT OR IGNORE makes competing first claims atomic; only the winner changes jobs.
  const keys = [
    "job_id",
    "status",
    "host",
    "pid",
    "code_sha",
    "started_at",
    "updated_at",
  ];
  await c.env.DB.batch([
    c.env.DB.prepare(
      `INSERT OR IGNORE INTO runs (${keys.join(",")}) VALUES (?,?,?,?,?,?,?)`,
    ).bind(...keys.map((k) => (r as Row)[k])),
    c.env.DB.prepare(
      `UPDATE jobs SET status='running',updated_at=? WHERE job_id=? AND cancel_requested=0 AND status NOT IN ('done','failed','cancelled') AND EXISTS (SELECT 1 FROM runs WHERE job_id=? AND host=? AND pid=? AND code_sha=?)`,
    ).bind(t, jobId, jobId, b.host, b.pid, b.code_sha),
  ]);
  const owner = await c.env.DB.prepare(
    "SELECT host,pid,code_sha FROM runs WHERE job_id=?",
  )
    .bind(jobId)
    .first<Row>();
  if (
    owner?.host !== b.host ||
    owner?.pid !== b.pid ||
    owner?.code_sha !== b.code_sha
  )
    fail(409, "ALREADY_CLAIMED", "Job is owned by another run");
  return c.json({
    ok: true,
    cancel_requested: !!(await getJob(c, jobId)).cancel_requested,
  });
});
runner.post("/jobs/:id/progress", async (c) => {
  const jobId = id(c.req.param("id")),
    b = await body(c, progress);
  const j = await getJob(c, jobId);
  if (terminal(j.status))
    return c.json({ ok: true, cancel_requested: !!j.cancel_requested });
  if (!["running", "uploading"].includes(j.status))
    fail(409, "NOT_CLAIMED", "Claim the job first");
  // Compare-and-swap prevents retries/out-of-order samples or concurrent requests losing history.
  for (let attempt = 0; attempt < 4; attempt++) {
    const old = await c.env.DB.prepare("SELECT * FROM job_live WHERE job_id=?")
      .bind(jobId)
      .first<Row>();
    if (old && b.seq <= old.seq)
      return c.json({ ok: true, cancel_requested: !!j.cancel_requested });
    const curve = JSON.parse(old?.live_curve_json ?? "[]");
    if (b.curve_point) curve.push(b.curve_point);
    const lines = [
      ...(old?.log_tail ? old.log_tail.split("\n") : []),
      ...b.log_lines,
    ].slice(-80);
    const result = await c.env.DB.prepare(
      `INSERT INTO job_live (job_id,seq,current_date,days_done,total_days,progress_pct,strategy_ret_pct,benchmark_ret_pct,max_dd_pct,trade_count,error_count,live_curve_json,log_tail,updated_at)
      SELECT ?,?,?,?,?,?,?,?,?,?,?,?,?,? WHERE EXISTS (SELECT 1 FROM jobs WHERE job_id=? AND status IN ('running','uploading'))
      ON CONFLICT(job_id) DO UPDATE SET seq=excluded.seq,current_date=excluded.current_date,days_done=excluded.days_done,total_days=excluded.total_days,progress_pct=excluded.progress_pct,strategy_ret_pct=excluded.strategy_ret_pct,benchmark_ret_pct=excluded.benchmark_ret_pct,max_dd_pct=excluded.max_dd_pct,trade_count=excluded.trade_count,error_count=excluded.error_count,live_curve_json=excluded.live_curve_json,log_tail=excluded.log_tail,updated_at=excluded.updated_at WHERE job_live.seq=?`,
    )
      .bind(
        jobId,
        b.seq,
        b.current_date,
        b.days_done,
        b.total_days,
        b.progress_pct,
        b.strategy_ret_pct,
        b.benchmark_ret_pct,
        b.max_dd_pct,
        b.trade_count,
        b.error_count,
        JSON.stringify(curve.slice(-5000)),
        lines.join("\n"),
        now(),
        jobId,
        old?.seq ?? -1,
      )
      .run();
    if (result.meta.changes)
      return c.json({
        ok: true,
        cancel_requested: !!(await getJob(c, jobId)).cancel_requested,
      });
    if (terminal((await getJob(c, jobId)).status))
      return c.json({ ok: true, cancel_requested: !!j.cancel_requested });
  }
  fail(
    409,
    "PROGRESS_CONFLICT",
    "Concurrent progress update; retry with a newer sequence",
  );
});
runner.get("/jobs/:id/artifacts", async (c) => {
  const jobId = id(c.req.param("id"));
  await getJob(c, jobId);
  const listed = await c.env.ARTIFACTS_BUCKET.list({
    prefix: `runs/${jobId}/`,
  });
  const present = listed.objects
    .map((o) => o.key.slice(`runs/${jobId}/`.length))
    .filter((k) => Object.hasOwn(artifacts, k));
  return c.json({ ok: true, job_id: jobId, artifact_files: present });
});
runner.put("/jobs/:id/artifacts/:name", async (c) => {
  const jobId = id(c.req.param("id")),
    name = artifactName(c.req.param("name"));
  await getJob(c, jobId);
  const maxBytes = 100 * 1024 * 1024;
  const length = Number(c.req.header("Content-Length"));
  if (Number.isFinite(length) && length > maxBytes)
    fail(413, "ARTIFACT_TOO_LARGE", "Artifact exceeds 100 MiB");

  const uploadEncoding = (c.req.header("X-Upload-Encoding") || "")
    .trim()
    .toLowerCase();
  let putBody: ReadableStream | ArrayBuffer;
  if (uploadEncoding === "gzip") {
    if (!c.req.raw.body) fail(400, "INVALID_GZIP", "Empty gzip body");
    let rawBuf: ArrayBuffer;
    try {
      const ds = new DecompressionStream("gzip");
      rawBuf = await new Response(c.req.raw.body.pipeThrough(ds)).arrayBuffer();
    } catch {
      fail(400, "INVALID_GZIP", "Failed to decompress gzip artifact body");
    }
    if (rawBuf.byteLength > maxBytes)
      fail(413, "ARTIFACT_TOO_LARGE", "Decompressed artifact exceeds 100 MiB");
    putBody = rawBuf;
  } else if (uploadEncoding) {
    fail(400, "UNSUPPORTED_ENCODING", `Unsupported X-Upload-Encoding: ${uploadEncoding}`);
  } else if (c.req.raw.body && Number.isFinite(length) && length >= 0) {
    putBody = c.req.raw.body;
  } else {
    const rawBuf = await c.req.arrayBuffer();
    if (rawBuf.byteLength > maxBytes)
      fail(413, "ARTIFACT_TOO_LARGE", "Artifact exceeds 100 MiB");
    putBody = rawBuf;
  }

  await c.env.ARTIFACTS_BUCKET.put(`runs/${jobId}/${name}`, putBody, {
    httpMetadata: { contentType: artifacts[name] },
  });
  const t = now();
  // Atomic SQLite JSON append prevents lost updates when multiple artifacts upload concurrently.
  await c.env.DB.batch([
    c.env.DB.prepare(
      `INSERT OR IGNORE INTO runs (job_id, status, artifact_files_json, updated_at) VALUES (?, 'uploading', '[]', ?)`,
    ).bind(jobId, t),
    c.env.DB.prepare(
      `UPDATE jobs SET status='uploading', updated_at=? WHERE job_id=? AND status IN ('queued','running')`,
    ).bind(t, jobId),
    c.env.DB.prepare(
      `UPDATE runs
       SET status = CASE WHEN status IN ('queued','running') THEN 'uploading' ELSE status END,
           artifact_files_json = CASE
             WHEN json_valid(artifact_files_json) AND json_type(artifact_files_json) = 'array' THEN
               CASE
                 WHEN EXISTS (SELECT 1 FROM json_each(artifact_files_json) WHERE value = ?)
                   THEN artifact_files_json
                 ELSE json_insert(artifact_files_json, '$[#]', ?)
               END
             ELSE json_array(?)
           END,
           updated_at = CASE WHEN status IN ('done','failed','cancelled') THEN updated_at ELSE ? END
       WHERE job_id = ?`,
    ).bind(name, name, name, t, jobId),
    // Auto-clear stale partial-upload warning once all 4 UI JSON artifacts are present in R2.
    c.env.DB.prepare(
      `UPDATE runs
       SET error = NULL,
           summary_json = CASE
             WHEN json_valid(summary_json) THEN json_set(summary_json, '$.error', json('null'))
             ELSE summary_json
           END
       WHERE job_id = ?
         AND error LIKE '部分图表产物上传失败%'
         AND json_valid(artifact_files_json)
         AND EXISTS (SELECT 1 FROM json_each(artifact_files_json) WHERE value = 'curve.json')
         AND EXISTS (SELECT 1 FROM json_each(artifact_files_json) WHERE value = 'positions.json')
         AND EXISTS (SELECT 1 FROM json_each(artifact_files_json) WHERE value = 'signals.json')
         AND EXISTS (SELECT 1 FROM json_each(artifact_files_json) WHERE value = 'transactions.json')`,
    ).bind(jobId),
  ]);
  return c.json({ ok: true, key: `runs/${jobId}/${name}` });
});
runner.post("/jobs/:id/complete", async (c) => {
  const jobId = id(c.req.param("id")),
    b = await body(c, complete),
    j = await getJob(c, jobId);
  const existing = runRecord(
    await c.env.DB.prepare("SELECT * FROM runs WHERE job_id=?")
      .bind(jobId)
      .first<Row>(),
  );
  if (terminal(j.status)) {
    if (j.status !== b.status)
      fail(409, "JOB_FINISHED", "Conflicting terminal status");
    return c.json({ ok: true });
  }
  if (!existing && !(j.cancel_requested && b.status === "cancelled"))
    fail(409, "NOT_CLAIMED", "Claim the job first");
  for (const name of b.artifact_files ?? []) artifactName(name);
  if (b.summary?.job_id && b.summary.job_id !== jobId)
    fail(400, "JOB_ID_MISMATCH", "Summary job_id differs");
  const mergedArtifacts = Array.from(
    new Set([...(existing?.artifact_files ?? []), ...(b.artifact_files ?? [])]),
  );
  const t = now(),
    r = {
      ...existing,
      ...b.summary,
      job_id: jobId,
      status: b.status,
      reconcile: b.reconcile ?? b.summary?.reconcile ?? null,
      error: b.error ?? null,
      finished_at: b.finished_at ?? t,
      artifact_files: mergedArtifacts,
      updated_at: t,
    } as RunSummary;
  await c.env.DB.batch([
    c.env.DB.prepare(
      "UPDATE jobs SET status=?,updated_at=? WHERE job_id=? AND status NOT IN ('done','failed','cancelled')",
    ).bind(b.status, t, jobId),
    saveRun(c.env.DB, r, true),
    c.env.DB.prepare(
      "DELETE FROM job_live WHERE job_id=? AND EXISTS (SELECT 1 FROM jobs WHERE job_id=? AND status IN ('done','failed','cancelled'))",
    ).bind(jobId, jobId),
  ]);
  if ((await getJob(c, jobId)).status !== b.status)
    fail(409, "JOB_FINISHED", "Conflicting terminal status");
  return c.json({ ok: true });
});
runner.post("/commands/:cmd_id/ack", async (c) => {
  const cmd = c.req.param("cmd_id");
  if (!/^\d+$/.test(cmd)) fail(400, "INVALID_COMMAND", "Invalid command id");
  const existing = await c.env.DB.prepare(
    "SELECT id, acked_at FROM commands WHERE id=?",
  )
    .bind(cmd)
    .first<Row>();
  if (!existing) fail(404, "COMMAND_NOT_FOUND", "Unknown command");
  if (!existing.acked_at) {
    await c.env.DB.prepare(
      "UPDATE commands SET acked_at=? WHERE id=? AND acked_at IS NULL",
    )
      .bind(now(), cmd)
      .run();
  }
  return c.json({ ok: true });
});

const paperSnapshotSchema = z.object({
  name: z.string().min(1).max(120).optional(),
  strategy: z.string().min(3).max(240).optional(),
  strategy_version: z.string().max(160).optional(),
  benchmark: z.string().min(3).max(32).optional(),
  start_date: z.iso.date().optional(),
  initial_cash: z.number().finite().min(10000).max(1e9).optional(),
  params: jsonObject.optional(),
  last_trade_date: z.iso.date(),
  total_value: finite,
  cash: finite,
  total_return_pct: finite,
  benchmark_return_pct: finite.nullable().optional(),
  excess_return_pct: finite.nullable().optional(),
  daily_return_pct: finite.nullable().optional(),
  max_drawdown_pct: finite.nullable().optional(),
  sharpe_rf0: finite.nullable().optional(),
  sharpe_rf04: finite.nullable().optional(),
  max_single_wt_pct: finite.nullable().optional(),
  trade_count: count.default(0),
  holdings: z.array(z.record(z.string(), z.unknown())).max(100).default([]),
  recent_trades: z.array(z.record(z.string(), z.unknown())).max(100).default([]),
  curve: z.array(z.tuple([z.iso.date(), finite, finite, finite, finite])).max(1200).default([]),
  meta: jsonObject.optional(),
});

runner.get("/paper/portfolios", async (c) => {
  const rows = await c.env.DB.prepare(
    "SELECT * FROM paper_portfolios WHERE enabled=1 ORDER BY created_at ASC",
  ).all<Row>();
  return c.json({
    ok: true,
    portfolios: rows.results.map((r) => paperRecord(r, false)),
  });
});

runner.post("/paper/portfolios/:id/snapshot", async (c) => {
  const pid = id(c.req.param("id"));
  const b = await body(c, paperSnapshotSchema);
  const t = now();
  const existing = await c.env.DB.prepare(
    "SELECT * FROM paper_portfolios WHERE portfolio_id=?",
  )
    .bind(pid)
    .first<Row>();
  const cleanMeta: Record<string, unknown> = { ...(b.meta ?? {}), refresh_requested: false };
  if (!existing) {
    if (!b.name || !b.strategy || !b.start_date) {
      fail(400, "PAPER_SEED_INCOMPLETE", "New paper portfolio snapshot requires name, strategy, and start_date");
    }
    await c.env.DB.prepare(
      `INSERT INTO paper_portfolios (
        portfolio_id,name,strategy,strategy_version,benchmark,start_date,initial_cash,params_json,
        enabled,status,last_trade_date,total_value,cash,total_return_pct,benchmark_return_pct,
        excess_return_pct,daily_return_pct,max_drawdown_pct,sharpe_rf0,sharpe_rf04,
        max_single_wt_pct,trade_count,holdings_json,recent_trades_json,curve_json,meta_json,updated_at,created_at
      ) VALUES (?,?,?,?,?,?,?,?,1,'active',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`,
    )
      .bind(
        pid,
        b.name,
        b.strategy,
        b.strategy_version ?? "",
        b.benchmark ?? "000300.XSHG",
        b.start_date,
        b.initial_cash ?? 100000,
        JSON.stringify(b.params ?? {}),
        b.last_trade_date,
        b.total_value,
        b.cash,
        b.total_return_pct,
        b.benchmark_return_pct ?? null,
        b.excess_return_pct ?? null,
        b.daily_return_pct ?? null,
        b.max_drawdown_pct ?? null,
        b.sharpe_rf0 ?? null,
        b.sharpe_rf04 ?? null,
        b.max_single_wt_pct ?? null,
        b.trade_count,
        JSON.stringify(b.holdings),
        JSON.stringify(b.recent_trades),
        JSON.stringify(b.curve),
        JSON.stringify(cleanMeta),
        t,
        t,
      )
      .run();
  } else {
    await c.env.DB.prepare(
      `UPDATE paper_portfolios SET
        strategy_version=COALESCE(NULLIF(?,''), strategy_version),
        initial_cash=COALESCE(?, initial_cash),
        params_json=CASE WHEN ? IS NOT NULL THEN ? ELSE params_json END,
        last_trade_date=?,
        total_value=?,
        cash=?,
        total_return_pct=?,
        benchmark_return_pct=?,
        excess_return_pct=?,
        daily_return_pct=?,
        max_drawdown_pct=?,
        sharpe_rf0=?,
        sharpe_rf04=?,
        max_single_wt_pct=?,
        trade_count=?,
        holdings_json=?,
        recent_trades_json=?,
        curve_json=?,
        meta_json=?,
        updated_at=?
      WHERE portfolio_id=?`,
    )
      .bind(
        b.strategy_version ?? "",
        b.initial_cash ?? null,
        b.params ? JSON.stringify(b.params) : null,
        b.params ? JSON.stringify(b.params) : null,
        b.last_trade_date,
        b.total_value,
        b.cash,
        b.total_return_pct,
        b.benchmark_return_pct ?? null,
        b.excess_return_pct ?? null,
        b.daily_return_pct ?? null,
        b.max_drawdown_pct ?? null,
        b.sharpe_rf0 ?? null,
        b.sharpe_rf04 ?? null,
        b.max_single_wt_pct ?? null,
        b.trade_count,
        JSON.stringify(b.holdings),
        JSON.stringify(b.recent_trades),
        JSON.stringify(b.curve),
        JSON.stringify(cleanMeta),
        t,
        pid,
      )
      .run();
  }
  return c.json({ ok: true, portfolio_id: pid, last_trade_date: b.last_trade_date, updated_at: t });
});

