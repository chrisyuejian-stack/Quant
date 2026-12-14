import { Hono } from "hono";
import { z } from "zod";
import { humanAuth } from "../middleware/auth";
import { type Env, type Row, artifacts, now, terminal } from "../types";
import { body, id, specSchema, fail, artifactName } from "../validation";
import { liveRecord, requireJob, detail, detailMany, insertJob } from "../services/db";
import { GitHub, strategies } from "../services/github";
import { REFERENCE_CATALOG, getReferenceSeries } from "../services/reference";
import { syncGitHub } from "../services/sync";
import { paperRecord, fetchLiveEtfQuotes } from "../services/paper";
import { buildTodayMarketResponse } from "../services/marketToday";
import type { CurveArtifact } from "../../../docs/web_gui/protocol_types";
export const publicRoutes = new Hono<Env>();
publicRoutes.use("*", humanAuth);
async function mustDetail(db: D1Database, jobId: string) {
  const d = await detail(db, jobId);
  if (!d) fail(404, "JOB_NOT_FOUND", "Unknown job");
  return d;
}
function integer(value: string | undefined, fallback: number, max: number) {
  if (value === undefined) return fallback;
  if (
    !/^\d+$/.test(value) ||
    !Number.isSafeInteger(Number(value)) ||
    Number(value) > max
  )
    fail(400, "INVALID_QUERY", "Invalid pagination or sequence");
  return Number(value);
}
publicRoutes.get("/overview", async (c) => {
  const db = c.env.DB;
  const [runner, stats, active, recent] = await Promise.all([
    db
      .prepare("SELECT * FROM runners ORDER BY last_seen_at DESC LIMIT 1")
      .first<Row>(),
    db
      .prepare("SELECT status,COUNT(*) AS n FROM jobs GROUP BY status")
      .all<Row>(),
    db
      .prepare(
        "SELECT job_id FROM jobs WHERE status IN ('running','uploading') ORDER BY updated_at DESC LIMIT 1",
      )
      .first<Row>(),
    db
      .prepare(
        `SELECT j.job_id FROM jobs j LEFT JOIN runs r ON r.job_id = j.job_id
         ORDER BY
           CASE WHEN j.status IN ('running','uploading') THEN 0 WHEN j.status='queued' THEN 1 ELSE 2 END ASC,
           COALESCE(r.started_at, r.finished_at, j.created_at) DESC,
           j.created_at DESC,
           j.job_id DESC
         LIMIT 10`,
      )
      .all<Row>(),
  ]);
  const online =
    !!runner && Date.now() - Date.parse(runner.last_seen_at) <= 90000;
  let sanitizedSummary: Record<string, unknown> = {};
  if (runner?.data_summary_json) {
    try {
      const parsed = JSON.parse(runner.data_summary_json);
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
        const { data_dir: _omitDir, ...safeRest } = parsed as Record<
          string,
          unknown
        >;
        sanitizedSummary = safeRest;
      }
    } catch {
      sanitizedSummary = {};
    }
  }
  const runnerStatus = runner
    ? {
        runner_id: runner.runner_id,
        hostname: runner.hostname ?? null,
        status: online ? runner.status : "offline",
        online,
        current_job_id: runner.current_job_id ?? null,
        code_sha: runner.code_sha ?? null,
        data_summary: sanitizedSummary,
        last_seen_at: runner.last_seen_at ?? null,
      }
    : { runner_id: "", status: "offline", online: false, last_seen_at: null };
  const counts: Row = {
    total: 0,
    queued: 0,
    running: 0,
    uploading: 0,
    done: 0,
    failed: 0,
    cancelled: 0,
  };
  for (const row of stats.results) {
    counts[row.status] = row.n;
    counts.total += row.n;
  }
  const recentIds = recent.results.map((r) => String(r.job_id));
  const batchIds = active
    ? Array.from(new Set([String(active.job_id), ...recentIds]))
    : recentIds;
  const details = await detailMany(db, batchIds);
  const byId = new Map(details.map((d) => [d.job.job_id, d]));
  return c.json({
    runner: runnerStatus,
    stats: counts,
    active_job: active ? (byId.get(String(active.job_id)) ?? null) : null,
    recent_jobs: recentIds
      .map((jid) => byId.get(jid))
      .filter((x): x is NonNullable<typeof x> => Boolean(x)),
  });
});
publicRoutes.get("/jobs", async (c) => {
  const params: (string | number)[] = [],
    where: string[] = [];
  for (const key of ["status", "author", "strategy"]) {
    const v = c.req.query(key);
    if (v) {
      where.push(`j.${key}=?`);
      params.push(v);
    }
  }
  const track = c.req.query("track");
  if (track === "track1") {
    where.push("j.strategy LIKE 'track1_live/%'");
  } else if (track === "track2") {
    where.push("j.strategy LIKE 'track2_research/%'");
  } else if (track === "live_core") {
    where.push(
      "(j.strategy NOT LIKE 'track2_research/factory/%' AND j.job_id NOT LIKE '%_rf_w%')",
    );
  } else if (track === "factory") {
    where.push(
      "(j.strategy LIKE 'track2_research/factory/%' OR j.job_id LIKE '%_rf_w%')",
    );
  } else if (track === "vault") {
    where.push("j.job_id LIKE '%_rf_vault_%'");
  }
  if (c.req.query("q")) {
    where.push(
      "(j.job_id LIKE ? ESCAPE '\\' OR j.notes LIKE ? ESCAPE '\\' OR j.strategy LIKE ? ESCAPE '\\')",
    );
    const q = "%" + c.req.query("q")!.replace(/[\\%_]/g, "\\$&") + "%";
    params.push(q, q, q);
  }
  const sql = where.length ? " WHERE " + where.join(" AND ") : "";
  const limit = integer(c.req.query("limit"), 50, 500),
    offset = integer(c.req.query("offset"), 0, 1000000);
  const [rows, total] = await Promise.all([
    c.env.DB.prepare(
      "SELECT j.job_id FROM jobs j LEFT JOIN runs r ON r.job_id = j.job_id" +
        sql +
        " ORDER BY CASE WHEN j.status IN ('running','uploading') THEN 0 WHEN j.status='queued' THEN 1 ELSE 2 END ASC, COALESCE(r.started_at, r.finished_at, j.created_at) DESC, j.created_at DESC, j.job_id DESC LIMIT ? OFFSET ?",
    )
      .bind(...params, limit, offset)
      .all<Row>(),
    c.env.DB.prepare("SELECT COUNT(*) AS n FROM jobs j" + sql)
      .bind(...params)
      .first<Row>(),
  ]);
  return c.json({
    items: await detailMany(
      c.env.DB,
      rows.results.map((r) => String(r.job_id)),
    ),
    total: total!.n,
  });
});
publicRoutes.post("/jobs", async (c) => {
  const raw = await body(
    c,
    z.object({
      ...specSchema.shape,
      job_id: specSchema.shape.job_id.optional(),
      author: specSchema.shape.author.optional(),
    }),
  );
  const accessEmail = (
    c.req.header("Cf-Access-Authenticated-User-Email") ?? ""
  ).trim();
  const emailLocal = accessEmail.includes("@")
    ? accessEmail.split("@")[0].trim()
    : "";
  const resolvedAuthor =
    (!raw.author || raw.author === "User") && emailLocal
      ? emailLocal.slice(0, 100)
      : (raw.author ?? "User");
  const jobId =
    raw.job_id ??
    `${now().slice(0, 10)}_${crypto.randomUUID().replace(/-/g, "").slice(0, 16)}_gui`;
  const parsed = specSchema.safeParse({
    ...raw,
    job_id: jobId,
    author: resolvedAuthor,
  });
  if (!parsed.success)
    fail(400, "INVALID_SPEC", "Invalid date range or task specification");
  if (await requireJob(c.env.DB, jobId))
    fail(409, "JOB_EXISTS", "Job already exists");
  // GitHub commit is authoritative; Cron recovers the mirror if D1 is unavailable.
  const sha = await new GitHub(c.env).createJob(parsed.data);
  try {
    await insertJob(c.env.DB, parsed.data, "gui", sha).run();
  } catch {
    fail(
      503,
      "JOB_MIRROR_PENDING",
      "Task committed to GitHub; D1 mirror pending. Sync before retrying.",
    );
  }
  return c.json(
    { job: (await mustDetail(c.env.DB, jobId)).job, github_commit_sha: sha },
    201,
  );
});
const sweepScalar = z.union([
  z.number().finite(),
  z.string().trim().min(1).max(64),
  z.boolean(),
]);
const sweepAxisSchema = z.object({
  key: z
    .string()
    .trim()
    .min(1)
    .max(64)
    .regex(/^[A-Za-z_][A-Za-z0-9_]*$/, "Parameter key must be a valid identifier"),
  values: z.array(sweepScalar).min(2).max(12),
});
publicRoutes.post("/sweeps", async (c) => {
  const raw = await body(
    c,
    z.object({
      author: specSchema.shape.author.optional(),
      strategy: specSchema.shape.strategy,
      start_date: specSchema.shape.start_date,
      end_date: specSchema.shape.end_date,
      initial_cash: specSchema.shape.initial_cash,
      benchmark: specSchema.shape.benchmark,
      price_mode: specSchema.shape.price_mode,
      reconcile_against: specSchema.shape.reconcile_against,
      base_params: z.record(z.string(), z.unknown()).default({}),
      notes: z.string().max(2000).default(""),
      sweep_name: z.string().trim().max(80).optional(),
      axis_x: sweepAxisSchema,
      axis_y: sweepAxisSchema.optional(),
    }),
  );
  if (raw.start_date > raw.end_date)
    fail(400, "INVALID_SPEC", "start_date must not exceed end_date");
  if (raw.axis_y && raw.axis_y.key === raw.axis_x.key)
    fail(400, "INVALID_SWEEP", "axis_x and axis_y must use distinct parameter keys");
  const yVals = raw.axis_y ? raw.axis_y.values : [null];
  const totalPoints = raw.axis_x.values.length * yVals.length;
  if (totalPoints < 2 || totalPoints > 25)
    fail(400, "INVALID_SWEEP", `Sweep grid size must be 2..25 (got ${totalPoints})`);

  const accessEmail = (
    c.req.header("Cf-Access-Authenticated-User-Email") ?? ""
  ).trim();
  const emailLocal = accessEmail.includes("@")
    ? accessEmail.split("@")[0].trim()
    : "";
  const resolvedAuthor =
    (!raw.author || raw.author === "User") && emailLocal
      ? emailLocal.slice(0, 100)
      : (raw.author ?? "User");

  const datePart = now().slice(0, 10);
  const randHex = crypto.randomUUID().replace(/-/g, "").slice(0, 8);
  const sweepId = `swp_${datePart.replace(/-/g, "")}_${randHex}`;
  const cleanName = (raw.sweep_name || raw.axis_x.key + (raw.axis_y ? `x${raw.axis_y.key}` : ""))
    .replace(/[\[\]\r\n]/g, "")
    .slice(0, 60);
  const userNotes = raw.notes.trim();

  const specs: z.infer<typeof specSchema>[] = [];
  let seq = 0;
  for (const yVal of yVals) {
    for (const xVal of raw.axis_x.values) {
      const jobId = `${datePart}_${randHex}_s${String(seq).padStart(2, "0")}`;
      seq += 1;
      const paramsOverride: Record<string, unknown> = {
        ...raw.base_params,
        [raw.axis_x.key]: xVal,
        ...(raw.axis_y ? { [raw.axis_y.key]: yVal } : {}),
      };
      const tag = `[SWEEP:${sweepId} x=${raw.axis_x.key}:${JSON.stringify(xVal)}${
        raw.axis_y ? ` y=${raw.axis_y.key}:${JSON.stringify(yVal)}` : ""
      } name=${cleanName}]`;
      const parsed = specSchema.safeParse({
        job_id: jobId,
        author: resolvedAuthor,
        strategy: raw.strategy,
        start_date: raw.start_date,
        end_date: raw.end_date,
        initial_cash: raw.initial_cash,
        benchmark: raw.benchmark,
        price_mode: raw.price_mode,
        params_override: paramsOverride,
        reconcile_against: raw.reconcile_against ?? null,
        notes: userNotes ? `${tag} ${userNotes}` : tag,
      });
      if (!parsed.success)
        fail(400, "INVALID_SPEC", "Invalid sweep task specification");
      specs.push(parsed.data);
    }
  }

  const sha = await new GitHub(c.env).createJobsBatch(
    specs,
    `[tools] GUI批量参数扫描 ${sweepId} (${specs.length}项)`,
  );
  try {
    await c.env.DB.batch(
      specs.map((s) => insertJob(c.env.DB, s, "gui", sha)),
    );
  } catch {
    fail(
      503,
      "JOB_MIRROR_PENDING",
      "Sweep committed to GitHub; D1 mirror pending. Sync before retrying.",
    );
  }
  return c.json(
    {
      sweep_id: sweepId,
      count: specs.length,
      github_commit_sha: sha,
      job_ids: specs.map((s) => s.job_id),
    },
    201,
  );
});
publicRoutes.get("/jobs/:id", async (c) =>
  c.json(await mustDetail(c.env.DB, id(c.req.param("id")))),
);
publicRoutes.post("/jobs/:id/cancel", async (c) => {
  const jobId = id(c.req.param("id"));
  const j = await requireJob(c.env.DB, jobId);
  if (!j) fail(404, "JOB_NOT_FOUND", "Unknown job");
  if (terminal(j.status))
    return c.json({ ok: true, cancel_requested: !!j.cancel_requested });
  const wasRequested = !!j.cancel_requested;
  const t = now();
  await c.env.DB.batch([
    c.env.DB.prepare(
      `INSERT INTO commands (job_id,type,created_at) SELECT ?,'cancel',? WHERE EXISTS (SELECT 1 FROM jobs WHERE job_id=? AND cancel_requested=0 AND status NOT IN ('done','failed','cancelled'))`,
    ).bind(jobId, t, jobId),
    c.env.DB.prepare(
      "UPDATE jobs SET cancel_requested=1,updated_at=? WHERE job_id=? AND status NOT IN ('done','failed','cancelled')",
    ).bind(t, jobId),
  ]);
  const githubUpdated = !wasRequested
    ? await new GitHub(c.env).markJobCancelled(jobId)
    : false;
  return c.json({
    ok: true,
    cancel_requested: true,
    github_updated: githubUpdated,
  });
});
publicRoutes.get("/jobs/:id/live", async (c) => {
  const jobId = id(c.req.param("id"));
  await mustDetail(c.env.DB, jobId);
  const live = liveRecord(
    await c.env.DB.prepare("SELECT * FROM job_live WHERE job_id=?")
      .bind(jobId)
      .first<Row>(),
  );
  const since = integer(c.req.query("since_seq"), 0, Number.MAX_SAFE_INTEGER);
  c.header("Cache-Control", "no-store");
  if (live && c.req.query("since_seq") !== undefined && live.seq <= since)
    return c.body(null, 204);
  return c.json(live);
});
publicRoutes.get("/jobs/:id/artifacts/:name", async (c) => {
  const jobId = id(c.req.param("id")),
    name = artifactName(c.req.param("name"));
  const d = await mustDetail(c.env.DB, jobId);
  const object = await c.env.ARTIFACTS_BUCKET.get(`runs/${jobId}/${name}`);
  if (!object) fail(404, "ARTIFACT_NOT_FOUND", "Artifact is not available");
  const headers = new Headers({
    "Content-Type": artifacts[name],
    "Cache-Control": terminal(d.job.status)
      ? "private, max-age=300"
      : "no-store",
    ETag: object.httpEtag,
    "X-Content-Type-Options": "nosniff",
  });
  if (c.req.header("If-None-Match") === object.httpEtag)
    return new Response(null, { status: 304, headers });
  return new Response(object.body, { headers });
});
publicRoutes.get("/compare", async (c) => {
  const ids = (c.req.query("ids") ?? "").split(",");
  if (ids.length > 4 || !ids.length || new Set(ids).size !== ids.length)
    fail(400, "INVALID_COMPARE", "Select one to four distinct jobs");
  ids.forEach(id);
  const items = await Promise.all(
    ids.map((jobId) => mustDetail(c.env.DB, jobId)),
  );
  const raw = await Promise.all(
    ids.map(async (jobId) => {
      const object = await c.env.ARTIFACTS_BUCKET.get(
        `runs/${jobId}/curve.json`,
      );
      return object ? await object.json<CurveArtifact>() : null;
    }),
  );
  const dates = [...new Set(raw.flatMap((c) => c?.dates ?? []))].sort();
  const curves = Object.fromEntries(
    ids.map((jobId, i) => {
      const curve = raw[i];
      if (!curve) return [jobId, null];
      const lookup = new Map(curve.dates.map((d, k) => [d, k]));
      const aligned: Row = { job_id: jobId, dates };
      for (const key of [
        "strategy_ret",
        "benchmark_ret",
        "excess_ret",
        "drawdown",
        "total_value",
        "daily_buy",
        "daily_sell",
        "ref_strategy_ret",
      ] as const) {
        if (curve[key])
          aligned[key] = dates.map((d) => {
            const k = lookup.get(d);
            return k === undefined ? null : (curve[key]![k] ?? null);
          });
      }
      aligned.monthly_returns = curve.monthly_returns;
      return [jobId, aligned];
    }),
  );
  const keys = [
    ...new Set(items.flatMap((i) => Object.keys(i.job.params_override ?? {}))),
  ].sort();
  const params_diff = keys
    .map((key) => ({
      key,
      values: Object.fromEntries(
        items.map((i) => [i.job.job_id, i.job.params_override?.[key] ?? null]),
      ),
    }))
    .filter(
      (d) =>
        new Set(Object.values(d.values).map((v) => JSON.stringify(v))).size > 1,
    );
  const specFields = [
    "strategy",
    "start_date",
    "end_date",
    "initial_cash",
    "benchmark",
    "price_mode",
  ] as const;
  const spec_diff = specFields
    .map((key) => ({
      key,
      values: Object.fromEntries(
        items.map((i) => [i.job.job_id, i.job[key] ?? null]),
      ),
    }))
    .filter(
      (d) =>
        new Set(Object.values(d.values).map((v) => JSON.stringify(v))).size > 1,
    );
  return c.json({ items, dates, curves, params_diff, spec_diff });
});
publicRoutes.get("/strategies", async (c) => c.json(await strategies(c.env)));
publicRoutes.get("/market/reference", async (c) => {
  const code = c.req.query("code");
  if (!code) {
    c.header("Cache-Control", "public, max-age=3600");
    return c.json({ indices: REFERENCE_CATALOG });
  }
  const series = await getReferenceSeries(code);
  c.header("Cache-Control", "public, max-age=3600");
  return c.json(series);
});
publicRoutes.post("/sync", async (c) => c.json(await syncGitHub(c.env)));

