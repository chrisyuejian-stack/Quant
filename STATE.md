# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Antigravity]

## 当前主导
- **Antigravity**：已完成 **Quant Research Factory Wave 6（19/19，累计 113 项）** 全量收割、R2 日频相关性与 2,185 日数学拼装复盘（零报错零拒单，全数对齐），归档里程碑战报 [`wave_06_report.md`](docs/research_factory/reports/wave_06_report.md)，并进化设计、全门禁通过及派发 **Wave 7（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 6 收割（19/19，累计 113 项）、归档《Wave 4–6 阶段性战报》并派发 Wave 7（19 项）**：
  - **Wave 6 里程碑突破**：① **Track E 全 ETF 正面帕累托全面超越 `BENCHMARK_V2`**：`w06_e2_v5_pareto_40_35_25`（0 个股全 ETF）25 万真实账户实现 **`+8.95% / -5.93% / Calmar 1.509 / Sharpe 2.034 / 费用 ¥1,312`**（全面超越 `V2` `+8.87% / -7.27% / 1.220 / 1.588 / 费用 ¥8,352`，探索 `+47.6%` 胜 `+37.1%`）；`w06_e1`（`45/30/25`）达 **`+8.38% / -5.32% / Calmar 1.576 / Sharpe 2.087`**，`w06_e4`（**`10万`小资金压测**）依然 **`+8.04% / -5.33% / Calmar 1.510 / Sharpe 2.039 / 0 拒单`**，`w06_e3`（`-20%`+`2x`成本）保持 `Sharpe 1.917`；② **Track D 首破晋级门**：`w06_d1`（纯方差+仅缩权益防线）获 **`+6.74% / -4.20% / Calmar 1.602 / Sharpe 2.031 / 11/11 正年`**，`w06_d3`（单非金商品抗通胀）获 **`-4.18% / Calmar 1.609 / 探索+54.5%`**，`w06_d2`（`thresh=0.26` 2x）暴露过低阈值在 2024 误砍（`+13.2%` vs `+20.0%`）；③ **Track A**：`w06_a1` 顶住 `-20%`+`2x` 成本实现 **`11/11 正年 / -4.89% DD / Sharpe 1.724 / corr 0.388 / ΔSharpe +0.1875`**，`w06_a2`（`erc_ortho`）达 `+7.63% / 1.650 / 11/11 正年`，`w06_a4`（`downside_ewma30`）达 `+7.49% / 1.568 / 11/11 正年`；④ **Track B**：`w06_b3`（`QARP`）创赛道新高 **Sharpe `0.918`**（贴近 Markowitz 门槛 `0.923`），`w06_b4`（`smooth_300`）压出赛道最低回撤 **`-9.09% / Calmar 0.675`**，**淘汰 `w06_b1`（`48/96d` 等权 `2x` 成本 `Calmar 0.447 < 0.45`）**；⑤ **Track C**：`w06_c1`（`7%`封顶）达赛道最低回撤 **`-9.06% / Calmar 0.998 / 8/9 正年`**，`w06_c4`（`residual_ir`）验证期 **`+65.1% / Sharpe 1.176`**，**划界 `w06_c2`（`top_k=4 + mkt_ma=140` 滞后入熊 `-17.56%` DD）**；
  - **工具升级**：修复 `tools/factory_audit.py` `_fetch_curve_daily_returns` 在 IPv6 云端环境下因强制 `curl -4` 超时阻塞的问题（优先 `urllib` + 无 `-4` 兜底，13s 完成全库 113 项 R2 对齐）。
  - **Wave 7 派发重点**：对 `w06_e2`（`40/35/25`）本身执行 `±20%` 双翼高原+`2x` 成本与 `10万` 小资金压测（为申请解封 `2026` 盲测箱完成最后一道铁闸），同步检验 `Core(商品)+TSMOM(下行半波)+Sector(广度缩放)` 冲击 `9/9` 全正年；Track A 验证 `erc_ortho` 紧高原`2x`、`erc+downside` 耦合、城投+30Y债券扩展与双速共振；Track B 耦合 `QARP+smooth_300` 双翼高原并首测申万行业内相对 `QARP` 与特质残差动量；Track C 验证 `w05_c3` 纯净`2x`成本、固定槽位广度缩放与 `LW+EWMA20 HRP`；Track D 验证 `w06_d1` 紧高原`2x`、`w06_d1+d3` 耦合及非对称下行日相关性防线。

## 进行中的运行（runs）
- **Quant Research Factory Wave 7（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM v7（4 项：`rf_w07_a1..a4`, `erc_ortho -20% 2x` / `erc+downside_ewma30` / `511220+511090` 信用久期扩展 / `dual_speed_agree` 四周期共振, `2015~2025`）
  - Track B 正交 A 股 Alpha v7（4 项：`rf_w07_b1..b4`, `QARP+smooth_300` ±20%高原与`30%`死区`2x`成本 / 申万行业内相对 `QARP` / 特质残差动量 IR+5%紧控波, `2017~2025`）
  - Track C 行业 ETF 风控轮动 v7（4 项：`rf_w07_c1..c4`, `w05_c3` 纯净`2x`成本 / 固定槽位市场广度缩放 / 残差IR+7.2%紧风控 / `LW+EWMA20` 行业 HRP 树, `2017~2025`）
  - Track D Core 压舱石深化 v7（3 项：`rf_w07_d1..d3`, `w06_d1 -20% 2x (thresh=0.33)` / `w06_d1+w06_d3` 抗通胀商品耦合 / 非对称下行日相关性防线, `2015~2025`）
  - Track E 全 ETF 三腿耦合 v6（4 项：`rf_w07_e1..e4`, `w06_e2 (40/35/25)` `-20%` 与 `+20%` 双翼高原+`2x`成本 / `10万`小资金压测 / `Core商品+TSMOM下行+Sector广度缩放` 冲击 `9/9` 全正年, `2017~2025`）

## 接下来的队列（按优先级）
1. **[Quant Research Factory Wave 7 收割与多 AI 联合审阅解封 `2026` 盲测箱]** 等待 Mac mini 完成 Wave 7（19 项，累计 132 项）后执行 `python3 tools/factory_audit.py harvest`；若 `w06_e2`（`40/35/25`）通过 `w07_e1/e2` 双翼高原+`2x`成本及 `w07_e3` 10万压测，输出 Wave 7 心跳摘要并正式提请 User 批准对 `w06_e2`（及 `w07_e4`）一次性解封 `2026` 盲测箱做样本外终审。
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

