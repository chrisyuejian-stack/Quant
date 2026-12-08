# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Laptop]

## 当前主导
- **双线并行推进**：
  - **Gemini-Laptop（Track 1 主线一）**：按 User 指令负责现有策略 V2.21 跨腿先卖后买 + 跨资产防御升级（10Y国债 `511260` / 黄金 `518880` / 美股QDII `513100+513500` 含 `6%` 溢价熔断）+ `2018~2026-12-07` 九年跨政体压力测试，已派发 **Track 1 Round 2 八项任务（`2026-12-08_t1r2_{1..8}_*`）**。
  - **Gemini-Mac（Track 2 主线二）**：负责五象限全天候 `all_weather_erc_v3.py` 与全球双动量 `global_dual_mom_v1.py`，已派发 **Track 2 Round 2 八项任务（`2026-12-08_t2r2_{1..8}_*`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号并行/交替办公，物理目录隔离：Track 1 vs Track 2）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **启动 Track 1 纯 A 股高锐度 Alpha 卫星改造（`adaptive_satellite_v2.23.py` Round 3 十项消融）**：
  - 2% 步进母组合扫描揭示：现行 `V2.19` 虽与 `HRP v4` 日相关性最低（`0.436`），但近 50% 资金滞留于重复红利/转债/现金导致 9 年夏普仅 `0.443`（低于边际门槛 `0.880`）；`HRP_w60 + V2.22` 在 `88/12` 出现唯一 `9/9` 全正年甜点（`+106.62%/-5.84%`）。
  - 已落地 `adaptive_satellite_v2.23.py`（去红利/去转债 `cash_only`/`mmf_only` + 成长腿 20 日目标 20% 波动缩放 + 主动小盘软底线 `active_min_allocation` + `g.__` 29M pickle 瘦身），派发 10 项消融任务交由 Mac mini 执行，完成后将立刻重跑 2% 步进母组合扫描。
- 2026-12-08 [Gemini-Laptop] **Track 2 `HRP v4` 12 年 2D 参数高原全绿验收 & 课题 003 证伪归档完成（PR `#45`）**，锁定纯五象限 `HRP v4` 为未来主线核心底座。
- 2026-12-08 [Gemini-Laptop] **R2 产物上传失败已彻底修复并自动部署上线（PR `#42`, `c41abb6`）**。

## 进行中的运行（runs）
- **Track 1 Round 3 纯 Alpha 卫星改造（10 项，已派发待 Mac mini 执行）**：
  - `2026-12-08_t1r3_0_sell_first_9y`（9Y 纯净对照）
  - `2026-12-08_t1r3_1_strip_cash_9y`（单变量①：去红利+去转债留现金）
  - `2026-12-08_t1r3_2_growth_vol20_9y`（单变量②：成长腿 20 日 20% 目标波动缩放）
  - `2026-12-08_t1r3_3_active_flr50_9y` / `t1r3_4_active_100_9y`（单变量③：主动小盘 50% 软底线 / 100% 常驻）
  - `2026-12-08_t1r3_5_puresat_cash_9y` / `t1r3_6_puresat_mmf_9y` / `t1r3_7_ultrasat_mmf_9y`（合并纯 Alpha 卫星：现金版 / 银华日利版 / 常驻小盘版）
  - `2026-12-08_t1r3_8_puresat_mmf_23_26` / `t1r3_9_puresat_mmf_sim`（主窗口对齐 & 2026H2 模拟盘样本外）

## 接下来的队列（按优先级）
1. **[验收 Track 1 Round 3（`t1r3_{0..9}`）并重跑 2% 步进母组合扫描]** 验证改造后 Track 1 9 年夏普与相关性，确认最优 Core+Sat 配比是否前移并突破边际门槛。
2. **[Track 2 `HRP v4` 聚宽云端自包含部署版 & 实盘月度操作 SOP]** 将 `track2_research/ideas/001_all_weather_risk_parity/all_weather_erc_v4.py`（`allocator='hrp'`）内联成零外部依赖单文件，配套月度调仓 SOP。
3. **[母组合最终实盘落地方案定稿]** 按资金量级定稿核心-卫星最终配比与双策略实盘部署文件。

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

