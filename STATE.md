# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 26 全量收割（49/49，零报错零淘汰，累计 821 项：`A:153 / B:48 / C:192 / D:165 / E:263`，`dry_streak=0/3`）**、**`health` 健康体检（`w26_e7/e12/e3/e22/e24/c3/c9/a3/d1` 全员 `🟢 GREEN`，`d1+a3+c9` 三腿 120d 相关性降至 `0.432`）**、出具阶段战报 [`wave_27_report.md`](docs/research_factory/reports/wave_27_report.md)，并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 `CHARTER.md` 第 7 节红线前提下派发 **Wave 27（50 项：`A9/C10/D8/E23`，其中 39 项 / 78.0% 为多维打假压测、2D/1D 高原与 `2x` 配对 + 3 份极简新版本 `a_v23 / c_v23 / e_v26` 引入 Da-Gurun-Warachka 信息离散度 `ID_Tilt` 与全赛道线性拥挤度同步）**。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 26 全量收割（49/49，零报错零淘汰，累计 821 项，`dry_streak=0/3`）、出具 [`wave_27_report.md`](docs/research_factory/reports/wave_27_report.md) 并派发 Wave 27（50 项：`A9/C10/D8/E23`，78.0% 压测/2D高原/`2x`配对）**：
  - **Wave 26 核心收割实证与 `health` 体检**：
    - **Track E（`w25_e15`/`w25_e13`/`w25_e22` 全 6 维压测大满贯 + `w26_e22` 破 10% 年化 + 3×3 2D 高原）**：**`w26_e7`**（`w25_e15 @ 1M`）追平厂史 #1 Sharpe **`2.196`**（`+9.05% / -4.31% / Cal 2.102 / 🟢 GREEN`，`3x` `Shp 2.000`、`100k` `2.128`、`st2018` `2.135` 全通关）；`w25_e15` 3×3 2D 迟滞×带宽高原（`hb 0.25..0.45 × band 0.08..0.16`）**9/9 全线 `Shp >= 2.093`**（`w26_e21` `band=0.16` 达 `Shp 2.192 / 1455 笔`）；**`w26_e22`**（`w25_e13 + inv_corr_ar_tilt`）录 **`+10.04% / -4.88% / Cal 2.059 / Shp 2.147 / 探索 +60.27% / 验证 +47.02% / 🟢 GREEN`**（`2x` `2.053`）；定位 `w26_e26` 回落源于同时在 Core 资产池塞入 Phase 3 稀释权益贝塔（`2024: +10.98%`）。
    - **Track D（`v24` `risk_on` 根治 `-6.07%` 负相关稀释 bug）**：**`w26_d1`**（`ar_subset='risk_on' + gate=0.25`）一举把 MaxDD 从 `-6.07%` 斩半至 **`-2.83%`**（**`+6.54% / Cal 2.316 / Shp 2.117 / 11/11 / 🟢 GREEN`**，`2x` `Shp 2.077`）；**`w26_d5`**（`+ phase3_ortho`）将相关性压至 **`0.568`**（`Shp 2.024 / -2.83%`）。
    - **Track C（`w25_c9`/`w25_c11` 6 维压测闭环 + `w26_c9` 线性拥挤缩回撤）**：**`w26_c3`**（`w25_c9 @ 1M`）录 **`+13.17% / -6.57% / Cal 2.006 / Shp 1.739 / 探索 +86.6% / 验证 +62.3% / corr 0.450 / ΔShp +0.2364 / 🟢 GREEN`**（`3x/100k/1M/st2018` 全通）；**`w26_c9`**（`linear_taper`）收紧 MaxDD 至 **`-6.30%` / `corr 0.442`**（`d1+a3+c9` 120d 相关性 **`0.432`**）；证伪 `w26_c11/c12`（原油/白银 LOF 不宜直接放入行业轮动）。
    - **Track A（`w26_a3` 线性拥挤度刷新 `Shp 1.653`）**：**`w26_a3`**（`w24_a7 + linear_taper 80-100pct`）升至 **`+6.10% / -4.01% / Cal 1.523 / Shp 1.653 / 11/11 / ΔShp +0.1779 / 🟢 GREEN`**（`2x` `1.543`）；`w26_a1`（能源白银）将 MaxDD 深压至 **`-3.24%`（`Cal 1.768`）**。
  - **已派发 Wave 27（50 项：`A9/C10/D8/E23`，78.0% 压测/高原/`2x`配对）**：
    - **Track A `v22/v23`（9 项）**：`a1..a5` 为 **`w26_a3`** 补齐 `3x/100k/1M/st2016/st2018` 全 6 维闭环；`a6..a9`（`v23`）验证 Da-Gurun-Warachka 信息离散度 **`trend_quality_mode='id_tilt'`** 及其对 **`comm19_em_split_energy`** 假突破滤噪增益（`1x/2x`）。
    - **Track C `v21/v22/v23`（10 项）**：`c1..c4` 为 **`w26_c9`** 补齐 `3x/100k/1M/st2018` 压测；`c5..c8` 扫描 **`w25_c9`** `hold_bonus(0.30/0.40) × rebal_band(0.11/0.14)` 4 点 2D 高原；`c9..c10`（`v23`）验证行业腿 **`id_tilt`** 抑制主题脉冲追高（`1x/2x`）。
    - **Track D `v24`（8 项）**：`d1..d5` 为 **`w26_d1`** 补齐 `3x/100k/1M/2016-10-10债熊/st2018` 全压测闭环；`d6..d7` 测 `ar_corr_gate ∈ {0.20, 0.30}` 1D 高原；`d8` 测 **`w26_d5`** `2016-10-10` 债熊专项压力。
    - **Track E `v24/v25/v26`（23 项）**：`e1..e4` 为 **`w26_e22`（`10.04%` CAGR）** 补齐 `3x/100k/1M/st2018` 闭环；`e5..e7` 为 **`w26_e21`（`band=0.16`）** 补齐 `2x/3x/1M`；`e8..e15` 在 `w25_e15` 上严格单变量测试 `band=0.14`、`sector_em_phase3`、`core_ar_subset='risk_on'`（无池稀释）与 `sector linear_taper`；`e16..e23`（`v26`）验证 **`tsmom_crowding_mode='linear_taper'`**、双活跃腿 **`id_tilt`**、`w26_e22 + band=0.14` 与 **`Gen-2 Full-Sync`** 无稀释合龙（全 `1x/2x` 配对）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 27（50 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w27_{a1..a9,c1..c10,d1..d8,e1..e23}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 27 对 **`w26_e22`/`w26_e21`/`w26_d1`/`w26_a3`/`w26_c9`** 全维压测闭环、`id_tilt` 信息离散度过滤与 `Gen-2 Full-Sync` 合龙结果后评估精简 Gen-2 候选。
2. **[收割 Wave 27（50 项）并推进 Wave 28]**：执行 `ready` → `harvest` → `health`，核验 `w26_e22` 3x/1M 表现、`e10..e23` 单变量合龙胜者与 `id_tilt` 增益，继续推进 Wave 28（非整 3 波，精简 5 行心跳总结）。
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

