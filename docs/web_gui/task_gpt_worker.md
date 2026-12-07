# 任务书 M1（GPT / Codex）：Cloudflare Worker API + D1 + R2 + GitHub 双向同步

- **负责方**：GPT (Codex)
- **分支建议**：`codex/cf-worker-v1`（提 PR 到 `main`，通过 CI 后将由 GitHub Actions 自动合并）
- **权威契约**：`docs/web_gui/PROTOCOL.md`、`docs/web_gui/protocol_types.ts`、`worker/migrations/0001_init.sql`

## 目标
在 `worker/` 目录实现 Cloudflare Worker 后端（Hono + TypeScript + Wrangler），作为 `https://quant.chrisyuejian.app` 的 API 网关与前端静态资源托管层（`web/dist`），**不包含任何回测计算逻辑**（所有计算仅在 Mac mini 本地运行）。

## 交付清单
1. `worker/package.json`、`worker/tsconfig.json`、`worker/wrangler.toml`：
   - 绑定 D1（`binding = "DB"`，`database_name = "quant"`，`database_id = "00000000-0000-0000-0000-000000000000"` 占位即可；`.github/workflows/deploy-cloudflare.yml` 会在部署时自动创建 `quant` 数据库与 `quant-artifacts` R2 并动态注入真实 UUID）、R2（`ARTIFACTS_BUCKET`，bucket 名 `quant-artifacts`）、Static Assets（`directory = "../web/dist"`, `not_found_handling = "single-page-application"`, `run_worker_first = ["/api/*"]`）。
   - 自定义域名路由：`quant.chrisyuejian.app`（`custom_domain = true`）。
   - Cron Trigger：`*/2 * * * *`（每 2 分钟同步 GitHub `main/jobs/*` 与 `runner-results/runs/*` → D1）。
   - `npm run typecheck`、`npm test` 脚本齐全（CI 会自动执行）。
2. `worker/src/index.ts` 与模块化路由（`routes/public.ts`, `routes/runner.ts`, `services/github.ts`, `services/sync.ts`, `middleware/auth.ts`）：
   - 实现 `docs/web_gui/PROTOCOL.md` 第 4 节全部人类前端端点（`/api/overview`, `/api/jobs`, `/api/jobs/:id`, `POST /api/jobs`, `POST /api/jobs/:id/cancel`, `/api/jobs/:id/live`, `/api/jobs/:id/artifacts/:name`, `/api/compare`, `/api/strategies`, `POST /api/sync`）。
   - 实现 `docs/web_gui/PROTOCOL.md` 第 4.2 节全部 Runner 端点（`/api/runner/heartbeat`, `/api/runner/jobs/:id/claim`, `/api/runner/jobs/:id/progress`, `PUT /api/runner/jobs/:id/artifacts/:name`, `/api/runner/jobs/:id/complete`, `/api/runner/commands/:cmd_id/ack`）。
   - `POST /api/jobs` **铁律**：先调用 GitHub Contents API 在 `main` 创建 `jobs/<job_id>/spec.json`（冲突返回 409），成功后再写入 D1 `jobs`；GitHub 失败则整单失败。
   - `GET /api/jobs/:id/artifacts/:name`：严格白名单校验文件名，从 R2 透传响应并设置合理 `Content-Type` 与缓存头（已完成任务可 `max-age=300`）。
   - 鉴权：`/api/runner/*` 强制恒定时间校验 `Authorization: Bearer <RUNNER_TOKEN>`；`/api/webhook/github` 校验 HMAC-SHA256（若配置 `GITHUB_WEBHOOK_SECRET`）；人类接口在生产环境由 Cloudflare Access 保护（可选校验 `Cf-Access-Authenticated-User-Email`）。
3. 自动化测试（Vitest 或 Miniflare/Wrangler 测试）：
   - 覆盖鉴权拒绝（401）、`POST /api/jobs` GitHub-first 顺序与失败回滚、Runner 心跳/进度/产物上传/完成全链路、取消指令下发与 ack、Artifacts 白名单防路径穿越。
4. 不要修改 `engine/`、`runner/` 或 `web/`（避免与 Grok 和 Gemini 冲突）。
