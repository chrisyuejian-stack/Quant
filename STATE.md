# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-07 [Gemini-Laptop]

## 当前主导
- **Gemini-Laptop**（2026-12-07 接棒 Grok `docs/web_gui/review_grok_v1.md`，按 P0 → P1 分小步 PR 逐项落地）。上一任：Grok。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（M2 `engine/artifacts.py` + `runner/cf_client.py` 已在 `main` 的 `c6ff01d`；已完成 `docs/web_gui/review_grok_v1.md` v1 审查简报）
  - `GPT (Codex)`（已完成 M1 `worker/`，PR #7 已合入 `main` 并通过 `Gemini-Mac` 交叉审阅）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设部署于 Cloudflare 的线上回测 GUI（实时进度/图表/任务队列/手动触发，并与 GitHub 双向同步），对账通过后开展 V2.19 单变量 A/B 优化。

## 进行中
- 2026-12-07 [Gemini-Laptop] **🎉 `docs/web_gui/review_grok_v1.md` 全部 P0（`P0-1 ~ P0-3`）与全部 P1（`P1-1 ~ P1-8`）及核心 P2 已通过 4 波小 PR 全量落地并自动部署上线**：
  - **第 3B 波（`P1-3` + `P1-4` + `P1-6` + `P1-7` + `P1-8` + `P2-1/P2-5/P2-10`）**：
    - `P1-3`：`POST /api/jobs/:id/cancel` 除写 D1 `commands` 外，同步通过 GitHub Contents API（携带当前 blob `sha`）将 `"cancel_requested": true` 写入 `main` 分支 `jobs/<id>/spec.json`；`mac_runner.py` 识别 `spec.cancel_requested` 直接跳过写 `cancelled`（CF 不可达时亦绝不误跑）；队列行增加「取消」按钮、`取消中` badge 以及离线/排队超 5 分钟时的「执行器离线 / 排队等待」提示。
    - `P1-4`：`worker/src/services/sync.ts` 改为单文件容错（坏 spec / 坏 run 记入返回 `errors[]`，不拖垮其余健康任务同步），并保护 `cancel_requested=1` 与新入队 `queued` 任务不被旧的非终态 `running` 快照覆盖。
    - `P1-6`：新增 `<=768px` 移动端响应式卡片队列（390px 宽度无需横向滚动即可直读收益/回撤/超额与对账状态并操作详情/取消/对比）+ 窄屏精简顶栏 + `env(safe-area-inset-bottom)` 防底栏遮挡。
    - `P1-7` / `P2-10`：`GET /api/strategies` 服务端直出完整 3 个实验规程预设（`v219_full` 全样本对账、`bear_stress` 2023-01~2024-09 熊市压力、`sim_period` 2026 模拟盘同期）；`POST /api/jobs` 在开启 Access 后自动从 `Cf-Access-Authenticated-User-Email` 提取默认作者名；修正新建抽屉占位符文案。
    - `P1-8`：队列筛选（`status` / `author` / `q`）与分页（`limit=50` / `offset` / `total`）全量接通服务端 `/api/jobs`，支持翻页与总条数统计。
    - `P2-1` / `P2-5`：对齐 `PROTOCOL.md` 架构图路径；将 `/api/webhook/github` 请求体上限单独放宽至 2 MiB。
  - **第 3A 波（#16 已合并部署）**：`P1-1` A/B 对比页改走 `/api/compare` 日期并集对齐 + 回撤子图 + 仅高亮差异参数；`P1-2` 对账偏差 `>1pp` 顶部醒目红条 + 6 路信号差异表 + Kernel 图 `breaker_events` 熔断图钉；`P1-5` 三态产物加载 + 400 行日志窗口 + 8 文件直链下载（含 `P2-7/P2-8/P2-9`）。
  - **第 2 波（#15 已合并部署）**：`P0-3` 独立 15s `HeartbeatDaemon`、最新进度节流冲刷、**先推 Git `runner-results` 再传 R2**、单文件 25s 硬截止不堵队列、Worker 与 UI `uploading` 完整曲线直出与停滞告警（含 `P2-2/P2-3/P2-12`）。
  - **第 1 波（#14 已合并部署）**：`P0-1` `humanAuth` 新增 `ACCESS_ENFORCE` JWT 失败关闭校验与 `overview.runner` 路径脱敏；`P0-2` 移除生产环境请求失败回退 `85.74%` 演示夹具路径。
