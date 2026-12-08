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
- 2026-12-08 [Gemini-Laptop] **Track 1 V2.23 纯 Alpha 卫星改造大获成功，首次跨过母组合边际夏普门槛（`1+1 > 2`）**：
  - `t1r3_7_ultrasat_mmf_9y`（`mmf_only` 去红利/去转债 + 成长 20% 控波 + 主动小盘常驻 100% + 先卖后买）：9 年累计 **`+178.76%`（年化 `12.24%`）**、最大回撤 **`-19.62%`**（比 `V2.19` 更低）、Sharpe(0) 从 `0.451` 翻倍至 **`0.843`**、最长水下从 `618d` 砍至 **`262d`**、与 `HRP v4` 相关性降至 **`0.362~0.387`**；
  - 2% 步进母组合扫描刷新帕累托前沿（`HRP_w60 + V2.23 UltraSat`）：
    - **`92/8`**（低利率夏普峰）：9 年 `+109.75%`（年化 `8.63%`）、DD `-4.95%`、Calmar `1.745`、Sharpe `1.911`、**9/9 全正年**；
    - **`78/22`**（全能黄金甜点）：9 年 **`+120.75%`（年化 `9.26%`）**、DD **`-5.93%`**、Calmar **`1.562`**、Sharpe **`1.661`**、**9/9 全正年**、26H2 模拟盘仅 **`-1.89%`**；
    - **`60/40`**（双位数年化档）：9 年 **`+134.75%`（年化 `10.01%`）**、DD **`-7.88%`**、Calmar **`1.270`**、Sharpe `1.340`。
- 2026-12-08 [Gemini-Laptop] **Track 2 `HRP v4` 12 年 2D 参数高原全绿验收 & 课题 003 证伪归档完成（PR `#45`）**，锁定纯五象限 `HRP v4` 为核心底座。

## 进行中的运行（runs）
- 当前队列已全部清空（Mac mini 空闲待命）；Track 1 Round 3 全部 10 项已归档（`origin/runner-results:cab64c0`）。

## 接下来的队列（按优先级）
1. **[封装 Track 2 `HRP v4` 聚宽云端自包含单文件版 + 实盘月度操作 SOP]** 将 `track2_research/ideas/001_all_weather_risk_parity/all_weather_erc_v4.py`（`allocator='hrp'`）内联成零外部依赖单文件，可直接粘进聚宽跑模拟盘/实盘。
2. **[`V2.23 UltraSat` 聚宽云端实盘化与小盘风控核验]** 补充 `V2.23 UltraSat` 的 `2023~2026`、`2026H2` 及 2015~2026 12 年压力检验，并输出精简自包含单文件与聚宽 `g.__` 体积验证。
3. **[母组合最终资金配比与双账户实盘落地]** 结合 User 总资金量级定稿 `92/8` / `78/22` / `60/40` 三档落地方案。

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

