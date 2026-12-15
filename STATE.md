# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-14 [Gemini-Laptop]

## 当前主导
- **Gemini-Laptop（全站 A 股红涨绿跌重构 + 「今日市场」实时分时标签页双 AI 合稿交付）**：结合 Gemini（PR #167）与 Grok（PR #168）双盲独立方案产出 [`design_today_market_synthesis.md`](docs/web_gui/design_today_market_synthesis.md)，连续交付：① 全站 A 股红涨绿跌色彩重构 + 金融/运维语义 Token 拆分 + 修复 `PaperView`/`RealAccountReconciler` 未定义类缺陷（PR #169 已合并部署）；② Cloudflare Worker `GET /api/market/today` 多源 242 分钟分时合成引擎（267→242 截断、QDII 早盘停牌防误填、调仓日预估单推演+收盘成交反推、Cache API + in-flight 并发合并、10 行业单批快照）与前端第 5 标签页「今日市场」（`TodayMarketView.tsx` + `EChartBox` 增量更新 + 手机 6 格底栏 + PWA shortcut + 本机实盘分时叠加）。
- **上一棒 Grok (Cursor)**：完成 PR #168 独立方案 [`design_today_market_grok.md`](docs/web_gui/design_today_market_grok.md)（实测腾讯/新浪/东财盘中行为，发现 ETF 267 点 15:30 截断坑、QDII 09:30–10:30 停牌坑与 `PaperView` 未定义类名缺陷）。
- **上一棒 Codex（影子模拟盘两层健康监测重构，PR #156 已合并）**：完成运维风控硬状态与市场晴雨表分离（73 passed，冻结策略完全未改）。
- **上一棒 Gemini-Mac（100% 脱离聚宽模拟盘全闭环，PR #150–#154 已合并）**：公网官方 `unit_nav` 同步 + 次日 09:30 预估调仓指令单 + 法定节假日日历 + Mac mini 本地 GUI 自动更新；并完成 `TriLeg ETF V1.2.1 Safe & Agg` 三方盲审定稿。
- **上一棒 DeepSeek（S5/S7 独立化证伪 + 转向可转债个券研究）**：完成 V1.2.1 Safe/Agg 坏政体压测与 2026 盲测开箱审阅（PR #139/#140/#142），S5/S7 独立化 30 项压测后证伪（见 [`review_deepseek_s5s7_standalone_falsified.md`](docs/strategy_audit/review_deepseek_s5s7_standalone_falsified.md)），转向可转债个券双低方向（导出脚本 [`export_cb_individual.py`](tools/jq_export/export_cb_individual.py)）。
- **上一棒 Antigravity**：已完成 Quant Research Factory **Wave 29 全量收割（48/48，累计 968 项，零报错零淘汰）** 并触发 `dry_streak=3/3` 饱和熔断自动休眠（[`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md`、双盲引擎审计、策略红队盲审、`review_grok_v12_safe_agg.md` PR #131 及 `design_today_market_grok.md` PR #168）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计、多轮策略红队及 `review_gpt_v12_safe_agg.md` PR #133）
  - `DeepSeek`（已完成 `review_deepseek_trileg_v11_2026-12-10.md`、`review_deepseek_v12_safe_agg.md` PR #132 与 S5/S7 证伪）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与 100% 脱离聚宽的实盘影子模拟盘工作站。

## 进行中
- 2026-12-14 [Gemini-Laptop + Grok] **【DeepSeek V4-Pro 量化副驾 Phase 1（PR #175）+ Grok 红队加固（PR #177）+ TTS 实时流式朗读与零横滚表格/卡片视图修复】**：
  - 后端（`worker/src/routes/copilot.ts`、`services/deepseek.ts`、`services/copilotTools.ts`、`services/copilotAuth.ts`、`migrations/0004_copilot.sql`、`0005_copilot_hardening.sql`）：默认 **`deepseek-v4-pro`**（可切换 `deepseek-flash` + 深度思考开关，多轮工具调用完整回传 `reasoning_content`）、字节稳定前缀吃满 Context Cache、10 个确定性工具（含 DeepSeek 官方联网 Search/Fetch + 官方语音 ASR/TTS + 服务端签名 `POST /api/copilot/dispatch` 确认派发 Mac mini 任务 + 列式 R2 `curve.json` 回撤解析 + 与前端同口径的 `reconcile_real_account` + 严格外链白名单与符号一致数字抽查）；安全底座升级：单条原子防爆破、D1 `session_version` 登出即刻吊销、`/chat`/`/asr`/`/tts` 统一原子预占 + USD 费用熔断 + `finally` 中断记账 + 上游超时保护；`/api/copilot/tts` 新增 `format: "pcm"` 24kHz 实时流式透传（`audio/pcm` + `X-Accel-Buffering: no`）；
  - 前端（`CopilotDrawer.tsx`、`api/copilot.ts`、`utils/audioWav.ts`、`utils/pcmPlayer.ts`）：桌面右侧抽屉（`⌘K` 呼出，关闭保留会话历史）+ 手机 `100dvh` 全屏面板（纯 TS 16kHz PCM WAV 录音、Web Audio 24kHz PCM 实时边下边播解决长回复“朗读永远合成中”并支持随时点击取消、宽表格自动切换无横滚堆叠键值卡片+一键切换表格/卡片视图、严格按组合绑定 `availableCash` 实盘快照防串台）；
  - Mac mini Local Hub（`runner/local_hub.py`）：改用 `read1(4096)` 实现真逐字流式 SSE/PCM 透传、断连即刻关上游、入站 `Origin`/`Host` 校验。
- 2026-12-14 [Gemini-Laptop + Grok] **【终端重大升级：全站 A 股红涨绿跌（PR #169）+「今日市场」实时分时页上线（PR #170/#171）+ 手机/iPad 全量响应式巡检修复（PR #172）】**：
  - 全站 CSS Token 严格解耦 `--mkt-up/#ff6b7a` / `--mkt-down/#2ebd85`（红涨绿跌）与 `--state-ok/#34d399` / `--state-error/#fb7185`（绿正常/红异常）及 `--trade-buy/#ff6b7a` / `--trade-sell/#38bdf8`，同步修复 `PaperView`/`RealAccountReconciler` 历史未定义类名缺陷；
  - 新增第 5 一级标签页「今日市场」（`?view=today`，手机 6 格底栏 + PWA shortcut），Worker `GET /api/market/today` 实现服务端 242 分钟合成（267→242 截断、QDII 早盘停牌保护、调仓日预估单推演/收盘反推、Cache API + in-flight 并发合并、10 行业单批快照、本机实盘叠加），Mac mini `local_hub.py` 同步补齐代理路由（PR #171）；
  - 完成手机（`390×844`）与 iPad（`768×1024` / `820×1180` / `1024×768`）五页面全量真机渲染巡检，修复 6 项实测溢出/重叠/折行/裁切缺陷（TopBar `901–1360px` 紧凑单行、Hero 卡片长版本徽章压缩与防溢出、`PaperView` 头部防溢出与 5 卡均衡网格、`TodayMarketView` iPad 768/820 断点统一与分时图右侧 `15:00` 防裁切、`MarketRegimeRadar` 5 桶均衡排版）。
- 2026-12-14 [Gemini-Laptop] **【课题 010（可转债个券双低）v1.2 因果排雷盾 7/7 终审结案 → 归档不上实盘】**：排雷工程生效，但近 4 年（`2022–2025`）6/7 变体仍落后 `V1.2.1`、唯一偏强项 `v12_04` 拼装仍降 Sharpe/Calmar 且 `2x` 成本拖累 `-1.97%/年`，已归档不上线。
- 2026-12-14 [Gemini-Laptop] **【线上终端实盘监控升级（PR #164 & #165 已合并部署）】**：实盘持仓对账差额下单器 + 市场状态一屏人话体检与五大资产桶雷达均已上线（按 User 要求跳过每日推送）。
- 2026-12-13 [Gemini-Laptop] **【模拟盘运维红灯根治闭环（PR #161 & #162 已合并）】**：`15:10` 收盘门控 + 不可变聚宽底座一键自愈 + 腾讯双域名熔断 + 新浪财经精确乘法复权三层容灾，User 已在 Mac mini 同步验证通过。
- 2026-12-09 [User / Gemini-Mac] **【三方盲审全闭环最终定稿 `V1.2.1` 三档实盘直贴版】**：`V1.2.1 Safe`（10年 `+8.16%/-4.22%/10/10全正`）与 `V1.2.1 Agg`（10年 `+9.95%/-6.07%/9/10`）保持只读冻结，作为当前唯一实盘/模拟盘运行主线。
- 2026-12-09 [Antigravity] **Quant Research Factory Wave 29 饱和休眠（968 项，`FACTORY_PAUSED`）** 保持休眠（详见 [`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。

## 进行中的运行（runs）
- 无。

## 接下来的队列（按优先级）
1. **[线上体验验收]** User 在桌面与手机 PWA 打开 [https://quant.chrisyuejian.app/?view=today](https://quant.chrisyuejian.app/?view=today) 体验「今日市场」分时对比、大类温度墙、行业强弱条与全站红涨绿跌配色；如有交互细节微调随时提出。
2. **[长期日常运行]** 保持冻结的 `V1.2.1 Safe / Agg` 稳定运行与跟踪，非极端结构性变化不随意改策略、不碰 2026 封存箱。

## 最近决策
- 2026-12-14 [User / Gemini-Laptop / Grok] **合稿实施全站 A 股红涨绿跌重构（PR #169）与「今日市场」实时分时标签页**：融合 Gemini & Grok 双盲设计，严格解耦金融涨跌色与系统健康灯，Worker 服务端 242 分钟合成（267→242 截断、停牌不回填今开、调仓日还原、Cache API），手机端扩至 6 格底栏。
- 2026-12-14 [User / Gemini-Laptop] **课题 010 可转债个券双低 `v1.2` 终审归档（不纳入实盘）+ 终端监控两项升级完结**：实证 2022–2025 双低衰退系结构性量化拥挤而非纯信用违约，即使加因果信用排雷且缩至 `<=10亿` 小盘券（`v12_04` 近 4 年 `+9.86%`），80/20 拼装仍拉低 `V1.2.1` 近 4 年 Sharpe(4%)/Calmar 且 `2x` 成本拖累达 `-1.97%/年`，决定归档不上实盘；线上终端交付实盘持仓对账差额器（PR #164）与市场状态人话体检雷达（PR #165），按 User 要求跳过每日主动推送。
- 2026-12-11 [DeepSeek] **S5/S7 独立化证伪**：把 S5(20日反转)+S7(低换手) 从卫星腿独立成纯选股策略后，2017-2025 全样本大幅亏损（baseline -41.87%、纯反转 -49.81%、纯低换手 -14.35%，均跑输中证1000 -10.55%），确认二者是「base 因子+卫星上下文里的增量小因子」而非可独立部署 alpha；停止独立化自动化，转向可转债个券双低（待 User 在聚宽跑 `export_cb_individual.py` 导出个券数据）。
- 2026-12-08 [User] 要求先完成 T-2 核验归档与母组合拼装分析，并深入评估 **Track 2 成为未来主线（Core）** 的可行性。
- 2026-12-08 [User] 明确双线并行分工：`Gemini-Mac` 主跑 Track 2、`Gemini-Laptop` 主跑 Track 1（物理文件与 MEMORY 严格隔离，共用 Mac mini 自动任务队列）。
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。

