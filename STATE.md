# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Antigravity]

## 当前主导
- **Antigravity**：已完成 **Quant Research Factory Wave 7（19/19，累计 132 项）** 全量收割、R2 日频相关性与 2,185 日拼装复盘（零报错零拒单，全数对齐），并进化设计、全门禁通过及派发 **Wave 8（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 7 收割（19/19，累计 132 项）并派发 Wave 8（19 项）**：
  - **Wave 7 两大核心里程碑**：① **`w06_e2`（`40/35/25` 全 ETF 帕累托新王）全面通过 `±20%` 双翼高原+`2x` 成本与 `10万` 小资金三道铁闸**：`w07_e1`（`-20%+2x`: `+7.46% / -5.49% DD / Calmar 1.360 / Sharpe 1.860`）、`w07_e2`（`+20%+2x`: `+8.62% / -6.07% DD / Calmar 1.421 / Sharpe 1.881`）、`w07_e3`（`10万`: **`+8.68% / -5.88% DD / Calmar 1.478 / Sharpe 2.015 / 0 拒单`**），正式具备**提请 User 批准一次性开启 `2026` 封存盲测箱**资格；② **Track A `w07_a3`（`comm11_credit` 纳入 `511220` 城投债 + `511090` 30Y 国债）实现重大突破**：**`+6.66% / -3.84% MaxDD（赛道最低）/ Calmar 1.736 / Sharpe 1.891（赛道新高）/ 11/11 全正年 / corr_v2 0.390（23-25 仅 0.239）/ vs 行业树 corr 0.226（23-25 仅 0.100）/ ΔSharpe +0.1831`**。
  - **其余四赛道复盘与淘汰诊断**：① **Track A**：`w07_a1` 通过 `erc_ortho` `-20%+2x` 闭环（`+7.05% / -4.99% / Sharpe 1.683 / 11/11`）；② **Track B**：**淘汰 `w07_b3`（`ind_neutral_qarp` `+4.28% / -13.86% / Calmar 0.309` ❌）** 与 `w07_b1`（`smooth_300` 混杂压低验证期至 `+20.8%` ❌）；`w07_b4`（`res_mom_qarp`）压出赛道最低回撤 **`-8.74% / 8/9 正年`** 但被 `smooth_300` + `5%` 控波过度限流；③ **Track C**：`w07_c1` 完成 `w05_c3` 纯净 `2x` 压力测试（`+10.74% / Sharpe 1.207`），`w07_c4`（`lw_ewma20 HRP`）达 **`+11.22% / -12.22% / Sharpe 1.260 / ΔSharpe +0.0444`**，`w07_c2` 获 `8/9 正年 / corr 0.531` 但确认 `slot_fill * breadth_damp` 在 2024 叠加 `mkt_bear_cap` 三重衰减少赚 `20.4pp`（`+3.0%` vs `+23.4%`，并导致 `w07_e4` 2024 仅 `+10.3%`）；淘汰 `w07_c3`（`residual_ir + 7.2% + 双重衰减`, `ΔSharpe -0.0229`）；④ **Track D**：`w07_d3`（`downside_days` 相关性防线）达 **`+6.48% / -4.18% / Calmar 1.550 / Sharpe 1.961 / 11/11 正年`**，避开 2024 误砍（`+19.3%`）；诊断 `w07_d2` 与 `w06_d3` 逐比特重合（`496` 笔）系因商品象限稀释矩阵均值相关导致 `0.32` 阈值从未触发。
  - **Wave 8 派发重点（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**：Track A 对 `w07_a3` 执行 `±20%+2x` 双翼高原并测试释放 `tv=0.075`+双速共振与单槽最优债券动态轮动；Track B 对纯净 `w06_b3`（无 `smooth_300`）补齐双翼高原、释放 `w07_b4` 至 `7%` 控波、并上线低贝塔 `1/PCF` 自由现金流防御核；Track C 对 `w07_c4` 执行 `±20%+2x` 高原、用单因子 `sqrt_slot` 修复 `w07_c2` 2024 过度阻尼并测试 `MA60` 国债趋势停泊；Track D 对 `w07_d3` 做紧高原 `2x`、修复 `w07_d2` 商品相关性稀释并首测非对称下行半协方差 `HRP`；Track E v7 将 `Credit-TSMOM + LW_EWMA20 Sector + sqrt_slot + Downside Core` 全面耦合实测 `40/35/25`、`35/40/25`、`2x` 成本与 `10万` 小资金压测冲击 `9/9` 全正年与 `Sharpe >= 2.15`。

