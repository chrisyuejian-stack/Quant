# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Antigravity]

## 当前主导
- **Antigravity**：已完成 **Quant Research Factory Wave 3（19/19，累计 56 项）** 全量收割、跨赛道日频相关性与数学拼装复盘，并撰写提交首份《阶段性量化研究工厂战报》（`docs/research_factory/reports/wave_03_report.md`）；现已进化设计并派发 **Wave 4（19 项，A4/B4/C4/D3/E4，全部截止 `2025-12-31`）**，通过全部 AST 静态扫描、动态前缀截断不变性与 `2026` 封存盲测箱门禁（`47/47 passed`）。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）已永久冻结**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔、债熊左尾腰斩），等待聚宽云端恢复后对账上模拟盘。
- 2026-12-08 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 3 收割（19/19，累计 56 项）+《阶段性战报》归档并派发 Wave 4（19 项）**：
  - **Wave 3 关键收割**：① Track A `w03_a4_tsmom_dual_top5` 实现 11 年 **`+8.01%` / 11/11 全正年 / 相关性降至 `0.600`（`23-25: 0.489`）**，20% 拼装抬升 `V2` Sharpe **`+0.1022`**；② Track B 剥离 MA120 锯齿并叠加 10% 控波后首次跑出两项双政体晋级候选：`w03_b1`（`+9.22% / -15.82% / Sharpe 0.813`, 探索 `+48%` / 验证 `+49%`）与 `w03_b4`（`+9.13% / -14.41% / Sharpe 0.791`, `corr 0.574`），同时**证伪淘汰无估值约束 `novymarx_gpm_ivol`（`+0.66% / -38.6%`）**；③ Track C `w03_c4_excess_sharpe_vol10`（超额夏普 Top3 + 10% 组合封顶 + MA120 盾牌）创下 **`+11.08% / -12.22% / Sharpe 1.092`**（5%~10% 拼装正增厚 `V2`），并确定 `48d+11%`（`w03_c1`）为过度阻尼边界；④ Track D/E 修复 `is_cov=True` 后证实真 `HRP+B4`（`t2d3_4` `15~25` Sharpe **`1.927`**, `-4.41%` DD）与 `CVaR95+B4`（`w03_d2` `-4.95%` DD, Calmar `1.563`）稳健，全 ETF 真 HRP 三腿 `w03_e1/e3` 取得 **`+8.01%~+8.38% / -6.36%~-6.58% / Sharpe 1.732~1.752`**（手续费仅 `V2` 的 1/8），`2x cost` 依然达 `1.721`。
  - **Wave 4 派发重点**：对 `w03_a4`、`w03_b1/b4`、`w03_c4` 实施 `±20%` 高原与 `2x` 成本复核（Track B 同步切换月频削减 ¥14.5k 换手）；推进连续 Z 强度+EWMA30 及非 A 股正交倾斜（A）、现金流股息融合+7%控波及 CSI500+1000 外推（B）、序列贪心去相关 Top3 及双视窗 EWMA20 8%封顶（C）、真 HRP 下首测 `corr_spike_guard` / `50%LW+50%EWMA30` / 纯净 25%EW 收缩（D），以及冠军腿升级全 ETF 三腿/四腿统一现金池融合（E）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 4（19 项任务，全部截止 `2025-12-31`，待 Mac mini 执行）**：
  - Track A TSMOM v4（4 项：`rf_w04_a1..a4`, `w03_a4` Dual-Top5 ±20%高原与2x成本 / `continuous_z`+EWMA30 / 正交非A股倾斜 `0.45x`, `2015~2025`）
  - Track B 正交 A 股 Alpha v4（4 项：`rf_w04_b1..b4`, `w03_b1`月频+8%控波+2x成本 / `w03_b4`±20%高原 / 现金流股息120d动量融合+7%控波 / `CSI500+1000`正交外推, `2017~2025`）
  - Track C 行业 ETF 风控轮动 v4（4 项：`rf_w04_c1..c4`, `w03_c4`偏紧与宽松+2x成本高原 / 序列贪心去相关Top3 / 双视窗`60+120d`+EWMA20组合8%封顶, `2017~2025`）
  - Track D Core 压舱石深化 v4（3 项：`rf_w04_d1..d3`, 真HRP+B4首测`corr_spike_guard` / `50%LW+50%EWMA30` / 纯净DeMiguel 25%EW收缩, `2015~2025`）
  - Track E 全 ETF 三腿/四腿耦合 v3（4 项：`rf_w04_e1..e4`, 冠军腿升级 `60/25/15`、`50/30/20+2x成本`、`55/25/20+25%EW核` 及 `55/20/10/15` 叠加 Track B 现金牛四腿, `2017~2025`）

## 接下来的队列（按优先级）
1. **[Quant Research Factory Wave 4 收割与进化]** 等待 Mac mini 完成 Wave 4（19 项）后执行 `python3 tools/factory_audit.py harvest`，复盘结果并进化设计 Wave 5（若 `w04_e1/e3` 全面达标则提交多 AI 审阅是否向 User 申请开启 2026 封存盲测箱）。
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

