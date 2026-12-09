# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 17 全量收割（46/46，零报错零淘汰，累计 404 项：`A:88 / B:48 / C:87 / D:78 / E:103`，`dry_streak=0/3`，最近突破 `w17`）**，并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 **`CHARTER.md` 第 7 节红队红线** 下派发 **Wave 18（46 项：`A4/C10/D17/E15`，其中 27 项 / 58.7% 为 `gen-stress` 压测 + 19 项红队合规新假设）**。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 17 全量收割（46/46，累计 404 项，连续 16 波零报错，本波 0 淘汰）并派发 Wave 18（46 项：`A4/C10/D17/E15`，58.7% 压测）**：
  - **Wave 17 核心收割实证**：
    - **Track D**：`w17_d10` 刷新全库 Calmar 至 **`2.764`**（`+7.88% / -2.85% / 11/11`）；Phase 3 手术刀 REITs **`w17_d11`**（`+7.63% / Cal 2.654 / 2022 +4.22%`）与细分债梯 **`w17_d12`**（`+7.41% / Shp 2.302 / 2018 +4.76%`）均 `11/11`；`w16_d9` 真实 `2x/3x` 成本通关，但定位 `ar_z_thresh` 悬崖须锁 `<=1.35`；
    - **Track C**：Phase 3 去噪红利/REITs **`w17_c10`** 达 **`+11.85% / -7.64% / Cal 1.551（历史新高）/ 9/9 全正`**（探索 `+78.4%`、2022 **`+6.13%`**）；
    - **Track A**：`w17_a8`（`+6.32% / Shp 1.725`）与去噪 Phase 3 `w17_a9`（`+6.07% / -4.00% / Cal 1.518 / 11/11`）提质，含原油/白银的 `w17_a10` 再次证伪；
    - **Track E**：`w16_e10`/`w15_e13` `2x/3x` 真实成本全绿 `9/9`；嫁接 `d9` 的 `w17_e8..e13` 推高 Calmar 至 `2.334` 但 2022 均微负（`8/9`）；引入 Phase 3 去噪池的 `w17_e14` 探索期跃至 `+57.5%`、2022 大涨 `+3.04%` 重回 `9/9`。
  - **已派发 Wave 18（46 项：`A4/C10/D17/E15`，全面落实 `CHARTER.md` 第 7 节红队红线）**：
    - **压测打假矩阵（27 项 / 58.7%，via `gen-stress --cost-param cost_stress_mult`）**：`w17_c10`（高原 `80/90` + `2x/3x` + `100k/1M` + `2018`）、`w17_d10`（`2x/3x` + `100k/1M` + `2018`）、`w17_d11`/`w17_d12`（各 `2x/3x` + `100k` + `2018`）、`w17_a8`/`w17_a9`（`2x/3x/2018`）、`w17_e14`（`2x/3x/100k`）；
    - **红队合规新假设（19 项，新建 `track_e_trileg_portfolio_v17.py` & `track_d_core_next_v18.py`）**：
      - `w18_e4..e15`（12 项）：**奥卡姆做减法 Gen-2 精简架构**——以现役 `TriLeg V1.1 (w11_e4)` 24 参极简骨架为底，全面植入**组合级单券硬上限 `0.25/0.28/0.30` + 精确 `T-2` 溢价（`log.warn`）+ 日历 ISO 周号 + `LOT_BUFFER=1.02`**，逐一单变量融合 `w17_c10`（9/9 去噪行业）、`w17_d11`（REITs Core）、`w17_d12`（细分债梯 Core）、`w17_a9`（去噪 Phase 3 TSMOM）与 OR-门吸收率；
      - `w18_d14..d17`（4 项）：`track_d_core_next_v18.py`（精确 `T-2` + 单券硬上限）检验 `REITs + 细分债梯` 双融合、三合一、`bond_bear_mode='confirmed_ma120'` 债熊防守与 `max_single_weight=0.25`；
      - `w18_c8..c10`（3 项）：对 `w17_c10` 做奥卡姆减法消融（关闭拥挤度、回退停泊、扩 `top_k=4`）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 18（46 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w18_{a1..a4,c1..c10,d1..d17,e1..e15}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 18 精简 Gen-2 候选实证结果。
2. **[收割 Wave 18（46 项）+ 满 3 波归档《Wave 16–18 阶段战报》（`wave_18_report.md`）]**：执行 `ready` → `harvest` → `health --check-legs`，按 `CHARTER.md` 第 7 节红线逐项比对 `w18_e4..e15` 与现役 `TriLeg V1.1` 的探索/验证双段、2017/2022 逆风年、单券集中度上限及 `2x/3x` 成本稳健性，决定是否锁定 Gen-2 实盘候选或推进 Wave 19。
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

