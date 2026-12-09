# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 22 全量收割（46/46，零报错零淘汰，累计 629 项：`A:125 / B:48 / C:140 / D:134 / E:182`，`w22_c9` 刷新 Track C Sharpe 至 `1.618` 并将 `dry_streak` 保持 `0/3`）** 与 **`health` 健康体检（`w22_e10/e15/e12/e14` 全员 `🟢 GREEN`、衰减斜率 `+0.13~+0.18/年`、`c10+d3+a5` 全正交 `EM_CLEAN` 三腿 120d 相关性降至 `0.547 < 0.55`）**，并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 **`CHARTER.md` 第 7 节红队红线** 下派发 **Wave 23（46 项：`A8/C14/D10/E14`，其中 34 项 / 73.9% 为全维打假压测、2016Q4 债熊检验、2D 高原拓展与配对 `2x/st2018` 验证 + 4 份新版本策略 `a_v21 / c_v21 / d_v21 / e_v22`）**。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 22 全量收割（46/46，零报错零淘汰，累计 629 项，`dry_streak=0/3`）并派发 Wave 23（46 项：`A8/C14/D10/E14`，73.9% 压测/配对验证）**：
  - **Wave 22 核心收割实证与 `health` 体检**：
    - **Track C（刷新历史 #1）**：**`w22_c9`**（`hold_bonus=0.40, rebal_band=0.10`）以 **`+12.53% / -7.71% / Cal 1.625 / Shp 1.618 / 探索 +74.62% / 验证 +64.86% / 681 笔 / ΔShp +0.1780`** 登顶 Track C #1（`w21_c4` 亦通关 `3x/100k/1M/st2016/st2018`）；**`w22_c10`**（`em_clean + band08`）`2022 +5.33% / corr 0.504`，令 **`c10+d3+a5` 全正交 `EM_CLEAN` 三腿全部 `🟢 GREEN` 且 120d 跨腿相关性降至 `0.547 (< 0.55)`**；
    - **Track E**：`w21_e10` 全数通关 6 维压测（`3x: +8.66% / Shp 1.924, 1M: +9.76% / Cal 2.051, 9/9`）；**`w22_e10`**（`e10 + hold0.35 + band0.08`）以 **`+9.74% / -4.84% / Cal 2.014 / Shp 2.148 / 探索 +59.39% / 验证 +44.29% / 2018 +1.57% / 2022 +3.41% / 9/9 / ΔShp +0.1731 / 🟢 GREEN`** 双段同步超越 `V1.1`（`2x` 达 `+9.27% / Shp 2.055 / 9/9`）；**`w22_e15`**（`e11 + c4`）录 **`+9.19% / -4.32% / Cal 2.128 / Shp 2.115 / 9/9 / 🟢 GREEN`**（`2x` `Cal 2.020`）；
    - **Track D**：`w21_d9` 通关 `3x/100k/1M/st2016/st2018`（`1M` `w22_d3`: `+6.97% / -2.64% / Shp 2.330 / 11/11`）；**`w22_d6`**（`rate_ladder_only + crowding85`）跃升至 **`+6.85% / -2.45% / Cal 2.795 / Shp 2.300 / 11/11`**；
    - **Track A**：`w21_a5` 通关 `3x/100k/1M/st2016/st2018`（`11/11`）；**`w22_a6`**（`max_fx_slots=3`）提至 **`+6.04% / -4.00% / Shp 1.617 / 11/11 / corr 0.363 / ΔShp +0.1711`**。
  - **已派发 Wave 23（46 项：`A8/C14/D10/E14`，34 项 / 73.9% 压测验证 + 4 份新版本策略）**：
    - **Track A `v20/v21`（8 项）**：`a1..a4` 补齐 `w22_a6`（`3x/100k/1M/st2016`）压测；`v21`（`a5..a8`）验证东盟 `513730`/沙特 `520830` 拆桶+黄金股 `517520`+政金债（`comm18_phase3_split`, `1x/2x`）与风险子集连续吸收率软衰减（`ar_subset=risk_on`, `1x/st2018`）；
    - **Track C `v20/v21`（14 项）**：`c1..c10` 为新冠军 `w22_c9` 补齐 6 维压测与 `hold_bonus(0.35/0.45)×rebal_band(0.10/0.12)` 2D 高原；`v21`（`c11..c14`）验证 `em_clean+c9`、`Phase 3`（东盟/沙特/黄金股/红利100/AI）与首次在 `w22_c9` 激活跨行业吸收率软衰减（`1x/2x`）；
    - **Track D `v20/v21`（10 项）**：`d1..d6` 补齐 `w22_d6` 全维压测及 `w22_d6`/`w21_d9` `2016-10-10` 债熊专项检验；`v21`（`d7..d10`）合成 `rate_ladder+em_clean+crowding85`（`1x/2x`）并扩展国开政金债梯 `159649/511580` 与自由现金流/东盟/沙特；
    - **Track E `v21/v22`（14 项）**：`e1..e8` 补齐 `w22_e10` 与 `w22_e15`（`3x/100k/1M/st2018`）压测闭环；`v22`（`e9..e14`）将 `w22_c9` 行业迟滞、`w22_a6` TSMOM 腿（`1x/2x`）、全正交低相关三腿（`d6_rateladder+em_clean / w22_a6 / w22_c10_c9`, `1x/2x`）与跨腿连续吸收率软衰减（`leg_ar_mode=soft_taper`）并入母组合验证。

## 进行中的运行（runs）
- **Quant Research Factory Wave 23（46 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w23_{a1..a8,c1..c14,d1..d10,e1..e14}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 23 `w22_e10`/`w22_e15` 全压测闭环与 `v22` 跨赛道合龙结果以评估精简 Gen-2 候选。
2. **[收割 Wave 23（46 项）并出具 Wave 24 满三波战报 / 检查饱和]**：执行 `ready` → `harvest` → `health`，核验 `w22_c9`/`w22_e10`/`w22_e15`/`w22_d6`/`w22_a6` 压测闭环及 `v21/v22` 正交突破，按 `CHARTER.md` 推进 Wave 24（满 3 波后附《Wave 24 阶段战报》）。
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

