# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 20 全量收割（44/44，零报错零淘汰，累计 538 项：`A:109 / B:48 / C:119 / D:114 / E:148`，`dry_streak=2/3`，最近突破 `w18`）** 与 **health 健康体检（全员 `🟢 GREEN`）**，并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 **`CHARTER.md` 第 7 节红队红线** 下派发 **Wave 21（45 项：`A8/C9/D10/E18`，其中 34 项 / 75.6% 为打假压测与参数高原 + 11 项 `v20` Phase 3 去噪池/纯利率债梯/跨腿 AR 非现金转移实验）**。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 20 全量收割（44/44，零报错零淘汰，累计 538 项，`dry_streak=2/3`）并派发 Wave 21（45 项：`A8/C9/D10/E18`，75.6% 压测）**：
  - **Wave 20 核心收割实证与 `health` 体检（全员 `🟢 GREEN`，衰减速斜率 `+0.02~+0.13/年`）**：
    - **Track E（无相位偏差突破）**：同口径 `weekly_hysteresis(0.15)` 下，**`w20_e10`**（`+9.44% / -4.54% / Cal 2.081 / Shp 2.089 / 9/9 / 2022 +2.9% / 🟢 GREEN`）以探索 **`+56.2% > +48.3%`**、验证 **`+43.7% > +39.9%`** 双段超越 `V1.1`（`w20_e7`：`+8.49% / 8/9`），`2x` 成本 `w20_e14` 仍达 **`+8.98% / Shp 1.993 / 9/9`**；融合 `w19_d9` Core 的 **`w20_e11`** 达 **`+9.10% / -4.18% / Cal 2.176 / Shp 2.100 / 9/9 / 🟢 GREEN`**；而 `w20_e12`（盲目全腿切现金 `leg_absorption_guard`）在牛市触发现金拖拽致验证期降至 `+36.8%`。
    - **Track C**：**`w19_c2` 全面通关 6 维压测**（`2x: +11.37%, 3x: +10.31%, 100k: +11.96%, 1M: +12.18% / Shp 1.518, st2016: 10/10, st2018: +11.42%`）；`w20_c8`（`weekly_hysteresis=0.15`）因周频换手增至 1134 笔在 2018 录 `-2.2%`；`w20_c10`（`em_energy`）2018 `+4.7%`/2022 `+3.3%` 防守优异但 2024 受原油/白银 LOF 损耗拖累至 `+0.5%`。
    - **Track D**：**`w19_d9` 全面通关 5 维压测**（`2x: +7.22% / Shp 2.190, 3x: +7.09% / Shp 2.156, 100k: Cal 2.996, 1M: Shp 2.249`）；**`w20_d8`**（REITs + 细分债梯 + `crowding90`）达 **`+6.84% / -2.45% / Cal 2.795 / Shp 2.255 / 11/11 / 🟢 GREEN`**。
    - **Track A**：**`w19_a8`** 通关 `ar_hard 0.68/0.76 × crowding 85/95` 2D 高原（`Shp 1.689~1.696`）、`2x`（`+5.73% / Shp 1.566`）与 `st2016`（**`+6.59% / Shp 1.750`**）；`w20_a7`（`comm17_em_energy`）`2016 +1.4% / Cal 1.675 / -3.23%` 但受原油/白银 LOF 稀释至 `Shp 1.515`。
  - **已派发 Wave 21（45 项：`A8/C9/D10/E18`，34 项 / 75.6% 压测高原 + 11 项 `v20` 精准实验）**：
    - **Track E `v20`（18 项：`track_e_trileg_portfolio_v20.py` + `v19`）**：① `e1..e9` 完成 `w20_e10`（`3x/100k/1M/st2018`）与 `w20_e11`（`2x/3x/100k/1M/st2018`）全维压测闭环；② `e10..e13` 对 `w20_e10` 做 `hold_bonus(0.10/0.25) × crowding(85/92)` 2D 高原；③ `e14..e18` 单变量验证 `e11 + Phase 3 债梯与 Core 90%拥挤守卫`、`e10 + TSMOM 去噪 Phase 3 池 comm16_phase3_clean`、`e11 + 跨腿非现金 ar_defensive_shift(Sector->Core)` 及 `2x` 成本压测；
    - **Track D `v20`（10 项：`track_d_core_next_v20.py` + `v19`）**：`w20_d8` 6 维压测（`2x/3x/100k/1M/2016-10-10 债熊/st2018`）+ `crowding_mult=0.85` 对照 + 纯利率政金债梯 `include_rate_ladder_only` + 去噪 Phase 3 全球池 `include_em_clean_quad`（± `2x`）；
    - **Track C `v20`（9 项：`track_c_sector_etf_v20.py`）**：`weekly_hysteresis` 高迟滞高原 `hold_bonus=0.25/0.35/0.45` + `band=0.08`(±`2x`) + 去原油/白银 LOF 损耗的 `base19_div_reit_em_clean`（`iso_even` & `weekly_hyst35` ± `2x`）；
    - **Track A `v20`（8 项：`track_a_tsmom_cta_v20.py` + `v19`）**：`w19_a8` 补齐 `3x/100k/1M/st2018` 压测 + `comm16_phase3_clean`(±`2x`) + `erc_ortho` 对照 + 连续因果 `absorption_mode='soft_taper'`。

## 进行中的运行（runs）
- **Quant Research Factory Wave 21（45 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w21_{a1..a8,c1..c9,d1..d10,e1..e18}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 21 `w20_e10/e11` 全维压测闭环结果以评估 Gen-2 升级候选。
2. **[收割 Wave 21（45 项）并出具 Wave 19–21 阶段战报]**：执行 `ready` → `harvest` → `health`，核验 `w20_e10`/`w20_e11`/`w20_d8`/`w19_a8` 全维压测闭环、Phase 3 去噪池与 `ar_defensive_shift` 实证，**出具 `docs/research_factory/reports/wave_21_report.md`（若触发 `dry_streak=3/3` 同步评估饱和收敛报告与下阶段新方向）**。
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

