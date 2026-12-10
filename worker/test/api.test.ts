import { env } from "cloudflare:workers";
import {
  createExecutionContext,
  waitOnExecutionContext,
} from "cloudflare:test";
import { describe, it, expect, vi } from "vitest";
import worker, { app } from "../src/index";
import { insertJob, detail } from "../src/services/db";
import { syncGitHub } from "../src/services/sync";
import { specSchema } from "../src/validation";
const spec = {
  job_id: "job_001",
  author: "GPT",
  strategy: "track1_live/strategy/adaptive_satellite_v2.19.py",
  start_date: "2023-01-03",
  end_date: "2026-08-14",
  initial_cash: 100000,
  params_override: {},
  notes: "测试",
};
async function seed(jobId = spec.job_id, overrides: Record<string, unknown> = {}) {
  await insertJob(
    env.DB,
    specSchema.parse({ ...spec, ...overrides, job_id: jobId }),
    "github",
  ).run();
}
function req(
  path: string,
  method = "GET",
  value?: unknown,
  auth = false,
  extra: Record<string, string> = {},
) {
  return app.request(
    "https://quant.test/api" + path,
    {
      method,
      headers: {
        ...(auth ? { Authorization: `Bearer ${env.RUNNER_TOKEN}` } : {}),
        ...(value === undefined ? {} : { "Content-Type": "application/json" }),
        ...extra,
      },
      body: value === undefined ? undefined : JSON.stringify(value),
    },
    env,
    createExecutionContext(),
  );
}
async function claim(jobId = spec.job_id) {
  return req(
    `/runner/jobs/${jobId}/claim`,
    "POST",
    {
      runner_id: "mac",
      host: "mac",
      pid: 42,
      code_sha: "abc",
      spec: { ...spec, job_id: jobId },
    },
    true,
  );
}
const snapshot = {
  seq: 1,
  current_date: "2023-01-03",
  days_done: 1,
  total_days: 10,
  progress_pct: 10,
  strategy_ret_pct: 2,
  benchmark_ret_pct: 1,
  max_dd_pct: -1,
  trade_count: 1,
  error_count: 0,
  curve_point: ["2023-01-03", 2, 1, -1],
  log_lines: ["hello"],
};
const json = (response: Response) => response.json<any>();
function mockGit(files: Record<string, Record<string, unknown>>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const path = new URL(
      typeof input === "string"
        ? input
        : input instanceof URL
          ? input.href
          : input.url,
    ).pathname;
    if (path.endsWith("/commits/main")) return Response.json({ sha: "main" });
    const branch = path.match(/\/git\/trees\/([^/]+)$/)?.[1];
    if (branch) {
      const entries = files[branch];
      return Response.json(
        entries
          ? {
              tree: Object.keys(entries).map((p, i) => ({
                path: p,
                sha: branch + "_" + i,
                type: "blob",
              })),
              truncated: false,
            }
          : { message: "Not found" },
        { status: entries ? 200 : 404 },
      );
    }
    const blob = path.match(/\/git\/blobs\/([^/]+)$/)?.[1];
    if (blob) {
      const [b, index] = blob.split("_");
      const value = Object.values(files[b])[Number(index)];
      return Response.json({
        encoding: "base64",
        content: btoa(
          Array.from(new TextEncoder().encode(JSON.stringify(value)), (b) =>
            String.fromCharCode(b),
          ).join(""),
        ),
      });
    }
    throw new Error("Unexpected GitHub request " + path);
  });
}
describe("authentication and validation", () => {
  it("rejects every runner route without correct bearer", async () => {
    for (const [path, method] of [
      ["/runner/heartbeat", "POST"],
      ["/runner/jobs/job_001/claim", "POST"],
      ["/runner/jobs/job_001/progress", "POST"],
      ["/runner/jobs/job_001/artifacts/log.txt", "PUT"],
      ["/runner/jobs/job_001/complete", "POST"],
      ["/runner/commands/1/ack", "POST"],
    ])
      expect((await req(path, method, {})).status).toBe(401);
    expect(
      (
        await req("/runner/heartbeat", "POST", {}, false, {
          Authorization: "Bearer wrong",
        })
      ).status,
    ).toBe(401);
  });
  it("enforces fail-closed ACCESS_ENFORCE JWT, optional ACCESS_EMAIL, and browser same origin", async () => {
    for (const [path, method] of [
      ["/overview", "GET"],
      ["/jobs", "GET"],
      ["/jobs", "POST"],
      ["/jobs/job_001/cancel", "POST"],
      ["/jobs/job_001/artifacts/log.txt", "GET"],
    ] as const) {
      const noJwt = await app.request(
        "https://quant.test/api" + path,
        { method },
        { ...env, ACCESS_ENFORCE: "1" },
        createExecutionContext(),
      );
      expect(noJwt.status).toBe(401);
      expect((await json(noJwt)).error.code).toBe("ACCESS_REQUIRED");
    }
    const badJwt = await app.request(
      "https://quant.test/api/overview",
      { headers: { "Cf-Access-Jwt-Assertion": "not-a-jwt" } },
      { ...env, ACCESS_ENFORCE: "1" },
      createExecutionContext(),
    );
    expect(badJwt.status).toBe(401);
    const okJwt = await app.request(
      "https://quant.test/api/overview",
      { headers: { "Cf-Access-Jwt-Assertion": "hdr.payload.sig" } },
      { ...env, ACCESS_ENFORCE: "1" },
      createExecutionContext(),
    );
    expect(okJwt.status).toBe(200);

    const r = await app.request(
      "https://quant.test/api/jobs",
      {},
      { ...env, ACCESS_EMAIL: "chen@example.test" },
      createExecutionContext(),
    );
    expect(r.status).toBe(401);
    expect(
      (
        await req("/sync", "POST", undefined, false, {
          Origin: "https://evil.test",
        })
      ).status,
    ).toBe(401);
  });
  it("returns JSON errors for invalid specs and missing endpoints", async () => {
    expect(
      (await req("/jobs", "POST", { ...spec, job_id: "../escape" })).status,
    ).toBe(400);
    expect(
      (await req("/jobs", "POST", { ...spec, start_date: "2027-01-01" }))
        .status,
    ).toBe(400);
    expect((await req("/jobs?limit=-1")).status).toBe(400);
    const r = await req("/missing");
    expect(r.status).toBe(404);
    expect((await json(r)).error.code).toBe("NOT_FOUND");
  });
});
describe("GitHub-first creation", () => {
  it("commits spec on main before D1 insert, preserving UTF-8", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (_input, init) => {
      expect(await detail(env.DB, spec.job_id)).toBeNull();
      const b = JSON.parse(init!.body as string);
      expect(b.branch).toBe("main");
      expect(b.sha).toBeUndefined();
      expect(
        new TextDecoder().decode(
          Uint8Array.from(atob(b.content), (c) => c.charCodeAt(0)),
        ),
      ).toContain("测试");
      return Response.json({ commit: { sha: "commit-sha" } }, { status: 201 });
    });
    const response = await req("/jobs", "POST", spec);
    expect(response.status).toBe(201);
    expect((await json(response)).github_commit_sha).toBe("commit-sha");
    expect((await detail(env.DB, spec.job_id))?.job.source).toBe("gui");
  });
  it.each([403, 409, 422, 500])(
    "does not write D1 when GitHub returns %s",
    async (status) => {
      vi.spyOn(globalThis, "fetch").mockResolvedValue(
        Response.json({ message: "failure" }, { status }),
      );
      expect((await req("/jobs", "POST", spec)).status).toBe(
        [409, 422].includes(status) ? 409 : 502,
      );
      expect(await detail(env.DB, spec.job_id)).toBeNull();
    },
  );
  it("retains the committed spec on a D1 failure and recovers via sync", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      Response.json({ commit: { sha: "committed" } }),
    );
    await env.DB.exec(
      "CREATE TRIGGER reject_jobs BEFORE INSERT ON jobs BEGIN SELECT RAISE(ABORT, 'simulated outage'); END;",
    );
    const r = await req("/jobs", "POST", spec);
    expect(r.status).toBe(503);
    expect((await json(r)).error.code).toBe("JOB_MIRROR_PENDING");
    expect(await detail(env.DB, spec.job_id)).toBeNull();
    await env.DB.exec("DROP TRIGGER reject_jobs");
    vi.restoreAllMocks();
    mockGit({ main: { "jobs/job_001/spec.json": spec } });
    await syncGitHub(env);
    expect(await detail(env.DB, spec.job_id)).not.toBeNull();
  });
  it("rejects duplicate jobs locally and generates optional job_id", async () => {
    await seed();
    const spy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(Response.json({ commit: { sha: "new" } }));
    expect((await req("/jobs", "POST", spec)).status).toBe(409);
    expect(spy).not.toHaveBeenCalled();
    const { job_id, ...withoutId } = spec;
    expect((await req("/jobs", "POST", withoutId)).status).toBe(201);
  });
});
describe("runner lifecycle", () => {
  it("heartbeats, claims, reports, uploads, completes and streams artifacts", async () => {
    let response = await req(
      "/runner/heartbeat",
      "POST",
      {
        runner_id: "mac",
        status: "idle",
        hostname: "mac",
        data_summary: { days: 100, data_dir: "/Users/chen/jqsim/data" },
      },
      true,
    );
    expect(response.status).toBe(200);
    expect((await json(response)).commands).toEqual([]);
    expect((await claim()).status).toBe(200); // missing mirror is filled from supplied Git spec
    expect((await claim()).status).toBe(200);
    expect(
      (await req("/runner/jobs/job_001/progress", "POST", snapshot, true))
        .status,
    ).toBe(200);
    expect((await json(await req("/jobs/job_001/live"))).live_curve).toEqual([
      snapshot.curve_point,
    ]);
    expect((await req("/jobs/job_001/live?since_seq=1")).status).toBe(204);
    const upload = await app.request(
      "https://quant.test/api/runner/jobs/job_001/artifacts/log.txt",
      {
        method: "PUT",
        headers: {
          Authorization: `Bearer ${env.RUNNER_TOKEN}`,
          "Content-Type": "text/html",
        },
        body: "完整日志",
      },
      env,
      createExecutionContext(),
    );
    expect(upload.status).toBe(200);
    const uploadingDetail = await detail(env.DB, "job_001");
    expect(uploadingDetail?.job.status).toBe("uploading");
    expect(uploadingDetail?.run?.status).toBe("uploading");
    expect(uploadingDetail?.run?.artifact_files).toEqual(["log.txt"]);
    expect(
      (
        await req(
          "/runner/jobs/job_001/complete",
          "POST",
          {
            status: "done",
            summary: { total_return_pct: 85.74, final_value: 185740 },
            artifact_files: ["log.txt"],
          },
          true,
        )
      ).status,
    ).toBe(200);
    const d = await json(await req("/jobs/job_001"));
    expect(d.job.status).toBe("done");
    expect(d.run.total_return_pct).toBe(85.74);
    expect(d.run.final_value).toBe(185740);
    expect(d.live).toBeNull();
    const artifact = await req("/jobs/job_001/artifacts/log.txt");
    expect(await artifact.text()).toBe("完整日志");
    expect(artifact.headers.get("Content-Type")).toContain("text/plain");
    expect(artifact.headers.get("Cache-Control")).toContain("max-age=300");
    expect(
      (
        await req(
          "/runner/jobs/job_001/progress",
          "POST",
          { ...snapshot, seq: 10 },
          true,
        )
      ).status,
    ).toBe(200);
    expect((await detail(env.DB, "job_001"))?.live).toBeNull();
    expect(
      (
        await req(
          "/runner/jobs/job_001/complete",
          "POST",
          { status: "done" },
          true,
        )
      ).status,
    ).toBe(200);
    const overview = await json(await req("/overview"));
    expect(overview.runner.online).toBe(true);
    expect(overview.runner.data_summary_json).toBeUndefined();
    expect(overview.runner.data_summary).toEqual({ days: 100 });
    expect(overview.stats.done).toBe(1);
  });
  it("ignores duplicate/old progress; retains only last 80 log lines", async () => {
    await claim();
    await req("/runner/jobs/job_001/progress", "POST", snapshot, true);
    await req(
      "/runner/jobs/job_001/progress",
      "POST",
      {
        ...snapshot,
        seq: 2,
        log_lines: Array.from({ length: 80 }, (_, i) => String(i)),
      },
      true,
    );
    await req(
      "/runner/jobs/job_001/progress",
      "POST",
      { ...snapshot, seq: 1 },
      true,
    );
    const live = (await detail(env.DB, "job_001"))!.live!;
    expect(live.seq).toBe(2);
    expect(live.live_curve).toHaveLength(2);
    expect(live.log_tail.split("\n")).toHaveLength(80);
    expect(live.log_tail).not.toContain("hello");
  });
  it("prevents a different process claiming an existing run", async () => {
    await claim();
    expect(
      (
        await req(
          "/runner/jobs/job_001/claim",
          "POST",
          { runner_id: "other", host: "other", pid: 43, code_sha: "abc", spec },
          true,
        )
      ).status,
    ).toBe(409);
  });
  it("delivers cancellation once, acknowledges idempotently, prevents queued claim", async () => {
    // Cancellation may mirror to GitHub; this lifecycle test must remain offline.
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({message:"Not found"}, {status:404}));
    await seed();
    await req("/jobs/job_001/cancel", "POST");
    await req("/jobs/job_001/cancel", "POST");
    let hb = await json(
      await req(
        "/runner/heartbeat",
        "POST",
        { runner_id: "mac", status: "idle" },
        true,
      ),
    );
    expect(hb.commands).toHaveLength(1);
    expect((await json(await claim())).cancel_requested).toBe(true);
    expect((await detail(env.DB, "job_001"))!.job.status).toBe("queued");
    const cmd = hb.commands[0].id;
    expect(
      (await req(`/runner/commands/${cmd}/ack`, "POST", {}, true)).status,
    ).toBe(200);
    expect(
      (await req(`/runner/commands/${cmd}/ack`, "POST", {}, true)).status,
    ).toBe(200);
    hb = await json(
      await req(
        "/runner/heartbeat",
        "POST",
        { runner_id: "mac", status: "idle" },
        true,
      ),
    );
    expect(hb.commands).toHaveLength(0);
    expect(
      (
        await req(
          "/runner/jobs/job_001/complete",
          "POST",
          { status: "cancelled" },
          true,
        )
      ).status,
    ).toBe(200);
  });
  it("returns running cancellation through progress", async () => {
    // Cancellation may mirror to GitHub; this lifecycle test must remain offline.
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({message:"Not found"}, {status:404}));
    await claim();
    await req("/jobs/job_001/cancel", "POST");
    expect(
      (
        await json(
          await req("/runner/jobs/job_001/progress", "POST", snapshot, true),
        )
      ).cancel_requested,
    ).toBe(true);
    expect(
      (
        await req(
          "/runner/jobs/job_001/complete",
          "POST",
          { status: "cancelled" },
          true,
        )
      ).status,
    ).toBe(200);
  });
  it.each([
    "secret.json",
    "..%2Fcurve.json",
    "%2e%2e%5ccurve.json",
    "curve.json%00",
  ])("rejects unlisted artifact %s for read and write", async (name) => {
    await claim();
    expect((await req(`/jobs/job_001/artifacts/${name}`)).status).toBe(400);
    expect(
      (await req(`/runner/jobs/job_001/artifacts/${name}`, "PUT", {}, true))
        .status,
    ).toBe(400);
    expect((await env.ARTIFACTS_BUCKET.list()).objects).toHaveLength(0);
  });
});
describe("GitHub synchronization", () => {
  it("mirrors specs and terminal run results without writing GitHub", async () => {
    const spy = mockGit({
      main: { "jobs/job_001/spec.json": spec },
      "runner-results": {
        "runs/job_001/status.json": {
          job_id: "job_001",
          status: "done",
          updated_at: "2026-12-01T00:00:00Z",
        },
        "runs/job_001/summary.json": { total_return_pct: 85.74 },
        "runs/job_001/reconcile.json": { signals: { ok: true } },
      },
    });
    expect(await syncGitHub(env)).toMatchObject({ jobs: 1, runs: 1 });
    const d = await detail(env.DB, "job_001");
    expect(d?.job.status).toBe("done");
    expect(d?.run?.total_return_pct).toBe(85.74);
    expect(d?.run?.reconcile?.signals).toEqual({ ok: true });
    const callsBeforeSecond = spy.mock.calls.length;
    expect(await syncGitHub(env)).toMatchObject({ jobs: 0, runs: 0 });
    const secondCalls = spy.mock.calls
      .slice(callsBeforeSecond)
      .map(([input]) => new URL(String(input)).pathname);
    // Second sync must NOT re-fetch main tree or ANY unchanged spec/run blobs!
    expect(secondCalls.some((p) => p.includes("/git/blobs/"))).toBe(false);
    expect(secondCalls.some((p) => p.includes("/git/trees/main"))).toBe(false);
    expect(spy.mock.calls.every(([, init]) => !init?.method)).toBe(true);
  });
  it("skips unchanged spec blobs across new main commits and honors ETag 304 (5000 req/hr guard)", async () => {
    const spec2 = { ...spec, job_id: "job_002" };
    let mainSha = "main_v1";
    let mainEntries: Record<string, { sha: string; val: unknown }> = {
      "jobs/job_001/spec.json": { sha: "spec1_sha", val: spec },
    };
    let resEtag = '"res-etag-1"';
    const blobFetches: string[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = new URL(typeof input === "string" ? input : String(input));
      const path = url.pathname;
      const inm = (init?.headers as Record<string, string> | undefined)?.["If-None-Match"];
      if (path.endsWith("/commits/main")) {
        const etag = `"${mainSha}"`;
        if (inm === etag) return new Response(null, { status: 304, headers: { etag } });
        return Response.json({ sha: mainSha }, { headers: { etag } });
      }
      if (path.endsWith(`/git/trees/${mainSha}`)) {
        return Response.json({
          tree: Object.entries(mainEntries).map(([p, v]) => ({ path: p, sha: v.sha, type: "blob" })),
          truncated: false,
        });
      }
      if (path.endsWith("/git/trees/runner-results")) {
        if (inm === resEtag) return new Response(null, { status: 304, headers: { etag: resEtag } });
        return Response.json({ tree: [], truncated: false }, { headers: { etag: resEtag } });
      }
      const b = path.match(/\/git\/blobs\/([^/]+)$/)?.[1];
      if (b) {
        blobFetches.push(b);
        const hit = Object.values(mainEntries).find((x) => x.sha === b);
        const raw = JSON.stringify(hit?.val ?? {});
        return Response.json({
          encoding: "base64",
          content: btoa(Array.from(new TextEncoder().encode(raw), (c) => String.fromCharCode(c)).join("")),
        });
      }
      throw new Error("Unexpected path " + path);
    });

    expect(await syncGitHub(env)).toMatchObject({ jobs: 1, runs: 0 });
    expect(blobFetches).toEqual(["spec1_sha"]);

    // Idle sync: both main and runner-results return 304 -> ZERO blob fetches!
    blobFetches.length = 0;
    expect(await syncGitHub(env)).toMatchObject({ jobs: 0, runs: 0 });
    expect(blobFetches).toEqual([]);

    // New commit adds job_002 while job_001 keeps spec1_sha -> ONLY spec2_sha is fetched!
    mainSha = "main_v2";
    mainEntries["jobs/job_002/spec.json"] = { sha: "spec2_sha", val: spec2 };
    expect(await syncGitHub(env)).toMatchObject({ jobs: 1, runs: 0 });
    expect(blobFetches).toEqual(["spec2_sha"]);
  });
  it("does not regress a newer completed run from stale Git status", async () => {
    await claim();
    await req(
      "/runner/jobs/job_001/complete",
      "POST",
      { status: "done", summary: { total_return_pct: 5 } },
      true,
    );
    mockGit({
      main: { "jobs/job_001/spec.json": spec },
      "runner-results": {
        "runs/job_001/status.json": {
          status: "running",
          updated_at: "2020-01-01T00:00:00Z",
        },
      },
    });
    await syncGitHub(env);
    expect((await detail(env.DB, "job_001"))?.job.status).toBe("done");
    expect((await detail(env.DB, "job_001"))?.run?.total_return_pct).toBe(5);
  });
  it("imports authoritative Git metrics for the same completed run despite second-resolution timestamps", async () => {
    await claim();
    await req(
      "/runner/jobs/job_001/complete",
      "POST",
      { status: "done", summary: { total_return_pct: 5 } },
      true,
    );
    const before = (await detail(env.DB, "job_001"))!.run!;
    mockGit({
      main: { "jobs/job_001/spec.json": spec },
      "runner-results": {
        "runs/job_001/status.json": {
          status: "done",
          updated_at: "2020-01-01T00:00:00Z",
        },
        "runs/job_001/summary.json": { total_return_pct: 6 },
      },
    });
    await syncGitHub(env);
    const after = (await detail(env.DB, "job_001"))!;
    expect(after.run?.total_return_pct).toBe(6);
    expect(after.run?.updated_at).toBe(before.updated_at);
    expect(after.job.github_commit_sha).toBe("main");
  });
  it("allows missing results branch but rejects truncated trees", async () => {
    mockGit({ main: { "jobs/job_001/spec.json": spec } });
    expect((await syncGitHub(env)).jobs).toBe(1);
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) =>
      String(input).includes("/commits/")
        ? Response.json({ sha: "main" })
        : Response.json({ tree: [], truncated: true }),
    );
    expect((await req("/sync", "POST")).status).toBe(502);
  });
  it("lists and caches strategy paths with baseline presets", async () => {
    const spy = mockGit({
      main: {
        "track1_live/strategy/adaptive_satellite_v2.19.py": {},
        "track2_research/test/strategy_a.py": {},
        "engine/backtester.py": {},
      },
    });
    let r = await json(await req("/strategies"));
    expect(r.strategies).toHaveLength(2);
    expect(r.presets).toHaveLength(3);
    expect(r.presets.map((p: any) => p.id)).toEqual([
      "v219_full",
      "bear_stress",
      "sim_period",
    ]);
    await req("/strategies");
    expect(spy).toHaveBeenCalledTimes(1);
  });
  it("continues syncing healthy jobs and runs when one spec is invalid, and protects cancel_requested/queued jobs (P1-4)", async () => {
    await seed("job_cancelled_q");
    await env.DB.prepare(
      "UPDATE jobs SET cancel_requested=1 WHERE job_id='job_cancelled_q'",
    ).run();

    mockGit({
      main: {
        "jobs/bad_job/spec.json": { job_id: "wrong_id", invalid: true },
        "jobs/job_001/spec.json": spec,
        "jobs/job_cancelled_q/spec.json": {
          ...spec,
          job_id: "job_cancelled_q",
          cancel_requested: true,
        },
      },
      "runner-results": {
        "runs/job_001/status.json": {
          job_id: "job_001",
          status: "done",
          updated_at: "2026-12-07T10:00:00Z",
        },
        "runs/job_001/summary.json": { total_return_pct: 8.07 },
        "runs/job_cancelled_q/status.json": {
          job_id: "job_cancelled_q",
          status: "running",
          updated_at: "2026-12-07T10:00:00Z",
        },
      },
    });
    const res = await syncGitHub(env);
    expect(res.ok).toBe(true);
    expect(res.errors.length).toBeGreaterThanOrEqual(1);
    expect(res.errors[0]).toContain("jobs/bad_job/spec.json");
    expect((await detail(env.DB, "job_001"))?.job.status).toBe("done");
    // cancel_requested job must NOT be revived to running by a non-terminal Git status
    expect((await detail(env.DB, "job_cancelled_q"))?.job.status).toBe(
      "queued",
    );
  });
  it("propagates cancel_requested=true to GitHub main spec.json with blob sha and derives author from Access email (P1-3, P1-7)", async () => {
    let putBody: any = null;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : (input as Request).url;
      if (url.includes("/contents/jobs/job_001/spec.json") && !init?.method) {
        const text = JSON.stringify(spec);
        return Response.json({
          sha: "blob-sha-123",
          encoding: "base64",
          content: btoa(
            Array.from(new TextEncoder().encode(text), (b) =>
              String.fromCharCode(b),
            ).join(""),
          ),
        });
      }
      if (
        url.includes("/contents/jobs/job_001/spec.json") &&
        init?.method === "PUT"
      ) {
        putBody = JSON.parse(init.body as string);
        return Response.json({ commit: { sha: "cancel-commit" } });
      }
      if (url.includes("/contents/jobs/") && init?.method === "PUT") {
        return Response.json({ commit: { sha: "create-commit" } }, { status: 201 });
      }
      return Response.json({}, { status: 404 });
    });

    const created = await json(
      await req(
        "/jobs",
        "POST",
        { ...spec, job_id: "job_access_author", author: "User" },
        false,
        { "Cf-Access-Authenticated-User-Email": "chenyuejian@example.com" },
      ),
    );
    expect(created.job.author).toBe("chenyuejian");

    await seed("job_001");
    const cancelRes = await json(await req("/jobs/job_001/cancel", "POST"));
    expect(cancelRes.cancel_requested).toBe(true);
    expect(cancelRes.github_updated).toBe(true);
    expect(putBody.sha).toBe("blob-sha-123");
    const decoded = JSON.parse(
      new TextDecoder().decode(
        Uint8Array.from(atob(putBody.content), (c) => c.charCodeAt(0)),
      ),
    );
    expect(decoded.cancel_requested).toBe(true);
  });
  it("runs the scheduled sync handler", async () => {
    mockGit({ main: { "jobs/job_001/spec.json": spec } });
    const ctx = createExecutionContext();
    worker.scheduled({} as ScheduledController, env, ctx);
    await waitOnExecutionContext(ctx);
    expect(await detail(env.DB, "job_001")).not.toBeNull();
  });
});
describe("comparison, filtering and webhook", () => {
  it("aligns different dates with nulls and reports differing params", async () => {
    await seed();
    await insertJob(
      env.DB,
      specSchema.parse({
        ...spec,
        job_id: "job_002",
        end_date: "2024-09-12",
        params_override: { threshold: 1 },
      }),
      "github",
    ).run();
    for (const [jobId, dates, values] of [
      ["job_001", ["2023-01-03", "2023-01-04"], [1, 2]],
      ["job_002", ["2023-01-04", "2023-01-05"], [3, 4]],
    ] as const)
      await env.ARTIFACTS_BUCKET.put(
        `runs/${jobId}/curve.json`,
        JSON.stringify({
          job_id: jobId,
          dates,
          strategy_ret: values,
          benchmark_ret: values,
        }),
      );
    const r = await json(await req("/compare?ids=job_001,job_002"));
    expect(r.dates).toHaveLength(3);
    expect(r.curves.job_002.strategy_ret).toEqual([null, 3, 4]);
    expect(r.params_diff[0].key).toBe("threshold");
    expect(r.spec_diff.map((d: any) => d.key)).toEqual(["end_date"]);
    expect((await req("/compare?ids=a,b,c,d,e")).status).toBe(400);
    const list = await json(await req("/jobs?author=GPT&q=job_001&limit=1"));
    expect(list.items).toHaveLength(1);
    expect(list.total).toBe(1);
  });
  it("fails closed on unsigned webhooks and accepts a signed ping", async () => {
    expect((await req("/webhook/github", "POST", {})).status).toBe(503);
    const bindings = { ...env, GITHUB_WEBHOOK_SECRET: "test-webhook-secret" },
      payload = JSON.stringify({ zen: "hello" });
    const key = await crypto.subtle.importKey(
      "raw",
      new TextEncoder().encode(bindings.GITHUB_WEBHOOK_SECRET),
      { name: "HMAC", hash: "SHA-256" },
      false,
      ["sign"],
    );
    const bytes = await crypto.subtle.sign(
      "HMAC",
      key,
      new TextEncoder().encode(payload),
    );
    const hex = Array.from(new Uint8Array(bytes), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join("");
    const headers = {
      "X-Hub-Signature-256": "sha256=" + hex,
      "X-GitHub-Event": "ping",
    };
    expect(
      (
        await app.request(
          "https://quant.test/api/webhook/github",
          { method: "POST", headers, body: payload },
          bindings,
          createExecutionContext(),
        )
      ).status,
    ).toBe(200);
    expect(
      (
        await app.request(
          "https://quant.test/api/webhook/github",
          { method: "POST", headers, body: payload + " " },
          bindings,
          createExecutionContext(),
        )
      ).status,
    ).toBe(401);
  });

  it("serves domestic and global reference index series and rejects unknown codes", async () => {
    const cat = await json(await req("/market/reference"));
    expect(cat.indices.length).toBeGreaterThanOrEqual(12);
    expect(cat.indices.some((x: any) => x.code === "CSI300" && x.group === "CN")).toBe(true);
    expect(cat.indices.some((x: any) => x.code === "SPX" && x.group === "GLOBAL")).toBe(true);

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : (input as Request).url;
      if (url.includes("web.ifzq.gtimg.cn")) {
        return Response.json({
          code: 0,
          data: {
            sh000300: {
              day: [
                ["2022-12-30", "3850", "3871.63", "3880", "3840", "100"],
                ["2023-01-03", "3870", "3887.90", "3895", "3860", "110"],
                ["2023-01-04", "3888", "3892.95", "3900", "3880", "120"],
                ["2023-01-05", "3910", "3968.58", "3975", "3905", "130"],
                ["2023-01-06", "3969", "3980.89", "3990", "3960", "140"],
              ],
            },
          },
        });
      }
      if (url.includes("finance.yahoo.com")) {
        return Response.json({
          chart: {
            result: [
              {
                meta: { gmtoffset: -18000 },
                timestamp: [1672410600, 1672756200, 1672842600, 1672929000, 1673015400],
                indicators: { quote: [{ close: [3839.5, 3824.14, 3852.97, 3808.1, 3895.08] }] },
              },
            ],
          },
        });
      }
      return Response.json({}, { status: 404 });
    });

    const cn = await json(await req("/market/reference?code=CSI300"));
    expect(cn.code).toBe("CSI300");
    expect(cn.points).toHaveLength(5);
    expect(cn.points[0]).toEqual(["2022-12-30", 3871.63]);

    const gl = await json(await req("/market/reference?code=SPX"));
    expect(gl.code).toBe("SPX");
    expect(gl.points).toHaveLength(5);
    expect(gl.points[0][1]).toBe(3839.5);

    expect((await req("/market/reference?code=UNKNOWN_IDX")).status).toBe(400);
  });

  it("discovers arbitrary Track 2 .py strategies with optional .meta.json sidecar and filters jobs by track", async () => {
    mockGit({
      main: {
        "track1_live/strategy/adaptive_satellite_v2.19.py": {},
        "track2_research/ideas/001_all_weather/all_weather_v1.py": {},
        "track2_research/ideas/001_all_weather/all_weather_v1.meta.json": {
          name: "全天候四象限 ETF 配置 v1",
          category: "asset_allocation",
          benchmark: "000300.XSHG",
          price_mode: "open",
          params: [
            { key: "bond_floor", label: "债券底仓", type: "float", default: 0.4 },
          ],
        },
        "track2_research/_template/idea_template.py": {},
        "track2_research/ideas/001_all_weather/test_helper.py": {},
      },
    });

    const stratRes = await json(await req("/strategies"));
    expect(stratRes.strategies).toHaveLength(2);
    const t1 = stratRes.strategies.find((s: any) => s.track === "track1");
    const t2 = stratRes.strategies.find((s: any) => s.track === "track2");
    expect(t1.path).toBe("track1_live/strategy/adaptive_satellite_v2.19.py");
    expect(t1.params.length).toBeGreaterThanOrEqual(4);
    expect(t2.path).toBe("track2_research/ideas/001_all_weather/all_weather_v1.py");
    expect(t2.idea_group).toBe("001_all_weather");
    expect(t2.label).toContain("全天候四象限 ETF 配置 v1");
    expect(t2.benchmark).toBe("000300.XSHG");
    expect(t2.params).toEqual([
      { key: "bond_floor", label: "债券底仓", type: "float", default: 0.4, placeholder: undefined, options: undefined },
    ]);

    // Submit a Track 2 job using non-'strategy*' filename and filter GET /api/jobs?track=track1|track2
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      Response.json({ commit: { sha: "commit_t2" } }),
    );
    await seed("job_t1");
    const createT2 = await req("/jobs", "POST", {
      strategy: "track2_research/ideas/001_all_weather/all_weather_v1.py",
      start_date: "2023-01-01",
      end_date: "2026-03-27",
      initial_cash: 100000,
      benchmark: "000300.XSHG",
      params_override: { bond_floor: 0.45 },
    });
    expect(createT2.status).toBe(201);

    // Reject underscore/template paths
    const rejectTpl = await req("/jobs", "POST", {
      strategy: "track2_research/_template/idea_template.py",
      start_date: "2023-01-01",
      end_date: "2026-03-27",
      initial_cash: 100000,
    });
    expect(rejectTpl.status).toBe(400);

    const onlyT1 = await json(await req("/jobs?track=track1"));
    expect(onlyT1.total).toBe(1);
    expect(onlyT1.items[0].job.job_id).toBe("job_t1");

    const onlyT2 = await json(await req("/jobs?track=track2"));
    expect(onlyT2.total).toBe(1);
    expect(onlyT2.items[0].job.strategy).toBe(
      "track2_research/ideas/001_all_weather/all_weather_v1.py",
    );
  });

  it("creates 1D/2D parameter plateau sweeps in one atomic GitHub commit and enforces grid limits", async () => {
    let createdTreeEntries: any[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : (input as Request).url;
      const method = (init?.method || "GET").toUpperCase();
      if (url.endsWith("/git/ref/heads/main") && method === "GET") {
        return Response.json({ object: { sha: "base_commit_sha" } });
      }
      if (url.endsWith("/git/commits/base_commit_sha") && method === "GET") {
        return Response.json({ tree: { sha: "base_tree_sha" } });
      }
      if (url.endsWith("/git/trees") && method === "POST") {
        const parsed = JSON.parse(String(init?.body || "{}"));
        createdTreeEntries = parsed.tree || [];
        return Response.json({ sha: "new_tree_sha" });
      }
      if (url.endsWith("/git/commits") && method === "POST") {
        return Response.json({ sha: "sweep_commit_sha" });
      }
      if (url.endsWith("/git/refs/heads/main") && method === "PATCH") {
        return Response.json({ object: { sha: "sweep_commit_sha" } });
      }
      return Response.json({}, { status: 404 });
    });

    // Reject duplicate X/Y keys
    const dup = await req("/sweeps", "POST", {
      strategy: "track1_live/strategy/adaptive_satellite_v2.19.py",
      start_date: "2023-01-03",
      end_date: "2026-08-14",
      initial_cash: 100000,
      axis_x: { key: "rebalance_days", values: [5, 10] },
      axis_y: { key: "rebalance_days", values: [15, 20] },
    });
    expect(dup.status).toBe(400);

    // Reject grid > 25 points (6 * 5 = 30)
    const tooBig = await req("/sweeps", "POST", {
      strategy: "track1_live/strategy/adaptive_satellite_v2.19.py",
      start_date: "2023-01-03",
      end_date: "2026-08-14",
      initial_cash: 100000,
      axis_x: { key: "rebalance_days", values: [1, 2, 3, 4, 5, 6] },
      axis_y: { key: "growth_min_score", values: [0, 0.01, 0.02, 0.03, 0.04] },
    });
    expect(tooBig.status).toBe(400);

    // Valid 2x3 = 6-point 2D sweep
    const res = await req("/sweeps", "POST", {
      strategy: "track1_live/strategy/adaptive_satellite_v2.19.py",
      start_date: "2023-01-03",
      end_date: "2026-08-14",
      initial_cash: 100000,
      benchmark: "000852.XSHG",
      sweep_name: "V219调仓与门槛高原",
      base_params: { conbond_fixed_weight: 0.15 },
      axis_x: { key: "rebalance_days", values: [5, 10, 15] },
      axis_y: { key: "growth_min_score", values: [0, 0.03] },
      notes: "稳健性检验",
    });
    expect(res.status).toBe(201);
    const body = await json(res);
    expect(body.count).toBe(6);
    expect(body.github_commit_sha).toBe("sweep_commit_sha");
    expect(body.job_ids).toHaveLength(6);
    expect(createdTreeEntries).toHaveLength(6);

    const listed = await json(await req(`/jobs?q=${encodeURIComponent(body.sweep_id)}`));
    expect(listed.total).toBe(6);
    const firstJob = listed.items[0].job;
    expect(firstJob.notes).toContain(`[SWEEP:${body.sweep_id}`);
    expect(firstJob.params_override.conbond_fixed_weight).toBe(0.15);
    expect([5, 10, 15]).toContain(firstJob.params_override.rebalance_days);
    expect([0, 0.03]).toContain(firstJob.params_override.growth_min_score);
  });

  it("returns queued pending_jobs in heartbeat, attaches post-done archival artifacts, and heals stuck uploading jobs on sync", async () => {
    await seed("job_fast_q");
    const hb = await json(
      await req("/runner/heartbeat", "POST", { runner_id: "mac-1", status: "idle" }, true),
    );
    expect(hb.ok).toBe(true);
    expect(hb.pending_jobs.some((j: any) => j.job_id === "job_fast_q")).toBe(true);

    // Claim -> upload UI JSON -> complete('done') -> upload archival CSV AFTER done
    const specObj = { ...spec, job_id: "job_fast_q" };
    expect(
      (await req("/runner/jobs/job_fast_q/claim", "POST", { runner_id: "mac-1", host: "mac", pid: 1, code_sha: "abc", spec: specObj }, true)).status,
    ).toBe(200);
    expect(
      (await req("/runner/jobs/job_fast_q/artifacts/curve.json", "PUT", { dates: [] }, true)).status,
    ).toBe(200);
    expect(
      (await req("/runner/jobs/job_fast_q/complete", "POST", { status: "done", summary: { job_id: "job_fast_q", total_return_pct: 5.5 }, artifact_files: ["curve.json"] }, true)).status,
    ).toBe(200);

    // Stage-2 background upload after job is already 'done'
    expect(
      (await req("/runner/jobs/job_fast_q/artifacts/position.csv", "PUT", "date,code\n", true)).status,
    ).toBe(200);
    const det = await json(await req("/jobs/job_fast_q"));
    expect(det.job.status).toBe("done");
    expect(det.run.artifact_files).toContain("curve.json");
    expect(det.run.artifact_files).toContain("position.csv");

    // Stuck 'uploading' job self-heals to 'done' during syncGitHub even when D1 updated_at is slightly newer
    await seed("job_stuck_up");
    const stuckSpec = { ...spec, job_id: "job_stuck_up" };
    await req("/runner/jobs/job_stuck_up/claim", "POST", { runner_id: "mac-1", host: "mac", pid: 2, code_sha: "abc", spec: stuckSpec }, true);
    await req("/runner/jobs/job_stuck_up/artifacts/positions.json", "PUT", { dates: [] }, true);
    const beforeHeal = await json(await req("/jobs/job_stuck_up"));
    expect(beforeHeal.job.status).toBe("uploading");

    mockGit({
      main: {
        "jobs/job_stuck_up/spec.json": stuckSpec,
      },
      "runner-results": {
        "runs/job_stuck_up/status.json": {
          job_id: "job_stuck_up",
          status: "done",
          updated_at: "2026-12-08T06:20:00.000Z",
          finished_at: "2026-12-08T06:20:00.000Z",
        },
        "runs/job_stuck_up/summary.json": {
          job_id: "job_stuck_up",
          total_return_pct: 34.6,
          max_drawdown_pct: -13.66,
        },
      },
    });
    const synced = await json(await req("/sync", "POST"));
    expect(synced.ok).toBe(true);
    const afterHeal = await json(await req("/jobs/job_stuck_up"));
    expect(afterHeal.job.status).toBe("done");
    expect(afterHeal.run.total_return_pct).toBe(34.6);
  });

  it("decompresses X-Upload-Encoding gzip artifacts, updates artifact_files atomically under concurrency, clears partial-upload warning, and allows same-host reclaim", async () => {
    await seed("job_gz_r2");
    const gzSpec = { ...spec, job_id: "job_gz_r2" };
    // First claim with pid 100
    expect(
      (await req("/runner/jobs/job_gz_r2/claim", "POST", { runner_id: "mac-1", host: "mac-mini", pid: 100, code_sha: "sha1", spec: gzSpec }, true)).status,
    ).toBe(200);
    // Same host reclaiming with new pid & code_sha succeeds (unlike different host -> 409)
    expect(
      (await req("/runner/jobs/job_gz_r2/claim", "POST", { runner_id: "mac-1", host: "mac-mini", pid: 200, code_sha: "sha2", spec: gzSpec }, true)).status,
    ).toBe(200);

    // Compress curve.json with gzip and upload via X-Upload-Encoding: gzip
    const curvePayload = JSON.stringify({ dates: ["2024-01-02"], strategy_pct: [1.23], padding: "x".repeat(2048) });
    const gzStream = new Blob([curvePayload]).stream().pipeThrough(new CompressionStream("gzip"));
    const gzBytes = await new Response(gzStream).arrayBuffer();
    const putGzRes = await worker.fetch(
      new Request("https://quant.chrisyuejian.app/api/runner/jobs/job_gz_r2/artifacts/curve.json", {
        method: "PUT",
        headers: {
          Authorization: `Bearer ${env.RUNNER_TOKEN}`,
          "Content-Type": "application/json; charset=utf-8",
          "X-Upload-Encoding": "gzip",
        },
        body: gzBytes,
      }),
      env,
      createExecutionContext(),
    );
    expect(putGzRes.status).toBe(200);

    // Download back from R2 via public route -> must be raw decompressed JSON!
    const getCurve = await req("/jobs/job_gz_r2/artifacts/curve.json");
    expect(getCurve.status).toBe(200);
    expect(await getCurve.text()).toBe(curvePayload);

    // Complete with partial upload warning (simulating missing positions/signals/transactions)
    expect(
      (
        await req(
          "/runner/jobs/job_gz_r2/complete",
          "POST",
          {
            status: "done",
            summary: { job_id: "job_gz_r2", total_return_pct: 12.3 },
            error: "部分图表产物上传失败（缺失: positions.json, signals.json, transactions.json）",
            artifact_files: ["curve.json"],
          },
          true,
        )
      ).status,
    ).toBe(200);

    // Upload remaining 3 UI JSONs + log.txt CONCURRENTLY -> atomic SQLite json_insert must retain all 5 files AND clear warning!
    const results = await Promise.all([
      req("/runner/jobs/job_gz_r2/artifacts/positions.json", "PUT", { dates: [] }, true),
      req("/runner/jobs/job_gz_r2/artifacts/signals.json", "PUT", { events: [] }, true),
      req("/runner/jobs/job_gz_r2/artifacts/transactions.json", "PUT", { rows: [] }, true),
      req("/runner/jobs/job_gz_r2/artifacts/log.txt", "PUT", "line1\nline2\n", true),
    ]);
    for (const r of results) expect(r.status).toBe(200);

    const det = await json(await req("/jobs/job_gz_r2"));
    expect(det.run.error).toBeNull();
    expect(det.run.artifact_files.sort()).toEqual([
      "curve.json",
      "log.txt",
      "positions.json",
      "signals.json",
      "transactions.json",
    ]);

    // Ground-truth R2 listing endpoint matches exactly
    const r2List = await json(await req("/runner/jobs/job_gz_r2/artifacts", "GET", undefined, true));
    expect(r2List.ok).toBe(true);
    expect(r2List.artifact_files.sort()).toEqual([
      "curve.json",
      "log.txt",
      "positions.json",
      "signals.json",
      "transactions.json",
    ]);

    // syncGitHub must NOT overwrite D1 artifact_files with summary.json's local list
    mockGit({
      main: { "jobs/job_gz_r2/spec.json": gzSpec },
      "runner-results": {
        "runs/job_gz_r2/status.json": {
          job_id: "job_gz_r2",
          status: "done",
          updated_at: "2026-12-09T00:00:00.000Z",
          finished_at: "2026-12-09T00:00:00.000Z",
        },
        "runs/job_gz_r2/summary.json": {
          job_id: "job_gz_r2",
          total_return_pct: 12.3,
          artifact_files: ["curve.json", "position.csv", "result.csv"],
        },
      },
    });
    await req("/sync", "POST");
    const afterSync = await json(await req("/jobs/job_gz_r2"));
    expect(afterSync.run.artifact_files.sort()).toEqual([
      "curve.json",
      "log.txt",
      "positions.json",
      "signals.json",
      "transactions.json",
    ]);
  });

  it("supports live_core, factory, and vault track partitions and limit up to 500", async () => {
    await seed("2026-12-09_trileg_v1_live", {
      strategy: "track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py",
    });
    await seed("2026-12-09_rf_w13_e1", {
      strategy: "track2_research/factory/track_e_v12.py",
    });
    await seed("2026-12-09_rf_vault_04_w11_e4", {
      strategy: "track2_research/factory/track_e_v10.py",
    });
    await seed("2026-12-08_t1_live", {
      strategy: "track1_live/strategy/adaptive_satellite_v2.19.py",
    });

    const liveCore = await json(await req("/jobs?track=live_core&limit=500"));
    expect(liveCore.items.map((x: any) => x.job.job_id).sort()).toEqual([
      "2026-12-08_t1_live",
      "2026-12-09_trileg_v1_live",
    ]);

    const factory = await json(await req("/jobs?track=factory&limit=500"));
    expect(factory.items.map((x: any) => x.job.job_id).sort()).toEqual([
      "2026-12-09_rf_vault_04_w11_e4",
      "2026-12-09_rf_w13_e1",
    ]);

    const vault = await json(await req("/jobs?track=vault&limit=500"));
    expect(vault.items.map((x: any) => x.job.job_id)).toEqual([
      "2026-12-09_rf_vault_04_w11_e4",
    ]);
  });

  it("manages live shadow paper-trading portfolios, heartbeat pending_paper_ids, runner snapshots, and live quotes", async () => {
    // 1. Create a paper portfolio via public GUI API -> automatically flags refresh_requested
    const createdRes = await req("/paper/portfolios", "POST", {
      portfolio_id: "paper_v121_agg_test",
      name: "TriLeg V1.2.1 Agg 实盘影子",
      strategy: "track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py",
      benchmark: "000300.XSHG",
      start_date: "2026-01-05",
      initial_cash: 250000,
      params: { w_core: 0.1, w_tsmom: 0.6, w_sector: 0.3 },
    });
    expect(createdRes.status).toBe(201);
    const created = await json(createdRes);
    expect(created.portfolio.portfolio_id).toBe("paper_v121_agg_test");
    expect(created.portfolio.status).toBe("active");

    // 2. Runner heartbeat surfaces pending_paper_ids immediately
    const hb1 = await json(
      await req("/runner/heartbeat", "POST", { runner_id: "mac-paper", status: "idle" }, true),
    );
    expect(hb1.pending_paper_ids).toContain("paper_v121_agg_test");

    // 3. Runner fetches active paper portfolio definitions
    const rList = await json(await req("/runner/paper/portfolios", "GET", undefined, true));
    expect(rList.ok).toBe(true);
    expect(rList.portfolios).toHaveLength(1);

    // 4. Runner uploads EOD snapshot (and auto-seeds a second portfolio directly)
    const snapRes = await req(
      "/runner/paper/portfolios/paper_v121_agg_test/snapshot",
      "POST",
      {
        strategy_version: "TriLeg_ETF_V1.2.1_Agg",
        last_trade_date: "2026-12-09",
        total_value: 274500.5,
        cash: 12500.5,
        total_return_pct: 9.8,
        benchmark_return_pct: 4.1,
        excess_return_pct: 5.48,
        daily_return_pct: 0.42,
        max_drawdown_pct: -2.85,
        sharpe_rf0: 2.15,
        sharpe_rf04: 1.48,
        max_single_wt_pct: 26.4,
        trade_count: 18,
        holdings: [
          {
            code: "518880.XSHG",
            name: "黄金ETF",
            shares: 12000,
            closeable_shares: 12000,
            avg_cost: 5.8,
            last_price: 6.04,
            market_value: 72480,
            weight_pct: 26.4,
            pnl: 2880,
            pnl_pct: 4.14,
            over_cap: false,
          },
        ],
        recent_trades: [
          {
            date: "2026-12-08",
            time: "09:30:00",
            code: "518880.XSHG",
            name: "黄金ETF",
            side: "buy",
            shares: 2000,
            price: 6.01,
            amount: 12020,
            fee: 5,
          },
        ],
        curve: [
          ["2026-01-05", 250000, 0, 0, 0],
          ["2026-12-09", 274500.5, 9.8, 4.1, -1.2],
        ],
        meta: { tier: "agg", hard_cap_pct: 28.0 },
      },
      true,
    );
    expect(snapRes.status).toBe(200);

    // Heartbeat pending_paper_ids is now empty after snapshot cleared refresh_requested
    const hb2 = await json(
      await req("/runner/heartbeat", "POST", { runner_id: "mac-paper", status: "idle" }, true),
    );
    expect(hb2.pending_paper_ids).toEqual([]);

    // Public detail returns full curve, holdings, trades, and metrics
    const detailRes = await json(await req("/paper/portfolios/paper_v121_agg_test"));
    expect(detailRes.portfolio.total_return_pct).toBe(9.8);
    expect(detailRes.portfolio.holdings).toHaveLength(1);
    expect(detailRes.portfolio.recent_trades).toHaveLength(1);
    expect(detailRes.portfolio.curve).toHaveLength(2);

    // 5. Public refresh button re-queues pending_paper_ids; PATCH edits capital/start_date/status & auto-triggers refresh
    expect((await req("/paper/portfolios/paper_v121_agg_test/refresh", "POST")).status).toBe(200);
    const hb3 = await json(
      await req("/runner/heartbeat", "POST", { runner_id: "mac-paper", status: "idle" }, true),
    );
    expect(hb3.pending_paper_ids).toEqual(["paper_v121_agg_test"]);

    // Clear refresh via snapshot, then edit initial_cash 250000 -> 100000 & start_date -> must auto-trigger refresh!
    await req(
      "/runner/paper/portfolios/paper_v121_agg_test/snapshot",
      "POST",
      {
        last_trade_date: "2026-12-09",
        total_value: 274500.5,
        cash: 12500.5,
        total_return_pct: 9.8,
      },
      true,
    );
    const edited = await json(
      await req("/paper/portfolios/paper_v121_agg_test", "PATCH", {
        name: "TriLeg V1.2.1 Agg (10万)",
        initial_cash: 100000,
        start_date: "2026-02-01",
      }),
    );
    expect(edited.refresh_triggered).toBe(true);
    expect(edited.portfolio.initial_cash).toBe(100000);
    expect(edited.portfolio.start_date).toBe("2026-02-01");
    expect(edited.portfolio.meta.refresh_requested).toBe(true);
    const hb3b = await json(
      await req("/runner/heartbeat", "POST", { runner_id: "mac-paper", status: "idle" }, true),
    );
    expect(hb3b.pending_paper_ids).toEqual(["paper_v121_agg_test"]);

    const patched = await json(
      await req("/paper/portfolios/paper_v121_agg_test", "PATCH", {
        name: "TriLeg V1.2.1 Agg (暂停)",
        status: "paused",
      }),
    );
    expect(patched.portfolio.status).toBe("paused");
    expect(patched.portfolio.enabled).toBe(false);

    // Paused portfolio is excluded from runner heartbeat pending_paper_ids
    const hb4 = await json(
      await req("/runner/heartbeat", "POST", { runner_id: "mac-paper", status: "idle" }, true),
    );
    expect(hb4.pending_paper_ids).toEqual([]);

    expect((await req("/paper/portfolios/paper_v121_agg_test", "DELETE")).status).toBe(200);
    expect((await req("/paper/portfolios/paper_v121_agg_test")).status).toBe(404);

    // 6. Live intraday ETF quote proxy parses Tencent qt.gtimg.cn format gracefully
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        'v_sh518880="1~GoldETF~518880~6.120~6.040~6.050~1000~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~20261210101500~0.080~1.32~6.15~6.03~0";',
        { status: 200 },
      ),
    );
    const qRes = await json(await req("/paper/quotes?codes=518880.XSHG"));
    expect(qRes.quotes["518880.XSHG"]).toMatchObject({
      code: "518880.XSHG",
      price: 6.12,
      prev_close: 6.04,
      change_pct: 1.32,
    });
  });
});

