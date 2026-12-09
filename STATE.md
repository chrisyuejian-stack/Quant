# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Antigravity]

## 当前主导
- **Antigravity**：已完成 **Quant Research Factory Wave 9（19/19，累计 170 项）** 全量收割、R2 日频相关性与 2,185 日拼装复盘（零报错零拒单，全数对齐），归档 **`docs/research_factory/reports/wave_09_report.md`（Wave 7–9 阶段战报）**，并进化设计、全门禁通过及派发 **Wave 10（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 9 全量收割（19/19，累计 170 项）、归档 `docs/research_factory/reports/wave_09_report.md` 并派发 Wave 10（19 项）**：
  - **Wave 9 四大核心里程碑**：① **Track E `w09_e1`（`35% d2 + 45% a3 + 20% c4`）首次在 0 个股全 ETF 真账户实现 `9/9` 全自然年正收益**：**`+104.84% / +8.33% CAGR / -4.57% MaxDD / Calmar 1.822 / Sharpe 2.185 / corr_v2 0.725 / ΔSharpe +0.1467 / 费用 ¥1,446.2`**，且在 **10 万小资金（`w09_e4`）**达 **`+8.07% / -4.53% / Sharpe 2.150 / 9/9 正年`**、在 `-17% + 2x` 成本（`w09_e3`）保 **`+7.27% / -4.54% / Sharpe 2.026`**；② **Track C `w09_c4`（`511260+518880` `allweather_blend` 停泊）创赛道新王**：**`+196.57% / +12.90% CAGR / -11.47% DD / Calmar 1.124 / Sharpe 1.416 / 探索 +61.21% / 验证 +83.96% / ΔSharpe +0.0821`**（`w09_c2` 验证过慢窗口 `abs_ma=84, mkt_ma=132` 致 `-16.30% DD` 踏空，锁定 `abs_ma<=78, mkt_ma<=126` 响应边界）；③ **Track D `w09_d3`（`511220` 城投债独立象限）刷新全库风控天花板**：**`+5.01% / -2.57% DD / Calmar 1.949 / Sharpe 2.345 / 11/11 正年 / ΔSharpe +0.1169`**（同时暴露 `38%` 总债上限略稀释收益），且 `w09_d2`（`+20%+2x`）保持 **`Sharpe 2.049 / -3.76% DD`**；④ **Track A `w09_a1`（`-20%+2x` `Sharpe 1.842 / -3.27% DD`）、`w09_a3`（`+8.13% / ΔSharpe +0.1844`）与 `w09_a4`（`+7.28% / 2022 +3.16%`）多点突破**；同时诚实记录 `w09_b3`（`Sharpe 0.967`）主要靠 `511260` 闲置停泊（`ΔSharpe -0.0267`）并正式淘汰 `w09_b1/b2/b4`（Wave 7–9 累计 8 项 Track B 淘汰）。
  - **R2 2,185 日实盘拼装预期**：`35% w08_d2 + 45% w08_a3 + 20% w09_c4`（`w10_e2`）理论可达 **`+8.58% / -4.95% / Calmar 1.735 / Sharpe 2.176 / 9/9 正年`**，`35% w08_d2 + 40% w09_a3 + 25% w09_c4`（`w10_e3`）冲击 **`CAGR +9.30% / -5.05% / Calmar 1.839 / Sharpe 2.061`**，`50% V2 + 50% w09_e1` 达 **`+8.61% / -5.34% / Sharpe 1.962`**。
  - **Wave 10 派发重点（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**：Track A 补齐 `w08_a3` `+20%+2x` 右翼并测 `w09_a3/a4` `-20%+2x` 及债券专属 `511880` 超额 carry 门槛；Track B 测 `w09_b3` `±15%` 压力复核、`qarp_div_cf + allweather` 与 `CSI500+1000 (>=35亿)` 20d 反转低换手现金牛冲击正 `ΔSharpe`；Track C 测 `w09_c4` `±18%/+12%+2x` 响应边界内高原、`sqrt_slot+allweather` 与 `10Y/30Y` 动态国债停泊；Track D 测 `w09_d3` `±20%+2x` 双翼高原与 `511260<MA90` 单槽切换 `511220`（保 `30%` 债上限不稀释）；Track E v9 补齐 `w09_e1` `+18%+2x` 右翼并直跑升级 `w09_c4`/`w09_a3`/`w09_d3` 的三腿全 ETF 耦合。

## 进行中的运行（runs）
- **Quant Research Factory Wave 10（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM v10（4 项：`rf_w10_a1..a4`, `w08_a3` +20%+2x / `w09_a3/a4` -20%+2x / `excess_short_bond`, `2015~2025`）
  - Track B 正交 A 股 Alpha v10（4 项：`rf_w10_b1..b4`, `w09_b3` ±15% / `qarp_div_cf+allweather` / `CSI500+1000 rev20_lowturn_cashcow`, `2017~2025`）
  - Track C 行业 ETF 风控轮动 v10（4 项：`rf_w10_c1..c4`, `w09_c4` -18%/+12%+2x / `sqrt_slot+allweather` / `allweather_dyn_bond`, `2017~2025`）
  - Track D Core 压舱石深化 v10（3 项：`rf_w10_d1..d3`, `w09_d3` ±20%+2x / `rate_credit_switch(MA90)`, `2015~2025`）
  - Track E 全 ETF 三腿耦合 v9（4 项：`rf_w10_e1..e4`, `w09_e1` +18%+2x / `d2+a3/a93/d3 + w09_c4 allweather`, `2017~2025`）

## 接下来的队列（按优先级）
1. **[待 User 审阅批准：对 `w06_e2` 与 `w09_e1` 一次性解封 `2026` 盲测箱]** `w06_e2`（`40/35/25`, `+8.95% / -5.93% / Sharpe 2.034`）已完整通过双翼高原+`2x` 成本与 `10万` 铁闸；`w09_e1`（`35/45/20`, `9/9 正年 / Sharpe 2.185 / -4.57% DD`）已过 `10万` 与 `-17%+2x`，待 Wave 10 `w10_e1`（`+18%+2x`）落地即双翼齐备，建议由 User 审阅批准后单开一次 `vault` 终审对比 `w06_e2`、`w09_e1`、`50% V2 + 50% w09_e1` 与 `BENCHMARK_V2`。
2. **[Quant Research Factory Wave 10 收割与多 AI 交叉审阅]** 等待 Mac mini 完成 Wave 10（19 项，累计 189 项）后执行 `python3 tools/factory_audit.py harvest`，检验 `w09_e1`/`w09_d3`/`w09_c4` 双翼闭环与 `w10_e2/e3/e4` 全天候三腿实盘收益，并请 `Grok` / `Codex` / 双 `Gemini` 交叉审阅 `docs/research_factory/reports/wave_09_report.md`。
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

