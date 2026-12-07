# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-07 [Grok]

## 当前主导
- **Grok**（自 2026-12-07，实现 Cloudflare Worker API）。上一任：Gemini-Mac。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已配置 `.cursor/rules/quant.mdc`，Cursor 自动加载协作规则，PR #3 已提交）
  - `GPT (Codex)`（后端 Worker 预备负责方）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设部署于 Cloudflare 的线上回测 GUI（实时进度/图表/任务队列/手动触发，并与 GitHub 双向同步），对账通过后开展 V2.19 单变量 A/B 优化。

## 进行中
1. **Cloudflare 线上回测 GUI 系统（已定稿，全速进入 V1 并行开发！）**
   - **已定稿决策（2026-12-06 [User]）**：
     - 域名：`https://quant.chrisyuejian.app`（Cloudflare Workers Paid $5 + Static Assets + D1 + R2 + Access）
     - 算力边界：**100% 回测计算留在 Mac mini 本地**，Cloudflare 仅做控制界面、实时中继与 R2 产物托管
     - V1 全速范围：任务队列 + Mac 心跳 + 2s 实时进度/曲线/日志 + 手动新建/复制/取消任务 + 净值/回撤/熊牛分段/6类资产堆叠仓位/Kernel卡档高亮/成交归因/聚宽对账 + **A/B 对比页** + 手机响应式
     - 自动化：已配置 `.github/workflows/ci-automerge.yml`（CI 通过自动 squash 合并同仓 PR）与 `.github/workflows/deploy-cloudflare.yml`（合入 `main` 自动构建 `web/`、执行 D1 migration 并部署 Worker 到 `quant.chrisyuejian.app`）
     - 开工暗号：User 说 **“我是陈”** 即刻沿下文「下一步」直接开工，无需反问确认
   - **已完成（本轮 `Gemini-Mac`）**：
     - 锁死协议契约并合入 `main`（PR #4 已由 GitHub Actions 自动合并！）：`docs/web_gui/PROTOCOL.md`、`docs/web_gui/protocol_types.ts`、`worker/migrations/0001_init.sql`
     - 三方并行任务书：`docs/web_gui/task_gpt_worker.md`（GPT）、`docs/web_gui/task_grok_mac_runner.md`（Grok/Cursor）
     - 全自动 CI/CD：`ci-automerge.yml`（已实测自动合并 PR #4 通过！）与 `deploy-cloudflare.yml`
     - **完整 V1 前端 `web/` 已交付**（React 19 + TS + Vite + ECharts，零报错通过 `tsc --noEmit && vite build`）：含任务队列与实时进度条、2s 实时生长净值/日志监控、5 诊断标签页（净值与回撤联动、年度与熊牛分段表、月度热力图、6 类资产仓位堆叠图、Kernel `raw vs confirmed` 卡档红框高亮、单标的平仓盈亏归因、聚宽对账、日志检索）、A/B 多任务对比页、手动新建/一键复制任务抽屉、手机底部导航栏，并内置真实 V2.19 回测数据演示兜底模式。
   - **已完成（2026-12-07 [Grok]）**：`worker/` 按 `docs/web_gui/task_gpt_worker.md` + `PROTOCOL.md` 实现（Hono API、D1、R2、GitHub-first 创建任务、Cron/webhook 同步）。分支 `cursor/cloudflare-worker-8006`，PR 待 CI 自动合并。未经交叉审阅。
   - **下一步**：
     1. CI 合并本 PR 后，User 创建 D1 `quant` / R2 `quant-artifacts`，把 `worker/wrangler.toml` 里的 `database_id` 换成真实 ID，并 `wrangler secret put` `RUNNER_TOKEN`、`GITHUB_TOKEN`、`GITHUB_WEBHOOK_SECRET`；
     2. Grok 按 `docs/web_gui/task_grok_mac_runner.md` 交付 `engine/` 进度回调与 `runner/` 上报（本 PR 未改 `engine/`、`runner/`、`web/`）；
     3. 核对 `https://quant.chrisyuejian.app` 与 Mac mini `secrets.env` 端到端贯通，再看 `2026-12-02_001_v219_reconcile`。
