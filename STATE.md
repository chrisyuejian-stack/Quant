# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Antigravity]

## 当前主导
- **Antigravity**：已完成 **Quant Research Factory Wave 2（19/19）** 全量收割入账与深度复盘，修复 `tools/factory_audit.py` IPv4 快速拉取及 Track D/E 评级漏判，并诊断出 `track_d_v2` / `track_e_v1` 遗漏 `is_cov=True` 导致 HRP 退化为 1/N 等权的关键代码缺陷；现已进化设计并派发 **Wave 3（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**，通过全部 AST 静态扫描、动态前缀截断不变性与 `2026` 封存盲测箱门禁。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 2 收割（19/19，累计 37 项）并派发 Wave 3（19 项）**：
  - **Wave 2 关键收割**：① Track A `comm9` 完美通过 `±20%` 窗口高原与 `2x` 成本压力（`11/11` 正年, `Sharpe 1.44~1.50`, 20%拼装 `ΔSharpe +0.082~+0.103`），主动再集中 `w02_a4` 拉升年化至 `+8.70%`（待 Wave 3 高原检验）；② Track C `w02_c4`（14%控波 + 沪深300 MA120 熊市半仓盾牌）将行业轮动最大回撤从 `-27.52%` 腰斩至 **`-13.19%`**（`Sharpe 0.991`, `corr_v2=0.546` 全场最低，5~10%拼装正增厚 `V2`）；③ **证伪淘汰 Track B 全线 4 项**：`MA120` 二元择时 + `ret_20` 反转在大中盘造成底部砍仓锯齿，`ind_neutral_qval` 低 PE 周期陷阱再次双政体失效（`-13.6%`）；④ **重大代码审计发现**：`track_d_v2` 与 `track_e_v1` 遗漏 `hierarchical_risk_parity_hrp(..., is_cov=True)` 导致 Core 意外退化为 1/N 等权——但意外发现 `w02_d1 (1/N+B6)` 取得 **11/11 全正年 `+9.86% / -6.74%`（Calmar `1.462`）**、`w02_e4` 取得 **`+10.19% / -7.57%`（Sharpe `1.826`）**。
  - **Wave 3 派发重点**：修复 `is_cov=True` 重跑真 `HRP` Core（Track D v3）与真 `HRP + c4` 盾牌全 ETF 三腿母组合（Track E v2），同步检验 Track A `a4` 高原/半集中 EWMA/双动量精选、Track B 高股息/FCF/毛利率+10%控波重置，以及 Track C `c4` ±20%高原+超额夏普组合 10% 控波。

## 进行中的运行（runs）
- **Quant Research Factory Wave 3（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM v3（4 项：`rf_w03_a1..a4`, `w02_a4` ±20%高原+2x成本 / 半集中`alpha=0.5`+EWMA30 / Top5多资产双动量, `2015~2025`）
  - Track B 正交 A 股 Alpha v3（4 项：`rf_w03_b1..b4`, 剥离MA120锯齿，测纯净 `w01_b4`+10%控波 / PIT股息+市现率 / Novy-Marx毛利率ROA+低IVOL / 低波股息120d动量, `2017~2025`）
  - Track C 行业 ETF 风控轮动 v3（4 项：`rf_w03_c1..c4`, `w02_c4` ±20%高原与2x成本 / `lowcrowd+c4盾牌` / 相对300超额夏普Top3+组合10%协方差控波, `2017~2025`）
  - Track D Core 压舱石深化 v3（3 项：`rf_w03_d1..d3`, 修复 `is_cov=True` 真HRP重测 `B4+B6` 与 `CVaR95` + DeMiguel `50%HRP+50%EW` 收缩+5.5%控波, `2015~2025`）
  - Track E 全 ETF 三腿母组合 v2（4 项：`rf_w03_e1..e4`, 修复 `is_cov=True` 真HRP+`c4`风控行业腿实测 `60/25/15`、`70/30/0`、`50/30/20` 及 `65/20/15+2x成本`, `2017~2025`）

## 接下来的队列（按优先级）
1. **[Quant Research Factory Wave 3 收割与首份阶段性战报]** 等待 Mac mini 完成 Wave 3（19 项）后执行 `tools/factory_audit.py harvest`，因满 3 波，须撰写并提交《阶段性量化研究工厂战报》（`docs/research_factory/reports/wave_03_report.md`）。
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