const paperCreateSchema = z.object({
  portfolio_id: z
    .string()
    .regex(/^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$/)
    .optional(),
  name: z.string().min(1).max(120),
  strategy: z.string().min(3).max(240),
  benchmark: z.string().min(3).max(32).default("000300.XSHG"),
  start_date: z.iso.date(),
  initial_cash: z.number().finite().min(10000).max(1e9).default(100000),
  params: z.record(z.string(), z.unknown()).default({}),
});

const paperPatchSchema = z.object({
  name: z.string().min(1).max(120).optional(),
  strategy: z.string().min(3).max(240).optional(),
  benchmark: z.string().min(3).max(32).optional(),
  start_date: z.iso.date().optional(),
  initial_cash: z.number().finite().min(10000).max(1e9).optional(),
  status: z.enum(["active", "paused"]).optional(),
  enabled: z.boolean().optional(),
  params: z.record(z.string(), z.unknown()).optional(),
});

publicRoutes.get("/paper/portfolios", async (c) => {
  const rows = await c.env.DB.prepare(
    "SELECT * FROM paper_portfolios ORDER BY enabled DESC, created_at DESC",
  ).all<Row>();
  return c.json({
    portfolios: rows.results.map((r) => paperRecord(r, false)),
  });
});

publicRoutes.get("/paper/portfolios/:id", async (c) => {
  const pid = id(c.req.param("id"));
  const row = await c.env.DB.prepare(
    "SELECT * FROM paper_portfolios WHERE portfolio_id=?",
  )
    .bind(pid)
    .first<Row>();
  if (!row) fail(404, "PAPER_NOT_FOUND", "Unknown paper portfolio");
  return c.json({ portfolio: paperRecord(row, true) });
});

