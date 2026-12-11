# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-11 [DeepSeek]

## 当前主导
- **DeepSeek（S5/S7 独立化证伪 + 转向可转债个券研究）**：完成 V1.2.1 Safe/Agg 坏政体压测与 2026 盲测开箱审阅（PR #139/#140/#142），S5/S7 独立化 30 项压测后证伪（纯反转/低换手单独跑大幅亏损，见 [`review_deepseek_s5s7_standalone_falsified.md`](docs/strategy_audit/review_deepseek_s5s7_standalone_falsified.md)），转向可转债个券双低方向（导出脚本 [`export_cb_individual.py`](tools/jq_export/export_cb_individual.py)）。
- **上一棒 Gemini-Mac（实时影子模拟盘 V2 升级：10万本金对齐 + 严格因果健康度/拥挤度监测 + 完整增删改编辑）**：
  - **PR #136（已合并部署 `0691ee7`）**：根治 Cloudflare Worker 耗尽 GitHub REST API `5,000 req/hr` 配额（`~68,460 req/hr -> <10 req/hr`，降幅 `99.98%`）。
  - **PR #137（已合并部署 `ea07b4f`）**：上线实时影子模拟盘全栈链路（D1 `paper_portfolios` + 盘中实时估值 + Mac mini 16:45 自动收盘结算 + Web GUI「模拟盘」）。
  - **PR #138（模拟盘 V2 升级）**：默认与快捷本金统一调整为 **10万（`¥100,000`）** 并新增 `--set-cash 100000` 一键批量转换脚本参数；接入 `engine/crowding_monitor.py` 严格因果 **策略健康度与拥挤度监测面板**（综合评分 0–100 + 红黄绿灯 + 504日持仓成交额拥挤度分位 + 60日 Kritzman-Li 吸收率/相关性 + 回撤余量/水下天数 + 滚动夏普/CUSUM 漂移检验）；补全 Web GUI & Worker `PATCH` **完整增/删/改（编辑名称、本金、起始日、策略、基准与参数，保存即自动触发 Mac mini 3–5 秒重算结算）**。
  - **三方盲审全闭环定稿 `TriLeg ETF V1.2.1 Safe & Agg`**（`1c4a14e` / `PR #134-#135`）：`V1.2.1 Safe` `+8.54% / -4.22% / Cal 2.02 / 9/9`；`V1.2.1 Agg` `+10.35% / -6.07% / Cal 1.71 / 8/9`（User 已启动 10 万档实盘模拟盘）。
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
- 2026-12-10 [User / Gemini-Mac] **【实时影子模拟盘 V2：10万本金 + 健康度/拥挤度 + 增删改】**：支持直接通过 GUI「编辑」按钮修改本金为 10 万，或在 Mac mini 执行一次 `paper_runner.py --data-dir ~/jqsim/data/jq --set-cash 100000` 同步切换两个模拟盘至 10 万并立即刷新健康度/拥挤度体检。
- 2026-12-09 [User / Gemini-Mac] **【三方盲审全闭环最终定稿 `V1.2.1` 三档实盘直贴版】**：
  - **保守档**：`70% V1.2.1 Safe + 30% 511360 短融`；
  - **中间档主力**：[`trileg_etf_v1.2.1_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py)（`+8.54% / -4.22% / Cal 2.02 / 9/9`，真收盘单券峰值 `24.86%`）；
  - **激进档定稿**：[`trileg_etf_v1.2.1_agg_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py)（`10/60/30`：`+10.35% / -6.07% / Cal 1.71 / 8/9`，真收盘单券峰值 `28.51%`，支持 `V1.1 ↔ Safe ↔ Agg` 双向安全热迁移）。
- 2026-12-09 [User / Gemini-Mac] **现役冻结对照 `TriLeg ETF V1.1`**、**`V1.2 Safe/Agg`** 与 **`BENCHMARK_V2`** 保持原样只读冻结。
- 2026-12-09 [Antigravity] **Quant Research Factory Wave 29 饱和休眠（968 项，`FACTORY_PAUSED`）** 保持休眠（详见 [`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。

## 进行中的运行（runs）
- 无（自动化工厂保持 `FACTORY_PAUSED` 休眠）。

## 接下来的队列（按优先级）
1. **[Mac mini 激活 16:45 模拟盘自动结算]** User 在 Mac mini 上运行 `cd ~/jqsim/Quant && git pull && bash runner/setup_mac.sh`（以及可选立即跑一次 `paper_runner.py --seed-defaults`），激活每日 16:45 自动收盘结算与 GUI 秒级刷新。
2. **[下一代研究方向三方独立提案]** 面向 Grok / GPT / DeepSeek 派发“下一代正交研究方向（新资产/新机制/可转债/股债衍生品/跨市场）”独立提案并综合定标，再决定是否唤醒工厂。
3. **[按需专项重启（唤醒工厂条件）]** 保持 `FACTORY_PAUSED` 休眠，待 User 敲定新研究方向或正式授权解封 `2026` 盲测箱时再唤醒。



## 最近决策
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