- 2026-12-07 [Gemini-Mac] **🎉 全链路彻底打通并完成首次 3.6 年全样本对账（耗时 13.13 秒！）**：
  - `Web GUI (quant.chrisyuejian.app) → Worker → D1 → GitHub main → Mac mini (13.13s 本地计算) → R2 + GitHub runner-results` 已实测双向全通！
  - **首轮对账核心结果（`2026-12-02_001_v219_reconcile`）**：
    - Kernel 信号几乎完美一致：`raw_pos 176/176`、`conf_pos 176/176`、`raw_sc 176/176`、`conf_sc 176/176`、`raw_act 175/176`、`conf_act 174/176`；基准收益 `23.69% == 23.69%`（0.00% 误差）。
    - **已锁定收益差异根因（本地 `8.07%` vs 聚宽 `85.74%`）**：原 `fq=None` 导出的行情 `factor` 全为 `1.0`，而 `px_index_etf.csv` 在 2026 年发生了 **4 次大幅基金拆分**（`515880` 2026-02-03 `-65.7%` 1拆3、`512480` 2026-07-03 `-50.7%` 1拆2、`515880` 2026-07-06 `-52.1%` 1拆2、`159995` 2026-07-07 `-50.1%` 1拆2）以及 `515080` 多年分红（~20%）。无真实 `factor` 导致持仓份额未按拆分调整、净值凭空腰斩并触发假熔断！

## 进行中的运行（runs）
- 已完成首轮全样本试跑：`2026-12-02_001_v219_reconcile`、`2026-12-07_ff56535996d74a81_gui`（均已推至 `origin/runner-results`）。本地收益 8.07%，对账差 -77.67pp（现已在 GUI 顶部醒目标红「未通过对账验收」），根因见上条复权因子。
- 历史遗留 `2026-12-07_8ca8d107de6c4f94_gui`（旧版上传中断在 D1 `uploading`）：现 GUI 详情页已支持在 `uploading` 状态下直接展示 R2 上已就绪的 `curve.json` / `positions.json` / `signals.json` / `log.txt` 并标出「上传阶段进度停滞」；下次 Mac mini 拉取最新 `main` 代码后也可以在 GUI 点「取消」将其彻底收尾。

## 接下来的队列（按优先级）
1. **[User 一次性安全开关]** 在 Cloudflare Zero Trust 为 `quant.chrisyuejian.app/*` 配置 Access 应用（Email OTP 即可），**仅对 `/api/runner/*` 与 `/api/webhook/github` 配置 Bypass**（切勿 Bypass 整个 `/api/*`）。确认浏览器跳出 Access 登录成功后，将 `worker/wrangler.toml` 中的 `ACCESS_ENFORCE = "0"` 改为 `"1"` 合并部署，彻底开启 Worker 端 JWT 失败关闭保护。
2. **[User 补导真实复权因子 + 对账验收]** 在聚宽研究环境运行 `tools/jq_export/export_factor_supplement.py` 导出真实 `factor`（`px_index_etf_factor.csv.gz` + `px_factor_2022..2026.csv.gz`），放入 Mac mini `~/Documents/jq_upload` 后执行 `bash runner/setup_mac.sh`（同时会自动拉取最新 `main` 的防卡死 Runner 代码并刷新缓存），随后在 `https://quant.chrisyuejian.app` 一键提交「V2.19 全样本对账」，验证收益收敛至聚宽官方 `85.74%`（顶部对账红条消失）。
3. **[AI / User 研究主线]** 对账验收通过后，按 `docs/experiment_protocol.md` 与 `track1_live/MEMORY.md` 待办队列，在 `https://quant.chrisyuejian.app` 开展 V2.19 单变量分段 A/B 优化（① 确认延迟卡档修复、② 跨腿先卖后买消除 32 笔废单、③ 熔断跟踪漏洞修复、④ 成长腿弱动量门槛）。

