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
- 2026-12-08 [Gemini-Laptop] **已交付双线聚宽云端直贴部署包 + 月度实盘操作 SOP，并派发 4 项最终核验与十年压力测试**：
  - **Core（核心压舱石）**：`track2_research/ideas/001_all_weather_risk_parity/all_weather_hrp_v4_jq_standalone.py`（零外部依赖单文件，内联纯 NumPy Ledoit-Wolf + HRP + 聚宽云端 `unit_net_value` T-2 溢价双环境回退，默认 `w60/b05`，可 2 行切 `w90/b03`）；
  - **Satellite（高锐度卫星）**：`track1_live/strategy/adaptive_satellite_v2.24_ultrasat_jq.py`（默认参数即 `UltraSat MMF`：`mmf_only` + `conbond=0` + `growth_vol=0.20` + `active_min=1.0` + `sell_first` + `g.__` 29M pickle 瘦身 + 2017~2025 央行政策利率）；
  - **实盘操作 SOP**：`docs/ops/core_satellite_monthly_sop.md`（按资金量级分档 `100/0` / `92/8` / `78/22` / `60/40`、每月 1 号 10 分钟实盘流程、季度 `±5%` 再平衡与风控红线）。
- 2026-12-08 [Gemini-Laptop] **Track 1 V2.23 UltraSat 9 年翻倍突破已归档（PR `#47`）**：9 年 `+178.76%`（年化 `12.24%`）/ `-19.62%` / Sharpe `0.843`，`78/22` 母组合达 `+120.75% / -5.93%`（年化 `9.26%`, `9/9` 全正年）。

## 进行中的运行（runs）
- **4 项最终核验与十年压力测试（已派发待 Mac mini 执行）**：
  - `2026-12-08_t2_vfy_hrp_standalone_12y`（`2015~2026` 独立单文件 `HRP v4` 逐比特等价核验）
  - `2026-12-08_t1r3_10_ultrasat_10y`（`2017~2026` 十年全基本面压力测试：直面 2017 小盘熊 + 2018 连续两年大熊市）
  - `2026-12-08_t1r3_11_ultrasat_23_26`（`2023~2026-08` 主窗口对齐，供线上拼装器直接拼装）
  - `2026-12-08_t1r3_12_ultrasat_sim`（`2026-08-28~12-07` 样本外模拟盘独立窗口）

## 接下来的队列（按优先级）
1. **[验收上述 4 项最终核验与 10 年压力测试]** 确认 `HRP v4` 单文件 12 年零误差等价、`V2.24 UltraSat` 通过 2017+2018 连续小盘熊考验。
2. **[User 聚宽云端回测与模拟盘上线]** User 将两份单文件分别粘贴至聚宽开跑模拟盘（核对 `V2.24` pickle 状态体积降至 `<2M`），并按 `docs/ops/core_satellite_monthly_sop.md` 执行。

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

