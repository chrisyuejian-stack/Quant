# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 28 全量收割（49/49，零报错零淘汰，累计 920 项：`A:171 / B:48 / C:213 / D:180 / E:308`，`dry_streak=2/3`）**、**`health` 健康体检（`w28_e8/e9/e3/e13/e15/a4/c5/d5` 全员 `🟢 GREEN` 且 Track E 年化斜率全正 `+0.11~+0.16`/年，`w28_d5+w27_a8+w27_c5` 独立三腿 120d 相关性 `0.547 < 0.55`）**，并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 `CHARTER.md` 第 7 节红线前提下派发 **Wave 29（48 项：`A8/C8/D8/E24`，其中 37 项 / 77.1% 为全 6 维压测闭环、2D 高原与 `2x` 配对 + 4 份零膨胀新版本 `a_v24 / c_v25 / d_v26 / e_v28`）**。
- **上一棒 Gemini-Mac（红队交叉审计与 Phase 3 落地）**：已完成 Grok 独立红队盲审交叉复核（[`cross_review_gemini_on_grok.md`](docs/strategy_audit/cross_review_gemini_on_grok.md)，3 项 P0 全部 0 未来函数安全关闭）并将四项 Gen-2 硬红线写入 [`CHARTER.md`](docs/research_factory/CHARTER.md) 第 7 节（奥卡姆剃刀反参数膨胀 + 探索/验证双段同步改善、三腿组合级单券硬上限 `<=0.28~0.30`、2016Q4–17 债熊与 2022 滞胀逆风必检、精确 `T-2` 溢价与 ISO 周号口径）；**User 决策维持 `TriLeg V1.1` 模拟盘不动**，静待满足红队红线的精简 Gen-2 候选。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md`、双盲引擎审计 `docs/engine_audit/review_grok_engine.md` 与策略红队盲审 `docs/strategy_audit/grok_redteam_audit_report.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-09 [User / Gemini-Mac] **【模拟盘上线就绪】`TriLeg ETF V1 / V1.1`（冻结 `w11_e4` 0 个股纯 ETF 三腿母组合）聚宽云端双端对账圆满通关**：
  - **聚宽云端 vs Mac mini 实盘对账（`2023-01-03 ~ 2026-08-14`, 25万）**：聚宽 **`+39.38%`（年化 `+9.94%`, MaxDD `-4.09%` @ `2026-02-02`, 夏普 `1.311`, 波动 `4.5%`, 539 笔 / ¥530.87）** vs Mac mini **`+38.46%`（年化 `+9.49%` @ `-4.11%`, 552 笔 / ¥576.21）**，**876 日日频相关系数 `0.999261`**，期末持仓分文对齐；10 年 25 万逐比特 `0.00%` 误差（`+124.79% / -4.15% / 10/10 正年`），10 年 10 万实测 `+118.97% / -4.11% / Calmar 2.008 / 10/10 正年`。
  - **模拟盘静音版 `v1.1` 发布**：`track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py`（保留 `v1` 完整不动；新增 100 股整手下单预检消除百元债 ETF `<100` 噪音日志 + `on_daily_first_init` 支持年中/周中任意交易日启动模拟盘当日 09:30 自动建仓）。
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）保持冻结对照**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔）。
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 28 全量收割（49/49，零报错零淘汰，累计 920 项，`dry_streak=2/3`）并派发 Wave 29（48 项：`A8/C8/D8/E24`，77.1% 压测/高原/`2x`配对）**：
  - **Wave 28 核心收割实证与 `health` 体检**：
    - **Track E（`w28_e8/e9` 并列全厂 #1 Sharpe `2.221`，`e13` 压降回撤至 `-4.14%`，`e15` 验证期飙升至 `+47.63%`）**：**`w28_e9`**（`e18 + core_riskon_ar`）以标准 `250k / 1.0x` 录 **`+9.01% / -4.43% / Cal 2.033 / Shp 2.221 / 探索 +57.13% / 验证 +37.86% / 9/9 / +0.11/yr / 🟢 GREEN`**（`2x` `2.133`），并列 `w28_e8`（`w27_e12 @ 1M`, `Shp 2.221 / -4.31%`）；**`w28_e13`**（`e18 + comm19_em_split_energy`）依托 Phase 3 全球能源白银压缩 MaxDD 至 **`-4.14% / Cal 2.174 / Shp 2.172 / uw=163 / 🟢 GREEN`**（`2x` `2.080`）；**`w28_e15`**（`w26_e22 + dual_id_tilt`）录 **`+10.19% / -4.92% / Cal 2.071 / Shp 2.183 / 探索 +61.52% / 验证 +47.63% / ΔShp +0.1819 / 1Y Shp 3.16 / CUSUM 3.3 / 🟢 GREEN`**（`2x` `2.085`）；`w27_e18`（`3x` `2.024 / 100k 2.148 / 1M 2.216 / st2018 2.165`）、`w27_e12`、`w26_e21` 全部完成全 6 维压测闭环。
    - **Track C（`w27_c5` 全 6 维压测通关 + `w28_c10 hrp_cvar_tilt` 验证期胜出）**：`w27_c5` 通过 `2x`（`1.572`）/`3x`（`1.443`）/`100k`（`1.683`）/`1M`（`1.656`）/`st2018`（`+12.61% / -6.08% / Cal 2.073 / Shp 1.674 / 8/8 / 🟢 GREEN`）；**`w28_c10`**（`v24 hrp_cvar_tilt`）收窄回撤至 `-6.40%`、提升验证期至 **`+58.98%`** 且 `2x`（`1.580`）反超 `w27_c5`。
    - **Track A（`w27_a8` 全 6 维通关 + `a5/a6` 消融证伪剥离 ID + `a7..a9` 高原）**：`w27_a8` 通过 `3x`（`1.356`）/`100k`（`1.550`）/`1M`（`1.587`）/`st2018`（`+6.34% / -3.29% / Cal 1.930 / Shp 1.682 / 8/8 / 🟢 GREEN`）；`a5/a6` 证实剥离 `id_tilt` 后全期与验证双降（`Shp 1.551 / val +23.33%`）；`a7..a9` 1D 高原稳定（`1.678/1.659/1.640`）。
    - **Track D（`w28_d5` 录 `Cal 2.342 / DD -2.74%`）**：**`w28_d5`**（`w26_d1 @ cov=72, alpha=0.55`）录 **`+6.42% / -2.74% / Cal 2.342 / Shp 2.059 / 验证 +26.75% / 11/11 / uw=116 / 🟢 GREEN`**；`w28_d1..d3`（`rate_cdb_unified`）录 `Shp 1.990 / 1x, 1.951 / 2x, 1.895 / st2016 (⚖️ HOLD)`；`w28_d5 + w27_a8 + w27_c5` 三腿 120d 相关性 `0.547 < 0.55`。
  - **已派发 Wave 29（48 项：`A8/C8/D8/E24`，77.1% 压测/高原/`2x`配对）**：
    - **Track E `v26/v28`（24 项）**：`e1..e12` 补齐 **`w28_e9`（`Shp 2.221`）**、**`w28_e13`（`-4.14%`）** 与 **`w28_e15`（`+10.19% / val +47.63%`）** `3x/100k/1M/st2018` 全 6 维压测闭环；`e13..e16` 及 `e21..e24` 严格单变量纯净合龙 **`e9+comm19_em_split_energy`**、**`e15+core_riskon_ar`**、**`e9+inv_corr_ar_tilt`**、**`e15+comm19_em_split_energy`**（全 `1x/2x`）；`e17..e20`（**`v28` 新假设**）验证 **`sector_alloc_mode='hrp_cvar_tilt'`** 与对称双腿 **`tsmom_risk_mode='hrp_cvar_tilt'`**（`1x/2x`）。
    - **Track C `v24/v25`（8 项）**：`c1..c4` 补齐 **`w28_c10`（`hrp_cvar_tilt`）** `3x/100k/1M/st2018` 压测闭环；`c5..c8`（**`v25` 新假设**）检验 **`base19_div_reit_em_split_energy`** 去高 Beta 洁净能源池与 **`rot_mode='decorr_sortino'`** 下行半波动率超额评分（`1x/2x`）。
    - **Track A `v23/v24`（8 项）**：`a1..a4`（**`v24` 新假设**）检验 **`risk_mode='hrp_downside_cvar'`**（0.5×LW+0.5×下行半方差协方差 HRP + 5% CVaR 倾斜）与 **`bond_pool_mode='clean4_cdb'`**（政金国开债梯 `511580/159649` 接入洁净 4 债池，`1x/2x`）；`a5..a8` 扫 **`w27_a8`** `target_vol_ann ∈ {0.075, 0.095} × rebal_band ∈ {0.02, 0.04}` 2D 高原。
    - **Track D `v24/v26`（8 项）**：`d1..d6` 补齐 **`w28_d5`（`Cal 2.342 / DD -2.74%`）** `2x/3x/100k/1M/st2016/st2018` 全 6 维压测与债熊检验；`d7..d8`（**`v26` 新假设**）检验 **`crowding_mode='linear_taper'`** 连续线性因果拥挤度软衰减（`1x/2x`）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 29（48 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w29_{a1..a8,c1..c8,d1..d8,e1..e24}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 29 对 **`w28_e9`/`w28_e13`/`w28_e15`/`w28_c10`/`w28_d5`** 全维闭环及 **`v24/v25/v26/v28`** 与纯净合龙结果后评估精简 Gen-2 候选。
2. **[收割 Wave 29（48 项）并评估 `dry_streak` / 推进 Wave 30 + `wave_30_report.md`]**：执行 `ready` → `harvest` → `health`，核验 `w28_e9`/`w28_e15`/`w28_c10`/`w28_d5` 压测闭环与合龙结果，若未触发饱和则推进 Wave 30 并编写 `docs/research_factory/reports/wave_30_report.md`（若达饱和 `3/3` 则输出收官报告并休眠工厂）。
3. **[Mac mini 本地一次性重启]** User 下次回到 Mac mini 旁时执行一次 `launchctl kickstart -k gui/$(id -u)/com.quant.jqsim-runner`，使 PR #91 的孤儿自愈与空闲自热重启正式生效。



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

