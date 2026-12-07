# Quant Worker (PROTOCOL v1)

Hono API gateway, D1 index/live state, R2 streaming artifacts, and GitHub synchronization. No backtest computation runs here. Contract: `../docs/web_gui/PROTOCOL.md` and `protocol_types.ts`; the existing migration is unchanged.

## Development and tests

Node 22 or newer:

```sh
cd worker
npm ci
npm run typecheck
npm test
npx wrangler d1 migrations apply DB --local
# Build web/dist using the frontend's own instructions before wrangler dev/deploy.
npm run dev
```

Tests use Cloudflare's Vitest plugin, the real migration, local workerd D1 and R2. Only outbound GitHub HTTP is mocked; no live GitHub writes or Cloudflare credentials are needed. Test bindings use explicit dummy values. Application errors consistently return `{error:{code,message}}`.

## Production

- `wrangler.toml` binds DB (`quant`), ARTIFACTS_BUCKET (`quant-artifacts`), and `../web/dist` with SPA fallback. `/api/*` always runs the Worker first; unknown APIs return JSON 404 rather than the SPA.
- The all-zero database UUID is intentional. The repository deployment workflow provisions D1/R2 and substitutes the real UUID before remote migrations and deploy; do not deploy that placeholder directly.
- Runtime secrets: `RUNNER_TOKEN`, `GITHUB_TOKEN` (single-repository Contents read/write); optional `GITHUB_WEBHOOK_SECRET`. No credentials are stored in this repository. Configure through Wrangler secrets, or the deployment workflow's `RUNNER_TOKEN`, `WORKER_GITHUB_TOKEN`, `GITHUB_WEBHOOK_SECRET` GitHub secrets. Deployment success alone does not establish these runtime bindings exist.
- Cloudflare Access must protect the frontend and human API. Bypass `/api/runner/*` (Bearer checked in constant time) and `/api/webhook/github` (HMAC checked). `workers_dev` is disabled. Optional `ACCESS_EMAIL` adds an exact trusted Access email header check; it is not a replacement for Cloudflare Access at the edge.
- Webhook URL: `/api/webhook/github`; push events on main/runner-results schedule synchronization. Without a webhook secret this bypassed endpoint fails closed (503); Cron every two minutes and authenticated manual sync still work.

## Consistency and retries

- Create commits `main/jobs/<id>/spec.json` before any D1 mutation. GitHub conflict is 409; GitHub failure leaves D1 unchanged. If the commit succeeds but D1 fails, 503 `JOB_MIRROR_PENDING` means the task already exists in GitHub. Sync recovers it; never delete the committed task as a rollback. Optional IDs are generated with a random suffix.
- Only MacRunner writes `runner-results`. Sync reads main specs and the three lightweight per-run JSON files using immutable blob SHAs; no CSV/log downloads, branch writes, or backtests. Missing results branch is valid. Truncated trees or invalid JSON fail explicitly. Source timestamps and terminal-state checks prevent stale snapshots regressing current runs. For the same terminal state, GitHub metrics remain authoritative even when Runner files have only second-resolution timestamps; the mirrored update timestamp never moves backward. A GitHub spec edit updates its definition without resetting runtime state or cancellation.
- A claim can fill an unsynchronized Git task. Competing host/pid/code SHA claims conflict. Cancellation is a durable flag plus one command per task, delivered until ack; queued tasks stay queued until Runner skips them and reports cancelled. Completion and ack retries are idempotent.
- Live progress ignores duplicate/older sequences. Compare-and-swap updates retain concurrent history; curve history is bounded to 5,000 samples and log tail to 80 lines. `?since_seq=N` returns 204 if unchanged, otherwise the latest full snapshot. No live row returns JSON null. Completed jobs ignore late progress and clear live state.
- R2 uploads are streamed and idempotent by key; only the eight protocol filenames are allowed for both GET and PUT. Supplied upload Content-Length above 100 MiB is rejected; requests without length remain subject to Cloudflare's request limits. JSON control requests are bounded to 256 KiB. Completed artifact responses have private max-age=300 and ETag; active ones use no-store.
- Compare uses the union of trading dates, fills missing observations with null, and returns per-job aligned curves and `params_diff`. It never aligns by array position or invents returns. Missing artifacts are null. Missing jobs are 404.
- Frontend response shapes: jobs list `{items:[{job,run,live}],total}`, detail `{job,run,live}`, overview `{runner,stats,active_job,recent_jobs}`, strategies `{strategies,presets}`. Runner online is derived from the last heartbeat (90 seconds).

Production Access, real GitHub Contents writes, Mac mini reporting, and remote deployment still require end-to-end validation after secrets/resources are configured. Local tests do not prove that live infrastructure is configured.