## 等待 User（一次性配置，配置完之后全程全自动）
- 2026-12-07 [GPT] Worker PR #7 已合并；手动触发部署 [run 47775191048](https://github.com/chrisyuejian-stack/Quant/actions/runs/47775191048) 后 readiness 判定不满足，后续 build/provision/migration/deploy 均 skipped。当前 main 已有 Worker 配置，因此依工作流条件可确定 CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID 至少一项未提供；此环境读取 Secret 名单被 GitHub integration 403 拒绝，无法确定具体缺哪项。请补齐这两项后重新运行 Deploy Cloudflare GUI，并配置 Runtime Secrets / Access。
- 2026-12-07 [GPT] 自动合并 #7 后没有自动出现 Deploy 工作流，已用 workflow_dispatch 补触发一次；需后续修正 GITHUB_TOKEN 自动合并的部署触发链路（GitHub 通常不为该 token 产生的 push 再触发 workflow），本次未改 CI/CD。
1. **GitHub Secrets 填 2 个值**（Settings → Secrets and variables → Actions）：`CLOUDFLARE_API_TOKEN`、`CLOUDFLARE_ACCOUNT_ID`。
2. **分别触发 GPT 和 Grok (Cursor) 并行开工**：
   - 发给 **GPT (Codex)**：`我是陈，请拉取 main 并按 docs/web_gui/task_gpt_worker.md 与 docs/web_gui/PROTOCOL.md 实现 worker/，提 PR 到 main`
   - 发给 **Grok (Cursor)**：`我是陈，请拉取 main 并按 docs/web_gui/task_grok_mac_runner.md 与 docs/web_gui/PROTOCOL.md 实现 engine/ 进度回调、artifacts.py 与 runner/cf_client.py，提 PR 到 main`
3. 以后你在 Mac mini 或笔记本上切换 Gemini 账号，只需进来发 **“我是陈”**，就会自动同步仓库接着干。

## 最近决策
- 2026-12-07 [Grok] v1 线上 GUI 审查（未经 Gemini 交叉落地）：生产人类 API 未套 Access，匿名可读 1MB 日志和逐笔成交；演示模式会在请求失败时塞入 85.74% 夹具；上传阶段会停住心跳并把 GUI 留在过期 live 进度。全文与建议顺序见 `docs/web_gui/review_grok_v1.md`。本轮不改 `web/`、`worker/`、`engine/`、`runner/` 的行为。
- 2026-12-07 [GPT] 按 M1 实现 Worker（未经交叉审阅）：GitHub-first 创建、D1 幂等状态与取消、R2 白名单流式存储、Cron/HMAC Webhook 同步。D1 UUID 按 User 指示保留占位，由最新部署工作流自动创建资源并替换。实现与本地验收见 `worker/README.md`、`worker/test/api.test.ts`；尚未验证生产 Access、Runtime Secrets 与真实 Mac mini 上报。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、A/B 对比与仓位堆叠等全速放进 V1、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。
- 2026-12-06 [User] Grok 改由 Cursor 直接调用（已配 `.cursor/rules/quant.mdc`）；双 Gemini 账号（`Gemini-Mac` 与 `Gemini-Laptop`）交替协同办公。
- 2026-12-02 [User] 优先在 Mac mini 搭建完全不依赖任何 AI 的本地回测模型与自动推送机制，几个 AI 统一通过 GitHub 分配和获取任务。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署；`web/` V1 前端分支 `gemini/web-gui-v1`。
- 线上 GUI 目标地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`；结果分支：`runner-results`。
