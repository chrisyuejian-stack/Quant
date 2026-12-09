# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Codex]

## 当前主导
- **Codex**：按 User 本轮要求完成现役 `TriLeg ETF V1.1 / w11_e4` 独立客观评估，报告见 [`review_gpt_trileg_v11_2026-12-09.md`](docs/strategy_audit/review_gpt_trileg_v11_2026-12-09.md)。6项相关测试通过；本地真实因子缺失、R2接口403，长期结果仅核对runner摘要，未认证最新实际拥挤度。未改现役/引擎，未派发工厂任务；后续需取线上代码哈希及实际持仓/净值作前瞻跟踪。下列工厂交接进度保留。
- **Antigravity**：已完成 Quant Research Factory **Wave 18 全量收割（46/46，零报错零淘汰，累计 450 项：`A:92 / B:48 / C:97 / D:95 / E:118`，`dry_streak=0/3`，最近突破 `w18`）** 与 **《Wave 16–18 阶段战报》归档**（[`wave_18_report.md`](docs/research_factory/reports/wave_18_report.md)），并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 **`CHARTER.md` 第 7 节红队红线** 下派发 **Wave 19（44 项：`A8/C11/D10/E15`，其中 28 项 / 63.6% 为 `gen-stress` 打假压测 + 16 项 `v18` 精准新假设）**。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 18 全量收割（46/46，累计 450 项，连续 17 波零报错，本波 0 淘汰）、归档 [`wave_18_report.md`](docs/research_factory/reports/wave_18_report.md) 并派发 Wave 19（44 项：`A8/C11/D10/E15`，63.6% 压测）**：
  - **Wave 18 核心收割实证与 `health` 体检（全员 `🟢 GREEN`）**：
    - **Track C（新科全库 #1）**：`w18_c9`（`w17_c10` 停泊切回纯国债 `allweather_dyn_bond`）跃升至 **`+12.60% / -7.64% / Cal 1.648 / Shp 1.559 / 探索 +85.34% / 验证 +56.20% / 9/9 / 2022 +6.32% / 🟢 GREEN`**；`w17_c10` 通关 `2x/100k/1M`（`9/9`）；
    - **Track D（5 维全绿通关）**：`w17_d10`（Ulcer+OR-AR）、`w17_d11`（REITs, `2022 +4.22%`）与 `w17_d12`（细分债梯）全数通关 `2x/3x/100k/1M/st2018`（`11/11` & `8/8`, `Cal 2.27~3.29`, `Shp 2.18~2.33`）；`w18_d16` 证实 `confirmed_ma120` 债熊防守再压 DD 至 `-2.65%`；
    - **Track A**：`w17_a8` 通关 `2x/3x`（`11/11`）；Phase 3 去噪 `w17_a9` 在 `st2018`（`w18_a4`）达 **`+6.34% / -4.03% / Shp 1.762 / 8/8 / 🟢 GREEN / 1Y Shp 3.26`**；
    - **Track E（Gen-2 归因定位）**：`w18_e7`/`w18_e12` 完成首批红队合规 `9/9` 验证（`Shp 2.088/2.091, DD -4.36%/-3.92%, 🟢 GREEN`），同时定位出 `v17` 隐式扩债池（`4->8` 债 + `dyn4`）是 `w18_e4` 验证期降至 `+35.51%` 的潜在干扰源，且 Wave 18 尚未对 `w16_e10`（探索 `+55.05%` / 验证 `+50.96%` 双段超 `V1.1`）做红队合规审计或换装 `w18_c9`。
  - **已派发 Wave 19（44 项：`A8/C11/D10/E15`，28 项 / 63.6% `gen-stress` + 16 项 `v18` 精准实验）**：
    - **Track E `v18`（15 项：`track_e_trileg_portfolio_v18.py`）**：① `e5/e6` 显式隔离 `v11_clean4 + dyn2` 与 ISO 相位归因 `w18_e4`；② `e7` 在全套红队硬约束（`cap<=0.28` + 精确 `T-2` + 行业港股红利 `T-2` + ISO + `LOT_BUFFER=1.02`）下审计 `w16_e10`；③ `e8..e12` 逐一单变量融合 `w18_c9`（Track C #1）、`w17_d10`、`w17_d11`（REITs）、`confirmed_ma120` 与 `w17_a9`；④ `e1..e4` + `e13..e15` 覆盖 `w18_e12`（`2x/3x/100k/18`）与 `w16_e10_rt / w19_e8`（`2x` 成本 + `35/35/30` 权重）；
    - **Track C `v18`（11 项）**：`w18_c9` 8 项全维打假压测（`pct 80/90` + `2x/3x` + `100k/1M` + `2016Q4/2018`）+ `c9..c11`（精确 `T-2` 港红利 + ISO + `linear_taper` + 剥离港红利纯国内 REIT/FCF 消融 + `ar_level=0.82`）；
    - **Track D `v18`（10 项）**：`w18_d16` & `w17_d10` 7 项压测（含 `2016-10-10` 债熊起点）+ `d8..d10` 将 `confirmed_ma120` + `cap 0.25/0.28` 嫁接至未稀释 `w17_d10` 与 `w17_d11`；
    - **Track A `v18`（8 项）**：`w17_a9` 6 项压测（`target_vol 0.075/0.095` + `3x` + `100k/1M` + `2016Q4`）+ `a7/a8`（精确 `T-2` + `excess_cash` + `N15 ar_hard=0.72`）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 19（44 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w19_{a1..a8,c1..c11,d1..d10,e1..e15}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 19 红队合规 Gen-2 候选实证结果。
2. **[收割 Wave 19（44 项）]**：执行 `ready` → `harvest` → `health`，核验 `w19_e7..e15` 能否在严格满足 `CHARTER.md` 第 7 节红线的前提下，于**探索期（`<=2022`）与验证期（`2023–2025`）双段同步超越 `TriLeg V1.1`** 并通过 `2x` 成本与 `2016Q4/2022` 逆风验证，决定 Gen-2 候选锁定或推进 Wave 20。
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

