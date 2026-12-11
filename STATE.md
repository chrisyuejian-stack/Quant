# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-11 [Gemini-Mac]

## 当前主导
- **Gemini-Mac（100% 脱离聚宽模拟盘全闭环：公网官方 `unit_nav` 同步 + 下个交易日 09:30 调仓指令单 + Mac mini 本地 GUI 自动更新）**：
  - **PR #150（已合并 `d6b3042`）**：修复 `runner/paper_runner.py` 默认数据目录（`~/jqsim/data/jq` → `~/jqsim/data`）并增加 `resolve_data_dir()` 防呆，Mac mini 10万模拟盘已全量验证通过（`factor_overlay=full`，截至 `2026-12-11`：`V1.2.1 Agg` `¥106,050.16 / +6.05% / DD -5.71% / 健康 100 / 拥挤 32.2%`；`V1.2.1 Safe` `¥104,265.67 / +4.27% / DD -3.62% / 警戒 88 / 拥挤 36.5%`）。
  - **PR #151（已合并 `cf49083`）**：彻底根治 Mac mini 本地 GUI（`http://127.0.0.1:8787`）不自动更新问题（独立 `LocalHubSelfUpdater` 15 秒轮询 + 跨进程 `web_build.lock` + 补齐 Homebrew/nvm/conda/volta `PATH` + 守护 `mac_runner.py` 重启前等待前端构建完成），并完整补齐本地 `/api/paper/*` 代理与 30ms 腾讯盘中直连行情。
  - **PR #152（本轮提交，100% 脱离聚宽模拟盘闭环）**：
    1. **免聚宽在线 ETF/QDII 官方 `unit_nav` 同步**：`tools/data_sync/sync_daily.py` 接入东方财富公募 F10 公开净值接口（+ AkShare 兜底），覆盖全部 18 只含溢价门控与 QDII 标的，经 Gate-1.5 历史重叠核验（相对误差 `≤0.5%`）后增量写入 `etf_nav_auto_daily`（即便当日行情 bar 未变也能在 21:30 独立刷净值）；同时放宽 `factor_rel_tol` 至 `1.5e-3`，消除 `510050.XSHG` 分红三位小数舍入误隔离。
    2. **下个交易日 09:30 预估调仓指令单**：`engine/backtester.py` + `engine/jq_compat.py` 新增默认关闭（`preview_next_open=False`）的回测后零污染干跑，在实盘模拟盘中基于当日收盘与最新净值自动预演下个交易日 09:30 调仓（先卖后买排序、手数/参考价/预估金额、现权重→目标权重、信号日志），并在 Web GUI [`PaperView.tsx`](web/src/components/PaperView.tsx) 提供券商风调仓指令面板与一键复制清单。
    3. **每日双时点自动调度**：`runner/setup_mac.sh` 升级 `com.quant.jqsim-daily-sync.plist` 为 `16:45`（收盘结算）+ `21:30`（晚间官方净值落库与次日 09:30 调仓单终稿刷新）。
  - **前期里程碑**：PR #136（根治 Worker GitHub API 限流）、PR #137/#138（实时影子模拟盘 V2：10万本金 + 严格因果健康度/拥挤度监测 + 完整增删改）、PR #134/#135（三方盲审全闭环定稿 `TriLeg ETF V1.2.1 Safe & Agg`）。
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
- 2026-12-11 [User / Gemini-Mac] **【100% 脱离聚宽的实时影子模拟盘】**：PR #152 合入后，Mac mini 本地 GUI 将自动重建前端并上线「下个交易日 09:30 预估调仓指令单」面板；Mac mini 上跑一次 `setup_mac.sh` 即可激活 `16:45 + 21:30` 双时点自动同步（日线行情 + 官方净值 + 次日调仓指令单）。
- 2026-12-09 [User / Gemini-Mac] **【三方盲审全闭环最终定稿 `V1.2.1` 三档实盘直贴版】**：
  - **保守档**：`70% V1.2.1 Safe + 30% 511360 短融`；
  - **中间档主力**：[`trileg_etf_v1.2.1_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py)（`+8.54% / -4.22% / Cal 2.02 / 9/9`，真收盘单券峰值 `24.86%`）；
  - **激进档定稿**：[`trileg_etf_v1.2.1_agg_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py)（`10/60/30`：`+10.35% / -6.07% / Cal 1.71 / 8/9`，真收盘单券峰值 `28.51%`，支持 `V1.1 ↔ Safe ↔ Agg` 双向安全热迁移）。
- 2026-12-09 [User / Gemini-Mac] **现役冻结对照 `TriLeg ETF V1.1`**、**`V1.2 Safe/Agg`** 与 **`BENCHMARK_V2`** 保持原样只读冻结。
- 2026-12-09 [Antigravity] **Quant Research Factory Wave 29 饱和休眠（968 项，`FACTORY_PAUSED`）** 保持休眠（详见 [`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。

## 进行中的运行（runs）
- 无（自动化工厂保持 `FACTORY_PAUSED` 休眠）。

## 接下来的队列（按优先级）
1. **[Mac mini 激活 16:45 + 21:30 双时点独立同步与首张次日调仓指令单]** PR #152 合入后，在 Mac mini 上执行一次 `setup_mac.sh` 并跑一遍 `sync_daily.py && paper_runner.py`，验证 `etf_nav_auto_daily` 落库、`510050` 解除隔离以及 GUI 实时展示「下个交易日 09:30 预估调仓指令单」。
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

