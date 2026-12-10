# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Gemini-Mac]

## 当前主导
- **Gemini-Mac（三方盲审全闭环定稿：`TriLeg ETF V1.2.1 Safe` & `V1.2.1 Agg` 6/6 复验与真实收盘峰值审计圆满收官）**：已完成 Grok（`PR #131`）+ DeepSeek（`PR #132`）+ GPT（`PR #133`）全部 6 项 P0/P1/P2 硬核缺陷闭环（`PR #134`, `tests/test_trileg_v121_redteam_closure.py` 6/6 端到端反例与双截止日物理扰动全绿，聚宽云端 pandas 0.23 零 `.to_numpy()`）并完成 6 项 Mac mini 复验（`v121_01..06`, **全部 0 报错 0 告警**）与 `position.csv` **真实收盘价**单券峰值独立审计（彻底闭环 GPT P1-05）：
  - **中间档主力定稿 [`trileg_etf_v1.2.1_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py)** (`1c4a14e`)：9 年 **`+8.54% / -4.22% / Vol 3.89% / Cal 2.02 / Shp4 1.10 / 9/9 全正`**（`2.5x` 对齐聚宽默认滑点 `+8.05% / -4.13% / Cal 1.95`；`2016Q4` 债熊起测 **`+8.36% / -4.22% / 10/10 全正`**）；**2,186 日真收盘单券峰值仅 `24.86%`（`>28.01%` 为 `0` 日）**；
  - **激进档官方定稿 [`trileg_etf_v1.2.1_agg_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py)** (`1c4a14e`)：9 年 **`+10.35% / -6.07% / Vol 5.59% / Cal 1.71 / Shp4 1.07 / 8/9`**（修复后波动更低、Calmar/Shp4 反升；`2.5x` 滑点 `+9.59% / -6.10% / Cal 1.57`；`10万` `+10.23% / -6.02% / Cal 1.70`）；**2,186 日真收盘单券峰值仅 `28.51%`（25万）/ `28.44%`（10万），`>28.5%` 容忍带为 `0` 日**。
- **上一棒 Antigravity**：已完成 Quant Research Factory **Wave 29 全量收割（48/48，累计 968 项，零报错零淘汰）** 并触发 `dry_streak=3/3` 饱和熔断自动休眠（[`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md`、双盲引擎审计、策略红队盲审及 `review_grok_v12_safe_agg.md` PR #131）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计、多轮策略红队及 `review_gpt_v12_safe_agg.md` PR #133）
  - `DeepSeek`（已完成 `review_deepseek_trileg_v11_2026-12-10.md` 与 `review_deepseek_v12_safe_agg.md` PR #132）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-09 [User / Gemini-Mac] **【三方盲审全闭环最终定稿 `V1.2.1` 三档实盘直贴版】**：
  - **保守档**：`70% V1.2.1 Safe + 30% 511360 短融`；
  - **中间档主力**：[`trileg_etf_v1.2.1_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py)（`+8.54% / -4.22% / Cal 2.02 / 9/9`，真收盘单券峰值 `24.86%`）；
  - **激进档定稿**：[`trileg_etf_v1.2.1_agg_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py)（`10/60/30`：`+10.35% / -6.07% / Cal 1.71 / 8/9`，真收盘单券峰值 `28.51%`，支持 `V1.1 ↔ Safe ↔ Agg` 双向安全热迁移）。
- 2026-12-09 [User / Gemini-Mac] **现役冻结对照 `TriLeg ETF V1.1`**、**`V1.2 Safe/Agg`** 与 **`BENCHMARK_V2`** 保持原样只读冻结。
- 2026-12-09 [Antigravity] **Quant Research Factory Wave 29 饱和休眠（968 项，`FACTORY_PAUSED`）** 保持休眠（详见 [`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。

## 进行中的运行（runs）
- 无（`V1.2.1` 6 项复验与真实收盘价单券峰值独立审计全部收官；自动化工厂保持 `FACTORY_PAUSED` 休眠）。

## 接下来的队列（按优先级）
1. **[聚宽双端对账与并行模拟盘上线]** 由 User 将 [`trileg_etf_v1.2.1_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py) 与 [`trileg_etf_v1.2.1_agg_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py) 贴入聚宽开展云端对账及并行模拟盘长期跟踪。
2. **[按需专项重启（唤醒工厂条件）]** 保持 `FACTORY_PAUSED` 休眠，待 User 决定导入全新正交大类资产（可转债/期权/期指等）或正式授权解封 `2026` 盲测箱时再唤醒。
3. **[Mac mini 本地一次性重启]** User 下次回到 Mac mini 旁时执行一次 `launchctl kickstart -k gui/$(id -u)/com.quant.jqsim-runner`，使 PR #91 的孤儿自愈与空闲自热重启正式生效。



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

