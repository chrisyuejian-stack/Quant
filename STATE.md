# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Gemini-Mac]

## 当前主导
- **Gemini-Mac**：**【Phase 3 正交新大类资产仓已正式在 Mac mini 验通上线！】**
  - User 已在聚宽导出并解压 `jq_phase3_orthogonal.tar.gz` 至 Mac mini `~/jqsim/data/` 并重启 `MacRunner`（20 任务批量提交 + 500 上限 Local Hub 已激活）；
  - 现场 `DataStore` 核验全绿：**`factor_overlay: full`**、总证券数 **`9,155`**、行情标的数 **`5,688`**（新增 **91 只全市场公募 REITs + 48 只全球原油/白银/印度/东南亚/沙特/港股红利/债梯/因子 ETF & LOF = 139 只全新正交标的，123,062 行日线+真实前复权因子+全量 NAV/溢价率**；抽检 `508001.XSHG` / `164824.XSHE` / `501018.XSHG` / `513690.XSHG` 行情与 NAV 均 `True`）；
  - 已收割 **Wave 15（47/47，累计 313 项）** 并执行 `factory_audit.py resume` 重置干波计数（`unlock_after_wave = w15`）。**注意**：Wave 15 是在 Phase 3 解压前跑完的，因此 **Wave 16 将是首个真正在 Phase 3 完整 139 只新资产上实跑的波次**（可重测 Wave 15 的 Phase 3 变体并展开 REITs/原油/白银/印度/港股红利/债梯深度探索！）。
- **上一棒 Antigravity**：已完成 Wave 14 收割与健康体检（`w14_e8` `+10.14% / -4.56% / Calmar 2.225`）并派发 Wave 15（47 项，74.5% 压测）。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 14 全量收割（20/20，累计 266 项）+ 健康体检并派发 Wave 15（47 项：`A11/C10/D12/E14`）**：
  - **Wave 14 核心实证与健康体检诊断**：
    1. **Track E `w14_e8` / `w14_e7` 刷新全库纪录且 `w13_e5` 四重铁闸全过**：**`w14_e8`**（`35% w13_d1 + 40% w12_a3 + 25% w12_c4`）在 25 万真实账户达 **`+10.14% CAGR / -4.56% MaxDD / Calmar 2.225 / Sharpe(0) 2.118 / Sharpe(4%) 1.250 / 9/9 全正年 (2018 +2.45%, 2022 +0.92%) / uw=147d / ΔSharpe=+0.1646`**；**`w14_e7`**（`35/45/20`）达 **`+9.92% / -4.40% / Calmar 2.253 / Sharpe(0) 2.118 / 9/9 正年`**；`w13_e5` 通关 `w14_e1..e4`（10万 `+9.64% / -4.61% / Shp 2.005 / 9/9`）；`health` 检查显示 `w14_e7/e8` 单策略均为 **`🟢 GREEN`**（滚动夏普衰减斜率 `+0.16~+0.17/年`, CUSUM `2.0`），但 **`--check-legs` 对 `(w13_d1, w12_a3, w12_c4)` 检出 `120d 相关性 = 0.595`（峰值 `0.836`）与 `AR_60d = 0.802` 的 `🟡 YELLOW` 分散失效警告**；
    2. **Track A 三路正交突破**：**`w14_a2`**（欧日转债+四象限席位上限）修复美欧日 84% 拥挤至 **`+8.48% / -5.72% / Shp 1.653 / 11/11`**；**`w14_a3`**（`hrp_budget` HERC）创 Track A 最低回撤 **`-4.15% / Calmar 1.803 / uw=226d / corr_v2=0.385`**；**`w14_a4`**（Moskowitz `excess_cash`）创 **`+9.00% CAGR / ΔSharpe=+0.2049`**；
    3. **Track C 非对称刹车有效 & `panoramic23` 归因**：**`w14_c3`**（`downside_vol_ratio` `dv20/v120>1.20`）压紧回撤至 **`-9.45% / Calmar 1.352`**（`2024 +29.06%, 2025 +26.44%`）；定位 `w14_c4`（`panoramic23` 597 笔、`2023 +1.39%`）源于 `562500/588000` 高位换手拥挤反杀；
    4. **Track D `w14_d3` 全面超越 `w13_d1`**：**`w14_d3`**（`hrp_cvar95_tilt`）达 **`+7.80% / -4.52% / Calmar 1.725 / Sharpe 1.963 / 11/11 / corr_v2=0.734`**，且 `w14_d4`（`confirmed_ma120`）验证 2022 无误触发（`+3.4%`）。
  - **已派发 Wave 15（47 项：`A11/C10/D12/E14`，74.5% `gen-stress` 压测矩阵 + 12 项新假设，全部 `<= 2025-12-31` & 冻结 Track B）**：
    - 压测闭环（35 项 via `gen-stress`）：`w14_e8` 2D 腿权重高原 + `2x/3x` 成本 + `10万/100万` + `2018` 起点（`w15_e1..e9`）、`w14_e7` `2x/10万`（`w15_e10..e11`）、`w14_d3` 2D 高原 + `2x/3x/10万/100万/2018`（`w15_d1..d9`）、`w14_a2` & `w14_a3` 成本/资金/起点（`w15_a1..a8`）、`w14_c3` 成本/资金/起点/阈值高原（`w15_c1..c7`）；
    - 新假设变体（12 项，`track_{a,c,d}_*_v15.py` & `track_e_trileg_portfolio_v14.py`）：重点验证 **Wave 14 各赛道强强协同**、**`engine/crowding_monitor.py` 因果成交额拥挤度降权 + Kritzman-Li 吸收率（AR）跨腿/跨资产守卫**（直击 `0.595` 相关性黄灯与 Track C `panoramic23` 追高踩踏）以及 **Phase 3 正交资产（公募 REITs / 原油 / 白银 / 印度东盟沙特 / 30Y公司债 / 自由现金流 AI）自动探测扩展**。

## 进行中的运行（runs）
- **Quant Research Factory Wave 15（47 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w15_{a1..a11,c1..c10,d1..d12,e1..e14}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 粘贴 `track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py` 在聚宽开启模拟盘（支持任意交易日首日 09:30 自动建仓、0 噪音日志），持续跟踪真实样本外表现。
2. **[收割 Wave 15（47 项）、归档《Wave 13–15 阶段战报》并推进 Wave 16]** 运行 `python3 tools/factory_audit.py ready` → `harvest` → `health --check-legs`，重点验收 `w14_e8` / `w14_d3` / `w14_a2` / `w14_c3` 压测高原、因果拥挤度与跨腿吸收率（AR）守卫效果、Phase 3 正交资产表现，并归档 `docs/research_factory/reports/wave_15_report.md`。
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

