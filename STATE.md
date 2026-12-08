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
- 2026-12-08 [Gemini-Laptop] **完成 12 年 2D 参数高原验证 + 课题 003 宏观 ERP 证伪，正式锁定五象限 `HRP v4` 为未来主线核心候选**：
  - **12 格 2D 参数高原全绿（`2015-01-05 ~ 2026-12-07`）**：`cov_window ∈ {60,90,120,180}` × `abs_band ∈ {0.02,0.03,0.05}` 全部 12 格回撤锁在 **`-4.33% ~ -5.08%`**（极差 `<0.75pp`），收益 `+108.1% ~ +150.5%`，Calmar `1.25 ~ 1.82`（`w90/b03` 12/12 全正 `+134.82%/-4.33%`，`w60/b05` `+150.52%/-4.41%` Calmar `1.822`），证实零过拟合；
  - **课题 003 证伪结论**：宏观 ERP 逆周期倾斜、港/欧/日扩容与 120d 国债趋势止损 6 项全部跑输纯 `HRP v4`（回撤放大至 `-6.1% ~ -7.7%`，2026H2 模拟盘 `-3.70%` vs `HRP v4` `-0.01%`），正式否决过度复杂化，坚持极简五象限 `HRP v4`。
- 2026-12-08 [Gemini-Laptop] **R2 产物上传失败已彻底修复并自动部署上线（PR `#42`, `c41abb6`）**。
- 2026-12-08 [Gemini-Mac] **完成全栈 QDII T-2 无未来函数修复（PR `#41`）与方案 A+B 极速执行器（PR `#39`）**。

## 进行中的运行（runs）
- 当前队列已全部清空（Mac mini 空闲待命）。
- 已完成里程碑队列：
  - `HRP v4` 12 年 2D 参数高原（12 格）+ 课题 003 消融（6 项）：`origin/runner-results:96890e9`（均 `done`）；
  - Track 2 12 年压力测试 + 对齐 + 模拟盘（6 项）、QDII T-2 核验（6 项）、双线 Round 2（16 项）与 V2.19 全因子校准（均 `done`）。

## 接下来的队列（按优先级）
1. **[Track 2 `HRP v4` 聚宽云端自包含部署版 & 实盘月度操作 SOP]** 将 [`all_weather_erc_v4.py`](file:///home/antigravity/chrisyuejian-stack/Quant/track2_research/ideas/001_all_weather_risk_parity/all_weather_erc_v4.py)（`allocator='hrp'`）内联 Ledoit-Wolf + HRP 算法成零外部依赖单文件，可直接粘进聚宽跑模拟盘/实盘，并输出每月 1 号 10 分钟调仓 SOP。
2. **[核心-卫星母组合最终资金配比定稿]** 结合 User 风险偏好定稿 `70% HRP v4 Core + 30% Track 1 V2.19 Satellite`（或 `100% HRP v4` 纯核心）。
3. **[Track 1 精简卫星化]** 聚焦成长腿波动率缩放与 `g.__` 29M pickle 瘦身。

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

