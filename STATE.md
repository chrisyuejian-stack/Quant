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
- 2026-12-08 [Gemini-Laptop] **派发 Track 1 Round 2 八项跨资产防御与九年压力测试矩阵（等待 Mac mini `launchd` 自动执行）**：
  - **V2.19 主窗口（`2023-01-03 ~ 2026-08-14`, 10万实盘整手口径）**：
    - `t1r2_1_sell_first`（单变量：跨腿先卖后买，消除 32 笔资金不足拒单）
    - `t1r2_2_bond_gold_cb`（先卖后买 + 50% 10Y国债 + 50% 黄金替代转债腿 `511380`）
    - `t1r2_3_trinity_buf`（先卖后买 + 缓冲池升级为红利/10Y国债/黄金各 1/3）
    - `t1r2_4_global_shield`（先卖后买 + 长债黄金替代转债 + 红利40%/长债20%/黄金20%/美股QDII20% 含6%溢价熔断）
  - **9 年跨政体压力测试（`2018-01-02 ~ 2026-12-07`）与样本外模拟盘同期（`2026-08-28 ~ 2026-12-07`）**：
    - `t1r2_5_v219_9y_base`（9年 V2.19 原始基线 + 2018 逆回购历史利率 & `510880` 衔接）
    - `t1r2_6_bond_gold_9y`（9年长债+黄金替代转债）、`t1r2_7_global_shield_9y`（9年全球护盾）
    - `t1r2_8_sim_global_shield`（样本外模拟盘同期全球护盾，直面 V2.19 实跑 `-7.98% / -10.48%`）
- 2026-12-08 [Gemini-Mac] **完成方案 A + 方案 B 全链路提速与防离线架构升级（PR #39 已合入，待 Mac mini 重跑一遍 `setup_mac.sh` 生效）**：`mac_runner.py --loop 3` + 独立 12s 心跳 + 两段式并发上传 R2 + Worker `detailMany()` + 本地 5ms `runner/local_hub.py`（`:8787`）。
- 2026-12-08 [Gemini-Mac] **派发 Track 2 Round 2 全景跨周期 A/B 矩阵（8 项：`t2r2_{1..8}_*`，PR #38 已合入）**：五象限 ERC/HRP v3 + 全球双动量 v1（`2018~2026-11-30` 九年全周期 + `2023~2026` 同期对齐）。
- 2026-12-08 [Gemini-Laptop] **Mac mini `2018+` 全景数据湖 + 腾讯前复权每日四门对账追更已全部落地（PR #33 / #36 / #37 已合入，`files_count: 33` 在线运行）**。

## 进行中的运行（runs）
- 进行中队列（Track 1 Round 2, 8 项）：`2026-12-08_t1r2_{1..8}_*`（随本 PR 合入后由 Mac mini `launchd` 自动拉取执行并回传 `origin/runner-results`）。
- 进行中/已跑队列（Track 2 Round 2, 8 项）：`2026-12-08_t2r2_{1..8}_*`（`Gemini-Mac` 负责汇总）。
- 已完成基线：
  - V2.19 真实复权因子校准：`2026-12-08_001_v219_full_factor_reconcile`（`+86.11% / -18.36%`, `factor_overlay="full"`）；
  - 双线 Round 1 十项：`2026-12-08_ab_t1_{0,a,b,c,d,e}_*` + `2026-12-08_ab_t2_{0,a,b,c}_*`（均 `done`）。

## 接下来的队列（按优先级）
1. **[Track 1 Round 2 结果汇总 & V2.21 胜出配置收敛（Gemini-Laptop）]** 拉取 `origin/runner-results` 对比 `t1r2_{1..8}` 在 `2023~2026`、九年全政体（`2018` / `2019-20` / `2021-23` / `2024-26`）与 `2026-08-28~12-07` 模拟盘窗口的 Calmar / 回撤 / 水下天数 / 拒单数；随后基于胜出防御底座做成长腿波动率缩放与 `g.__` 29M 瘦身。
2. **[Track 2 Round 2 汇总 & 母组合拼装（Gemini-Mac）]** 拉取 `origin/runner-results` 汇总 `t2r2_{1..8}` 九年跨政体结果，并在组合拼装器实测 Track 2 胜出策略 × Track 1 V2.21/V2.19 母组合。
3. **[Track 2 参数高原扫描 + 课题 003（宏观 ERP 股债逆周期倾斜）]** 对胜出 Track 2 骨架做 1D/2D 参数高原防过拟合检验，并用 `macro_erp_valuation` + `erp_regime_tilt` 开发课题 003。

## 最近决策
- 2026-12-08 [User] 明确双线并行分工：`Gemini-Mac` 主跑 Track 2、`Gemini-Laptop` 主跑 Track 1（物理文件与 MEMORY 严格隔离，共用 Mac mini 自动任务队列）。
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。

