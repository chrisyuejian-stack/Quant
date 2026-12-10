# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Gemini-Mac]

## 当前主导
- **Gemini-Mac（`TriLeg ETF V1.2 Safe` 纯工程安全带升级与 10 项相位/压测矩阵派发）**：在完成 Gen-2 蒸馏与双红队证伪结案（`PR #123`，裁决 `REJECT_KEEP_V11`）及 1,141 项全量实验回溯后，应 User 指令落地现役冻结冠军 `TriLeg V1.1` 的纯工程安全带版本 [`trileg_etf_v1.2_safe_jq_standalone.py`](track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2_safe_jq_standalone.py)（**0 新增 Alpha 参数、0 事后 REITs、100% 保留 V1.1 35/45/20 核**；仅叠加 5 项纯工程安全带：剪除冗余 `core_corr_guard`、零参重叠双周交错半仓 `stagger_50_50` 消相位、真实持仓 28% 硬顶与 14:55 遥测、Core `confirmed_ma120` 债熊护盾、统一价格面板对齐+T-2 溢价陈旧降权+单一 09:30 幂等调度与 `after_code_changed` 平滑迁移），并通过 `tests/test_trileg_v12_safe_jq.py`（7/7 全绿含双截止日物理扰动审计），同步派发 10 项全量等价/相位包络/成本/规模/债熊验证矩阵（`2026-12-09_v12_safe_01..10_*`，全部 `<= 2025-12-31`，严守 2026 盲测隔离墙）。
- **上一棒 Antigravity**：已完成 Quant Research Factory **Wave 29 全量收割（48/48，累计 968 项，零报错零淘汰）** 并触发 `dry_streak=3/3` 饱和熔断自动休眠（[`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md`、双盲引擎审计 `docs/engine_audit/review_grok_engine.md` 与策略红队盲审 `docs/strategy_audit/grok_redteam_audit_report.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-09 [User / Gemini-Mac] **【模拟盘上线就绪】`TriLeg ETF V1 / V1.1`（冻结 `w11_e4` 0 个股纯 ETF 三腿母组合）聚宽云端双端对账圆满通关**：
  - **聚宽云端 vs Mac mini 实盘对账（`2023-01-03 ~ 2026-08-14`, 25万）**：聚宽 **`+39.38%`（年化 `+9.94%`, MaxDD `-4.09%` @ `2026-02-02`, 夏普 `1.311`, 波动 `4.5%`, 539 笔 / ¥530.87）** vs Mac mini **`+38.46%`（年化 `+9.49%` @ `-4.11%`, 552 笔 / ¥576.21）**，**876 日日频相关系数 `0.999261`**，期末持仓分文对齐；10 年 25 万逐比特 `0.00%` 误差（`+124.79% / -4.15% / 10/10 正年`），10 年 10 万实测 `+118.97% / -4.11% / Calmar 2.008 / 10/10 正年`。
  - **模拟盘静音版 `v1.1` 发布**：`track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py`（保留 `v1` 完整不动；新增 100 股整手下单预检消除百元债 ETF `<100` 噪音日志 + `on_daily_first_init` 支持年中/周中任意交易日启动模拟盘当日 09:30 自动建仓）。
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）保持冻结对照**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔）。
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 29 全量收割（48/48，累计 968 项，零报错零淘汰）并因连续 3 干波（`w27,w28,w29`）触发饱和熔断自动休眠**（详见 [`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）：
  - **Track E 三大 Gen-2 候选全 6 维压测大满贯（`24 项`）**：
    - **`w28_e9`（`v26`: `e18 + core_riskon_ar`）**：`250k 1x` `+9.01% / -4.43% / Shp 2.221`；`w29_e3 (1M)` 创全厂夏普极值 **`+9.15% / -4.35% / Cal 2.101 / Shp 2.239 / 1Y 2.80 / +0.11/yr / CUSUM 5.1 / 🟢 GREEN`**；`3x`（`w29_e1`: `2.042`）、`100k`（`2.177`）、`st2018`（`2.178`）全通关，且 `2018 +3.21%~+3.28% / 2022 +2.27%~+2.29%` 显著胜出 `V1.1`；
    - **`w28_e13`（`v26`: `e18 + comm19_em_split_energy`）**与 **`w29_e19`（`v28 dual_cvar + comm19_energy`）**：稳守 **`-4.14%` MaxDD**（`w29_e7 1M` `Cal 2.191 / Shp 2.184`；`w29_e5 3x` `1.992`；`w29_e19` 创最低水下 `121` 天与 `2018 +4.02%`）；
    - **`w28_e15`（`v26`: `w26_e22 + dual_id_tilt`）**：唯一在探索（`+61.52% > +49.34%`）与验证（`+47.63% > +44.14%`）**双段同步胜出 `V1.1`** 的候选，`w29_e11 (1M)` 达 **`+10.29% / -4.95% / Shp 2.191`**（`3x` `2.000`, `100k` `2.158`, `st2018` `2.137`, `CUSUM 3.3~3.5 / 🟢 GREEN`）；
    - **纯净消融界定**：`w29_e21`（`e9 + inv_corr_ar_tilt`）`+9.32% / -4.62% / Shp 2.216`；`w29_e17`（`v28 sec_cvar_tilt` `2.201`）与 `w29_e23`（`e15 + comm19_energy` `2.115`）均未超越基线。
  - **Track D / C / A 全 6 维压测与证伪实证（`24 项`）**：
    - **Track D**：`w28_d5` 完成全 6 维闭环（`1M` `w29_d4` `+6.59% / -2.80% / Cal 2.350 / Shp 2.091 / 🟢 GREEN`；`st2018` `Cal 2.360`；`3x` `1.960`）及 `2016-10-10` 债熊起测（`w29_d5`: `+6.05% / -2.73% / Cal 2.217 / Shp 2.003`）；`w29_d7`（`v26 linear_taper`）录 `Shp 2.061` 打平阶跃；
    - **Track C**：`w28_c10`（`hrp_cvar_tilt`）完成 `3x`（`1.462`）/`100k`（`1.681`）/`1M`（`1.638`）/`st2018`（`1.715 / +12.77% / -6.08% / 🟢 GREEN`）闭环；证伪 `w29_c5`（`em_split_en` `-9.08%` DD）与 `w29_c7`（`decorr_sortino` `Shp 1.451`）；
    - **Track A**：`w29_a5..a8` 2D 高原平坦（`Shp 1.528~1.548`）；证伪 `w29_a3`（`clean4_cdb` 机会成本 `10/11` 正年 `1.446`）与 `w29_a1`（`dn_cvar` `-2.94%` DD 但 `Shp 1.580`）；
    - **跨腿相关性预警（`--check-legs`）**：`w29_d4 + w27_a8 + w29_c3` 120d 相关性升至 **`0.553`（🟡 YELLOW > 0.55）**（`w29_a1` 替换后达 `0.585`），实证三腿同时叠加下行/CVaR 倾斜会削弱正交性。
  - **工厂自动休眠生效**：已执行 `python3 tools/factory_audit.py pause`，`docs/research_factory/saturation_state.json` 置 `paused=true`，`ready` 输出 `STATUS: FACTORY_PAUSED`。

## 进行中的运行（runs）
- `2026-12-09_v12_safe_01..10_*`（10 项 `TriLeg ETF V1.2 Safe` 中间档纯工程安全带等价/相位包络/成本/规模/债熊核验矩阵，全部 `<= 2025-12-31`）；
- `2026-12-09_v12_agg_01..10_*`（10 项基于同一 `TriLeg V1.2 Safe` 底座的**激进档纯风险预算前沿矩阵**：0 新增因子/0 事后 REITs，仅调节三腿配比与组合目标波动率，测试 `20/45/35`、`15/45/40`、`10/45/45`、`0/50/50`、`10/60/30`、`10/35/55`、`0/0/100` 及 `2x` 成本与 `2016Q4` 债熊，全部 `<= 2025-12-31`；自动化工厂保持 `FACTORY_PAUSED` 休眠）。

## 接下来的队列（按优先级）
1. **[收割 `V1.2 Safe`（10 项）+ `V1.2 Aggressive` 前沿（10 项）并冻结三档实盘直贴版]** 待 Mac mini 跑完上述 20 项后，一并完成：① 中间档 `V1.2 Safe` 相位包络/真实硬顶/债熊验收；② 在激进档前沿中择优冻结唯一 `TriLeg ETF V1.2 Agg` 独立聚宽直贴文件，形成统一安全带底座的**保守 / 中间 / 激进**三档实盘体系。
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