publicRoutes.post("/paper/portfolios", async (c) => {
  const b = await body(c, paperCreateSchema);
  if (b.strategy.includes("..") || b.strategy.startsWith("/"))
    fail(400, "INVALID_STRATEGY", "Invalid strategy path");
  const pid =
    b.portfolio_id ??
    `paper_${b.start_date.replace(/-/g, "")}_${crypto.randomUUID().slice(0, 8)}`;
  const t = now();
  const existing = await c.env.DB.prepare(
    "SELECT portfolio_id FROM paper_portfolios WHERE portfolio_id=?",
  )
    .bind(pid)
    .first<Row>();
  if (existing) fail(409, "PAPER_EXISTS", "Paper portfolio already exists");
  await c.env.DB.prepare(
    `INSERT INTO paper_portfolios (portfolio_id,name,strategy,benchmark,start_date,initial_cash,params_json,enabled,status,meta_json,updated_at,created_at)
     VALUES (?,?,?,?,?,?,?,1,'active',?,?,?)`,
  )
    .bind(
      pid,
      b.name,
      b.strategy,
      b.benchmark,
      b.start_date,
      b.initial_cash,
      JSON.stringify(b.params ?? {}),
      JSON.stringify({ refresh_requested: true }),
      t,
      t,
    )
    .run();
  const created = await c.env.DB.prepare(
    "SELECT * FROM paper_portfolios WHERE portfolio_id=?",
  )
    .bind(pid)
    .first<Row>();
  return c.json({ ok: true, portfolio: paperRecord(created, true) }, 201);
});

