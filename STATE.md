# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 16 全量收割（45/45，累计 358 项：`1 ⚓ / 287 🔬 / 37 ⚖️ / 33 ❌`，连续 15 波 340 项零报错零拒单）**、Champion 衰减与跨腿体检（`w16_d9/c1/e10/e8` 单体均 `🟢 GREEN`，`w16_d9` 刷新全库 Calmar 至 **`2.707`**；三腿 `(w16_d9, w08_a1, w16_c1)` 120 日相关性 `0.59` `🟡 YELLOW`）、两项根因修复（实证 `px_phase3_etf` 已在 Mac mini 触发，并将 `tools/factory_audit.py gen-stress` 默认 `--cost-param` 修正为 `cost_stress_mult` 防 `2x/3x` 成本压测静默失效，同时为 46 项任务补全 `created_at` 派发时间），在严格遵守 `<= 2025-12-31` 信息防火墙与冻结 Track B 下派发 **Wave 17（46 项：`A10/C10/D12/E14`，其中 30 项 / 65.2% 为 `gen-stress` 压测 + 16 项 `v17`/`e_v16` 新假设）**。
- **上一棒 Gemini-Mac（数据与工程同步）**：**【Phase 3 正交资产仓已正式在 Mac mini `~/jqsim/data/` 验通上线！】** User 已完成聚宽导出与解压并重启 `MacRunner`，现场 `DataStore` 实测全绿：**`factor_overlay: full`**、总证券 `9,155`、行情标的 `5,688`（新增 **91 只全市场公募 REITs + 48 只全球原油/白银/印度/东南亚/沙特/港股红利/债梯/因子 ETF & LOF = 139 只正交标的**）；已重置 `saturation_state.json`（`unlock_after_wave=w15`）并修复 `BRIEF.md` 自动折叠；**User 决策维持 `TriLeg V1.1` 模拟盘不动，静待 Wave 17–18 融合 `w16_d9`（`-2.87% DD`）+ Phase 3 新资产后再换代对账！**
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 16 全量收割（45/45，累计 358 项）+ 健康体检 + 根因修复并派发 Wave 17（46 项：`A10/C10/D12/E14`）**：
  - **Wave 16 核心实证与根因诊断**：
    1. **Track D 历史级突破 `w16_d9` & `w15_d4` 稳健验证**：**`w16_d9`**（`downside_or_ar_soft` OR-门软吸收率 + `bond_bear_mode='none'`）刷新全库 Calmar 纪录至 **`2.707`（`+7.78% / -2.87% MaxDD / Sharpe 2.242 / 11/11 正年 / 🟢 GREEN`）**；反面教训 `w16_d8`（同时混入原油/欧亚港/可转债/印度）在 2020-03 回撤 `-9.40%` 被 `❌ KILLED`；`w16_d10`（`hrp_cvar_ulcer_tilt`）达 `+7.83% / Cal 1.762`；
    2. **Track C `w16_c1` 登顶 Sharpe #1 & 2022 拆解线索**：**`w16_c1`**（`crowding_pct_thresh=85.0`）创 Track C 新高 **Sharpe `1.502`（`+12.65% / val +79.78% / 🟢 GREEN`）**；`w16_c11`（`allweather_dyn_credit + breadth + ar`）改善 2022 但双节流阀拖累整体至 `+9.88%`；`w16_c10` 证伪 `513180/513050` 高 Beta 噪声（`8/9 -> 7/9`）；
    3. **Track E `9/9` 双冠军 & Track A Phase 3 落地实证**：**`w16_e10`**（`w14_e8 + sector turnover_taper`）达 **`+9.96% / -4.58% / Cal 2.173 / Shp 2.120 / 9/9 / 🟢 GREEN`**，**`w16_e8`（`w15_e13`）**达 **`+10.01% / -4.56% / Cal 2.196 / Shp 2.101 / 9/9 / 🟢 GREEN`**；`w16_a9`（`comm16_warehouse_global`）将 MaxDD 压至 `-3.53% (11/11, corr_v2=0.381)`；同时 `w15_a10`（589 笔）vs `w16_a3`（621 笔）实证 **Mac mini 已部署 `px_phase3_etf`**，`501018/161226` 噪声拉低了 `comm13_split_cb`；
    4. **工具链除虫与健康体检**：`w16_d9/c1/e10/e8` 单体全部 **`🟢 GREEN`**（`decay_slope +0.01~+0.17/yr`），三腿 `(w16_d9, w08_a1, w16_c1)` `--check-legs` 120d corr=`0.59` (`🟡 YELLOW`, `AR Z=1.47`)；同时修复 `tools/factory_audit.py gen-stress` 默认 `--cost-param` 为 `cost_stress_mult`（解决 Wave 16 `2x/3x` 成本与 `1x` 同值问题），并在 `v17/e_v16` 双兼容 `cost_stress_mult`/`cost_mult`；
  - **已派发 Wave 17（46 项：`A10/C10/D12/E14`，65.2% `gen-stress` 压测矩阵 + 16 项新假设，全部 `<= 2025-12-31` & 冻结 Track B）**：
    - 压测闭环（30 项 via `gen-stress --cost-param cost_stress_mult`）：`w16_d9`（`ar_soft_floor 0.70/0.78 × ar_z_thresh 1.15/1.55` + 真实 `2x/3x` 成本 + `100k/1M` + `2018`）、`w16_c1`（`pct_thresh 80/88` + 真实 `2x/3x` + `100k/1M` + `2018`）、`w15_a10`（`target_vol 0.065/0.080` + 真实 `2x/3x`）与 `w16_a9`（`target_vol=0.105` + `2x` + `2018`）、`w16_e10`（真实 `2x/3x` + `100k/1M` + `2018`）与 `w15_e13`（真实 `2x/3x`）；
    - 新假设变体（16 项，`track_{a,c,d}_*_v17.py` & `track_e_trileg_portfolio_v16.py`）：重点验证 **将 `w16_d9`（Calmar `2.707`）Core 腿正式并入 Track E `w16_e10`/`w15_e13` 三强耦合（`w17_e8..e14`）**、**Track D `CVaR+Ulcer` 双尾协同与手术刀式 Phase 3 REITs / 细分久期债梯（`511010/511270/511030/511130`）**、**Track C 单变量拆解 `allweather_dyn_credit`（修复 2022 不误伤 2024）+ OR-门吸收率 + 去噪红利/REITs 池**，以及 **Track A 去噪 Phase 3（`comm14_reit_india_clean` 剔原油白银）与适配 N=16+ `ar_hard_thresh=0.75`**。

## 进行中的运行（runs）
- **Quant Research Factory Wave 17（46 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w17_{a1..a10,c1..c10,d1..d12,e1..e14}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 17–18 融合 `w16_d9` + Phase 3 新资产后再换代对账。
2. **[收割 Wave 17（46 项）并推进 Wave 18]** 运行 `python3 tools/factory_audit.py ready` → `harvest` → `health --check-legs`，重点验收 `w16_d9`/`w16_c1`/`w16_e10`/`w15_e13` 真实 `2x/3x` 成本稳健性、`w17_e8..e14`（`w16_d9` 并入 Track E 能否突破 `Calmar 2.40+`）以及 Phase 3 去噪 REITs/印度/港红利/债梯，然后派发 Wave 18 并按满 3 波规则归档《Wave 16–18 阶段战报》（`wave_18_report.md`）。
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

