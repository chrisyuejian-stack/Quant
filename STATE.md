# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Antigravity]

## 当前主导
- **Antigravity**：已完成 **Quant Research Factory Wave 10（19/19，累计 189 项）** 全量收割、R2 日频相关性与 2,185 日拼装复盘（零报错零拒单，全数对齐），并进化设计、全门禁通过及派发 **Wave 11（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 10 全量收割（19/19，累计 189 项）并派发 Wave 11（19 项）**：
  - **Wave 10 四大核心突破与双翼闭环**：① **Track E 全 ETF 全面破局 & `w09_e1` 完整通过全部铁闸**：`w10_e1`（`w09_e1 +18%+2x`：`+7.47% / -4.58% DD / Calmar 1.632 / Sharpe 1.937`）配对 `w09_e3` 补全 `w09_e1` 双翼高原闭环（随时具备申请开封 `2026` 盲测资格）；**`w10_e2`**（`35% d2 + 45% a3 + 20% w09_c4`）在 25 万账户实现 **`+8.54% CAGR / -4.60% DD / Calmar 1.856 / Sharpe 2.180 / 9/9 全正年 (2018 +2.2%, 2022 +0.6%) / ΔSharpe +0.1493`**；**`w10_e3`**（`35% d2 + 40% w09_a3 + 25% w09_c4`）全 ETF 达 **`+9.25% CAGR`（正面超越 `BENCHMARK_V2` `+8.87%`）/`-4.86% DD / Calmar 1.902 / Sharpe 2.064`**；**`w10_e4`** 达成 **`9/9` 正年 & `-4.26% DD / Calmar 1.915 / Sharpe 2.165`**；② **Track C `w10_c4`（`10Y/30Y` 动态趋势国债+黄金全天候停泊 + `band=0.04`）刷新赛道全维度纪录**：**`+202.13% / +13.14% CAGR / -11.08% DD / Calmar 1.186 / Sharpe 1.436 / 验证 +82.59% / ΔSharpe +0.0902`**，`w10_c3`（`sqrt_slot+allweather`）达 `8/9` 正年 / `Sharpe 1.402`；同时 `w10_c2`（`abs_ma=78, mkt_ma=126` 致 2024 仅 `+3.5%`）进一步坐实响应上沿 `abs_ma <= 74, mkt_ma <= 122`；③ **Track A `w10_a4`（债券专属 `511880` 60d carry 超额门槛）突破**：**`+8.68% CAGR / -6.34% DD / Calmar 1.369 / Sharpe 1.619 / 11/11 正年 / ΔSharpe +0.1908`**，且 `w10_a1`（`+7.36% / Sharpe 1.694`）补全 `w08_a3` 双翼高原；④ **Track D `w09_d3` 闭环双翼高原 & 暴露现金稀释**：`w10_d1/d2`（`±20%+2x`）以 **`Sharpe 2.190~2.444 / -2.20%~-2.76% DD`** 闭环 `w09_d3`，`w10_d3`（单槽切换 `511220`）得 `⚖️ HOLD`（`Calmar 1.510 / Sharpe 1.842`）；Track B `w10_b3` 首破 `Sharpe 1.023`（`ΔSharpe -0.0272`）并正式淘汰 **`w10_b4`**（`CSI500+1000` 20d 反转低换手 `+2.60% / Sharpe 0.408 / ΔSharpe -0.1912` ❌）。
  - **R2 2,185 日实盘拼装预期**：耦合 `w10_a4 + w10_c4` 后，`35% w08_d2 + 45% w10_a4 + 20% w10_c4`（`w11_e3`）理论可达 **`+9.42% CAGR / -4.97% DD / Calmar 1.893 / Sharpe 2.091 / 9/9 全正年`**，`35% w09_d3 + 45% w10_a4 + 20% w10_c4`（`w11_e4`）理论可达 **`+8.70% CAGR / -4.50% DD / Calmar 1.934 / Sharpe 2.151 / 9/9 全正年`**。
  - **Wave 11 派发重点（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**：Track A 对 `w10_a4` 跑 `±20%+2x` 双翼、补齐 `w09_a4` 右翼并测试 `multi_bucket(cap=2) + excess_short_bond + downside_ewma30`；Track B 对 `w10_b3` 跑 `-15%+2x` 高原并攻坚 **个股级 `MA90` 双动量过滤（不切大盘一刀切）+ 低贝塔高股息贵族 + `10Y/30Y` 动态停泊**（作为是否冻结 Track B 主动个股扩编的终极检验）；Track C 对 `w10_c4` 跑 `-15%/+10%+2x` 响应区内双翼、耦合 `sqrt_slot + dyn_bond` 及测试 `MA30` 快退缓冲降档；Track D 测试常态 `50%/80%` 债限溢出再投入非债风险平价象限（`+ 5.5%` 波动封顶）与 `511260/511220` 平滑倾斜；Track E v10 对 `w10_e2` 跑 `±18%/+15%+2x` 双翼并实测 `w11_e3/e4` 全冠军耦合真账户效果。

## 进行中的运行（runs）
- **Quant Research Factory Wave 11（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM v11（4 项：`rf_w11_a1..a4`, `w10_a4` ±20%+2x / `w09_a4` +20%+2x / `cap2+excess_short+downside`, `2015~2025`）
  - Track B 正交 A 股 Alpha v11（4 项：`rf_w11_b1..b4`, `w10_b3` -15%+2x / 个股级 `MA90` 双动量 / `lowbeta_div_fcf` / `allweather_dyn_bond`, `2017~2025`）
  - Track C 行业 ETF 风控轮动 v11（4 项：`rf_w11_c1..c4`, `w10_c4` -15%/+10%(abs_ma<=74)+2x / `sqrt_slot+dyn_bond` / `MA30` 快退缓冲, `2017~2025`）
  - Track D Core 压舱石深化 v11（3 项：`rf_w11_d1..d3`, `w09_d3` 债限溢出 50%/80%(5.5%封顶)再投入非债象限 / `511260+511220` 平滑倾斜, `2015~2025`）
  - Track E 全 ETF 三腿耦合 v10（4 项：`rf_w11_e1..e4`, `w10_e2` -18%/+15%+2x / `d2+a104+c104` / `d3+a104+c104`, `2017~2025`）

## 接下来的队列（按优先级）
1. **[待 User 审阅批准：对 `w06_e2` 与 `w09_e1` 一次性解封 `2026` 盲测箱]** `w06_e2`（`40/35/25`, `+8.95% / -5.93% / Sharpe 2.034`）与 **`w09_e1`（`35/45/20`, `+8.33% / -4.57% / Sharpe 2.185 / 9/9 正年`）均已完整通过双翼高原+`2x` 成本与 `10万` 铁闸**（`w10_e1` 落地完赛），建议由 User 审阅批准后单开一次 `vault` 终审对比 `w06_e2`、`w09_e1`、`50% V2 + 50% w09_e1` 与 `BENCHMARK_V2`。
2. **[Quant Research Factory Wave 11 收割与 Wave 10–12 战报归档]** 等待 Mac mini 完成 Wave 11（19 项，累计 208 项）后执行 `python3 tools/factory_audit.py harvest`，检验 `w11_e3/e4` 全冠军冲 `+9.4% / 9/9`、`Track D` 溢出再投入与 `Track B` 个股 `MA90` 双动量终极裁决，并派发 Wave 12。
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