publicRoutes.patch("/paper/portfolios/:id", async (c) => {
  const pid = id(c.req.param("id"));
  const b = await body(c, paperPatchSchema);
  if (b.strategy !== undefined && (b.strategy.includes("..") || b.strategy.startsWith("/")))
    fail(400, "INVALID_STRATEGY", "Invalid strategy path");
  const row = await c.env.DB.prepare(
    "SELECT * FROM paper_portfolios WHERE portfolio_id=?",
  )
    .bind(pid)
    .first<Row>();
  if (!row) fail(404, "PAPER_NOT_FOUND", "Unknown paper portfolio");
  const nextStatus =
    b.status ?? (b.enabled === false ? "paused" : b.enabled === true ? "active" : String(row.status));
  const nextEnabled = nextStatus === "active" ? 1 : 0;
  const nextName = b.name ?? String(row.name);
  const nextStrategy = b.strategy ?? String(row.strategy);
  const nextBenchmark = b.benchmark ?? String(row.benchmark || "000300.XSHG");
  const nextStartDate = b.start_date ?? String(row.start_date);
  const nextInitialCash = b.initial_cash ?? Number(row.initial_cash ?? 100000);
  const nextParams =
    b.params !== undefined ? JSON.stringify(b.params) : String(row.params_json || "{}");

  const configChanged =
    (b.strategy !== undefined && b.strategy !== String(row.strategy)) ||
    (b.benchmark !== undefined && b.benchmark !== String(row.benchmark || "000300.XSHG")) ||
    (b.start_date !== undefined && b.start_date !== String(row.start_date)) ||
    (b.initial_cash !== undefined && Math.abs(b.initial_cash - Number(row.initial_cash ?? 0)) > 1e-6) ||
    (b.params !== undefined && nextParams !== String(row.params_json || "{}"));

  let metaObj: Record<string, unknown> = {};
  try {
    metaObj = JSON.parse(String(row.meta_json || "{}"));
  } catch {
    metaObj = {};
  }
  if (configChanged && nextEnabled === 1) {
    metaObj.refresh_requested = true;
  }

  await c.env.DB.prepare(
    `UPDATE paper_portfolios
     SET name=?,strategy=?,benchmark=?,start_date=?,initial_cash=?,status=?,enabled=?,params_json=?,meta_json=?,updated_at=?
     WHERE portfolio_id=?`,
  )
    .bind(
      nextName,
      nextStrategy,
      nextBenchmark,
      nextStartDate,
      nextInitialCash,
      nextStatus,
      nextEnabled,
      nextParams,
      JSON.stringify(metaObj),
      now(),
      pid,
    )
    .run();
  const updated = await c.env.DB.prepare(
    "SELECT * FROM paper_portfolios WHERE portfolio_id=?",
  )
    .bind(pid)
    .first<Row>();
  return c.json({ ok: true, portfolio: paperRecord(updated, true), refresh_triggered: configChanged && nextEnabled === 1 });
});

