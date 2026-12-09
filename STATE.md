# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Antigravity]

## 当前主导
- **Antigravity**：已完成 **Quant Research Factory Wave 11（19/19，累计 208 项）** 全量收割、R2 日频相关性/仓位归因与 2,185 日拼装复盘（零报错零拒单，全数对齐），并进化设计、全门禁通过及派发 **Wave 12（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 11 全量收割（19/19，累计 208 项：`17 🔬 / 2 ⚖️ / 0 ❌`）并派发 Wave 12（19 项）**：
  - **Wave 11 五大突破与实证洞见**：① **Track E `w11_e4`（`35% d3 + 45% w10_a4 + 20% w10_c4`）全指标严格帕累托碾压 `BENCHMARK_V2`**：在 25 万真账户达成 **`+8.93% CAGR / -4.15% MaxDD / Calmar 2.154 / Sharpe 2.178 / 9/9 全正年 (2018 +1.8%, 2022 +0.3%) / 水下 161d / 费用 ¥1,680.5 / corr_v2 0.689 / ΔSharpe +0.1630`**（`0` 个股全面胜出 `V2` `+8.87% / -7.27% / 1.220 / 1.588 / 8/9`）；**`w11_e3`** 达 **`+9.59% CAGR / -4.72% DD / Calmar 2.035 / Sharpe 2.123`**；`w11_e1/e2` 闭环 `w10_e2` 双翼高原（`Sharpe 2.047 / 1.949`）；② **Track C `w11_c4`（`MA30` 快退减半缓冲 + `10Y/30Y` 动态债停泊）刷新全维度纪录**：**`+201.92% / +13.13% CAGR / -10.19% DD / Calmar 1.289 / Sharpe 1.469 / 8/9 正年 / ΔSharpe +0.1028`**（赛道首次跨过 `+0.10`）；同时 `w11_c2`（`abs_ma=74, mkt_ma=122`, `2024 +5.4% / -15.60% DD`）精准锁死安全上沿 **`abs_ma <= 72, mkt_ma <= 120`**；③ **Track D `w11_d1`（常态 `50%` 债限溢出再投入非债象限）消除现金稀释**：将 `短债盾牌` 均值从 `w09_d3` 的 `37.5%` 压降至 `21.0%`，CAGR 跃升 **`+2.65pp/yr` 至 `+7.66% / -4.70% DD / Calmar 1.631 / Sharpe 1.845 / 11/11 正年 (2022 +1.6%) / ΔSharpe +0.1042`**（`w11_d2/d3` 触发 `⚖️ HOLD`，因黄金商品最高占 `43.2%` 且 `5.5%` 封顶偏松致 2020-03 回撤 `-5.86%`）；④ **Track A 双翼闭环 & `w11_a4` 晋级**：`w11_a1/a2` 闭环 `w10_a4` 双翼高原，`w11_a3` 补全 `w09_a4` 右翼，**`w11_a4`**（`multi_bucket cap2 + excess_short_bond + downside_ewma30`）录得 **`+7.64% / -5.89% / Sharpe 1.637 / 11/11 正年 / corr_v2 0.430 / ΔSharpe +0.1872 / 费用 ¥1,951.6`**；⑤ **Track B 首破 `Sharpe 1.375` 与诚实归因**：`w11_b3/b4`（个股 `MA90` 双动量 + 全天候停泊）跃升至 **`Sharpe 1.335/1.375, MaxDD -4.55%/-4.78%, 8/9 正年, ΔSharpe +0.0677/+0.0710`**，但 R2 `positions.json` 归因拆解揭示其仅 `13.1%~14.7%` 资金在个股、`~80%` 停泊于 `511260/511090/518880`（贡献 `+35.7%~+39.6%`，而 `lowbeta_div_fcf` 股票腿本身贡献 `+10.24%` 远胜 `QARP` `+3.83%~+6.02%`），Wave 12 将执行双翼高原及 `short_only` 去债金伪装消融裁决。
  - **R2 2,185 日实盘拼装预期**：将 `w11_e4` 升级耦合 **`35% w11_d1 + 45% w10_a4 + 20% w11_c4`**（`w12_e4`），理论可达 **`+9.75% CAGR / -4.75% MaxDD / Calmar 2.054 / Sharpe 2.091 / 9/9 全正年 (2018 +1.08%, 2022 +0.33%)`**。
  - **Wave 12 派发重点（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**：Track A 对 `w11_a4` 跑 `±20%+2x` 双翼，耦合 `best_bond + downside_ewma30 + 低CN倾斜(0.20)` 与 **跨资产四象限席位上限（股2/债1/商2/外2）**；Track B 对 `w11_b3/b4` 跑 `±18%+2x` 高原，同时执行 **`short_only` 纯短融去债金伪装消融**与 **`target_vol_direct` ~35% 真实股票仓位暴露**终极检验；Track C 对 `w11_c4` 跑响应区内 `-15%/+12%(abs_ma<=72,mkt_ma<=120)+2x` 双翼、耦合 `sqrt_slot + MA30` 及 **非对称下行半协方差 HRP（`lw_downside20`）**；Track D 对 `w11_d1` 跑 `±20%+2x` 双翼及 **黄金商品封顶 `28%` + `4.6%` 事前控波**；Track E v11 对 `w11_e4` 跑 `-18%/+15%+2x` 双翼与 **`10 万` 小资金压测**，并实测 **`w12_e4`（`35% w11_d1 + 45% w10_a4 + 20% w11_c4`）** 真账户冲击 **`+9.8% / 9/9`**！

