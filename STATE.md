# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Gemini-Mac]

## 当前主导
- **Gemini-Mac**：刚完成 **Phase 3 正交新大类资产扩容导出器**（`tools/jq_export/export_phase3_orthogonal.py` + `engine/data_store.py` 零覆盖即插即用加载）与 **高吞吐基础设施升级（扩容项 1 & 2）**：
  - CI 动态防未来函数门禁增量提速（`tests/test_research_factory_gates.py` 仅全扫 AST + 对 PR 变更与每赛道最新 2 版跑重型前缀截断，单波上限 20 → 80）；
  - `runner/mac_runner.py` `--loop` 模式 20 任务合并单次 git commit + 单次 push（大幅缓解 GitHub REST/推送频率与提交膨胀）；
  - Web GUI / Worker / Local Hub 新增 **`⭐ 实盘与基准` / `🔒 2026 盲测箱` / `🏭 Factory 流水线`** 视图分区并将展示上限提升至 `500`；
  - `docs/research_factory/CHARTER.md` 升级至 **12~60 项重型压测波次（1~2h 节奏，50%+ 算力投入反过拟合刑具与 Phase 3 新资产）**。
- **上一棒 Antigravity**：已完成 Wave 12 复核并派发 **Wave 13（19 项：`A5/C4/D4/E6`，全部 `<= 2025-12-31`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-09 [User / Gemini-Mac] **【模拟盘上线就绪】`TriLeg ETF V1 / V1.1`（冻结 `w11_e4` 0 个股纯 ETF 三腿母组合）聚宽云端双端对账圆满通关**：
  - **聚宽云端 vs Mac mini 实盘对账（`2023-01-03 ~ 2026-08-14`, 25万）**：聚宽 **`+39.38%`（年化 `+9.94%`, MaxDD `-4.09%` @ `2026-02-02`, 夏普 `1.311`, 波动 `4.5%`, 539 笔 / ¥530.87）** vs Mac mini **`+38.46%`（年化 `+9.49%`, MaxDD `-4.11%` @ `2026-02-02`, 552 笔 / ¥576.21）**，**876 日日频相关系数 `0.999261`**，期末持仓分文对齐；10 年 25 万逐比特 `0.00%` 误差（`+124.79% / -4.15% / 10/10 正年`），10 年 10 万实测 `+118.97% / -4.11% / Calmar 2.008 / 10/10 正年`。
  - **模拟盘静音版 `v1.1` 发布**：`track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py`（保留 `v1` 完整不动；新增 100 股整手下单预检消除百元债 ETF `<100` 噪音日志 + `on_daily_first_init` 支持年中/周中任意交易日启动模拟盘当日 09:30 自动建仓）。
- 2026-12-08 [Gemini-Laptop] **实盘基准 `BENCHMARK_V2`（`core_satellite_v2_jq_standalone.py`, `main` @ `3dbff69`）保持冻结对照**（9 年 `+119.09%/-6.22%` 9/9 全正、23~26 `+62.27%/-4.36%` 700 笔）。
- 2026-12-09 [Gemini-Mac] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 12 全量收割（19/19，累计 227 项：`15 🔬 / 2 ⚖️ / 2 ❌`，连续 11 波 209 项零报错零拒单）**：
  - **Wave 12 核心成果与终裁**：① **`w12_e4`（`35% d111 + 45% a104 + 20% c114`，0 个股纯 ETF）刷新全库天花板**：**`+131.35% / +9.81% CAGR / -4.53% MaxDD / Calmar 2.168 / Sharpe(0) 2.099 / Sharpe(4%) 1.212 / 9/9 全正年 / 费用 ¥1,793 / corr_v2 0.727 / ΔSharpe +0.1565`**；② **`w11_e4` 全铁闸通关**：`-18%+2x`（`w12_e1`: `+7.25% / -4.16% / Shp 1.996`）、`+15%+2x`（`w12_e2`: `+7.88% / -4.42% / Shp 1.836`）与 **`10万` 压测（`w12_e3`: `+8.61% / -4.11% / Calmar 2.094 / Shp 2.147 / 9/9 正年 / 费用 ¥639`）** 全绿；③ **Track B 正式冻结**：去债金伪装消融 **`w12_b3`**（`-17.28% DD / Shp 0.570 / ΔShp -0.1234` ❌）与真实敞口 **`w12_b4`**（`-16.85% DD / Shp 0.633 / ΔShp -0.1273` ❌）彻底证伪 A 股主动选股腿；④ **Track C `w12_c4`**（下行半协方差 HRP）创赛道新高 **`+13.13% / -10.15% / Shp 1.472 / ΔShp +0.1061`**，**Track A `w12_a3`** 达 `+8.76% / -5.95% / 11/11 / ΔShp +0.1951`，**Track D `w12_d2`** 达 `Shp 1.924 / 11/11 / ΔShp +0.1272`。
  - **Automation 续跑信息防火墙已生效（`docs/research_factory/CHARTER.md` 第 5 节）**：Track B 已冻结，Wave 13+ 仅聚焦 Track A / C / D / E（12~20 项），**必须继续强制 `end_date <= 2025-12-31`，严禁根据 `2026` 盲测结果反向调参或选型**。