## 进行中的运行（runs）
- **Quant Research Factory Wave 8（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM v8（4 项：`rf_w08_a1..a4`, `w07_a3 comm11_credit ±20% 2x` / `tv=0.075+dual_speed_agree` / `best_bond_single` 单槽最优债券轮动, `2015~2025`）
  - Track B 正交 A 股 Alpha v8（4 项：`rf_w08_b1..b4`, 纯净 `w06_b3` ±20%高原与`30%`死区`2x`成本 / `res_mom_qarp` 无限流`7%`控波 / `defensive_bab_cf` 低贝塔 `1/PCF` 现金流核, `2017~2025`）
  - Track C 行业 ETF 风控轮动 v8（4 项：`rf_w08_c1..c4`, `w07_c4 lw_ewma20 HRP` ±20%高原`2x` / `sqrt_slot` 单因子修复2024阻尼 / `MA60` `511260` 国债趋势避风港, `2017~2025`）
  - Track D Core 压舱石深化 v8（3 项：`rf_w08_d1..d3`, `w07_d3` `-20% 2x` / 核心五象限下行相关性修复商品象限防线 / `lw_downside_ewma30` 非对称下行半协方差 `HRP`, `2015~2025`）
  - Track E 全 ETF 三腿耦合 v7（4 项：`rf_w08_e1..e4`, `Credit-TSMOM + LW_EWMA20 Sector + sqrt_slot + Downside Core` `40/35/25`、`35/40/25`、`2x` 成本与 `10万` 压测, `2017~2025`）

## 接下来的队列（按优先级）
1. **[待 User 审阅批准：对 `w06_e2` 一次性解封 `2026` 盲测箱]** `w06_e2`（`40/35/25` 全 ETF）已完整通过 `w07_e1/e2`（`±20%+2x` 成本 `Sharpe 1.860~1.881`, `MaxDD -5.49%~-6.07%`）与 `w07_e3`（`10万` 资金 `+8.68% / -5.88% / Sharpe 2.015`），建议 User 审阅批准后单开一次 `vault` 终审对比 `w06_e2`、`50% V2 + 50% w06_e2` 与 `BENCHMARK_V2`。
2. **[Quant Research Factory Wave 8 收割与《Wave 7–9 战报》归档前推进]** 等待 Mac mini 完成 Wave 8（19 项，累计 151 项）后执行 `python3 tools/factory_audit.py harvest`，重点检验 `w08_e1/e2` 是否实现全 ETF **`9/9` 全正年 & `Sharpe >= 2.15`**，并向 Wave 9（下一份 3 波里程碑战报）推进。
3. **[聚宽云端对账与模拟盘上线]** 待聚宽回测节点恢复后，User 在聚宽粘贴 `core_satellite_v2_jq_standalone.py`（`main` @ `3dbff69`）跑 `2023-01-03 ~ 2026-08-14`（`25万`），与 Mac mini 基准 **`+62.27% / -4.36% / 700 笔`** 对账并检查 pickle 体积后挂模拟盘。



## 最近决策
- 2026-12-08 [User] 要求先完成 T-2 核验归档与母组合拼装分析，并深入评估 **Track 2 成为未来主线（Core）** 的可行性。
- 2026-12-08 [User] 明确双线并行分工：`Gemini-Mac` 主跑 Track 2、`Gemini-Laptop` 主跑 Track 1（物理文件与 MEMORY 严格隔离，共用 Mac mini 自动任务队列）。
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。

