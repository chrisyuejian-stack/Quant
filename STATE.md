# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-14 [Gemini-Laptop]

## 当前主导
- **Gemini-Laptop（课题 010 可转债双低 v1.2 终审结案 + 终端监控升级 1&2 上线闭环）**：已完成课题 010 `v1.2`（因果信用排雷盾）7/7 实测收割与「全 8 年 + 近 4 年 (`2022–2025`)」双段 80/20 拼装终审并结案归档（不纳入实盘，继续坚守只读冻结的纯 ETF `V1.2.1 Safe / Agg`）；同步完成终端实盘监控两项核心升级——① 实盘持仓对账 / 100 股差额下单器（PR #164）、② 市场状态一屏人话体检 + 五大资产桶姿态雷达（PR #165，均已自动合入 `main` 并触发 Cloudflare 部署；第 3 项每日推送按 User 要求跳过）；并完成模拟盘红灯根因排查与 PR #161/#162 三层多源同步根治。
- **上一棒 Codex（影子模拟盘两层健康监测重构，PR #156 已合并）**：完成运维风控硬状态与市场晴雨表分离（73 passed，冻结策略完全未改）。
- **上一棒 Gemini-Mac（100% 脱离聚宽模拟盘全闭环，PR #150–#154 已合并）**：公网官方 `unit_nav` 同步 + 次日 09:30 预估调仓指令单 + 法定节假日日历 + Mac mini 本地 GUI 自动更新；并完成 `TriLeg ETF V1.2.1 Safe & Agg` 三方盲审定稿。
- **上一棒 DeepSeek（S5/S7 独立化证伪 + 转向可转债个券研究）**：完成 V1.2.1 Safe/Agg 坏政体压测与 2026 盲测开箱审阅（PR #139/#140/#142），S5/S7 独立化 30 项压测后证伪（见 [`review_deepseek_s5s7_standalone_falsified.md`](docs/strategy_audit/review_deepseek_s5s7_standalone_falsified.md)），转向可转债个券双低方向（导出脚本 [`export_cb_individual.py`](tools/jq_export/export_cb_individual.py)）。
- **上一棒 Antigravity**：已完成 Quant Research Factory **Wave 29 全量收割（48/48，累计 968 项，零报错零淘汰）** 并触发 `dry_streak=3/3` 饱和熔断自动休眠（[`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md`、双盲引擎审计、策略红队盲审及 `review_grok_v12_safe_agg.md` PR #131）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计、多轮策略红队及 `review_gpt_v12_safe_agg.md` PR #133）
  - `DeepSeek`（已完成 `review_deepseek_trileg_v11_2026-12-10.md`、`review_deepseek_v12_safe_agg.md` PR #132 与 S5/S7 证伪）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与 100% 脱离聚宽的实盘影子模拟盘工作站。

## 进行中
- 2026-12-14 [Gemini-Laptop] **【课题 010（可转债个券双低）v1.2 因果排雷盾 7/7 终审结案 → 归档不上实盘】**：
  - 排雷盾按设计生效（`[CB_DIAG_V12_2024]` 正股挂载 `531/531`），`Z普转退/搜特/岭南` 彻底消失，单券最大亏损由 `-¥24,000` 压降至 `-¥7,200~-¥12,661`；全 8 年（`2018–2025`）最佳 `v12_04_small10yi` 达 `+15.19% / -21.73%`、`v12_02_lowpx_def` 达 `+14.22% / -20.94%`，80/20 拼装全 8 年均可增厚 `V1.2.1`；
  - **但近 4 年现代政体（`2022–2025`）一锤定音**：6/7 变体年化仅 `+3.96%~+7.42%`（远落后 `V1.2.1 Safe +8.83%` / `Agg +10.34%`），证实 2022 后衰退根源是**量化拥挤导致的双低结构性 Alpha 衰减**而非单纯信用雷；唯一偏强项 `v12_04_small10yi`（`<=10亿` 小盘券）近 4 年回升至 `+9.86% / -19.82%`（`corr 0.314`），但 `80/20` 拼装仍**拉低近 4 年 Sharpe(4%) 与 Calmar**（Safe `1.20→1.02` / `3.98→2.59`；Agg `1.11→1.03` / `2.58→2.39`），且 `2x` 成本压测拖累达 `-1.97%/年`（`v12_07` vs `v12_01`），叠加 15 只个券周频运维与转债日线数据源维护成本，**正式归档为研究备忘、不纳入实盘**。
- 2026-12-14 [Gemini-Laptop] **【线上终端实盘监控升级（PR #164 & #165 已合并部署）】**：
  - ① 实盘持仓对账 / 100 股差额下单器（`RealAccountReconciler.tsx` + `reconcile.ts`）：按 `portfolio_id` 持久化、一键带入目标组合、实盘 100 股差额测算与一键复制；
  - ② 市场状态一屏人话体检 + 五大资产桶姿态雷达（`MarketRegimeRadar.tsx` + `marketRadar.ts`）：保留两层健康监测隔离，零篡改运维评分；
  - ③ 每日收盘自动推送通知：按 User 要求明确跳过。
- 2026-12-13 [Gemini-Laptop] **【模拟盘运维红灯根治闭环（PR #161 & #162 已合并）】**：定位两个模拟盘 `🔴 异常 54/100` 为 `sync_daily.py` 盘中写入污染 + `px_auto_daily` 自锁 + `web.ifzq.gtimg.cn` HTTP 501 限流；已上线 `15:10` 收盘门控 + 不可变聚宽底座一键自愈 + 腾讯双域名熔断 + 新浪财经精确乘法复权三层容灾。
- 2026-12-13 [Gemini-Laptop] **【课题 009（方案二：独立高弹性主题 ETF 进攻桶）7/7 验收完结并证伪】**：`80% Safe/Agg + 20% 主题桶` 全维度被 `100% V1.2.1 Agg` 与 `V1.2 0/50/50` 帕累托碾压（`corr=0.69~0.72`），正式否决。
- 2026-12-09 [User / Gemini-Mac] **【三方盲审全闭环最终定稿 `V1.2.1` 三档实盘直贴版】**：`V1.2.1 Safe`（10年 `+8.16%/-4.22%/10/10全正`）与 `V1.2.1 Agg`（10年 `+9.95%/-6.07%/9/10`）保持只读冻结，作为当前唯一实盘/模拟盘运行主线。
- 2026-12-09 [Antigravity] **Quant Research Factory Wave 29 饱和休眠（968 项，`FACTORY_PAUSED`）** 保持休眠（详见 [`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。

## 进行中的运行（runs）
- 无（课题 010 `t010_v12_01..07` 7/7 已全部收割结案，`origin/runner-results:97bb68a`）。

## 接下来的队列（按优先级）
1. **[Mac mini 同步验收]** User 在 Mac mini 执行 PR #162 拉取并同步（或待每日 16:45 定时任务自动运行），确认两个模拟盘 `paper_v121_agg_250k` / `paper_v121_safe_250k` 运维健康分恢复绿灯 `100/100`，并在 `https://quant.chrisyuejian.app` 试用新上线的「实盘持仓对账 / 差额下单器」与「市场状态人话体检 + 五大资产桶雷达」。
2. **[长期日常运行]** 保持冻结的 `V1.2.1 Safe / Agg` 稳定运行与跟踪，非极端结构性变化不随意加策略、不碰 2026 封存箱。

## 最近决策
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