- 2026-12-09 [Antigravity] **已派发 Quant Research Factory Wave 13（19 项：`A5 / C4 / D4 / E6`，全部 `end_date <= 2025-12-31`）**：
  - **Track E `v12`（6 项）**：闭环 `w12_e4` `±20%+2x` 双翼高原（`w13_e1/e2`）、`10万` 小资金压测（`w13_e3`）与 `2018-01-02` 冷启动起点敏感度压力测试（`w13_e6`），并耦合 Wave 12 冠军子腿 `w11_d1 + w12_a3 + w12_c4`（`w13_e4` `35/45/20`、`w13_e5` `30/45/25`，R2 2,185 日模拟预测突破 `+10.04% CAGR / -4.73% DD / 9/9 正年`）；
  - **Track A `v13`（5 项）**：闭环 `w12_a3` `±20%+2x` 双翼高原（`w13_a1/a2`）与 `w12_a4` 紧高原（`w13_a3`），新假设检验 **欧日 QDII 分拆独立桶+可转债 `511380` 凸性扩展（`w13_a4`）** 与 **24d 动量失速急刹守卫（`w13_a5`）**；
  - **Track C `v13`（4 项）**：闭环 `w12_c4`（`lw_downside20`）安全响应区内双翼高原+`2x` 成本（`w13_c1/c2`），新假设检验 **因果沪深 300 `vol20/vol120` 波动率突刺危机刹车（`w13_c3`）** 与 **非对称下行 Sortino 排名（`w13_c4`）**；
  - **Track D `v13`（4 项）**：建立 `w12_d2` `1x` 净费干净锚（`w13_d1`），新假设检验 **Core 非对称下行半协方差 `lw_downside36`（`w13_d2`）**、**利率债 `< MA90` 软降久期至短融盾牌（`w13_d3`）** 与 **周频极端波动突刺盘中急刹（`w13_d4`）**。

## 进行中的运行（runs）
- **Quant Research Factory Wave 13（19 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w13_{a1..a5,c1..c4,d1..d4,e1..e6}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 粘贴 `track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py` 在聚宽开启模拟盘（支持任意交易日首日 09:30 自动建仓、0 噪音日志），持续跟踪真实样本外表现。
2. **[收割 Wave 13（19 项）并推进 Wave 14（严守 `<= 2025-12-31` 信息防火墙 & 冻结 Track B）]** 运行 `python3 tools/factory_audit.py harvest`，重点复核 `w12_e4`/`w12_c4`/`w12_a3` 双翼高原与 `10万`/`2018起点` 压测，检验 `w13_e4/e5`、欧日/转债扩展、波动突刺危机刹车与债熊久期软减半护盾的增量表现，并设计 Wave 14（12~20 项）。
3. **[备选并行对照]** 视 User 需求，可同步将 `core_satellite_v2_jq_standalone.py` 或 `w09_e1` 上聚宽模拟盘双轨实测对照。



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

