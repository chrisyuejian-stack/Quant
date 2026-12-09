# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 13 全量收割（19/19，累计 246 项：`1 ⚓ / 180 🔬 / 33 ⚖️ / 32 ❌`，连续 12 波 228 项零报错零拒单）**，在严格遵守 `CHARTER.md` 第 5 节 `<= 2025-12-31` 信息防火墙与冻结 Track B 的前提下完成 R2 全周期归因复盘并派发 **Wave 14（20 项：`A4/C4/D4/E8`，含 50% 抗过拟合压测矩阵，全部 `<= 2025-12-31`）**。
- **上一棒 Gemini-Mac**：刚完成 **Phase 3 正交新大类资产扩容导出器**（`tools/jq_export/export_phase3_orthogonal.py` + `engine/data_store.py` 零覆盖即插即用加载）与 **高吞吐基础设施升级（扩容项 1 & 2）**：
  - CI 动态防未来函数门禁增量提速（`tests/test_research_factory_gates.py` 仅全扫 AST + 对 PR 变更与每赛道最新 2 版跑重型前缀截断，单波上限 20 → 80）；
  - `runner/mac_runner.py` `--loop` 模式 20 任务合并单次 git commit + 单次 push（大幅缓解 GitHub REST/推送频率与提交膨胀）；
  - Web GUI / Worker / Local Hub 新增 **`⭐ 实盘与基准` / `🔒 2026 盲测箱` / `🏭 Factory 流水线`** 视图分区并将展示上限提升至 `500`；
  - `docs/research_factory/CHARTER.md` 升级至 **12~60 项重型压测波次（1~2h 节奏，50%+ 算力投入反过拟合刑具与 Phase 3 新资产）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-09 [User / Gemini-Mac] **【模拟盘上线就绪】`TriLeg ETF V1 / V1.1`（冻结 `w11_e4` 0 个股纯 ETF 三腿母组合）聚宽云端双端对账圆满通关**：
  - **聚宽云端 vs Mac mini 实盘对账（`2023-01-03 ~ 2026-08-14`, 25万）**：聚宽 **`+39.38%`（年化 `+9.94%`, MaxDD `-4.09%` @ `2026-02-02`, 夏普 `1.311`, 波动 `4.5%`, 539 笔 / ¥530.87）** vs Mac mini **`+38.46%`（年化 `+9.49%`, MaxDD `-4.11%` @ `2026-02-02`, 552 笔 / ¥576.21）**，**876 日日频相关系数 `0.999261`**，期末持仓分文对齐；10 年 25 万逐比特 `0.00%` 误差（`+124.79% / -4.15% / 10/10 正年`），10 年 10 万实测 `+118.97% / -4.11% / Calmar 2.008 / 10/10 正年`。
  - **模拟盘静音版 `v1.1` 发布**：`track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py`（保留 `v1` 完整不动；新增 100 股整手下单预检消除百元债 ETF `<100` 噪音日志 + `on_daily_first_init` 支持年中/周中任意交易日启动模拟盘当日 09:30 自动建仓）。
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）保持冻结对照**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔）。
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 13 全量收割（19/19，累计 246 项：`1 ⚓ / 180 🔬 / 33 ⚖️ / 32 ❌`，连续 12 波 228 项零报错零拒单）并派发 Wave 14（20 项）**：
  - **Wave 13 核心成果与证伪归因**：
    1. **Track E 全 ETF 突破 `+10.01% CAGR` 且 `w12_e4` 全铁闸通关**：**`w13_e5`**（`30% w11_d1 + 45% w12_a3 + 25% w12_c4`）创全库首个 **`+10.01% CAGR / -4.63% MaxDD / Calmar 2.163 / Sharpe(0) 2.053 / Sharpe(4%) 1.216 / 9/9 全正年 (2018 +2.0%, 2022 +0.3%) / uw=150d / corr_v2=0.713 / ΔSharpe=+0.1570`**；**`w13_e4`**（`35/45/20`）达 **`+9.70% / -4.49% / Calmar 2.158 / 9/9 (2022 +0.7%) / uw=147d`**；**`w12_e4`** 圆满通关 `w13_e1`（`-20%+2x`: **`9/9 正年 / -4.27% DD / Sharpe 1.966`**）、`w13_e2`（`+20%+2x`: `+9.18% / -4.88%`）、`w13_e3`（`10万`: `+9.45% / -4.42% / Sharpe 2.058`）与 `w13_e6`（`2018-01-02` 冷启动: `+8.80% / -4.76%`）四重铁闸；
    2. **Track D `w13_d1` 全面超越 `w11_d1`，证伪 `lw_downside36` 与滞后 `crisis_vol_brake`**：`w13_d1`（`w12_d2` `1x` 净费锚）11 年达 **`+7.96% / -4.67% / Calmar 1.704 / Sharpe 1.948 / 11/11 (2022 +3.4%)`**（9 年 **`+8.29% / Calmar 1.774 / Sharpe(0) 2.092 / Sharpe(4%) 1.071`**），R2 模拟预测耦合进 `w13_d1+w12_a3+w12_c4` 可冲 **`+10.09% CAGR / Sharpe(4%) 1.263 / 9/9`**；`w13_d2`（`lw_downside36` 歪曲树致 2015 `-6.08%` ❌ `HOLD`）与 `w13_d4`（滞后 `v10/v120>=1.85` 暴跌底部 2020-03-23 斩仓扩回撤至 `-5.41%` ❌ `HOLD`）正式淘汰；`w13_d3`（`<=MA90` 债熊减半）虽降 2015–17 回撤但 2022 震荡误损至 `+1.4%`；
    3. **Track A & C 双翼收官与证伪**：**`w12_a3`** 通过 `w13_a1/a2` 双翼+`2x` 闭环（`+9.12% / -6.94% / Sharpe 1.518 / 11/11 / ΔShp +0.1856`），淘汰 **`w13_a5`（24d 失速急刹 `-7.16%` DD）**，定位 `w13_a4`（欧日+转债降 `23-25` 相关至 `0.469/0.222`）美欧日 `84.4%` 席位拥挤缺陷；Track C **`w13_c1`**（`-15%+2x`）压出 **`-7.85% DD / Calmar 1.355`**，淘汰 **`w13_c4`（Sortino 排名劣于 `excess_sharpe`）** 与无效对称 **`w13_c3`（与 `w12_c4` 相关 `1.000`）**，并确认 `w13_c2` 慢视窗踏空 2024。
  - **已派发 Wave 14（20 项：`A4/C4/D4/E8`，50% 抗过拟合压测矩阵，全部 `<= 2025-12-31` & 冻结 Track B）**：
    - Track E `v13`（8 项）：`w13_e5` 四重铁闸（`±20%+2x` / `10万` / `2018起点`, `w14_e1..e4`）、`w13_e4` 双翼高原+`2x`（`w14_e5..e6`）及全 Wave 13 冠军耦合 **`35% w13_d1 + 45% w12_a3 + 20% w12_c4`（`w14_e7`）** 与 **`35% w13_d1 + 40% w12_a3 + 25% w12_c4`（`w14_e8`）**；
    - Track A `v14`（4 项）：`w12_a4` `+20%+2x` 右翼（`w14_a1`）、欧日转债+四象限上限防拥挤（兼容探测 Phase 3, `w14_a2`）、**HERC 趋势预算 HRP**（`w14_a3`）与 **Moskowitz 全资产超短债纯超额动量**（`w14_a4`）；
    - Track C `v14`（4 项）：`w12_c4` 安全响应右翼+`2x`（`w14_c1`）、`7.0%` 紧方差封顶（`w14_c2`）、**非对称下行半波突刺刹车 `dv20/v120>1.20`**（`w14_c3`）与 **全景池扩容（`512890/588000/513530/562500`）**（`w14_c4`）；
    - Track D `v14`（4 项）：`w13_d1` `-20%+2x` 左翼（`w14_d1`）、`10万` 压测（`w14_d2`）、**树保真 `HRP+CVaR95` 尾部倾斜**（`w14_d3`）与 **确认型 `MA120+r60<-0.5%` 结构性债熊护盾+`511520`**（`w14_d4`）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 14（20 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w14_{a1..a4,c1..c4,d1..d4,e1..e8}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 粘贴 `track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py` 在聚宽开启模拟盘（支持任意交易日首日 09:30 自动建仓、0 噪音日志），持续跟踪真实样本外表现。
2. **[收割 Wave 14（20 项）并推进 Wave 15（严守 `<= 2025-12-31` 信息防火墙 & 冻结 Track B）]** 运行 `python3 tools/factory_audit.py harvest`，重点验收 `w13_e5` 四重铁闸、`w13_e4` 双翼与 `w14_e7/e8`（`w13_d1+w12_a3+w12_c4`），检验 Track A HERC/Moskowitz 超额动量、Track C `7.0%` 紧封顶/下行突刺刹车/全景池扩容及 Track D `HRP+CVaR95`/`MA120+r60` 债熊护盾表现，并设计 Wave 15（Wave 15 收割时归档《Wave 13–15 阶段战报》）。
3. **[备选并行对照]** 视 User 需求，可同步将 `core_satellite_v2_jq_standalone.py` 或 `w09_e1` 上聚宽模拟盘双轨实测对照。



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

