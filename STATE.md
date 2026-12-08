# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Laptop]

## 当前主导
- **Gemini-Laptop**：已完成 **Core + Satellite 一体化聚宽直贴单文件 v1（`core_satellite_v1_jq_standalone.py`）** 的 4 项真账户全周期验收（Mac mini `origin/runner-results:d545fd0`，零报错零拒单）及聚宽云端适配优化（PR #50 修复 `from jqdata import *` 覆盖内置 `sum`、PR #51/#52 实现首日冷启动 6 倍提速与转债安全批量预热，已合入 `main` @ `0e3e9ba`）。当前 Mac mini 回测队列清空待命，待聚宽云端平台恢复后由 User 跑 `2023-01-03 ~ 2026-08-14`（25 万）做引擎/数据仓双端对账。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号并行/交替办公，全靠 `STATE.md` 与 GitHub 无缝交接）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **Core + Satellite 一体化聚宽直贴单文件 v1（`track2_research/ideas/004_core_satellite_live/core_satellite_v1_jq_standalone.py`，默认 `78% HRP v4 w60/b05 + 22% V2.24 UltraSat MMF` + `511880` 合池现金管理）Mac mini 4 项实盘级验证全部通过（0 报错、0 资金不足拒单）**：
  - **`2026-12-08_cs_v1_78_22_250k_9y`**（`2018-01-02 ~ 2026-12-07`, `25万`）：累计 **`+109.56%`**（年化 `+8.69%`）、MaxDD **`-6.17%`**、Calmar `1.409`、Sharpe(0) `1.519`、最长水下 `263d`、`8/9` 正年（2018 仅 `-1.59%`, 2022 `+0.73%`, 2024 `+19.21%`, 2025 `+18.98%`, 2026 `+1.67%`），1,518 笔，费用 `¥7,151`；
  - **`2026-12-08_cs_v1_78_22_100k_9y`**（`2018-01-02 ~ 2026-12-07`, `10万`）：累计 **`+104.31%`**（年化 `+8.38%`）、MaxDD **`-5.73%`**、Calmar `1.462`、Sharpe(0) `1.488`、最长水下 `266d`、`8/9` 正年，1,105 笔，费用 `¥3,565`；
  - **`2026-12-08_cs_v1_78_22_250k_23_26`**（`2023-01-03 ~ 2026-08-14`, `25万` — **聚宽对账基准锚**）：累计 **`+62.18%`**（年化 `+14.42%`）、MaxDD **`-4.30%`**、Calmar `3.356`、Sharpe(0) `2.384`、最长水下 `89d`、`4/4` 全正（2023 `+10.25%` / 2024 `+19.17%` / 2025 `+18.79%` / 2026 `+3.92%`），606 笔，费用 `¥2,316`；
  - **`2026-12-08_cs_v1_78_22_250k_sim`**（`2026-08-28 ~ 2026-12-07`, `25万`, 样本外模拟盘窗）：`-1.65% / -2.37%`（同期基准 `-13.74%`，旧版 V2.19 实跑 `-7.98% / -10.48%`），42 笔，费用 `¥204`。
  - **聚宽云端对账状态**：已于 PR #50–#52 修复聚宽内置 `sum` 覆盖并优化首日冷启动（`main` @ `0e3e9ba`）；12-08 当日因聚宽云端回测节点宕机（10 行 `HELLO` 探针亦卡死）暂缓，待聚宽恢复后直接对账。

## 进行中的运行（runs）
- 无（Mac mini 队列已清空并待命，`origin/runner-results:904d327`）。

## 接下来的队列（按优先级）
1. **[聚宽云端对账与模拟盘上线]** 待聚宽平台恢复后，User 用 `core_satellite_v1_jq_standalone.py`（`main` @ `0e3e9ba`）跑 `2023-01-03 ~ 2026-08-14`（25 万），与 `2026-12-08_cs_v1_78_22_250k_23_26`（`+62.18% / -4.30% / 606 笔`）做逐年收益、最大回撤、成交笔数与 pickle 体积（`< 2MB`）对账，验收无误后挂模拟盘。
2. **[下一阶段研究候选方向]** 等 User 选定下一研究课题（如：卫星腿低相关 Alpha 源扩容/小盘微盘结构强化、Core 国债久期与大宗商品/非美分散探索、跨腿动态波动率预算或资金体量分层实盘摩擦建模、或面向模拟盘/实盘的监控与归因工具）。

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

