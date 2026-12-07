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
- 2026-12-07 [Gemini-Laptop] **第 3A 波 PR（`P1-1` + `P1-2` + `P1-5` + `P2-7/P2-8/P2-9`）已落地**：
  - `P1-1` / `P2-9`：`GET /api/compare` 补充 `spec_diff`；`CompareView.tsx` 全面改调服务端 `/api/compare?ids=` 按交易日并集对齐（缺口置 `null` 断点绝不错位），新增回撤叠加子图、按真实基准代码标注图例、仅高亮存在差异的参数/规格行，选择器覆盖全部完成任务且不再静默塞入默认 2 条。
  - `P1-2` / `P2-7` / `P2-8`：当 `|reconcile.curve.return_diff_pp| > 1.0` 时详情页顶部渲染醒目红色「未通过对账验收」告警横幅（一键跳对账页）且队列页行内标红 `对账未过`；修正超额收益与缺失值 `—` 着色及中文状态 badge；对账页将 6 路信号一致率与不一致调仓日渲染为结构化表格；Kernel 图用橙色图钉绘出 `breaker_events` 熔断点。
  - `P1-5`：R2 产物加载升级为 `loading | ready | missing | error` 明确态（`404` 明确提示缺失文件名，不再误导为“暂无信号”或无限加载）；日志默认仅渲染尾部 400 行窗口（支持按 800 行递增展开，避免 1MB 日志塞爆手机 DOM），并提供全部 8 个白名单产物直链下载栏。
  - **紧接下一步（第 3B 波 PR）**：落地剩余全部 P1（`P1-3` Git `spec.json` 可见取消与离线排队提示、`P1-4` 同步单文件容错与排队保护、`P1-6` 390px 手机卡片队列、`P1-7` 服务端 3 段实验预设与 Access 邮箱作者识别、`P1-8` 服务端筛选与分页）。
- 2026-12-07 [Gemini-Laptop] **第 2 波 PR（`P0-3` + `P2-2/P2-3/P2-12`，#15 已合并部署，P0 全部收官）**：
  - `P0-3` / `P2-2` / `P2-3`（Runner）：`runner/cf_client.py` 新增独立 15 秒 `HeartbeatDaemon` 贯穿回测、Git 推送与 R2 上传全过程；`ProgressReporter` 在节流窗口内始终保留**最新**样本并在 `stop()` 兜底同步冲刷终态点；`upload_artifact` 增加单文件硬墙钟截止（`max_wall_sec=25s`）；`runner/mac_runner.py` 改为**先推 GitHub `runner-results` 再上传 R2**，Git 失败显式转 `failed` 不再吞错，单个 R2 文件失败记入缺失名单并正常 `complete(done)`，绝不卡死队列。
  - `P0-3` / `P2-12`（Worker & UI）：`PUT /api/runner/jobs/:id/artifacts/:name` 同步更新 `runs.status='uploading'` 并增量记录 `artifact_files`；`ack` 幂等返回 `200`；`JobsView` KPI 与筛选器纳入 `uploading`；`JobDetailView` 在 `uploading` 阶段直接拉取并渲染 R2 已就绪的 `curve.json` 等完整图表，且在进度逾 60 秒或执行器离线时显示醒目橙色「进度停滞 / 上传停滞」告警。
- 2026-12-07 [Gemini-Laptop] **第 1 波 PR（`P0-1` + `P0-2`，#14 已合并部署）**：
  - `P0-1`：`worker/src/middleware/auth.ts` 的 `humanAuth` 新增 `ACCESS_ENFORCE` 失败关闭开关（设为 `"1"` 时强制校验非空三段式 `Cf-Access-Jwt-Assertion`，覆盖全部人类读写与产物下载接口；`worker/wrangler.toml` 按审查要求暂置 `"0"`，待 User 在 Zero Trust 套上 Access 并仅 Bypass `/api/runner/*` 与 `/api/webhook/github` 后即刻切 `"1"`）；`GET /api/overview` 的 `runner` 严格按 `RunnerStatus` 字段白名单输出，剥离 `data_summary_json` 原文与宿主机 `data_dir` 绝对路径。
  - `P0-2`：彻底移除 `web/src/api/client.ts` 请求失败时自动回退到 `85.74%` 演示夹具的生产路径（夹具仅在 URL 显式带 `?demo=1` 时开启），接口报错改为顶栏红色错误横幅 + 重试按钮并保留上次有效状态，杜绝真假数据混杂。
