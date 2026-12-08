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
- 2026-12-08 [Gemini-Laptop] **已获 User 正式授权启动「量化自动化研究工厂（Quant Research Factory）」**（宪章：`docs/research_factory/CHARTER.md`、铁闸与收割器：`tools/factory_audit.py`、CI 门禁：`tests/test_research_factory_gates.py` 10/10 通过）：
  - 四道硬铁闸全部落地：冻结基准隔离 + AST 静态扫描 + 动态**前缀截断不变性测试**（防未来函数）+ **`2026` 封存盲测箱**（所有日常工厂实验严格截止 `2025-12-31`）；
  - 五大探索赛道（Track A~E）全开、25 万纯多头中低频、每小时定时自动收割并迭代下一波，每满 3 波输出阶段性战报。

## 进行中的运行（runs）
- **Quant Research Factory Wave 1（18 项任务，全部截止 `2025-12-31`，Mac mini 执行中）**：
  - Track A 跨资产 TSMOM CTA-Lite（4 项：`rf_w01_a1..a4`, `2015~2025`）
  - Track B 正交 A 股截面 Alpha（4 项：`rf_w01_b1..b4`, 中盘质量/财报漂移/低IVOL/现金牛低波, `2017~2025`）
  - Track C 行业/风格 ETF 系统轮动（4 项：`rf_w01_c1..c4`, 夏普动量/R²趋势/低拥挤动量/宽基风格, `2017~2025`）
  - Track D Core 压舱石深化（3 项：`rf_w01_d1..d3`, B4+B6/CVaR-HRP/相关性飙升防御, `2015~2025`）
  - Track E 基准对照与动态耦合（3 项：`rf_w01_e1..e3`, v2锚/70-30/长债顶25%, `2017~2025`）

## 接下来的队列（按优先级）
1. **[Quant Research Factory 自动化波次迭代]** 定时触发器每小时自动收割上一波结果（`tools/factory_audit.py harvest` → 更新 `docs/research_factory/LEADERBOARD.md`）、淘汰证伪方向、对晋级苗头做 ±20% 参数高原/2倍费率/拼装深化并派发下一波；每满 3 波向 User 提交阶段性战报。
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

