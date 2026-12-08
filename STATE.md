# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Laptop]

## 当前主导
- **Gemini-Laptop**：已完成 **Core + Satellite 一体化实盘单文件 v2（`core_satellite_v2_jq_standalone.py`，78% `HRP v4 + B4 长债硬顶30%转短融511360` + 22% `V2.25 UltraSat S5反转0.15 + S7低换手0.15`）** 及卫星 `S5+S7` 联合与高原的 **全部 8 项收官验证（`origin/runner-results:9cc45e6`，全部 0 报错 0 拒单）**，正式定稿 **`v2`** 为最终实盘上线候选。当前 Mac mini 回测队列已清空待命，待聚宽云端回测恢复后，由 User 跑 `core_satellite_v2_jq_standalone.py`（`2023-01-03 ~ 2026-08-14`, `25万`）与 Mac mini（`+62.27%/-4.36%/700笔`）双端对账后上模拟盘。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号并行/交替办公，全靠 `STATE.md` 与 GitHub 无缝交接）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Gemini-Laptop] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 1 收割（18/18）并派发 Wave 2（19 项）**：
  - Wave 1 收割入账 `registry.csv` & `LEADERBOARD.md`：晋级 `PLATEAU_PENDING` 7 项（不含锚点 `e1`）——Track A 全胜（`a2` 年化 `+7.06%`, Sharpe `1.498`, `11/11` 正年, 20% 拼装 **ΔSharpe `+0.0979`**；`a1` Sharpe `1.586`, ΔSharpe `+0.0846`）、Track C（`c1` 年化 `+17.64%`, Sharpe `0.930`；`c3` `+16.89%`, Sharpe `0.905`）、Track E（`e3` 长债顶 25% Calmar `1.229`）；淘汰 8 项（Track B `b1..b4` 与 Track C `c2/c4` 证伪；Track D `v1` 因 `apply_qdii_premium_guard` 参数签名报错已于 `v2` 修复）；
  - Wave 2 全部 19 项任务严格截止 `2025-12-31`，已通过 AST 静态扫描、动态前缀截断不变性照妖镜与 `2026` 封存盲测箱门禁。

## 进行中的运行（runs）
- **Quant Research Factory Wave 2（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM 高原与主动集中（4 项：`rf_w02_a1..a4`, ±20%窗口扰动/2x成本压力/主动预算再集中, `2015~2025`）
  - Track B 正交 A 股 Alpha v2（4 项：`rf_w02_b1..b4`, CashCow+20d反转+MA120盾牌/低IVOL反转盾牌/申万行业限2只质量价值/10%控波, `2017~2025`）
  - Track C 行业 ETF 轮动 v2（4 项：`rf_w02_c1..c4`, 48d/72d ±20%高原/2x成本+Top3/14%控波+沪深300 MA120盾牌, `2017~2025`）
  - Track D Core 压舱石深化 v2（3 项：`rf_w02_d1..d3`, 修复QDII接口重测 B4+B6/CVaR95/相关性飙升防御, `2015~2025`）
  - Track E 全 ETF 三腿耦合母组合与高原（4 项：`rf_w02_e1..e4`, `V2` 长债顶20%高原 + Core/TSMOM/Sector 60-25-15 / 50-30-20 / 70-30-0 实盘模拟, `2017~2025`）

## 接下来的队列（按优先级）
1. **[Quant Research Factory 自动化波次迭代]** 等待 Mac mini 完成 Wave 2（19 项）后执行 `tools/factory_audit.py harvest`，收割复盘并在 Wave 3 后形成首份《阶段性量化研究工厂战报》（`docs/research_factory/reports/wave_03_report.md`）。
2. **[聚宽云端对账与模拟盘上线]** 待聚宽回测节点恢复后，User 在聚宽粘贴 `core_satellite_v2_jq_standalone.py`（`main` @ `3dbff69`）跑 `2023-01-03 ~ 2026-08-14`（`25万`），与 Mac mini 基准 **`+62.27% / -4.36% / 700 笔`** 对账并检查 pickle 体积后挂模拟盘。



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

