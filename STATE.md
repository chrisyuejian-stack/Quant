# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-07 [Gemini-Mac]

## 当前主导
- **Gemini-Mac**（自 2026-12-07 复核 GPT `worker/` 与修复自动部署触发链；与 `Gemini-Laptop` 随时切换接棒）。上一任：GPT (Codex)。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已配置 `.cursor/rules/quant.mdc`，Cursor 自动加载协作规则，待交付 M2 `engine/` + `runner/cf_client.py`）
  - `GPT (Codex)`（已完成 M1 `worker/`，PR #7 已合入 `main` 并通过 `Gemini-Mac` 交叉审阅）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设部署于 Cloudflare 的线上回测 GUI（实时进度/图表/任务队列/手动触发，并与 GitHub 双向同步），对账通过后开展 V2.19 单变量 A/B 优化。

## 进行中
- 2026-12-07 [Gemini-Mac] **线上 GUI 与 Mac mini 双向贯通代码全部完成**：
  - `https://quant.chrisyuejian.app` 已于 deploy run `#47780841064` 全绿上线（自动创建 D1 `quant` & R2 `quant-artifacts`、迁移 `0001_init.sql`、注入 `RUNNER_TOKEN` 与 `GITHUB_TOKEN`）。
  - 交付 M2（分支 `gemini/mac-runner-cf-v1`）：`engine/backtester.py` 非阻塞进度回调与取消中断、`engine/artifacts.py` 预聚合 4 个前端图表 JSON、`runner/cf_client.py` 零依赖心跳/2s 实时推流/R2 上传、`runner/mac_runner.py` 与 `setup_mac.sh` 升级（30s launchd 心跳 + 连通性自检），4 项 `pytest` 全部通过。
  - **下一步（Mac mini 端一键拉新并打通首轮全样本对账）**：
    1. User 在 Mac mini 终端执行 `cd ~/jqsim/Quant && git checkout main && git pull && bash runner/setup_mac.sh`，验证 `✅ Cloudflare 线上控制台心跳连通成功` 并观察 `https://quant.chrisyuejian.app` 实时曲线与 `runner-results` 推送；
    2. 排查首轮 `2026-12-02_001_v219_reconcile` 逐笔对账报告，补导复权因子（`tools/jq_export/export_factor_supplement.py`），开始 V2.19 单变量 A/B 优化。
- 2026-12-07 [Gemini-Mac] 已交叉审阅 GPT 的 `worker/`（PR #7，`public.ts` / `runner.ts` / `github.ts` / `wrangler.toml` 与 `web/` 和 `PROTOCOL.md` 100% 接口一致），并修复自动合并后触发部署链路（PR #10）。
- 2026-12-07 [GPT] `codex/cf-worker-v1`：Worker 协议接口已实现并通过 27 项集成测试（PR #7 已合入 `main`）。

## 进行中的运行（runs）
- `2026-12-02_001_v219_reconcile`（待 Mac mini 拉新 `setup_mac.sh` 后重跑并实时推流至 `https://quant.chrisyuejian.app` 及 `runner-results`）。

## 接下来的队列（按优先级）
1. Mac mini 拉新启动并验收 `https://quant.chrisyuejian.app` 实时心跳、实时净值曲线、R2 全量图表与 GitHub `runner-results` 推送。
2. 核实 `2026-12-02_001_v219_reconcile` 逐笔对账结果；视需要补导复权因子（`tools/jq_export/export_factor_supplement.py`）。
3. 对账通过后，直接在 `https://quant.chrisyuejian.app` 上开展单变量 A/B 实验优化 V2.19（确认延迟卡档、熔断漏洞修复、先卖后买、成长腿门槛等）。

## 等待 User（一次性配置，配置完之后全程全自动）
- 2026-12-07 [GPT] Worker PR #7 已合并；手动触发部署 [run 47775191048](https://github.com/chrisyuejian-stack/Quant/actions/runs/47775191048) 后 readiness 判定不满足，后续 build/provision/migration/deploy 均 skipped。当前 main 已有 Worker 配置，因此依工作流条件可确定 CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID 至少一项未提供；此环境读取 Secret 名单被 GitHub integration 403 拒绝，无法确定具体缺哪项。请补齐这两项后重新运行 Deploy Cloudflare GUI，并配置 Runtime Secrets / Access。
- 2026-12-07 [GPT] 自动合并 #7 后没有自动出现 Deploy 工作流，已用 workflow_dispatch 补触发一次；需后续修正 GITHUB_TOKEN 自动合并的部署触发链路（GitHub 通常不为该 token 产生的 push 再触发 workflow），本次未改 CI/CD。
1. **GitHub Secrets 填 2 个值**（Settings → Secrets and variables → Actions）：`CLOUDFLARE_API_TOKEN`、`CLOUDFLARE_ACCOUNT_ID`。
2. **分别触发 GPT 和 Grok (Cursor) 并行开工**：
   - 发给 **GPT (Codex)**：`我是陈，请拉取 main 并按 docs/web_gui/task_gpt_worker.md 与 docs/web_gui/PROTOCOL.md 实现 worker/，提 PR 到 main`
   - 发给 **Grok (Cursor)**：`我是陈，请拉取 main 并按 docs/web_gui/task_grok_mac_runner.md 与 docs/web_gui/PROTOCOL.md 实现 engine/ 进度回调、artifacts.py 与 runner/cf_client.py，提 PR 到 main`
3. 以后你在 Mac mini 或笔记本上切换 Gemini 账号，只需进来发 **“我是陈”**，就会自动同步仓库接着干。

## 最近决策
- 2026-12-07 [GPT] 按 M1 实现 Worker（未经交叉审阅）：GitHub-first 创建、D1 幂等状态与取消、R2 白名单流式存储、Cron/HMAC Webhook 同步。D1 UUID 按 User 指示保留占位，由最新部署工作流自动创建资源并替换。实现与本地验收见 `worker/README.md`、`worker/test/api.test.ts`；尚未验证生产 Access、Runtime Secrets 与真实 Mac mini 上报。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、A/B 对比与仓位堆叠等全速放进 V1、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。
- 2026-12-06 [User] Grok 改由 Cursor 直接调用（已配 `.cursor/rules/quant.mdc`）；双 Gemini 账号（`Gemini-Mac` 与 `Gemini-Laptop`）交替协同办公。
- 2026-12-02 [User] 优先在 Mac mini 搭建完全不依赖任何 AI 的本地回测模型与自动推送机制，几个 AI 统一通过 GitHub 分配和获取任务。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署；`web/` V1 前端分支 `gemini/web-gui-v1`。
- 线上 GUI 目标地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`；结果分支：`runner-results`。
