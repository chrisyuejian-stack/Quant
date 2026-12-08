# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Mac]

## 当前主导
- **Gemini-Mac**（2026-12-08 完成真实复权因子全样本校准验收 `86.11% vs 85.74%` + 6 路信号 `176/176` 全零误差，并落地 **Phase 2 Slice 1**：P2-2 组合风险工程与持有体感诊断面板 + P2-3 多策略在线组合拼装器 Portfolio Blender）。上一任：Gemini-Laptop。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台（极客深色终端 PWA、实时遥测/图表/国内外参考指数对比/双主线研究/风险工程/组合拼装/参数高原），推进 Phase 2 全栈工具箱与 Track 1 / Track 2 研究。

## 进行中
- 2026-12-08 [Gemini-Mac] **落地 Phase 2 Slice 1（P2-2 组合风险工程与持有体感 + P2-3 多策略在线组合拼装器）**：
  - **引擎产物预聚合升级（`engine/artifacts.py`）**：
    - `curve.json` 新增可选 `experience`：任意日入场持有 1 年（244d）/ 6 个月（122d）胜率、中位数、最差 5%/极值与回报分布直方图、Top 5 历史水下回撤修复周期、基于基准 ±15% 峰谷自动切分的动态牛熊段；
    - `positions.json` 新增可选 `risk_analytics`：基于 `MV_t - MV_{t-1} - NetFlow_t` 精确盯市恒等式的 Cariño 对数收益归因、欧拉风险贡献（`RC%`，`ΣRC ≈ 100%`）、最大回撤窗子腿归因，以及**常态全期 vs 危机下跌期（最差 20% 交易日）条件相关性矩阵 + 危机飙升 `Δρ`**；
    - 新增 `tests/test_phase2_risk_analytics.py` 回归测试（51 项 Python 测试全绿）。
  - **前端风险工程面板与组合拼装器（`web/`）**：
    - `web/src/utils/portfolioAnalytics.ts`：提供客户端持有体感兼容回退计算（旧运行立即可用）与多策略组合拼装引擎（支持等波风险平价 / 等权 / 自定义滑块、月度/季度/不调仓再平衡、可调单边 bps 摩擦成本、回撤压缩与夏普增益、Cariño 收益归因与欧拉 `RC%`、策略间常态 vs 危机条件相关性）；
    - `JobDetailView` 新增 **`风险工程与持有体感`** Tab（`RiskEngineeringPanel.tsx`），`CompareView` 新增 **`★ 组合拼装器 // PORTFOLIO BLENDER`** 模式切换（`PortfolioBlenderPanel.tsx`）。
- 2026-12-08 [Gemini-Mac] **Mac mini 真实复权因子全样本校准验收完成**：`2026-12-08_001_v219_full_factor_reconcile`（14.76s，`factor_overlay="full"`）总收益 `+86.11%` vs 聚宽官方 `+85.74%`（`+0.37pp`）、6 路信号 `176/176` 全零误差、日收益相关 `0.9915`，已记入 `track1_live/MEMORY.md`。
- 2026-12-07 [Gemini-Laptop] **落地 Phase 1 平台解耦与通用化底座（PR #27 已合入，`docs/platform_roadmap.md` Phase 1 全部交付）**。

## 进行中的运行（runs）
- 真实复权因子全样本校准基线：`2026-12-08_001_v219_full_factor_reconcile`（`done`，`+86.11%`，`max_dd -18.36%`，`factor_overlay="full"`，已推至 `origin/runner-results`）。
- 历史首轮占位因子试跑：`2026-12-02_001_v219_reconcile`、`2026-12-07_ff56535996d74a81_gui`、`2026-12-07_8ca8d107de6c4f94_gui`。

## 接下来的队列（按优先级）
1. **[Phase 2 Slice 2：P2-4 防过拟合参数高原扫描（1D/2D Batch Sweep）]** 在 `worker/` 新增 `POST /api/sweeps`（单次 GitHub commit 原子批量创建 ≤25 个网格任务）与 `GET /api/sweeps`，在 `web/` `NewJobModal` 增加 1D/2D 网格扫描入口，并上线一维敏感度曲线与二维参数高原热力图（夏普 / 卡玛 / 回撤 / 换手）。
2. **[Phase 2 Slice 3：P2-1 全景场内配置数据底座 + 宏观定价锚]** 编写 `tools/jq_export/export_allocation_universe.py`（~40 只核心配置 ETF：宽基/红利低波/国债政金债转债/黄金商品/海外 QDII/货币 + 中债10Y/ERP/宽基估值分位）并在 `engine/data_store.py` 支持无损叠加加载。
3. **[Track 1 & Track 2 研究推进]** 在 `Track 1` 开展 V2.19 单变量分段 A/B 优化（① 确认延迟卡档修复、② 跨腿先卖后买消除 32 笔废单、③ 熔断跟踪漏洞修复、④ 成长腿弱动量门槛），并在 `Track 2` 依托通用配置底座开展多资产配置与金融工程新课题。

## 最近决策
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-07 [Grok] v1 线上 GUI 审查简报见 `docs/web_gui/review_grok_v1.md`（已由 `Gemini-Laptop` 通过 PR #14~#17 全部落地）。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。
