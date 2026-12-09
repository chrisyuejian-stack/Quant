# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 25 全量收割（48/48，零报错零淘汰，累计 772 项：`A:149 / B:48 / C:180 / D:159 / E:236`，`dry_streak=0/3`）**、**`health` 健康体检（`w25_e7/e15/e22/e21/e13/c5/c9/c11/a5/d6` 全员 `🟢 GREEN`，年化衰减斜率 `+0.06~+0.18`，`d3+a3+c11` 三腿 120d 相关性压降至 `0.464`）**、定位 `w25_d1..d6` 回撤放大根因（`ar_corr_gate=0.35` 混入负相关国债导致误拦截），并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 `CHARTER.md` 第 7 节红线前提下派发 **Wave 26（49 项：`A4/C12/D6/E27`，其中 29 项 / 59.2% 为多维打假压测与 `2D` 参数高原 + 20 项 `1x/2x` 配对假设及精简新版本 `d_v24 / e_v25`）**。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 25 全量收割（48/48，零报错零淘汰，累计 772 项，`dry_streak=0/3`）并派发 Wave 26（49 项：`A4/C12/D6/E27`，59.2% 压测/2D高原）**：
  - **Wave 25 核心收割实证与 `health` 体检**：
    - **Track E（`w24_e15` 通关 6 维压测登顶 #1 Sharpe + `w25_e13` / `w25_e22` 新突破）**：**`w25_e7`**（`w24_e15` @ 1M）刷新 Track E 历史 #1 Sharpe 至 **`2.196`**（`+9.07% / -4.31% / Cal 2.107 / 🟢 GREEN`，`3x` `Shp 1.999`、`100k` `2.126`、`st2018` `2.135` 全通关）；**`w25_e13`**（`w24_e5 + sec_ar_softtaper`）录 **`+9.84% / -4.72% / Cal 2.083 / Shp 2.157 / 探索 +60.1% / 验证 +44.8% / 9/9 / slope +0.18 / 🟢 GREEN`**（`2x` `Shp 2.069`）；**`w25_e15` (`v24`: `a7_emsplit`)** 录 **`+8.94% / -4.38% / Cal 2.042 / Shp 2.183 / 🟢 GREEN`**（`2x` `Shp 2.088`）；**`w25_e22`**（`e15 + leg_inv_corr_tilt`）探索/验证双段同步改善（`+9.23% / +58.1% / +39.6% / Shp 2.175 / 🟢 GREEN`）；`w25_e17`（`sec_emsplit`）将与 `BENCHMARK_V2` 相关性从 `0.687` 压降至 **`0.634`**。
    - **Track C（`w24_c11` 登顶 #1 + `w25_c9/c11` 降相关双突破）**：**`w25_c5`**（`w24_c11_st2018`）刷新 Track C 历史 #1 Sharpe 至 **`1.742`**（`+13.61% / -6.08% / Cal 2.237 / 🟢 GREEN`），全 6 维闭环；**`w25_c9`**（`em_phase3 + ar_softtaper`）录 **`+12.38% / -6.57% / Cal 1.885 / Shp 1.644 / corr 0.452 / ΔShp +0.2088 / CUSUM 3.1 / 🟢 GREEN`**（`2x` 拖累仅 `-0.12%`）；**`w25_c11`**（`em_split + ar_softtaper`）将 **`d3+a3+c11`** 三腿 120d 相关性压降至 **`0.464`**（`🟢 GREEN`）。
    - **Track A（`w24_a7` 全 7 维闭环）**：`w24_a7` 全数通关 `1x/2x/3x/100k/1M/st2016/st2018`（`1M` **`+6.07% / -4.02% / Shp 1.635 / 11/11 / 🟢 GREEN`**，`st2018` **`+6.36% / Shp 1.753`**）；`rebal_band=0.025` 显著优于 `0.04/0.06`。
    - **Track D（定位 `v23 ar_corr_gate=0.35` 负相关国债稀释根因）**：`v23` 在 `_compute_soft_absorption_trim` 保留了负相关国债利率债导致股债跷跷板期 `mean_pairwise_corr < 0.35`，错误拦截 AR Z-Score 减仓保护（MaxDD `-2.83% -> -6.07%`）；已由 `v24`（`ar_subset='risk_on'`）修复。
  - **已派发 Wave 26（49 项：`A4/C12/D6/E27`，59.2% 纯压测/2D高原 + 20 项 `1x/2x` 配对假设）**：
    - **Track A `v22`（4 项）**：`a1..a2` 检验 `w24_a7 + comm17_phase3_em_energy`（原油/白银 QDII，`1x/2x`）；`a3..a4` 检验 `crowding_mode='linear_taper'`（`80-100pct`, `1x/2x`）；
    - **Track C `v21/v22`（12 项）**：`c1..c8` 为 **`w25_c9` 与 `w25_c11`** 补齐 `3x/100k/1M/st2018` 全压测闭环；`c9..c10` 测 `w25_c9 + linear_taper`（`1x/2x`）；`c11..c12` 测 `base19_div_reit_em_energy + ar_softtaper`（`1x/2x`）；
    - **Track D `v24`（6 项）**：`d1..d2` 验证 `ar_subset='risk_on' + ar_corr_gate=0.25` 根因修复（`1x/2x`）；`d3..d6` 在无污染 `w23_d7 + risk_on` 底座上重测 Phase 3 国开政金债梯（`159649/511580`）与自由现金流/东盟/沙特（`159201/513730/520830`）（`1x/2x`）；
    - **Track E `v23/v24/v25`（27 项）**：`e1..e13` 为 **`w25_e13`、`w25_e15`、`w25_e22`** 补齐全部剩余压测闭环（`2x/3x/100k/1M/st2018`）；`e14..e21` 为 `w25_e15` 扫描 `sector_hold_bonus × sector_rebal_band` 8 点 2D 高原；`e22..e23` 验证 `w25_e13 + inv_corr_ar_tilt`（`1x/2x`）；`e24..e25` 验证 `w25_e15 + sector_emsplit` 三腿全 EM-Split 合龙（`1x/2x`）；`e26..e27` (`v25`) 验证 `Core risk_on AR + P3 正交 + EM-Split` 完整合成（`1x/2x`）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 26（49 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w26_{a1..a4,c1..c12,d1..d6,e1..e27}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 26 对 **`w25_e13 / w25_e15 / w25_e22`** 全维压测闭环、2D 高原验证与 `v24/v25` `risk_on` 合龙结果后评估精简 Gen-2 候选。
2. **[收割 Wave 26（49 项）并出具 Wave 27 阶段战报]**：执行 `ready` → `harvest` → `health`，核验 `w25_e13/e15/e22`、`w25_c9/c11` 全压测闭环与 `d_v24 / e_v25` 突破，推进 Wave 27（满 3 波附战报 `wave_27_report.md`）。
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