publicRoutes.post("/paper/portfolios/:id/refresh", async (c) => {
  const pid = id(c.req.param("id"));
  const row = await c.env.DB.prepare(
    "SELECT * FROM paper_portfolios WHERE portfolio_id=?",
  )
    .bind(pid)
    .first<Row>();
  if (!row) fail(404, "PAPER_NOT_FOUND", "Unknown paper portfolio");
  let metaObj: Record<string, unknown> = {};
  try {
    metaObj = JSON.parse(String(row.meta_json || "{}"));
  } catch {
    metaObj = {};
  }
  metaObj.refresh_requested = true;
  await c.env.DB.prepare(
    "UPDATE paper_portfolios SET meta_json=?,updated_at=? WHERE portfolio_id=?",
  )
    .bind(JSON.stringify(metaObj), now(), pid)
    .run();
  return c.json({ ok: true, portfolio_id: pid, refresh_requested: true });
});

publicRoutes.delete("/paper/portfolios/:id", async (c) => {
  const pid = id(c.req.param("id"));
  await c.env.DB.prepare("DELETE FROM paper_portfolios WHERE portfolio_id=?")
    .bind(pid)
    .run();
  return c.json({ ok: true, deleted: pid });
});

publicRoutes.get("/paper/quotes", async (c) => {
  const raw = c.req.query("codes") ?? "";
  const codes = raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  if (!codes.length) return c.json({ quotes: {}, fetched_at: now() });
  const res = await fetchLiveEtfQuotes(codes);
  c.header("Cache-Control", "no-store");
  return c.json(res);
});

publicRoutes.get("/market/today", async (c) => {
  const rawPortfolios = (c.req.query("portfolios") ?? "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, 6);
  const rawExtraCodes = (c.req.query("extra_codes") ?? "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, 12);
  const rawDate = (c.req.query("date") ?? "").trim();
  const date = /^\d{4}-\d{2}-\d{2}$/.test(rawDate) ? rawDate : undefined;

  const data = await buildTodayMarketResponse(c.env.DB, {
    portfolioIds: rawPortfolios.length > 0 ? rawPortfolios : undefined,
    extraCodes: rawExtraCodes.length > 0 ? rawExtraCodes : undefined,
    date,
  });
  c.header("Cache-Control", "no-store");
  return c.json(data);
});
