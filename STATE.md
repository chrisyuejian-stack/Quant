# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 21 全量收割（45/45，零报错零淘汰，累计 583 项：`A:117 / B:48 / C:128 / D:124 / E:166`，`w21_c4` 刷新 Track C Sharpe 至 `1.612` 并将 `dry_streak` 重置为 `0/3`）**、**`health` 健康体检（单腿全员 `🟢 GREEN`，`c7+d8+a5` 120d 跨腿相关性降至 `0.555`）** 与 **阶段战报 [`docs/research_factory/reports/wave_21_report.md`](docs/research_factory/reports/wave_21_report.md)**，并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 **`CHARTER.md` 第 7 节红队红线** 下派发 **Wave 22（46 项：`A8/C12/D10/E16`，其中 38 项 / 82.6% 为打假压测与 2D 高原 + `track_e_trileg_portfolio_v21.py` 耦合 `w21_c4`/`w21_c7` 单变量实验）**。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 21 全量收割（45/45，零报错零淘汰，累计 583 项，`dry_streak=0/3`）并派发 Wave 22（46 项：`A8/C12/D10/E16`，82.6% 压测）**：
  - **Wave 21 核心收割实证与 `health` 体检（单腿全员 `🟢 GREEN`，衰减速斜率 `+0.02~+0.14/年`）**：
    - **Track C（刷新历史 #1）**：**`w21_c4`**（`weekly_hysteresis(0.35)` + `rebal_band=0.08`）以 **`+12.41% / -7.96% / Cal 1.558 / Shp 1.612 / 探索 +79.3% / 验证 +59.0% / 798 笔 / 🟢 GREEN`** 登顶 Track C #1（`2x` 达 `Shp 1.455`），重置 `dry_streak=0/3`；去噪池 **`w21_c7`**（`base19_div_reit_em_clean + hyst35`）录 **`+12.16% / Shp 1.589 / 2022 +5.43% / corr 0.488 / ΔShp +0.1801`**（`2x` 达 `Shp 1.497`），且使 **`c7+d8+a5` 三腿 120d 相关性降至 `0.555`（对比 `c4` 组 `0.598`）**。
    - **Track E**：**`w20_e10`**（`3x: +8.42% / Shp 1.877`, `100k: +9.14%`, `1M: +9.55% / Cal 2.139`, `st2018: +9.17%`）与 **`w20_e11`**（`2x: +8.64%`, `3x: +8.12%`, `100k: +8.77%`, `1M: +9.22% / Cal 2.215`, `st2018: +8.83%`）全数通关 6 维压测；**`w21_e10`**（`hold_bonus=0.10, pct=85.0`）刷新至 **`+9.68% / -4.74% / Cal 2.044 / Shp 2.133 / 探索 +59.4% / 验证 +43.6% / 2022 +2.86% / 9/9 / 🟢 GREEN`**；**`w21_e16`**（`e11 + ar_defensive_shift`）将 2022 提至 **`+3.00%`**（`CUSUM 1.9`）。
    - **Track D**：**`w20_d8`** 全数通关 6 维压测（`2x/3x/100k/1M/2016-10-10 债熊/st2018`）；**`w21_d8`** 证实纯利率债梯等价全债梯；**`w21_d9`**（接入 `em_clean`）达 **`+6.71% / -2.59% / Shp 2.265 / 2022 +3.41% / 水下 96 天 / 11/11 / 🟢 GREEN`**（`2x` `+6.58% / Shp 2.225`）。
    - **Track A**：**`w19_a8`** 全数通关 6 维压测（`3x: +5.33%`, `st2018: +6.44% / Shp 1.787 / 8/8 / 🟢 GREEN`）；**`w21_a5`**（`comm16_phase3_clean`）回撤收紧至 **`-3.73%`**、`corr 0.370`、`2x Shp 1.535`（`11/11`）；证伪 `w21_a6`（`erc_ortho` 2022 `-0.08%`, `-5.22%`）。
  - **已派发 Wave 22（46 项：`A8/C12/D10/E16`，38 项 / 82.6% 压测高原 + 1 份新代码 `track_e_trileg_portfolio_v21.py`）**：
    - **Track E（16 项：`v19/v20/v21`）**：① `e1..e8` 补齐 `w21_e10`（`2x/3x/100k/1M/st2018`）与 `w21_e16`（`2x/100k/st2018`）压测闭环；② `v21`（`e9..e16`）严格单变量将 `w21_c4`（`sector_rebal_band=0.08`, `hold_bonus=0.35`）与 `w21_c7`（`base19_div_reit_em_clean`）耦合进 `w21_e10` 与 `w20_e11`（配对 `1x/2x`）；
    - **Track C `v20`（12 项）**：`w21_c4` 补齐 5 维压测（`3x/100k/1M/st2016/st2018`）+ `hold_bonus(0.30/0.40)×rebal_band(0.06/0.10)` 2D 高原 + `w21_c7` 叠加 `rebal_band=0.08`（`1x/2x/st2018`）；
    - **Track D `v20`（10 项）**：`w21_d9` 补齐 5 维压测 + `w21_d8` 拥挤分位高原（`85/95`）+ `w19_d9` 直连 `em_clean` 去债梯稀释（`1x/2x/st2016`）；
    - **Track A `v20`（8 项）**：`w21_a5` 补齐 5 维压测 + `comm16_phase3_clean` 放宽 `max_fx_slots=3`（`1x/2x/st2018`）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 22（46 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w22_{a1..a8,c1..c12,d1..d10,e1..e16}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 22 `w21_e10` / `v21` 耦合压测结果以评估 Gen-2 候选。
2. **[收割 Wave 22（46 项）并检查饱和状态]**：执行 `ready` → `harvest` → `health`，核验 `w21_e10`/`w21_c4`/`w21_d9`/`w21_a5` 全维压测闭环及 `v21` 耦合结果，按 `CHARTER.md` 规范推进 Wave 23（或遇 `RESEARCH_SATURATED` 出具收敛报告并休眠）。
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

