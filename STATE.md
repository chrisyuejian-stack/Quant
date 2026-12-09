# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Gemini-Mac]

## 当前主导
- **Gemini-Mac**：已完成 **Generation-1 `2026` 盲测箱终审（7/7 全绿）** 与《终审报告》（`docs/research_factory/reports/vault_gen1_2026_report.md`）归档，**正式冻结总冠军 `w11_e4` 为零外部依赖聚宽直贴单文件 `TriLeg ETF V1`**（`track2_research/ideas/006_trileg_etf_live/trileg_etf_v1_jq_standalone.py`，4/4 逐比特与防未来函数单测通过），并派发 3 项 Mac mini 双端对账与 10 年核验任务（`2026-12-09_trileg_v1_jq_*`）。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-09 [User / Gemini-Mac] **【重大里程碑】Generation-1 `2026` 盲测箱（沪深300 `-13.73%` 熊市）三代全 ETF 冠军全面完胜 `BENCHMARK_V2`，正式冻结 `TriLeg ETF V1`（`w11_e4` 零外部依赖聚宽直贴单文件）**：
  - **2026 盲考战绩（0 报错 0 拒单）**：
    - `w11_e4`（冻结 `TriLeg ETF V1`）：10 年连续 **`+124.79%` (`+8.55%` CAGR) / `-4.15%` DD / Calmar `2.060` / Sharpe(4%) `1.040` / 水下 `161d` / `10/10` 全正年**（2026 `+4.43% / -3.84%`, 2026H2 `+0.01% / -1.45%`, 费用 ¥1,946）；2026 全新 25 万建仓 **`+3.57% / -4.07%`（费用 ¥132）**；
    - `w09_e1`（2026 盲考单项第一）：2026 连续 **`+5.53% / -3.71%`**（2026H2 逆市 **`+0.58% / -0.61%`**），2026 建仓 **`+4.10% / -3.73%`**，10 年 `10/10` 全正（`+116.16% / -4.57% / Sharpe 2.060`）；
    - `w06_e2`：10 年 `+124.43% / -5.93%`（2026 `+4.17% / -2.98%`），2026 建仓 `+3.06% / -3.36%`；
    - 对比冻结基准 `BENCHMARK_V2`：10 年 `+115.38% / -7.27%`（2026 `+0.60% / -6.12%`, 2026H2 `-2.55% / -3.62%`），2026 建仓 **`-0.45% / -6.12%`**（费用 ¥749）。
  - **聚宽独立单文件交付**：`track2_research/ideas/006_trileg_etf_live/trileg_etf_v1_jq_standalone.py`（+ `.meta.json` + `tests/test_trileg_etf_v1_jq.py` 4/4 通过，纯 NumPy 内联 6 大配置算子，零外部 `models.*` 依赖，内置聚宽云端 `unit_net_value + fq=None` T-2/T-1 溢价回退与内置函数保护），正待 User 粘贴至聚宽云端跑 `2023-01-03 ~ 2026-08-14`（25万）双端对账。
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）保持冻结对照**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔）。
- 2026-12-09 [Gemini-Mac] **Research Factory Automation 续跑守则已生效（`docs/research_factory/CHARTER.md` 第 5 节）**：Track B 已冻结；Wave 13+ 继续聚焦 Track A / C / D / E（12~20 项），**必须强制 `end_date <= 2025-12-31`，严禁根据 `2026` 盲测结果反向调参或选型**。

## 进行中的运行（runs）
- **`TriLeg ETF V1`（冻结 `w11_e4` 聚宽单文件）Mac mini 对账与核验（3 项，待 Mac mini 执行）**：
  - `2026-12-09_trileg_v1_jq_23_26_250k`（`2023-01-03 ~ 2026-08-14`, 25万 — 聚宽云端对账主窗）
  - `2026-12-09_trileg_v1_jq_17_26_250k`（`2017-01-03 ~ 2026-12-07`, 25万 — 10 年逐比特等价核验，对标 `+124.79% / -4.15% / 1,502 笔`）
  - `2026-12-09_trileg_v1_jq_17_26_100k`（`2017-01-03 ~ 2026-12-07`, 10万 — 10 年小资金压测）

## 接下来的队列（按优先级）
1. **[聚宽双端对账：`TriLeg ETF V1` (`trileg_etf_v1_jq_standalone.py`)]** User 将 `track2_research/ideas/006_trileg_etf_live/trileg_etf_v1_jq_standalone.py` 粘贴至聚宽跑 `2023-01-03 ~ 2026-08-14`（`25万`），与 Mac mini `2026-12-09_trileg_v1_jq_23_26_250k` 对账确认无误差后挂模拟盘。
2. **[Quant Research Factory Automation 续跑 Wave 13（严守 `<= 2025-12-31` 信息防火墙 & 冻结 Track B）]** 派发 Wave 13（仅 Track A / C / D / E，12~20 项，如 `A4/C4/D4/E4`）：优先补齐 **`w12_e4`（`+9.81% / -4.53%`）双翼高原+`2x`成本+10万铁闸**、Track C `w12_c4` 双翼高原、Track A/D 低相关危机对冲深化，严禁参考 `2026` 盲测诊断挑参。
3. **[备选并行对照]** 视 User 需求，可同步将 `core_satellite_v2_jq_standalone.py`（`23~26 +62.27%/-4.36%`）或 `w09_e1` 上聚宽模拟盘双轨实测对照。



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

