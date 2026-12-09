# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 19 全量收割（44/44，零报错零淘汰，累计 494 项：`A:100 / B:48 / C:108 / D:105 / E:133`，`dry_streak=1/3`，最近突破 `w18`）** 与 **health 健康体检（全员 `🟢 GREEN`）**，并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 **`CHARTER.md` 第 7 节红队红线** 下派发 **Wave 20（44 项：`A9/C11/D9/E15`，其中 26 项 / 59.1% 为打假压测 + 18 项 `v19` 无相位偏差周频迟滞与 Phase 3 正交实验）**。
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
  - **聚宽云端 vs Mac mini 实盘对账（`2023-01-03 ~ 2026-08-14`, 25万）**：聚宽 **`+39.38%`（年化 `+9.94%`, MaxDD `-4.09%` @ `2026-02-02`, 夏普 `1.311`, 波动 `4.5%`, 539 笔 / ¥530.87）** vs Mac mini **`+38.46%`（年化 `+9.49%`, MaxDD `-4.11%` @ `2026-02-02`, 夏普 `1.311` 对应曲线, 552 笔 / ¥576.21）**，**876 日日频相关系数 `0.999261`**，期末持仓分文对齐；10 年 25 万逐比特 `0.00%` 误差（`+124.79% / -4.15% / 10/10 正年`），10 年 10 万实测 `+118.97% / -4.11% / Calmar 2.008 / 10/10 正年`。
  - **模拟盘静音版 `v1.1` 发布**：`track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py`（保留 `v1` 完整不动；新增 100 股整手下单预检消除百元债 ETF `<100` 噪音日志 + `on_daily_first_init` 支持年中/周中任意交易日启动模拟盘当日 09:30 自动建仓）。
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）保持冻结对照**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔）。
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 19 全量收割（44/44，累计 494 项，连续 18 波零报错零淘汰，`dry_streak=1/3`）并派发 Wave 20（44 项：`A9/C11/D9/E15`，59.1% 压测）**：
  - **Wave 19 核心收割实证与 `health` 体检（全员 `🟢 GREEN`）**：
    - **Track C**：`w19_c6`（`w18_c9` @ 1M）登顶 Track C #1 **`+12.51% / -7.45% / Cal 1.681 / Shp 1.560 / 9/9 / 🟢 GREEN`**；`w19_c2`（`crowding_pct_thresh=90.0`）将 MaxDD 大幅压降至 **`-6.78%`（Cal `1.793`, `9/9`, `🟢 GREEN`）**；`w19_c9/c10/c11` 显示固定 `iso_even` 双周采样导致 CAGR 跌至 `9.94%~10.77%`（即便剔除港股红利仅留国内 REIT/FCF 亦跌至 `10.77%`），定位双周相位方差为主因；
    - **Track D**：`w19_d5/d6`（`cvar_tilt_alpha=0.35/0.55`）`+7.99%/+7.86% / -2.98%/-2.86% / Cal 2.681/2.743 / Shp 2.274/2.276 / 11/11 / 🟢 GREEN`；`w19_d8/d9`（`confirmed_ma120 + cap28` ± REITs）达 **`+7.63%/+7.40% / -2.64% / Cal 2.894/2.807 / Shp 2.224/2.251 / 2022 +1.3%/+3.7% / 11/11 / 🟢 GREEN`**；
    - **Track A**：`w17_a9` 通关 `target_vol 0.075/0.095 / 3x(Shp 1.440,11/11) / 100k / 1M / st2016(Shp 1.730)`；`w19_a8`（`ar_hard=0.72` + 跨资产名额上限）达 **`+6.15% / -4.00% / Shp 1.675 / 11/11 / ΔShp +0.1734`**；
    - **Track E（奇偶周相位归因突破）**：红队 `V1.1` 在 `_week_tick`（`w19_e6`：`+8.93% / 9/9 / 验证 +43.54%`）与 `iso_even`（`w19_e5`：`+8.44% / 8/9 / 验证 +36.61%`）间因单周相位差产生 **`6.93%`** 验证期偏移且 `2022` 翻负（`-0.3%`）；在同口径 `iso_even` 下，`w19_e7`（`w16_e10_rt`）以探索 **`+56.28% > +51.24%`**、验证 **`+40.53% > +36.61%`（9/9）** 双段超越 `V1.1`，`w19_e8`（`+w18_c9`）`2022 +2.4%`，`w19_e9`（`+Ulcer`）`Cal 2.130 / Shp 2.024 / 🟢 GREEN`。
  - **已派发 Wave 20（44 项：`A9/C11/D9/E15`，26 项 / 59.1% 打假压测 + 18 项 `v19` 精准实验）**：
    - **Track E `v19`（15 项：`track_e_trileg_portfolio_v19.py` + `v18`）**：① `e1..e5` 对 `w19_e9` 做 `2x/3x/100k/1M/st2018` 全维压测；② `e6..e8` 补齐 `V1.1` 与 `w16_e10_rt` 在 `iso_odd` 及全新无相位偏差周频迟滞 **`weekly_hysteresis`（`hold_bonus=0.15`）** 的同口径基准；③ `e9..e12` 在 `weekly_hysteresis` 下逐一单变量推进 `w16_e10_rt`、`w18_c9 (pct=90%)`、`w19_d9 (REITs+Ulcer+confirmed_ma120)` 与 `w19_a8 (comm14+AR=0.72)+leg_absorption_guard`；④ `e13..e15` 对 `e9/e10` 做 `2x` 成本压测与 `35/35/30` 权重验证；
    - **Track C `v19`（11 项：`track_c_sector_etf_v19.py` + `v17`）**：`w19_c2`（`crowding=90`, DD `-6.78%`）6 项压测（`2x/3x/100k/1M/16Q4/18`）+ `c7..c11`（`iso_odd` 归因 + `weekly_hysteresis` 及其 `2x` 压测 + Phase 3 全球能源白银/EM `base19_div_reit_em_energy` ± `AR=0.82`）；
    - **Track D `v19`（9 项：`track_d_core_next_v19.py` + `v18`）**：`w19_d9` 5 项压测（`2x/3x/100k/1M/16Q4`）+ `d6..d9`（Phase 3 细分债梯 + 印度/原油白银 + `compute_turnover_crowding_pct` 90 分位因果守卫）；
    - **Track A `v19`（9 项：`track_a_tsmom_cta_v19.py` + `v18`）**：`w19_a8` 2D 高原（`ar_hard 0.68/0.76 × crowding 85/95` + `2x` + `16Q4`）+ `a7..a9`（Phase 3 `comm17_phase3_em_energy` 油气/原油/白银/东盟沙特/日经 + `linear_taper` + `2x` 压测）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 20（44 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w20_{a1..a9,c1..c11,d1..d9,e1..e15}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 20 无相位偏差 Gen-2 候选实证结果。
2. **[收割 Wave 20（44 项）并准备 Wave 21 阶段战报]**：执行 `ready` → `harvest` → `health`，核验 `weekly_hysteresis`（`w20_e9..e12` vs `w20_e7`）能否彻底消除奇偶周相位运气并实现双段同步超越，同时验收 Phase 3 全球能源/白银/EM 与细分债梯正交增益（届时可由 `w21` 出具 W19–21 阶段战报）。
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

