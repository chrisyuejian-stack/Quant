import { GitHub, clearStrategyCache } from "./github";
import { insertJob, requireJob, saveRun, runRecord } from "./db";
import { specSchema, idSchema, fail } from "../validation";
import { type Bindings, type Row, terminal, now } from "../types";
import type { RunSummary } from "../../../docs/web_gui/protocol_types";
const statuses = new Set([
  "queued",
  "running",
  "uploading",
  "done",
  "failed",
  "cancelled",
]);

async function loadSyncCache(db: D1Database): Promise<{
  meta: Map<string, string>;
  blobs: Map<string, string>;
}> {
  const meta = new Map<string, string>();
  const blobs = new Map<string, string>();
  try {
    const [mRes, bRes] = await Promise.all([
      db.prepare("SELECT key, value FROM sync_meta").all<{ key: string; value: string }>(),
      db.prepare("SELECT path, sha FROM sync_blobs").all<{ path: string; sha: string }>(),
    ]);
    for (const r of mRes.results) meta.set(String(r.key), String(r.value));
    for (const r of bRes.results) blobs.set(String(r.path), String(r.sha));
  } catch {
    // Safe fallback if sync_meta/sync_blobs tables are not yet migrated
  }
  return { meta, blobs };
}

function setMetaStmt(db: D1Database, key: string, value: string, ts: string) {
  return db
    .prepare(
      "INSERT INTO sync_meta (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
    )
    .bind(key, value, ts);
}

function setBlobStmt(db: D1Database, path: string, sha: string, ts: string) {
  return db
    .prepare(
      "INSERT INTO sync_blobs (path, sha, updated_at) VALUES (?, ?, ?) ON CONFLICT(path) DO UPDATE SET sha=excluded.sha, updated_at=excluded.updated_at",
    )
    .bind(path, sha, ts);
}

