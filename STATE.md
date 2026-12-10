# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Gemini-Mac]

## 当前主导
- **Gemini-Mac（统一安全带底座三档实盘定稿：`V1.2 Safe` + `V1.2 Agg` 全部验通冻结）**：已收割 Mac mini 全部 20 项实测（`v12_safe_01..10` + `v12_agg_01..10`，全部 `0` 报错）并交叉核对 DeepSeek 独立审阅（`review_deepseek_trileg_v11_2026-12-10.md` 全部 3 项 P1/P2 上线前闭环项在 V1.2 底座均已 100% 落地）：
  - **中间档主力定稿 [`trileg_etf_v1.2_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2_safe_jq_standalone.py)**：10/10 全零报错零告警（`~22,000` 交易日 `0` 日硬顶违约）；零参交错半仓 `stagger_50_50` 精准落在偶/奇周相位均值中点（`+8.56% / -4.22% / Vol 3.91% / Cal 2.03 / Shp0 2.12 / Shp4 1.10 / 9/9 全正`，对比 `iso_even +8.94% 8/9` 与 `iso_odd +8.16% 8/9`），`2016Q4` 债熊起测 `10/10` 全正（`+8.35%/-4.22%`）、`2018` 起测 `8/8` 全正（`+8.20%/-4.14%`）、`3x` 成本（`0.30% > 聚宽默认 0.246%`）仍 `+7.90% / -4.14% / Cal 1.91`；
  - **激进档官方定稿 [`trileg_etf_v1.2_agg_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2_agg_jq_standalone.py)**（前沿最优 `#05`：`10% Core / 60% TSMOM(tv=13%, cap=30%) / 30% Sector(pvol=12%, vcap=22%)`，0 新增因子/0 事后 REITs/同底座安全带）：9 年 **`+10.31% / -6.07% / Vol 5.63% / Cal 1.70 / Shp0 1.77 / Shp4 1.06 / 8/9 正年`**，且 **5 项独立压测全绿通关（0 报错）**：`2.5x`（对齐聚宽默认 0.25% 滑点）`+9.55% / -6.10% / Cal 1.56`、`3x` `+9.31% / -6.12% / Cal 1.52`、`10万` `+10.24% / -6.02% / Cal 1.70`、`100万` `+10.44% / -6.09% / Cal 1.72`、`2016Q4` 债熊起测 **`+10.05% / -6.07% / Cal 1.66`（2016Q4 `+0.6%` 正收益）**。
- **上一棒 Antigravity**：已完成 Quant Research Factory **Wave 29 全量收割（48/48，累计 968 项，零报错零淘汰）** 并触发 `dry_streak=3/3` 饱和熔断自动休眠（[`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md`、双盲引擎审计 `docs/engine_audit/review_grok_engine.md` 与策略红队盲审 `docs/strategy_audit/grok_redteam_audit_report.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `DeepSeek`（已完成 `docs/strategy_audit/review_deepseek_trileg_v11_2026-12-10.md` 独立交叉审阅）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-09 [User / Gemini-Mac] **【统一三档实盘直贴版定稿并全部压测收官】**：
  - **保守档**：`70% V1.2 Safe + 30% 511360 短融`（目标波动 `~2.8%`，回撤 `~-3.0%`）；
  - **中间档主力**：[`trileg_etf_v1.2_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2_safe_jq_standalone.py)（`+8.56% / -4.22% / Cal 2.03 / 9/9 全正 / 10/10 零报错零告警`，支持从 `V1.1` 模拟盘通过 `after_code_changed` 平滑热迁移）；
  - **激进档定稿**：[`trileg_etf_v1.2_agg_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2_agg_jq_standalone.py)（`10/60/30` 趋势主导：`+10.31% / -6.07% / Cal 1.70 / Shp4 1.06 / 8/9`，`2.5x/3x/10万/100万/2016Q4` 5/5 压测全通；另可在文件内调 3 行切至 `#04` 纯双引擎 `0/50/50` `+11.66% / -8.38%`）。
- 2026-12-09 [User / Gemini-Mac] **现役冻结对照 `TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)** 与 **`BENCHMARK_V2` (`core_satellite_v2_jq_standalone.py`)** 保持原样只读冻结。
- 2026-12-09 [Antigravity] **Quant Research Factory Wave 29 饱和休眠（968 项，`FACTORY_PAUSED`）** 保持休眠（详见 [`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。

## 进行中的运行（runs）
- 无（`V1.2 Safe` 10 项 + `V1.2 Agg` 前沿 10 项 + `V1.2 Agg` 压测闭环 5 项共 25 项全部收官，自动化工厂保持 `FACTORY_PAUSED` 休眠）。

## 接下来的队列（按优先级）
1. **[聚宽双端对账与并行模拟盘上线]** 由 User 按需将 [`trileg_etf_v1.2_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2_safe_jq_standalone.py) 与 [`trileg_etf_v1.2_agg_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2_agg_jq_standalone.py) 贴入聚宽进行云端对账并开启/迁移模拟盘跟踪。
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

