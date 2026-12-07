# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-06 [Gemini-Mac]

## 当前主导
- **Gemini-Mac**（自 2026-12-06；与笔记本上的 **Gemini-Laptop** 随时切换接棒）。上一任：Claude。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已配置 `.cursor/rules/quant.mdc`，Cursor 自动加载协作规则，PR #3 已提交）
  - `GPT (Codex)`（后端 Worker 预备负责方）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设部署于 Cloudflare 的线上回测 GUI（实时进度/图表/任务队列/手动触发，并与 GitHub 双向同步），对账通过后开展 V2.19 单变量 A/B 优化。

## 进行中
1. **Cloudflare 线上回测 GUI 系统设计（已出综合定稿草案，待 User 拍板 4 个决定）**
   - 已完成：
     - Antigravity 方案：`docs/web_gui/design_antigravity.md`
     - Grok 独立方案（PR #3）：`docs/web_gui/design_grok.md`（已合并至分支 `antigravity/web-gui-design`）
     - 对比与综合定稿草案：`docs/web_gui/design_synthesis_draft.md`
     - Cursor 调用 Grok 规则配置：`.cursor/rules/quant.mdc` + `AGENTS.md` 更新
   - **下一步（接棒指引，供 Gemini-Mac / Gemini-Laptop 直接续接）**：
     1. 等 User 确认 `design_synthesis_draft.md` 第 5 节的 4 个决定（Free vs $5 Paid、域名、V1 范围、四方分工）；
     2. 定稿后立刻产出 `docs/web_gui/PROTOCOL.md`（D1 SQL migration + REST API TS Schema + R2 JSON 产物契约）并合入 `main`；
     3. 按分工并行开工：GPT (`worker/`) ∥ Grok/Cursor (`engine/` 进度回调 + `runner/cf_client.py`) ∥ Gemini 双账号 (`web/`)。
2. **Mac mini 本地回测执行器首次运行与对账**
   - 已完成：PR #1 与 PR #2 已合并至 `main`；Mac mini 已通过 `runner/setup_mac.sh` 安装 `launchd` 服务 `com.quant.jqsim-runner` 并拉起后台进程。
   - 待核实：截至 2026-12-06 `runner-results` 分支尚未出现在 GitHub，待 User 查看 `~/jqsim/logs/runner.log` 与 `runner.err.log` 确认首轮 `2026-12-02_001_v219_reconcile` 进度或推送凭据状态。
3. **GPT/Codex 独立复核**：已完成并合并（`track1_live/analysis/gpt_review_2026-12-01.md`）。

## 进行中的运行（runs）
- `2026-12-02_001_v219_reconcile`（已在 `main` 队列中，Mac mini 后台执行器已拉起，待确认输出与推送）。

## 接下来的队列（按优先级）
1. 拍板 `docs/web_gui/design_synthesis_draft.md` → 锁死 `PROTOCOL.md` → 多 AI 并行开发上线 V1 线上回测 GUI。
2. 核实 Mac mini `2026-12-02_001_v219_reconcile` 对账结果；视需要补导复权因子（`tools/jq_export/export_factor_supplement.py`）。
3. 对账通过后，按单变量 A/B 队列依次提交 `jobs/` 实验：
   - 修复确认延迟卡档（`apply_confirmation_delay_online`）
   - 修复 Codex 发现的两个高危漏洞（熔断卖出失败保留跟踪 + 三日熔断不被反弹豁免屏蔽）
   - 先卖后买 + 缓存改 `g.__` 前缀
   - 成长腿低分单押控制 / 缓冲池部分换短债/货币 ETF
4. 同期（2026-08-28~11-30）回测与模拟盘逐笔对比。

## 等待 User
- 审阅并拍板 `docs/web_gui/design_synthesis_draft.md` 中的 4 个决定，确认是否合并 PR #4（含 Grok 的 PR #3 与 `.cursor/rules/quant.mdc`）到 `main`。
- 顺手查看 Mac mini `~/jqsim/logs/runner.log` 与 `runner.err.log` 确认首轮全样本对账与 GitHub 推送状态。
- 下次登录聚宽研究环境时运行 `tools/jq_export/export_factor_supplement.py` 补导复权因子。

## 最近决策
- 2026-12-06 [User] Grok 改由 Cursor 直接调用（已配 `.cursor/rules/quant.mdc`）；双 Gemini 账号（`Gemini-Mac` 与 `Gemini-Laptop`）交替协同办公。
- 2026-12-06 [User] 建设部署在 Cloudflare 的线上回测 GUI（任务列表、实时动态、详细数据与图表、手动建任务回测）；先由 Antigravity 与 Grok 分别独立设计，讨论定稿后与 GPT 分工实现。
- 2026-12-02 [User] 优先在 Mac mini 搭建完全不依赖任何 AI 的本地回测模型与自动推送机制，几个 AI 统一通过 GitHub 分配和获取任务。
- 2026-12-01 [User] 所有 AI 对策略拥有最大权限，任何一方可随时主导（防止某方额度用完）。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），主干 `main` 已同步全部引擎/执行器/复核文档；当前 GUI 设计与 Cursor 配置分支 `antigravity/web-gui-design`（已合入 Grok PR #3）。
- Mac mini 工作台位于 `~/jqsim`（原始数据来自 `~/Documents/jq_upload`，整理至 `~/jqsim/data`）；结果推送分支约定为 `runner-results`。
