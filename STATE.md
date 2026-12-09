# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 27 全量收割（50/50，零报错零淘汰，累计 871 项：`A:162 / B:48 / C:202 / D:173 / E:286`，`dry_streak=1/3`）**、**`health` 健康体检（`w27_e7/e18/e12/e20/e3/e14/c5/d3/a3/a8` 全员 `🟢 GREEN` 且衰减斜率全正 `+0.02~+0.20`/年，`d3+a8+c5` 独立三腿 120d 相关性降至 `0.498`）**，并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 `CHARTER.md` 第 7 节红线前提下派发 **Wave 28（49 项：`A9/C11/D7/E22`，其中 37 项 / 75.5% 为全 6 维压测闭环、2D/1D 高原与 `2x` 配对 + 3 份极简新版本 `c_v24 / d_v25 / e_v27` 引入 `hrp_cvar_tilt` 左尾倾斜、无稀释政金国开债梯并入与 `inv_corr_ar_combo / dyn3_cdb`）**。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 27 全量收割（50/50，零报错零淘汰，累计 871 项，`dry_streak=1/3`）并派发 Wave 28（49 项：`A9/C11/D7/E22`，75.5% 压测/高原/`2x`配对）**：
  - **Wave 27 核心收割实证与 `health` 体检**：
    - **Track E（`w27_e7` 与 `w27_e18` 双双刷新全厂 #1 Sharpe `2.203`，`w26_e22` 完成全 6 维压测闭环）**：**`w27_e7`**（`w26_e21 @ 1M`）录 **`+9.06% / -4.45% / Cal 2.036 / Shp 2.203 / 探索 +57.6% / 验证 +38.0% / 🟢 GREEN`**（`2x` `2.100`、`3x` `2.010`）；**`w27_e18`**（`w25_e15 + dual_id_tilt`）单变量直接并列 #1 Sharpe **`2.203`**（`+9.02% / -4.43% / Cal 2.035 / 1Y Shp 2.82 / 2Y 3.04 / +0.12/yr / 🟢 GREEN`，`2x` `2.113`）；**`w27_e12`**（`core_riskon_ar`）修复负相关稀释录 **`+8.90% / -4.38% / Cal 2.033 / Shp 2.198 / 🟢 GREEN`**（`2x` `2.104`）；**`w27_e14`**（`sec_crowd_lin`）收紧回撤至 **`-4.12% / Cal 2.070 / 🟢 GREEN`**；**`w26_e22`** 家族补齐 `3x`（`+9.11% / -4.93% / Shp 1.961`）、`100k`（`+9.94% / Shp 2.143`）、`1M`（**`+10.20% / -4.91% / Cal 2.075 / Shp 2.167`**）、`st2018`（`+9.94% / -4.77% / Shp 2.104`），且 **`w27_e20`**（`band=0.14`）验证期升至 `+48.40%`（`+10.05% / Shp 2.144`）。
    - **Track C（`w27_c5` 刷新行业腿全期 Sharpe 新高 `1.759`）**：**`w27_c5`**（`w25_c9 + hold_bonus=0.30, rebal_band=0.11`）录 **`+13.10% / -6.49% / Cal 2.017 / Shp 1.759 / 探索 +90.75% / 验证 +57.92% / 9/9 / corr 0.460 / ΔShp +0.2350 / 🟢 GREEN`**，4 点 2D 高原全线 `Shp 1.627~1.759`；`w26_c9` 通过 `3x/100k/1M` 压测（`100k` `-6.29% / Shp 1.565`）。
    - **Track D（`w26_d1` 全 6 维压测 + 1D 高原完美闭环）**：`w27_d1..d7` 证实 `w26_d1` 在 `3x`（`+6.28% / -2.84% / Shp 2.034`）、`100k`（`+6.47% / -2.83% / Shp 2.182`）、`1M`（**`+6.79% / -2.85% / Cal 2.384 / Shp 2.173 / 🟢 GREEN`**）、`st2016` 债熊（`-2.83% / Shp 2.050`）、`st2018`（`-2.83% / Shp 2.124`）及 `ar_corr_gate ∈ {0.20, 0.25, 0.30}` 全线稳守 `-2.83%~-2.85%` 回撤；`d3+a8+c5` 三腿 120d 相关性降至 **`0.498`**（60d `0.606`, AR `0.739`）。
    - **Track A（`w26_a3` 全 6 维通关 + `w27_a8` Phase 3 能源白银斩降回撤至 `-3.31%`）**：`w27_a1..a5` 完成 `w26_a3` 6 维闭环（`1M` `Shp 1.663 🟢`、`st2018` `1.792`、`3x` `1.434`）；**`w27_a8`**（`comm19_em_split_energy + id_tilt`）录 **`+5.88% / -3.31% / Cal 1.777 / Shp 1.571 / 验证 +26.05% / 11/11 / 🟢 GREEN`**。
  - **已派发 Wave 28（49 项：`A9/C11/D7/E22`，75.5% 压测/高原/`2x`配对）**：
    - **Track A `v22/v23`（9 项）**：`a1..a4` 补齐 **`w27_a8`** `3x/100k/1M/st2018` 全 6 维闭环；`a5..a6` 单变量消融 `comm19_em_split_energy` 剥离 `id_tilt`；`a7..a9` 扫 `w26_a3` `crowding_lo_pct ∈ {70, 75, 85}` 1D 高原。
    - **Track C `v21/v23/v24`（11 项）**：`c1..c5` 补齐新 Champion **`w27_c5`（`Shp 1.759`）** `2x/3x/100k/1M/st2018` 全 6 维闭环；`c6..c9` 单变量检验 `w27_c5` 叠加 `id_tilt` 与 `linear_taper`；`c10..c11`（**`v24` 新假设**）检验因果 5% 左尾倾斜 **`alloc_mode='hrp_cvar_tilt'`**（`1x/2x`）。
    - **Track D `v24/v25`（7 项）**：`d1..d3`（**`v25` 新假设**）检验 **`bond_pool_mode='rate_cdb_unified'`** 将 Phase 3 国开政金债梯（`511580/159649/511020`）无簇稀释并入纯利率梯（`1x/2x/2016-10-10` 债熊）；`d4..d7` 测 **`w26_d1`** `cov_window ∈ {72, 100} × cvar_tilt_alpha ∈ {0.35, 0.55}` 2D 平台。
    - **Track E `v24/v25/v26/v27`（22 项）**：`e1..e8` 完成 **`w27_e18`（`Shp 2.203`）** `3x/100k/1M/st2018`、**`w26_e21`** `100k/st2018`（满 6/6）与 **`w27_e12`** `3x/1M` 压测闭环；`e9..e18` 严格单变量纯净合龙 **`e18+core_riskon_ar`**、**`w25_e15+inv_corr_ar_tilt`**、**`e18+comm19_em_split_energy`**、**`w26_e22+dual_id_tilt`** 与 **`e18+band=0.16`**（全 `1x/2x`）；`e19..e22`（**`v27` 新假设**）验证 **`leg_tilt_mode='inv_corr_ar_combo'`** 与 **`sector_park_bond_mode='dyn3_cdb'`**（`1x/2x`）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 28（49 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w28_{a1..a9,c1..c11,d1..d7,e1..e22}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 28 对 **`w27_e18`/`w26_e21`/`w27_c5`/`w27_a8`** 全维闭环及 **`v24/v25/v27`** 与纯净合龙胜者结果后评估精简 Gen-2 候选。
2. **[收割 Wave 28（49 项）并评估 `dry_streak` / 推进 Wave 29]**：执行 `ready` → `harvest` → `health`，核验 `w27_e18`/`w27_c5`/`w27_a8` 压测闭环与 `e9..e22` 合龙结果，推进 Wave 29（并准备 Wave 30 阶段战报）。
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

