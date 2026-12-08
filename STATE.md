# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Antigravity]

## 当前主导
- **Antigravity**：已完成 **Quant Research Factory Wave 5（19/19，累计 94 项）** 全量收割、R2 日频相关性与 2,185 日数学拼装复盘（零报错零拒单，全数对齐），并进化设计、全门禁通过及派发 **Wave 6（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`，`72/72 passed`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 5 收割（19/19，累计 94 项）并派发 Wave 6（19 项）**：
  - **Wave 5 关键收割**：① Track A `w05_a1_ortho_cn_plat_lo`（`48/96/192d`, `top4`, `tilt=0.35`, `tv=0.055`）取得 **`+7.17% / -5.32% / Calmar 1.349 / Sharpe 1.793 / 11/11 全正年`**，相关性压至 **`0.406`（`23-25: 0.301`）**，20% 拼装抬升 `V2` Sharpe **`+0.1889`**（全库最高）；`w05_a3`（`erc_ortho`）创 Track A 最高年化 **`+8.46% / 1.599`**；② Track B `w05_b1` 获 `Sharpe 0.904`（2018 `+0.5%`），**划界 `w05_b2`（无权重死区 2x 成本费用飙至 ¥19,645 降 `HOLD`）**；③ Track C `w05_c3_dual_ewma20_hrp_alloc`（`decorr=0.20 + HRP(is_cov=True)`）创 **`+11.34% / -11.89% / Calmar 0.954 / Sharpe 1.271 / 20% ΔSharpe +0.0470`** 新纪录，**诊断 `w05_c4` 对称连续盾牌在 `[1.00, 1.03]` 误压仓位少赚 2024 `7.2pp`**；④ Track D `w05_d3`（仅缩权益/QDII相关性防线+CVaR95）将 `-6.37%` 回撤骤降至 **`-4.33%`**（**`+6.79% / Calmar 1.570 / 11/11 正年`**），`w05_d2`（2x 成本）获 **Sharpe `2.058` / `-3.69%` DD / `11/11` 正年**，淘汰 `w05_d1`（`48d/cap25%` 2022 `-0.3%`）；⑤ **Track E 全 ETF 突破**：`w05_e1`（`60/25/15`）达 **`+7.95% / -5.47% / Sharpe 2.111`**（费用 ¥887），`w05_e2`（`45/30/25`）25 万真账户实现 **`+8.53% / -6.10% / Calmar 1.399 / Sharpe 2.041 / ΔSharpe +0.1211`**（与 R2 预测 `+8.41% / 2.043` 几乎零误差），`w05_e3` 在 `2x` 成本仍保持 `Sharpe 1.973`。
  - **Wave 6 派发重点**：对 `w05_a1`、`w05_a3`、`w05_c3`、`w05_d3/w06_d1` 与 `w05_e2` 执行 `±20%` 高原与 `2x` 成本复核；验证 Track A `erc_ortho+w05_a1` 紧耦合与下行半波 `downside_ewma30`、Track B `25%` 权重死区降费 + 真 `BAB` 低贝塔残差 `IVOL` 现金牛 + `QARP` + 平滑 300 波动率预算、Track C `w05_c3 HRP` 非对称盾牌与真滚动 `Beta` 残差信息比率、Track D 纯方差+仅缩权益防线与 `gold_only+单非金商品` 抗通胀核，以及 **Track E v5 接入 Wave 5 冠军升级 `45/30/25`、零个股全 ETF `40/35/25` 帕累托超越 `V2` 挑战与 `10 万` 小资金整手压测**。

## 进行中的运行（runs）
- **Quant Research Factory Wave 6（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM v6（4 项：`rf_w06_a1..a4`, `w05_a1` 2x高原 / `ERC+w05_a1` 紧耦合 / `w05_a3` 2x高原 / `downside_ewma30` 非对称下行半波缩放, `2015~2025`）
  - Track B 正交 A 股 Alpha v6（4 项：`rf_w06_b1..b4`, `w05_b1+25%权重死区+2x成本` / 真 `BAB+残差IVOL` 现金牛 / `QARP` 性价比现金牛 / 平滑 300 波动率预算, `2017~2025`）
  - Track C 行业 ETF 风控轮动 v6（4 项：`rf_w06_c1..c4`, `w05_c3 HRP` ±20%甜区高原与2x成本 / 非对称连续大盘盾牌 / 真滚动 `Beta` 残差信息比率, `2017~2025`）
  - Track D Core 压舱石深化 v6（3 项：`rf_w06_d1..d3`, 纯方差+仅缩权益防线单变量复核 / `±20%`高原+`2x`成本 / `LW+EWMA30+gold_only+单非金商品`, `2015~2025`）
  - Track E 全 ETF 三腿升级耦合 v5（4 项：`rf_w06_e1..e4`, `45/30/25` Wave 5 冠军升级 / `40/35/25` 零个股帕累托超越 `V2` 挑战 / `-20%`严紧高原+`2x`成本闭环 / `10万`小资金颗粒度压测, `2017~2025`）

## 接下来的队列（按优先级）
1. **[Quant Research Factory Wave 6 收割与《阶段性战报》归档]** 等待 Mac mini 完成 Wave 6（19 项，累计 113 项）后执行 `python3 tools/factory_audit.py harvest`，撰写并归档《阶段性量化研究工厂战报》`docs/research_factory/reports/wave_06_report.md`（每满 3 波里程碑）；并组织多 AI 交叉审阅全 ETF 帕累托冠军（`w05_e1/e2` 与 `w06_e1/e2`）是否向 User 申请开启 `2026` 封存盲测箱。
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