## 进行中的运行（runs）
- **Quant Research Factory Wave 12（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM v12（4 项：`rf_w12_a1..a4`, `w11_a4` ±20%+2x / `best_bond+downside+cn0.20` / 跨资产四象限席位上限, `2015~2025`）
  - Track B 正交 A 股 Alpha v12（4 项：`rf_w12_b1..b4`, `w11_b3/b4` ±18%+2x / `short_only` 去债金消融 / `target_vol_direct` ~35% 暴露实测, `2017~2025`）
  - Track C 行业 ETF 风控轮动 v12（4 项：`rf_w12_c1..c4`, `w11_c4` -15%/+12%(abs_ma<=72)+2x / `sqrt_slot+MA30` / `lw_downside20` 半协方差 HRP, `2017~2025`）
  - Track D Core 压舱石深化 v12（3 项：`rf_w12_d1..d3`, `w11_d1` ±20%+2x / 黄金商品 `28%` 封顶+`4.6%` 事前控波, `2015~2025`）
  - Track E 全 ETF 三腿耦合 v11（4 项：`rf_w12_e1..e4`, `w11_e4` -18%/+15%+2x / `10万` 压测 / `d111+a104+c114` 全 Wave 11 冠军耦合, `2017~2025`）

## 接下来的队列（按优先级）
1. **[待 User 审阅批准：对 `w06_e2`、`w09_e1` 与（待 Wave 12 双翼闭环后的）`w11_e4` 一次性解封 `2026` 盲测箱]** `w06_e2`（`+8.95% / -5.93% / Sharpe 2.034`）与 **`w09_e1`（`+8.33% / -4.57% / Sharpe 2.185 / 9/9 正年`）均已完整通过双翼高原+`2x` 成本与 `10万` 铁闸**；**`w11_e4`（`+8.93% / -4.15% / Calmar 2.154 / Sharpe 2.178 / 9/9`）** 待 Wave 12 `w12_e1..e3` 落地后亦将双翼+`10万`全通关，建议届时由 User 统一批准单开一次 `vault` 终审对比 `w06_e2`、`w09_e1`、`w11_e4`、`50% V2 + 50% w11_e4` 与 `BENCHMARK_V2`。
2. **[Quant Research Factory Wave 12 收割与《Wave 10–12 阶段战报》归档]** 等待 Mac mini 完成 Wave 12（19 项，累计 227 项）后执行 `python3 tools/factory_audit.py harvest`，检验 `w12_e4`（`35% d111 + 45% a104 + 20% c114`）真账户表现、`w11_e4` 双翼+`10万` 闭环及 Track B 去债金归因终裁，写入 `docs/research_factory/reports/wave_12_report.md` 并派发 Wave 13。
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

