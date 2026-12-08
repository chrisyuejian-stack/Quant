# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Antigravity]

## 当前主导
- **Antigravity**：已完成 **Quant Research Factory Wave 4（19/19，累计 75 项）** 全量收割、R2 日频相关性与数学拼装复盘（修复 `tools/factory_audit.py` R2 并发重试使 75 项相关性 100% 补齐），并进化设计、全门禁通过及派发 **Wave 5（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`，`60/60 passed`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 4 收割（19/19，累计 75 项）并派发 Wave 5（19 项）**：
  - **Wave 4 关键收割**：① Track A `w04_a4_tsmom_ortho_cn_tilt`（`continuous_z+ewma30+ortho_cn_tilt=0.45`）取得 **`+7.79% / -7.60% / Calmar 1.025 / Sharpe 1.681 / 11/11 全正年`**，相关性压至 **`0.446`（`23-25: 0.348`）**，20% 拼装抬升 `V2` Sharpe **`+0.1842`**；`w04_a1/a2` 确认 `Dual-Top5` 稳健通过 `±20%` 高原与 `2x` 成本（`w04_a2` `+9.30% / 1.532 / 11/11`）；② Track B `w04_b3_cashcow_div_fusion_vol7`（月频+行业限2+7%控波）实现 **`+7.29% / -11.96% / Sharpe 0.917`**（探索 `+37.9%`/验证 `+36.3%` 完全对称），**淘汰 `w04_b4`（CSI500+1000 静态质量低波 `+2.34% / -19.08% / 0.294`）**；③ Track C `w04_c4_excess_sharpe_dual_ewma20`（`+10.92% / -11.54% / Sharpe 1.234`, `ΔSharpe +0.0360`）与 `w04_c1`（`+9.72% / -9.41% / Calmar 1.033 / Sharpe 1.212`, `ΔSharpe +0.0424`）**首次令行业腿 `20% ΔSharpe` 转正**，划界淘汰 `w04_c2`（`84d/12%` 宽松失控至 `-22.80%`）；④ Track D `w04_d2_hrp_b4_ewma_blend`（`50%LW+50%EWMA30` 真 HRP）取得 **Sharpe `1.974` / MaxDD `-4.18%` / Calmar `1.570` / `11/11` 全正年**，**彻底淘汰 `w04_d3`（25% EW `-8.34%` DD）与 `w04_d1`（全资产误砍 `-6.37%` DD）**；⑤ Track E `w04_e1`（`60/25/15` 未升级腿）达 `+8.45% / -6.13% / Sharpe 1.810`、`w04_e3` 首破 `+9.01%` CAGR、`w04_e4` 达 `-5.95%` DD。
  - **Wave 5 派发重点**：对 `w04_a4`、`w04_b3`、`w04_c4`、`w04_d2` 实施 `±20%` 高原与 `2x` 成本复核；验证 Track A Top5 `ERC` 聚类去重与 `511880` 短债利率门槛、Track B 逆波加权+`5.5%`紧控波与红利现金牛+`20d`温和反转（无 `MA120`）、Track C `HRP` 行业树配权与连续沪深300盾牌、Track D `CVaR95` + 仅削减权益/QDII 相关性防线，以及 **Track E v4 将 Wave 4 四赛道冠军子腿全面耦合进 `60/25/15`、`45/30/25`（R2 理论 Sharpe `>2.0`）、`40/35/25+2x成本` 与升级四腿 `50/25/15/10`**。

## 进行中的运行（runs）
- **Quant Research Factory Wave 5（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM v5（4 项：`rf_w05_a1..a4`, `w04_a4` Ortho-CN ±20%高原与2x成本 / Top5协方差ERC聚类去重 / `511880` 短债利率超额门槛, `2015~2025`）
  - Track B 正交 A 股 Alpha v5（4 项：`rf_w05_b1..b4`, `w04_b3` ±20%高原与2x成本 / 组合内逆波加权+5.5%紧控波 / 现金流红利+20d温和超跌反转(无MA120), `2017~2025`）
  - Track C 行业 ETF 风控轮动 v5（4 项：`rf_w05_c1..c4`, `w04_c4 dual_ewma20` ±20%甜区高原(`<=9.5%`封顶)与2x成本 / 真HRP行业树配权+0.20去相关 / 连续沪深300趋势盾牌, `2017~2025`）
  - Track D Core 压舱石深化 v5（3 项：`rf_w05_d1..d3`, `w04_d2 LW+EWMA30` ±20%高原与2x成本 / `CVaR95`+仅缩权益/QDII相关性防线(不砍国债黄金), `2015~2025`）
  - Track E 全 ETF 三腿/四腿全冠军耦合 v4（4 项：`rf_w05_e1..e4`, 全面升级接入 `d2+a4+c4+b3`：`60/25/15`、`45/30/25`、`40/35/25+高原+2x成本`、`50/25/15/10` 升级四腿, `2017~2025`）

## 接下来的队列（按优先级）
1. **[Quant Research Factory Wave 5 收割与 Wave 6 战报]** 等待 Mac mini 完成 Wave 5（19 项）后执行 `python3 tools/factory_audit.py harvest`，深度复盘并进化 Wave 6（第 6 波需撰写归档《阶段性量化研究工厂战报》`docs/research_factory/reports/wave_06_report.md`；若 `w05_e2/e3` 与 `w04_a4/d2` 达标则发起多 AI 审阅是否向 User 申请开启 2026 封存盲测箱）。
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

