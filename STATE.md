# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 24 全量收割（49/49，零报错零淘汰，累计 724 项：`A:141 / B:48 / C:168 / D:153 / E:214`，`dry_streak=1/3`）**、**`health` 健康体检（`w24_e3/e15/e5/e7/e11/e17/c6/c11/c12/a7/d3/d7` 全员 `🟢 GREEN`，`d7+a7+c12` 三腿 120d 相关性降至 `0.449`，`d7+a7+c11` 仅 `0.543`）**、补充《Wave 24 阶段战报》（[`docs/research_factory/reports/wave_24_report.md`](docs/research_factory/reports/wave_24_report.md)），并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 **`CHARTER.md` 第 7 节红队红线** 下派发 **Wave 25（48 项：`A8/C12/D6/E22`，其中 37 项 / 77.1% 为全维打假压测、高原敏感度、2016Q4 债熊与 `2x` 成本配对 + 3 份精简新版本策略 `c_v22 / d_v23 / e_v24`）**。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 24 全量收割（49/49，零报错零淘汰，累计 724 项，`dry_streak=1/3`）、补充《Wave 24 阶段战报》并派发 Wave 25（48 项：`A8/C12/D6/E22`，77.1% 压测/高原/2x配对）**：
  - **Wave 24 核心收割实证与 `health` 体检**：
    - **Track E（三冠军合龙 + `w23_e10` 全压测闭环）**：**`w24_e5`**（`e10 + c8 hb0.35/band0.12`）达 **`+9.82% / -4.72% / Cal 2.079 / Shp 2.146 / 探索 +59.4% / 验证 +45.1% / 9/9 / ΔShp +0.1727 / 🟢 GREEN`**（`cost2x` `Shp 2.064`）；**`w24_e15` (`v23`)**（`e7 + sec_ar_softtaper`）达 **`+8.96% / -4.38% / Cal 2.045 / Shp 2.181 / 🟢 GREEN`**（`cost2x` `Shp 2.087`）；**`w24_e11`**（`clean_tri_d6_a6_c8`）达 **`+8.22% / -3.53% / Cal 2.332 / Shp 2.115 / 🟢 GREEN`**（`cost2x` `Shp 2.014`）；`w23_e10` 通关全 6 维压测（`1M` **`Shp 2.185`**、`3x` `Shp 1.975`）。
    - **Track C（`w23_c8` 全压测通关 & `AR`/`em_phase3` 升级）**：`w23_c8` 通关 `2x/3x/100k/1M/st2016/st2018`（`st2018` **`+13.58% / Cal 2.020 / Shp 1.733`**，`2D` 高原确认 `band=0.12` 最优）；**`w24_c11`**（`c8 + ar_softtaper`）录 **`+13.20% / -6.57% / Cal 2.011 / Shp 1.700 / 🟢 GREEN`**；**`w24_c12`**（`c8 + em_phase3`）录 `+12.42% / -6.57% / Shp 1.655 / corr 0.445 / ΔShp +0.2141 / 🟢 GREEN`，使 **`d7+a7+c12`** 120d 相关性降至 **`0.449`**。
    - **Track D（`w23_d7` 全压测闭环 + `v22` 盲区定位）**：`w23_d7` 通关 `3x/100k/1M/2016-10-10债熊/st2018`（`1M` **`+6.97% / -2.64% / Cal 2.645 / Shp 2.366`**，`2016-10-10` `+6.30% / -2.54% / Shp 2.227`）；`w24_d7` 定位出 `ar_full_history=True` 在低相关期误触发 Z-Score 减仓（已由 `v23 ar_corr_gate` 修复）。
    - **Track A（`comm17_em_split` + 校准 `risk_on` 软衰减）**：`w23_a7` 通关 `2x/3x/st2016`（`3x` `Shp 1.398`）；`w24_a5`（`band=0.08`）以 374 笔降幅 43% 录 `Shp 1.632`；**`w24_a7` (`v22`)** 录 **`+6.02% / -4.00% / Shp 1.627 / 11/11 / 🟢 GREEN`**（`cost2x` `Shp 1.523`）。
  - **已派发 Wave 25（48 项：`A8/C12/D6/E22`，77.1% 压测/高原/2x配对 + 3 份精简策略 `c_v22 / d_v23 / e_v24`）**：
    - **Track A `v22`（8 项）**：`a1..a5` 为 `w24_a7` 补齐 `3x/100k/1M/st2016/st2018`；`a6..a7` 测 `rebal_band(0.04/0.06)` 高原；`a8` 验证 `trend_excess_mode='excess_cash'`；
    - **Track C `v20/v21/v22`（12 项）**：`c1..c5` 为 `w24_c11` 补全 `2x/3x/100k/1M/st2018`；`c6..c8` 为 `w23_c10` 补齐 `3x/100k/1M`；`c9..c10` 验证 `w24_c12 + ar_softtaper`（`1x/2x`）；`v22`（`c11..c12`）验证去 `517520` 噪声的 **`base19_div_reit_em_split + ar_softtaper`**（`1x/2x`）；
    - **Track D `v23`（6 项）**：`d1..d3` 验证 `ar_full_history + ar_corr_gate=0.35`（`1x/2x/2016-10-10债熊`）；`d4..d5` 耦合 Phase 3 国开政金债梯（`159649/511580`，`1x/2x`）；`d6` 测 `z=1.75, gate=0.30` 高原；
    - **Track E `v22/v23/v24`（22 项）**：`e1..e12` 为 **`w24_e5`、`w24_e15`、`w24_e11`** 补齐剩余 4 维压测（`3x/100k/1M/st2018`）；`e13..e14` 测 `w24_e5 + sec_ar_softtaper`（`1x/2x`）；`v24`（`e15..e20`）将 `w24_a7` TSMOM、`base19_div_reit_em_split` Sector 与 `Core ar_corr_gate=0.35` 合龙至 `w24_e15` / `w24_e11`（全 `1x/2x` 配对）；`e21..e22` 测 `0.35/0.35/0.30` 与 `inv_corr_ar_tilt`。

## 进行中的运行（runs）
- **Quant Research Factory Wave 25（48 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w25_{a1..a8,c1..c12,d1..d6,e1..e22}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 25 对 **`w24_e5 / w24_e15 / w24_e11`** 全维压测闭环及 `E v24` 三冠军合龙结果后评估精简 Gen-2 候选。
2. **[收割 Wave 25（48 项）并检查研究饱和]**：执行 `ready` → `harvest` → `health`，核验 `w24_e5/e15/e11`、`w24_c11`、`w24_a7` 全压测闭环及 `v22/v23/v24` 正交突破，按 `CHARTER.md` 推进 Wave 26。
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

