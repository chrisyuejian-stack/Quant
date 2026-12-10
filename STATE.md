# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Gemini-Mac]

## 当前主导
- **Gemini-Mac（三方盲审全闭环版 `TriLeg ETF V1.2.1 Safe` & `V1.2.1 Agg` 落地与 6 项复验派发）**：已完成 Grok（`PR #131`）+ DeepSeek（`PR #132`）+ GPT（`PR #133`）三方独立红队盲审交叉复核，新建零依赖聚宽直贴升级版 [`trileg_etf_v1.2.1_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py) 与 [`trileg_etf_v1.2.1_agg_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py)（旧版 `v1.1` / `v1.2` 原样只读冻结），100% 闭环全部 6 项硬核代码缺陷（GPT P1-01 硬顶不吞清仓+查返回值+T+1整手；Grok P0-1/GPT P1-04 显式 `_TIER_CONFIG` 双向档位热迁移；GPT P1-02 Core 债熊无条件绕过偏离带；GPT P1-03/Grok P1-3/P1-4 TSMOM & Sector 最终权重层统一溢价降权+主路径 `unit_net_value` 无单位歧义+拒绝负年龄 fail-closed；Grok P1-2 空半仓区分 `None/{}`；Grok P1-1 非调仓强减现金即泊短融 + GPT §3.4 成功后写日期锁 + DeepSeek P2 移除可转债 `511380` + 聚宽 pandas 0.23 零 `.to_numpy()`），通过端到端反例单测 `tests/test_trileg_v121_redteam_closure.py`，并派发 6 项 Mac mini 复验与真实收盘持仓峰值审计（`2026-12-09_v121_01..06_*`，全部 `<= 2025-12-31`）。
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
- 2026-12-09 [User / Gemini-Mac] **【三方盲审闭环升级版 `V1.2.1 Safe` & `V1.2.1 Agg`】**：
  - **保守档**：`70% V1.2.1 Safe + 30% 511360 短融`；
  - **中间档主力**：[`trileg_etf_v1.2.1_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py)；
  - **激进档定稿**：[`trileg_etf_v1.2.1_agg_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py)（`10/60/30` 趋势主导）。
- 2026-12-09 [User / Gemini-Mac] **现役冻结对照 `TriLeg ETF V1.1`**、**`V1.2 Safe/Agg`** 与 **`BENCHMARK_V2`** 保持原样只读冻结。
- 2026-12-09 [Antigravity] **Quant Research Factory Wave 29 饱和休眠（968 项，`FACTORY_PAUSED`）** 保持休眠（详见 [`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。

## 进行中的运行（runs）
- `2026-12-09_v121_01..06_*`（6 项 `TriLeg V1.2.1 Safe` & `V1.2.1 Agg` 三方红队全闭环复验：`Safe` 默认/`2.5x`/`2016Q4` + `Agg` 默认/`2.5x`/`10万`，全部 `<= 2025-12-31`，收割时同步从 `position.csv` 独立核算真实收盘价单券峰值以闭环 GPT P1-05）。

## 接下来的队列（按优先级）
1. **[收割 `v121_01..06` 复验与真实收盘价单券峰值审计]** 核对修复前后零收益异常跳变与真实收盘单券峰值后，提供最新 `V1.2.1 Safe` / `V1.2.1 Agg` 供聚宽双端对账及并行模拟盘上线。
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