2. **Mac mini 本地回测执行器首次运行与对账**
   - 已安装 `launchd` 服务 `com.quant.jqsim-runner`；待核实 `~/jqsim/logs/runner.log` 与 `runner.err.log` 确认首轮 `2026-12-02_001_v219_reconcile` 推送状态。
3. **GPT/Codex 独立复核**：已完成并合并（`track1_live/analysis/gpt_review_2026-12-01.md`）。

## 进行中的运行（runs）
- `2026-12-02_001_v219_reconcile`（已在 `main` 队列中，Mac mini 后台执行器已拉起，待确认输出与推送）。

## 接下来的队列（按优先级）
1. **合拢 V1 线上回测 GUI**：`worker/` 已按任务书实现，待 CI 合并；Grok 仍需按 `docs/web_gui/task_grok_mac_runner.md` 交付 `engine/` + `runner/`，再自动部署到 `https://quant.chrisyuejian.app`。
2. 核实 Mac mini `2026-12-02_001_v219_reconcile` 对账结果；视需要补导复权因子（`tools/jq_export/export_factor_supplement.py`）。
3. 对账通过后，直接在 `quant.chrisyuejian.app` 上开展单变量 A/B 实验优化 V2.19。

## 等待 User（一次性配置，配置完之后全程全自动）
1. **GitHub Secrets 填 2 个值**（Settings → Secrets and variables → Actions）：`CLOUDFLARE_API_TOKEN`、`CLOUDFLARE_ACCOUNT_ID`。
   - 另外在仓库里执行一次：`npx wrangler d1 create quant`、`npx wrangler r2 bucket create quant-artifacts`，把返回的 D1 `database_id` 写进 `worker/wrangler.toml`（现在是占位 UUID）。然后 `wrangler secret put`：`RUNNER_TOKEN`、`GITHUB_TOKEN`、`GITHUB_WEBHOOK_SECRET`。
2. **分别触发 GPT 和 Grok (Cursor) 并行开工**：
   - 发给 **GPT (Codex)**：`我是陈，请拉取 main 并按 docs/web_gui/task_gpt_worker.md 与 docs/web_gui/PROTOCOL.md 实现 worker/，提 PR 到 main`
   - 发给 **Grok (Cursor)**：`我是陈，请拉取 main 并按 docs/web_gui/task_grok_mac_runner.md 与 docs/web_gui/PROTOCOL.md 实现 engine/ 进度回调、artifacts.py 与 runner/cf_client.py，提 PR 到 main`
3. 以后你在 Mac mini 或笔记本上切换 Gemini 账号，只需进来发 **“我是陈”**，就会自动同步仓库接着干。

## 最近决策
- 2026-12-07 [Grok] 按 `docs/web_gui/task_gpt_worker.md` 与 `PROTOCOL.md` 实现 `worker/`（人类接口、Runner 接口、GitHub 先写后 D1、R2 白名单透传、Cron/webhook 同步）。`engine/`、`runner/`、`web/` 未改。未经交叉审阅。部署前须替换 `worker/wrangler.toml` 的占位 `database_id` 并创建 R2 bucket `quant-artifacts`。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、A/B 对比与仓位堆叠等全速放进 V1、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。
- 2026-12-06 [User] Grok 改由 Cursor 直接调用（已配 `.cursor/rules/quant.mdc`）；双 Gemini 账号（`Gemini-Mac` 与 `Gemini-Laptop`）交替协同办公。
- 2026-12-02 [User] 优先在 Mac mini 搭建完全不依赖任何 AI 的本地回测模型与自动推送机制，几个 AI 统一通过 GitHub 分配和获取任务。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署；`web/` V1 前端分支 `gemini/web-gui-v1`。
- 线上 GUI 目标地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`；结果分支：`runner-results`。
