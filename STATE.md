# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Mac]

## 当前主导
- **Gemini-Mac**（2026-12-08 接手 Mac mini 现场实操：修复聚宽研究环境 `export_factor_supplement.py` 全局 API 导入兼容性 PR #28，完成真实复权因子导出与 Mac mini `prepare_data.py --require-factors` 入库，派发全样本真实复权因子校准对账任务 `2026-12-08_001_v219_full_factor_reconcile`）。上一任：Gemini-Laptop。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台（极客深色终端 PWA、实时遥测/图表/国内外参考指数对比/双主线研究），完成真实 `factor` 三门校准对账验收后推进 V2.19 单变量优化与 Phase 2 配置研究工具箱。

## 进行中
- 2026-12-08 [Gemini-Mac] **Mac mini 真实复权因子入库与 V2.19 全样本三门校准对账**：
  - 已通过 PR #28 修复 `tools/jq_export/export_factor_supplement.py` 在聚宽研究环境（Jupyter）的全局 API 解析与向量化过滤；User 已在聚宽导出真实 `factor` 并完成 Mac mini `--require-factors` 入库校验。
  - 已派发校准任务 `jobs/2026-12-08_001_v219_full_factor_reconcile/spec.json`，等待 Mac mini `launchd` 自动执行并拉取 `origin/runner-results` 核对三门对账指标。
- 2026-12-07 [Gemini-Laptop] **落地 Phase 1 平台解耦与通用化底座（PR #27 已合入，`docs/platform_roadmap.md` Phase 1 全部交付）**：
  - **引擎与配置体验指标（`engine/jq_compat.py`、`engine/backtester.py`）**：补齐聚宽标准 `run_weekly` / `run_monthly`（按全市场交易日历正/负序交易日触发）、按日合并持久化 `record(**kwargs)` 至 `records.json`，并在 `summary.json` 新增个人资金配置核心持有体验指标 `calmar_ratio`（卡玛比率）与 `max_underwater_days`（最长水下恢复期）及可选 `asset_groups` / `strategy_meta`。
  - **产物预聚合三级自适应解耦（`engine/artifacts.py`）**：`_build_positions` 升级为 `custom_groups`（策略自声明 `g.asset_groups`）→ `v219_sleeves`（100% 兼容 V2.19 核心卫星 6 子腿）→ `by_asset`（`<=8` 只 ETF/标的直出名称）→ `by_asset_class`（`>8` 只自动归入 A股个股/宽基行业ETF/红利价值/债券转债/黄金商品/海外QDII/货币）+ `现金`；`_build_signals` 优先消费通用 `records.json` 生成多路动态序列，自动回退兼容 V2.19 Kernel 日志解析。
  - **Worker 双主线自动发现与过滤（`worker/`）**：解除 `track2_research` 仅允许 `strategy*.py` 的硬编码限制，自动发现 `track1_live/strategy/*.py` 与 `track2_research/**/*.py`（排除 `_` / `test_*`），按需零额外开销加载同名 `.meta.json` / `quant_meta.json`，并支持 `GET /api/jobs?track=track1|track2` 服务端过滤。
  - **前端双主线工作区与动态策略表单（`web/`）**：`JobsView` 与 `CompareView` 新增 `ALL | T1 · 实盘主策略 | T2 · 新想法实验室` 双主线切换栏；`NewJobModal` 按主线分组并根据策略 `params` 动态渲染参数控件、预设按钮与手机端友好的 `+ 键值参数快捷注入`；`JobDetailView` 支持通用 `record()` 多指标芯片交互图、动态子腿色板及 `CALMAR // 卡玛·水下期` 指标卡。
  - **模板与全栈自动化测试**：更新 `templates/strategy_template.py`（附 `__QUANT_META__` 与 `g.asset_groups` 示例），新增 `tests/test_phase1_platform_decoupling.py`（49 项 Python 测试全绿）与 `worker/test/api.test.ts` 双主线发现/过滤测试（31 项 Worker 测试全绿）。
- 2026-12-07 [Gemini-Laptop] **前端首屏按需瘦身、复权/三门对账可视化适配与平台演进蓝图定稿（PR #26 已合入并部署）**。
- 2026-12-07 [GPT] **按 `plan_engine_fixes.md` 落地引擎 A~F 六组汇合修复与 46 项回归测试（PR #25 已合入 `main` `0bb5b3b`，验收记录见 `docs/engine_audit/validation_engine_fixes.md`）**。
- 2026-12-07 [Gemini-Laptop] **全平台可安装 PWA 与移动端（`<= 768px`）全面审计及原生级重构（PR #23 已合入并部署）**。
- 2026-12-07 [GPT & Grok] **双盲独立引擎审计全部完成并汇合（PR #21 `review_gpt_engine.md` + PR #22 `review_grok_engine.md` + PR #24 `plan_engine_fixes.md`）**。
- 2026-12-07 [Gemini-Laptop] **极客深色终端 UI 重构、图表色彩统一、14 个国内外参考指数叠加（PR #19、#20）与方案 A 除权派现修复（PR #18）**。

## 进行中的运行（runs）
- 刚派发校准任务：`2026-12-08_001_v219_full_factor_reconcile`（等待 Mac mini `launchd` 自动执行并回推 `origin/runner-results`）。
- 历史首轮占位因子试跑：`2026-12-02_001_v219_reconcile`、`2026-12-07_ff56535996d74a81_gui`、`2026-12-07_8ca8d107de6c4f94_gui`（均已推至 `origin/runner-results`）。

## 接下来的队列（按优先级）
1. **[核验 `2026-12-08_001_v219_full_factor_reconcile` 三门校准结果]** 拉取 `origin/runner-results` 中的 `summary.json` / `reconcile.json`，确认 `factor_overlay == "full"` 且净值/股数/信号三门对账收敛至聚宽 `85.74%` 基准，并记录入 `track1_live/MEMORY.md`。
2. **[Phase 2 个人资金金融工程与资产配置研究工具箱（按 `docs/platform_roadmap.md`）]** 规划并推进：① 全景大类资产（国内/QDII/商品/债券 ETF）与宏观底座扩展、② 资产配置专属分析面板（风险贡献占比 RC、下跌段条件相关性矩阵、滚动再平衡成本分析）、③ 在线多策略/多子腿组合拼装器（Portfolio Meta-Allocator）、④ 单/双参数敏感度高原扫描（2D Parameter Sweep）。
3. **[Track 1 & Track 2 研究推进]** 对账验收通过后，在 `Track 1` 开展 V2.19 单变量分段 A/B 优化（① 确认延迟卡档修复、② 跨腿先卖后买消除 32 笔废单、③ 熔断跟踪漏洞修复、④ 成长腿弱动量门槛），并在 `Track 2` 依托通用配置底座开展多资产配置与金融工程新课题。

## 最近决策
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-07 [Grok] v1 线上 GUI 审查简报见 `docs/web_gui/review_grok_v1.md`（已由 `Gemini-Laptop` 通过 PR #14~#17 全部落地）。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。
