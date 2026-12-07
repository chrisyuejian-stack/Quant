import { GitHub, clearStrategyCache } from "./github";
import { insertJob, requireJob, saveRun, runRecord } from "./db";
import { specSchema, idSchema, fail } from "../validation";
import { type Bindings, type Row, terminal } from "../types";
import type { RunSummary } from "../../../docs/web_gui/protocol_types";
const statuses = new Set([
  "queued",
  "running",
  "uploading",
  "done",
  "failed",
  "cancelled",
]);
export async function syncGitHub(env: Bindings) {
  const gh = new GitHub(env);
  const head = await gh.request("/commits/main");
  if (typeof head.sha !== "string" || !head.sha)
    fail(502, "INVALID_GITHUB_HEAD", "Missing main commit SHA");
  const main = await gh.tree(head.sha);
  let jobs = 0,
    runs = 0;
  // Sequential and bounded to repository metadata; never download CSV/log blobs.
  for (const entry of main.filter(
    (e) => e.type === "blob" && /^jobs\/[^/]+\/spec\.json$/.test(e.path),
  )) {
    const existing = await requireJob(env.DB, entry.path.split("/")[1]);
    if (existing?.github_commit_sha === head.sha) continue;
    const parsed = specSchema.safeParse(await gh.blob(entry));
    if (
      !parsed.success ||
      entry.path !== `jobs/${parsed.data.job_id}/spec.json`
    )
      fail(502, "INVALID_GITHUB_SPEC", `Invalid spec at ${entry.path}`);
    const s = parsed.data;
    await env.DB.batch([
      insertJob(env.DB, s, "github", head.sha),
      env.DB.prepare(
        `UPDATE jobs SET author=?,strategy=?,start_date=?,end_date=?,initial_cash=?,benchmark=?,price_mode=?,params_override=?,reconcile_against=?,notes=?,github_path=?,github_commit_sha=? WHERE job_id=?`,
      ).bind(
        s.author,
        s.strategy,
        s.start_date,
        s.end_date,
        s.initial_cash,
        s.benchmark ?? "000852.XSHG",
        s.price_mode,
        JSON.stringify(s.params_override),
        s.reconcile_against ?? null,
        s.notes,
        entry.path,
        head.sha,
        s.job_id,
      ),
    ]);
    jobs++;
  }
  const resultTree = await gh.tree("runner-results", true);
  const groups = new Map<string, Record<string, (typeof resultTree)[number]>>();
  for (const e of resultTree) {
    const m = e.path.match(/^runs\/([^/]+)\/(status|summary|reconcile)\.json$/);
    if (!m || e.type !== "blob" || !idSchema.safeParse(m[1]).success) continue;
    if (!groups.has(m[1])) groups.set(m[1], {});
    groups.get(m[1])![m[2]] = e;
  }
  for (const [id, files] of groups) {
    const job = await requireJob(env.DB, id);
    if (!job) continue; // Results without a main spec have no authoritative task definition.
    const payload: Row = {};
    for (const [name, entry] of Object.entries(files))
      payload[name] = await gh.blob(entry);
    const merged = { ...payload.summary, ...payload.status } as Row;
    if (merged.job_id && merged.job_id !== id)
      fail(502, "INVALID_GITHUB_RUN", `Mismatched job_id for ${id}`);
    if (!statuses.has(merged.status))
      fail(502, "INVALID_GITHUB_RUN", `Invalid run status for ${id}`);
    // Git timestamps are authoritative. Never date an old snapshot at sync time.
    const stamp = merged.updated_at ?? merged.finished_at ?? merged.started_at;
    if (typeof stamp !== "string" || !Number.isFinite(Date.parse(stamp)))
      fail(502, "INVALID_GITHUB_RUN", `Missing run timestamp for ${id}`);
    const updated = new Date(stamp).toISOString();
    const existing = await env.DB.prepare("SELECT * FROM runs WHERE job_id=?")
      .bind(id)
      .first<Row>();
    if (
      existing &&
      existing.updated_at > updated &&
      !(terminal(merged.status) && existing.status === merged.status)
    )
      continue;
    const r: RunSummary = {
      ...(runRecord(existing) ?? {}),
      ...payload.summary,
      ...payload.status,
      job_id: id,
      updated_at:
        existing && existing.updated_at > updated
          ? existing.updated_at
          : updated,
      reconcile: payload.reconcile ?? payload.summary?.reconcile ?? null,
    };
    // A stale Git running status must never revive a Worker-completed run.
    if (terminal(job.status) && !terminal(r.status)) continue;
    await env.DB.batch([
      saveRun(env.DB, r),
      env.DB.prepare(
        `UPDATE jobs SET status=?, updated_at=? WHERE job_id=? AND (updated_at<=? OR status='queued')`,
      ).bind(r.status, r.updated_at, id, r.updated_at),
      ...(terminal(r.status)
        ? [
            env.DB.prepare(
              "DELETE FROM job_live WHERE job_id=? AND EXISTS (SELECT 1 FROM jobs WHERE job_id=? AND status IN ('done','failed','cancelled'))",
            ).bind(id, id),
          ]
        : []),
    ]);
    runs++;
  }
  clearStrategyCache();
  return { ok: true, jobs, runs };
}