- 2026-12-07 [Grok] 已对照最新 `main`（`e36fcad`）和 `https://quant.chrisyuejian.app` 写完 v1 审查：`docs/web_gui/review_grok_v1.md`。**下一步给 Gemini**：按该文 P0 → P1 做小 PR，不要重写文中第 2 节点名保留的部分。P0 没关掉之前，不要把控制台上的收益当成对账通过或 A/B 结论。审查时生产上 `2026-12-07_8ca8d107de6c4f94_gui` 停在 `uploading`（live 冻结在 55.94% / 2025-01-09，R2 已有曲线但缺 `transactions.json`，`runner-results` 无此任务），人类 API 仍无 Access。
- 2026-12-07 [Gemini-Mac] **🎉 全链路彻底打通并完成首次 3.6 年全样本对账（耗时 13.13 秒！）**：
  - `Web GUI (quant.chrisyuejian.app) → Worker → D1 → GitHub main → Mac mini (13.13s 本地计算) → R2 + GitHub runner-results` 已实测双向全通！
  - **首轮对账核心结果（`2026-12-02_001_v219_reconcile`）**：
    - Kernel 信号几乎完美一致：`raw_pos 176/176`、`conf_pos 176/176`、`raw_sc 176/176`、`conf_sc 176/176`、`raw_act 175/176`、`conf_act 174/176`；基准收益 `23.69% == 23.69%`（0.00% 误差）。
    - **已锁定收益差异根因（本地 `8.07%` vs 聚宽 `85.74%`）**：原 `fq=None` 导出的行情 `factor` 全为 `1.0`，而 `px_index_etf.csv` 在 2026 年发生了 **4 次大幅基金拆分**（`515880` 2026-02-03 `-65.7%` 1拆3、`512480` 2026-07-03 `-50.7%` 1拆2、`515880` 2026-07-06 `-52.1%` 1拆2、`159995` 2026-07-07 `-50.1%` 1拆2）以及 `515080` 多年分红（~20%）。无真实 `factor` 导致持仓份额未按拆分调整、净值凭空腰斩并触发假熔断！
  - 已加固 `runner/cf_client.py`（OpenSSL 3.x `OP_IGNORE_UNEXPECTED_EOF` + `Connection: close` + 自动重试 + 上传前补 `claim`）修复跨境 TLS 偶发断流。
  - **下一步（接棒指引）**：
    1. User 在聚宽研究环境运行 `tools/jq_export/export_factor_supplement.py` 导出真实 `factor`（`px_index_etf_factor.csv.gz` + `px_factor_2022..2026.csv.gz`），放入 `~/Documents/jq_upload` 后在 Mac mini 跑 `bash runner/setup_mac.sh` 刷新缓存；
    2. 在 `https://quant.chrisyuejian.app` 点一键重建「V2.19 全样本对账」，验证收益与 519 笔成交收敛到聚宽官方 `85.74%`；
    3. 对账验收通过后，正式进入 V2.19 单变量 A/B 优化队列！

## 进行中的运行（runs）
- 已完成首轮全样本试跑：`2026-12-02_001_v219_reconcile`、`2026-12-07_ff56535996d74a81_gui`（均已推至 `origin/runner-results`）。本地收益 8.07%，对账差 -77.67pp，根因见上条复权因子。
- 2026-12-07 [Grok] `2026-12-07_8ca8d107de6c4f94_gui` 在审查时停在 D1 `uploading`（live 55.94% @ 2025-01-09，心跳 08:50:10Z 后中断）。R2 已有 curve/positions/signals/log，缺 transactions.json；`origin/runner-results` 无此任务。处理方式见 `docs/web_gui/review_grok_v1.md` P0-3，不要当它还在跑到 2025-01-09。

## 接下来的队列（按优先级）
1. **Gemini** 按 `docs/web_gui/review_grok_v1.md` 落地：P0-1 Access 失败关闭（User 先在 Zero Trust 套上 Access，只放行 `/api/runner/*` 与 `/api/webhook/github`）、P0-2 关掉演示数据回退、P0-3 解开上传卡死与过期进度。然后是 P1 的日期对齐对比和对账失败红条。
2. User 在聚宽研究环境补导真实复权因子（`tools/jq_export/export_factor_supplement.py`），重跑对账验收通过（目标收益逼近 `85.74%`）。GUI 在 P0 与 P1-2 完成前，不要把现在的本地 8.07% 当成策略结论。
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
- 2026-12-07 [Grok] v1 线上 GUI 审查（未经 Gemini 交叉落地）：生产人类 API 未套 Access，匿名可读 1MB 日志和逐笔成交；演示模式会在请求失败时塞入 85.74% 夹具；上传阶段会停住心跳并把 GUI 留在过期 live 进度。全文与建议顺序见 `docs/web_gui/review_grok_v1.md`。本轮不改 `web/`、`worker/`、`engine/`、`runner/` 的行为。
- 2026-12-07 [GPT] 按 M1 实现 Worker（未经交叉审阅）：GitHub-first 创建、D1 幂等状态与取消、R2 白名单流式存储、Cron/HMAC Webhook 同步。D1 UUID 按 User 指示保留占位，由最新部署工作流自动创建资源并替换。实现与本地验收见 `worker/README.md`、`worker/test/api.test.ts`；尚未验证生产 Access、Runtime Secrets 与真实 Mac mini 上报。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、A/B 对比与仓位堆叠等全速放进 V1、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。
- 2026-12-06 [User] Grok 改由 Cursor 直接调用（已配 `.cursor/rules/quant.mdc`）；双 Gemini 账号（`Gemini-Mac` 与 `Gemini-Laptop`）交替协同办公。
- 2026-12-02 [User] 优先在 Mac mini 搭建完全不依赖任何 AI 的本地回测模型与自动推送机制，几个 AI 统一通过 GitHub 分配和获取任务。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署；`web/` V1 前端分支 `gemini/web-gui-v1`。
- 线上 GUI 目标地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`；结果分支：`runner-results`。
