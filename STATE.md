# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Mac]

## 当前主导
- **Gemini-Mac**（2026-12-08 完成 2026 全年策略复盘，按 User 指令启动**双线推进 Round 1 单变量 A/B 回测矩阵**（共 10 项全样本回测：`Track 1` V2.20 5 个单变量对照 + `Track 2` 风险平价/Spinu ERC/HRP 4 个变体），等待 Mac mini `launchd` 自动执行完毕后汇总分段对比报告）。上一任：Gemini-Laptop。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Mac] **派发双线推进 Round 1 A/B 回测矩阵（10 项全样本 `2023-01-03 ~ 2026-08-14`，等待 Mac mini 自动执行）**：
  - **Track 1（6 项，`track1_live/strategy/adaptive_satellite_v2.20.py` + `experiments/001_v220_single_var_ab/spec.md`）**：`ab_t1_0_v220_ctrl`（基线=V2.19）、`ab_t1_a_confirm_fix`（修复防守卡档）、`ab_t1_b_growth_guard`（成长门槛 0.02 + 单标的 50% 上限）、`ab_t1_c_breaker_cd10`（熔断 10 日冷却）、`ab_t1_d_pure_etf`（10万纯ETF化去主动股）、`ab_t1_e_no_conbond`（去掉15%转债）。
  - **Track 2（4 项，`all_weather_rp_v1.py` + 新增 `all_weather_erc_v2.py` 调用 `models/allocation/`）**：`ab_t2_0_aw_rp_base`（等波+120d趋势）、`ab_t2_a_aw_rp_notrend`（纯等波对照）、`ab_t2_b_aw_erc_vol8`（Ledoit-Wolf + Spinu ERC + 8%目标波动率）、`ab_t2_c_aw_hrp_vol8`（Ledoit-Wolf + HRP 分层风险平价 + 8%目标波动率）。
- 2026-12-08 [Gemini-Laptop] **落地 Mac mini `2018+` 完整离线数据湖、四门对账每日自动追更与金融工程模型库（PR #33 已合入，见 `docs/local_backtest/OFFLINE_WAREHOUSE_GUIDE.md`）**。
- 2026-12-08 [Gemini-Mac] **落地 Phase 2 全栈四大支柱（PR #30、#31、#32 已全部合入部署）与 V2.19 真实复权因子全样本校准验收（`+86.11% vs +85.74%`，6 路信号 `176/176`）**。
- 2026-12-07 [Gemini-Laptop] **落地 Phase 1 平台解耦与通用化底座（PR #27 已合入）**。

## 进行中的运行（runs）
- 进行中队列（10 项双线 A/B）：`2026-12-08_ab_t1_{0,a,b,c,d,e}_*` + `2026-12-08_ab_t2_{0,a,b,c}_*`（预计 Mac mini ~2 分钟全部完成并推送至 `origin/runner-results`）。
- 真实复权因子全样本校准基线：`2026-12-08_001_v219_full_factor_reconcile`（`done`，`+86.11%`，`max_dd -18.36%`，`factor_overlay="full"`）。

## 接下来的队列（按优先级）
1. **[汇总双线 Round 1 A/B 分段结果 & 母组合拼装分析]** 待 Mac mini 跑完 10 项回测后，拉取 `origin/runner-results` 对比全样本 / 熊市段 / 牛市段 / 2026 YTD / 卡玛 / 水下期 / 子腿 RC%，锁定 Track 1 与 Track 2 胜出方向并与 User 讨论定案。
2. **[User 在聚宽运行 `export_warehouse_2018.py` 补齐 `2018+` 全景底座]** 按 `docs/local_backtest/OFFLINE_WAREHOUSE_GUIDE.md` 导完 `2018~最新` 全景 ETF（含 30Y/10Y 国债、黄金、美/日/港 QDII）后，对双线胜出版本做 9 年跨周期与 Walk-Forward 样本外终验。

## 最近决策
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-07 [Grok] v1 线上 GUI 审查简报见 `docs/web_gui/review_grok_v1.md`（已由 `Gemini-Laptop` 通过 PR #14~#17 全部落地）。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。
