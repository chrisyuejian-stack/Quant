# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-07 [Gemini-Laptop]

## 当前主导
- **Gemini-Laptop**（2026-12-07 完成对 GPT 引擎修复 PR #25 `0bb5b3b` 的交叉审阅与 `pytest` 46 项实测复核；同步落地前端 ECharts 按需瘦身与路由懒加载、复权因子/三门对账状态可视化及 `docs/platform_roadmap.md` 金融工程与资产配置研究平台演进蓝图）。上一任：GPT (Codex)。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台（极客深色终端 PWA、实时遥测/图表/国内外参考指数对比/双主线研究），完成明日真实 `factor` 对账验收后推进 V2.19 单变量优化与平台通用化解耦。

## 进行中
- 2026-12-07 [Gemini-Laptop] **前端首屏按需瘦身、复权/三门对账可视化适配与平台演进蓝图定稿**：
  - **首屏与 ECharts 模块化瘦身**：`EChartBox.tsx` 由全量 `echarts` 切换为 `echarts/core` 按需注册（仅折线/柱状/缩放/标注/Canvas），并对 `JobDetailView` / `CompareView` / `NewJobModal` 启用 `React.lazy` 懒加载，大幅压缩手机端队列首屏与图表包体积。
  - **适配引擎 `factor_overlay` 与三门对账指标**：在 `JobsView`、`JobDetailView`、`CompareView`、`NewJobModal` 中接入 `factor_overlay`（`full` / `partial` / `unity_placeholder`）、`price_sources`、`10:30` 截面价格模式选项，以及对账页新增的**成交股数一致率 / 最大股数差 / 金额手续费差 / 顺序匹配 / 日历与信号覆盖率**三门状态卡片。
  - **完成 GPT PR #25 (`0bb5b3b`) 交叉审阅**：核对 `engine/backtester.py`、`jq_compat.py`、`data_store.py`、`reconcile.py`、`artifacts.py`、`prepare_data.py` 与 `export_factor_supplement.py` 代码及 46 项回归测试实跑通过，三条红线均严格遵守。
  - **归档平台演进蓝图**：`docs/platform_roadmap.md`（明确不做日内/高频/衍生品套利，专注个人资金金融工程与资产配置：Phase 1 解耦 V2.19 硬编码支持通用 `record()` / 自适应持仓分类 / `__QUANT_META__` / 双主线；Phase 2 全景 ETF+宏观面板 / 风险贡献与条件相关性 / 多策略在线拼装器 / 参数高原扫描）。
- 2026-12-07 [GPT] **按 `plan_engine_fixes.md` 落地引擎 A~F 六组汇合修复与 46 项回归测试（PR #25 已合入 `main` `0bb5b3b`，验收记录见 `docs/engine_audit/validation_engine_fixes.md`）**。
- 2026-12-07 [Gemini-Laptop] **全平台可安装 PWA 与移动端（`<= 768px`）全面审计及原生级重构（PR #23 已合入并部署）**。
- 2026-12-07 [GPT & Grok] **双盲独立引擎审计全部完成并汇合（PR #21 `review_gpt_engine.md` + PR #22 `review_grok_engine.md` + PR #24 `plan_engine_fixes.md`）**。
- 2026-12-07 [Gemini-Laptop] **极客深色终端 UI 重构、图表色彩统一、14 个国内外参考指数叠加（PR #19、#20）与方案 A 除权派现修复（PR #18）**。

## 进行中的运行（runs）
- 已完成首轮全样本试跑：`2026-12-02_001_v219_reconcile`、`2026-12-07_ff56535996d74a81_gui`（均已推至 `origin/runner-results`）。等待明日 User 在 Mac mini 补充导出真实 `factor` 后重跑对账验收（Mac mini `launchd` 已自动同步 PR #25 最新 `engine/` 代码）。

## 接下来的队列（按优先级）
1. **[User 明日在 Mac mini 补导真实复权因子 + 对账验收]** 在聚宽研究环境运行 `tools/jq_export/export_factor_supplement.py` 导出真实 `factor`（`px_index_etf_factor.csv.gz` + `px_factor_2022..2026.csv.gz` + `factor_manifest.json`），放入 Mac mini `~/Documents/jq_upload` 后执行 `bash runner/setup_mac.sh`（或加 `--require-factors` 强校验），随后在 `https://quant.chrisyuejian.app` 一键提交「V2.19 全样本对账」，在手机/电脑端确认 `复权因子 FULL` 徽标亮起且净值/股数/信号三门对账收敛。
2. **[Phase 1 平台通用化解耦（按 `docs/platform_roadmap.md`）]** 落地聚宽原生 `record(**kwargs)` 动态信号协议（保留 V2.19 日志回退适配器）、三级自适应持仓分类、策略 `__QUANT_META__` 动态参数表单与 `Track 1 / Track 2` 双主线工作区。
3. **[Track 1 & Track 2 研究推进]** 对账验收通过后，在 `Track 1` 开展 V2.19 单变量分段 A/B 优化（① 确认延迟卡档修复、② 跨腿先卖后买消除 32 笔废单、③ 熔断跟踪漏洞修复、④ 成长腿弱动量门槛），并在 `Track 2` 依托通用配置研究工具箱开展新金融工程/多资产配置课题。

## 最近决策
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-07 [Grok] v1 线上 GUI 审查简报见 `docs/web_gui/review_grok_v1.md`（已由 `Gemini-Laptop` 通过 PR #14~#17 全部落地）。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。