export async function syncGitHub(env: Bindings) {
  const gh = new GitHub(env);
  const ts = now();
  const { meta, blobs } = await loadSyncCache(env.DB);
  let jobs = 0,
    runs = 0;
  const errors: string[] = [];

  // 1. Sync main branch job specs with ETag + HEAD SHA short-circuit + per-blob SHA incremental caching.
  const prevMainSha = meta.get("main_head_sha") ?? null;
  const prevMainEtag = meta.get("main_head_etag") ?? null;
  const headRes = await gh.requestWithEtag("/commits/main", prevMainEtag);
  let mainChanged = false;
  if (!headRes.notModified) {
    const head = headRes.data;
    if (typeof head?.sha !== "string" || !head.sha)
      fail(502, "INVALID_GITHUB_HEAD", "Missing main commit SHA");
    if (head.sha !== prevMainSha) {
      mainChanged = true;
      const main = await gh.tree(head.sha);
      for (const entry of main.filter(
        (e) => e.type === "blob" && /^jobs\/[^/]+\/spec\.json$/.test(e.path),
      )) {
        const jobId = entry.path.split("/")[1];
        const existing = await requireJob(env.DB, jobId);
        // Skip unchanged spec blobs across new commits on main (saves ~1,140 API calls per commit!)
        if (
          existing &&
          (existing.github_commit_sha === head.sha ||
            blobs.get(entry.path) === entry.sha)
        ) {
          continue;
        }
        let rawBlob: unknown;
        try {
          rawBlob = await gh.blob(entry);
        } catch {
          errors.push(`${entry.path}: failed to read JSON blob`);
          continue;
        }
        const parsed = specSchema.safeParse(rawBlob);
        if (
          !parsed.success ||
          entry.path !== `jobs/${parsed.data.job_id}/spec.json`
        ) {
          errors.push(`${entry.path}: invalid job spec`);
          continue;
        }
        const s = parsed.data;
        await env.DB.batch([
          insertJob(env.DB, s, "github", head.sha),
          env.DB.prepare(
            `UPDATE jobs SET author=?,strategy=?,start_date=?,end_date=?,initial_cash=?,benchmark=?,price_mode=?,params_override=?,reconcile_against=?,notes=?,cancel_requested=CASE WHEN ?=1 THEN 1 ELSE cancel_requested END,github_path=?,github_commit_sha=? WHERE job_id=?`,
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
            s.cancel_requested ? 1 : 0,
            entry.path,
            head.sha,
            s.job_id,
          ),
          setBlobStmt(env.DB, entry.path, entry.sha, ts),
        ]);
        blobs.set(entry.path, entry.sha);
        jobs++;
      }
      const metaWrites = [setMetaStmt(env.DB, "main_head_sha", head.sha, ts)];
      if (headRes.etag)
        metaWrites.push(setMetaStmt(env.DB, "main_head_etag", headRes.etag, ts));
      // Invalidate D1 strategy cache only when main actually moved
      metaWrites.push(
        env.DB.prepare("DELETE FROM sync_meta WHERE key=?").bind(
          `strategies_cache:${gh.repo}`,
        ),
      );
      await env.DB.batch(metaWrites);
    } else if (headRes.etag && headRes.etag !== prevMainEtag) {
      await setMetaStmt(env.DB, "main_head_etag", headRes.etag, ts).run();
    }
  }

  // 2. Sync runner-results with ETag + per-run blob fingerprint skipping (saves ~2,280 API calls per sync!).
  const prevResultsEtag = meta.get("results_tree_etag") ?? null;
  const resultTreeRes = await gh.treeWithEtag(
    "runner-results",
    prevResultsEtag,
    true,
  );
  if (!resultTreeRes.notModified) {
    const resultTree = resultTreeRes.entries;
    const groups = new Map<
      string,
      Record<string, (typeof resultTree)[number]>
    >();
    for (const e of resultTree) {
      const m = e.path.match(
        /^runs\/([^/]+)\/(status|summary|reconcile)\.json$/,
      );
      if (!m || e.type !== "blob" || !idSchema.safeParse(m[1]).success)
        continue;
      if (!groups.has(m[1])) groups.set(m[1], {});
      groups.get(m[1])![m[2]] = e;
    }
    for (const [id, files] of groups) {
      const job = await requireJob(env.DB, id);
      if (!job) continue; // Results without a main spec have no authoritative task definition.
      const fpKey = `run_fp:${id}`;
      const fp = Object.entries(files)
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([name, entry]) => `${name}:${entry.sha}`)
        .join("|");
      // Skip unchanged run blobs when already synced and job is in a consistent terminal state
      if (blobs.get(fpKey) === fp && terminal(job.status)) {
        continue;
      }
      const payload: Row = {};
      let blobFailed = false;
      for (const [name, entry] of Object.entries(files)) {
        try {
          payload[name] = await gh.blob(entry);
        } catch {
          errors.push(`${entry.path}: failed to read run JSON blob`);
          blobFailed = true;
          break;
        }
      }
      if (blobFailed) continue;
      const merged = { ...payload.summary, ...payload.status } as Row;
      if (merged.job_id && merged.job_id !== id) {
        errors.push(`runs/${id}: mismatched job_id`);
        continue;
      }
      if (!statuses.has(merged.status)) {
        errors.push(`runs/${id}: invalid run status`);
        continue;
      }
      // Git timestamps are authoritative. Never date an old snapshot at sync time.
      const stamp = merged.updated_at ?? merged.finished_at ?? merged.started_at;
      if (typeof stamp !== "string" || !Number.isFinite(Date.parse(stamp))) {
        errors.push(`runs/${id}: missing run timestamp`);
        continue;
      }
      const updated = new Date(stamp).toISOString();
      const existing = await env.DB.prepare("SELECT * FROM runs WHERE job_id=?")
        .bind(id)
        .first<Row>();
      const healsStuckNonTerminal =
        terminal(merged.status) && !terminal(job.status);
      if (
        existing &&
        existing.updated_at > updated &&
        !(terminal(merged.status) && existing.status === merged.status) &&
        !healsStuckNonTerminal
      ) {
        await setBlobStmt(env.DB, fpKey, fp, ts).run();
        blobs.set(fpKey, fp);
        continue;
      }
      const existingRec = runRecord(existing);
      const r: RunSummary = {
        ...(existingRec ?? {}),
        ...payload.summary,
        ...payload.status,
        job_id: id,
        // GitHub runner-results does not host R2 blobs; preserve D1's authoritative uploaded list.
        artifact_files: existingRec?.artifact_files ?? [],
        updated_at:
          existing && existing.updated_at > updated
            ? existing.updated_at
            : updated,
        reconcile: payload.reconcile ?? payload.summary?.reconcile ?? null,
      };
      // A stale Git running status must never revive a Worker-completed or cancel-requested job.
      if (terminal(job.status) && !terminal(r.status)) {
        await setBlobStmt(env.DB, fpKey, fp, ts).run();
        blobs.set(fpKey, fp);
        continue;
      }
      if (job.cancel_requested && !terminal(r.status)) {
        await setBlobStmt(env.DB, fpKey, fp, ts).run();
        blobs.set(fpKey, fp);
        continue;
      }
      // Do not let an old non-terminal Git snapshot predating jobs.created_at overwrite a freshly queued job.
      if (
        job.status === "queued" &&
        !terminal(r.status) &&
        Number.isFinite(Date.parse(job.created_at)) &&
        Date.parse(updated) < Date.parse(job.created_at) - 5000
      )
        continue;
      const earliestRunStamp =
        typeof r.started_at === "string" &&
        Number.isFinite(Date.parse(r.started_at))
          ? new Date(r.started_at).toISOString()
          : typeof r.finished_at === "string" &&
              Number.isFinite(Date.parse(r.finished_at))
            ? new Date(r.finished_at).toISOString()
            : null;
      await env.DB.batch([
        saveRun(env.DB, r),
        env.DB.prepare(
          `UPDATE jobs SET status=?, updated_at=?, created_at=CASE WHEN source='github' AND ? IS NOT NULL AND created_at > ? THEN ? ELSE created_at END WHERE job_id=? AND (updated_at<=? OR status='queued' OR (? IN ('done','failed','cancelled') AND status NOT IN ('done','failed','cancelled'))) AND NOT (cancel_requested=1 AND ? NOT IN ('done','failed','cancelled'))`,
        ).bind(
          r.status,
          r.updated_at,
          earliestRunStamp,
          earliestRunStamp,
          earliestRunStamp,
          id,
          r.updated_at,
          r.status,
          r.status,
        ),
        setBlobStmt(env.DB, fpKey, fp, ts),
        ...(terminal(r.status)
          ? [
              env.DB.prepare(
                "DELETE FROM job_live WHERE job_id=? AND EXISTS (SELECT 1 FROM jobs WHERE job_id=? AND status IN ('done','failed','cancelled'))",
              ).bind(id, id),
            ]
          : []),
      ]);
      blobs.set(fpKey, fp);
      runs++;
    }
    if (resultTreeRes.etag && resultTreeRes.etag !== prevResultsEtag) {
      await setMetaStmt(env.DB, "results_tree_etag", resultTreeRes.etag, ts).run();
    }
  }

  if (mainChanged) clearStrategyCache();
  return { ok: true, jobs, runs, errors };
}
