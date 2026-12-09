# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Antigravity]

## 当前主导
- **Antigravity**：已完成 **Quant Research Factory Wave 8（19/19，累计 151 项）** 全量收割、R2 日频相关性与 2,185 日拼装复盘（零报错零拒单，全数对齐），并进化设计、全门禁通过及派发 **Wave 9（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 8 收割（19/19，累计 151 项）并派发 Wave 9（19 项）**：
  - **Wave 8 四大核心里程碑**：① **Track A `w07_a3`（`comm11_credit`）通过双翼高原+`2x`成本闭环**（`w08_a1` `-20%+2x`: **`+6.06% / -2.76% MaxDD / Calmar 2.197 / Sharpe 1.954 / 11/11 正年 / corr_v2 0.368 / ΔSharpe +0.1906`**；`w08_a2` `+20%+2x`: `+7.27% / -5.03% / Sharpe 1.790`），且 **`w08_a3`（`dual_speed_agree + tv=0.075`）创全库最高 `20% ΔSharpe = +0.1983`**（`corr_v2=0.382`, `23-25: 0.212`），`w08_a4`（`best_bond_single`）达 `+7.88% / 11/11 正年`；② **Track C `w08_c4`（`lw_ewma20 HRP` + `MA60` `511260` 国债闲置停泊）创赛道新纪录**：**`+11.66% / -11.92% DD / Calmar 0.979 / Sharpe 1.315 / 探索 +58.3% / 验证 +69.7% / ΔSharpe +0.0603`**，且 `w08_c3`（`sqrt_slot`）成功修复 `w07_c2` 2024 踏空（`2024 +15.0%`, `Sharpe 1.229`, `ΔSharpe +0.0420`）；③ **Track D `w08_d2` 修复商品稀释相关性缺陷**，实现 **`+6.69% / -4.18% DD / Calmar 1.600 / Sharpe 1.917 / 11/11 正年 (2022 +1.3%) / ΔSharpe +0.1005`**；④ **Track E `w08_e1/e2` 将全 ETF MaxDD 压至 `-4.63%/-4.72%`（`Calmar 1.709/1.706`, `Sharpe 2.096/2.105`）**，R2 2,185 日拼装证实将 `w08_d2 + w08_a3 + w08_c4` 按 `35/45/20` 耦合可达 **`+8.34% / -4.91% DD / Calmar 1.700 / Sharpe 2.172 / 9/9 全正年 (2022 +0.06%)`**。
  - **Track B 淘汰与诊断（Wave 8 3 项淘汰）**：正式淘汰 **`w08_b4`（`defensive_bab_cf` 无动量价值陷阱 `uw=1204d / Calmar 0.300 / corr 0.601` ❌）**、**`w08_b3`（`res_mom_qarp` 短窗剥离噪声 `DD -16.38% / Calmar 0.384` ❌）** 与 **`w08_b1`（`48/96d+2x` 成本费用 `¥11,356` / `Calmar 0.343` ❌）**，诊断出 `w06_b3`（`0.918`）58% 闲置资金仅吃短融且 `120d` 未剔除 20d 短期反转；Track D 淘汰 `lw_downside_ewma30`（`w08_d3` `+6.04%` 过度偏债降收益）。
  - **Wave 9 派发重点（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**：Track A 对 `w08_a3`/`w08_a4` 补齐 `±20%+2x` 高原并测 `best_bond+dual_speed` 与 `max_bond_slots=2+downside`；Track B 测试 `w06_b3` 双月频降费抗 `2x`、`Skip-1M 动量+QMJ(1/PCF+ROA-低杠杆)`、闲置资金 `MA60` 国债停泊与 PIT 股东净利增速；Track C 对 `w08_c4` 跑 `±20%+2x` 双翼高原并耦合 `sqrt_slot` 及 `511260+518880` 全天候避风港；Track D 对 `w08_d2` 跑 `±20%+2x` 双翼高原并测 `511220` 城投债独立象限；Track E v8 将 `w08_d2 + w08_a3/a4 + w08_c4` 全冠军耦合直测 `35/45/20`、`35/40/25`、`2x` 成本与 `10万` 压测，冲击 **`9/9` 全正年与 `Sharpe >= 2.15`**。

## 进行中的运行（runs）
- **Quant Research Factory Wave 9（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM v9（4 项：`rf_w09_a1..a4`, `w08_a3`/`w08_a4` ±20%+2x 高原 / `best_bond+dual_speed` / `max_bond_slots=2+downside`, `2015~2025`）
  - Track B 正交 A 股 Alpha v9（4 项：`rf_w09_b1..b4`, `w06_b3` 双月频2x / `Skip-1M+QMJ` / `MA60` 国债停泊 / `PIT净利增速+Skip-1M`, `2017~2025`）
  - Track C 行业 ETF 风控轮动 v9（4 项：`rf_w09_c1..c4`, `w08_c4` ±20%+2x 双翼高原 / `sqrt_slot+treasury_blend` / `511260+518880` 全天候避风港, `2017~2025`）
  - Track D Core 压舱石深化 v9（3 项：`rf_w09_d1..d3`, `w08_d2` ±20%+2x 双翼高原 / `511220` 城投债票息象限, `2015~2025`）
  - Track E 全 ETF 三腿耦合 v8（4 项：`rf_w09_e1..e4`, `w08_d2+w08_a3/a4+w08_c4` `35/45/20`、`35/40/25`、`2x` 成本与 `10万` 压测, `2017~2025`）

## 接下来的队列（按优先级）
1. **[待 User 审阅批准：对 `w06_e2` 一次性解封 `2026` 盲测箱]** `w06_e2`（`40/35/25` 全 ETF）已完整通过 `w07_e1/e2`（`±20%+2x` 成本 `Sharpe 1.860~1.881`, `MaxDD -5.49%~-6.07%`）与 `w07_e3`（`10万` 资金 `+8.68% / -5.88% / Sharpe 2.015`），建议 User 审阅批准后单开一次 `vault` 终审对比 `w06_e2`、`50% V2 + 50% w06_e2` 与 `BENCHMARK_V2`。
2. **[Quant Research Factory Wave 9 收割与《Wave 7–9 阶段性战报》归档]** 等待 Mac mini 完成 Wave 9（19 项，累计 170 项）后执行 `python3 tools/factory_audit.py harvest`，输出 **`docs/research_factory/reports/wave_09_report.md`**，并检验 `w09_e1`（`35/45/20`）是否成为首个真账户 **`9/9` 全正年 & `Sharpe >= 2.15` & `MaxDD >= -5.0%`** 的全 ETF 母组合。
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

