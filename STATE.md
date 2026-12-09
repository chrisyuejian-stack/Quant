# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Gemini-Mac]

## 当前主导
- **Gemini-Mac（数据与工程同步）**：**【Phase 3 正交资产仓已正式在 Mac mini `~/jqsim/data/` 验通上线！】** User 已完成聚宽导出与解压并重启 `MacRunner`，现场 `DataStore` 实测全绿：**`factor_overlay: full`**、总证券 `9,155`、行情标的 `5,688`（新增 **91 只全市场公募 REITs + 48 只全球原油/白银/印度/东南亚/沙特/港股红利/债梯/因子 ETF & LOF = 139 只正交标的**，抽检 `508001.XSHG` / `164824.XSHE` / `501018.XSHG` / `513690.XSHG` 行情与 NAV 均 `True`）；已重置 `saturation_state.json`（`unlock_after_wave=w15`）并修复 45~80 项大波次下 `BRIEF.md` 自动折叠以防 CI 体积超标。**User 决策维持 `TriLeg V1.1` 模拟盘不动，静待 Wave 17–18 融合 `w16_d9`（`-2.87% DD`）+ Phase 3 新资产后再换代对账！**
- **上一棒 Antigravity**：已完成 Quant Research Factory **Wave 15 全量收割（47/47，累计 313 项：`1 ⚓ / 244 🔬 / 36 ⚖️ / 32 ❌`，连续 14 波 295 项零报错零拒单）**、**《Wave 13–15 阶段战报》（`docs/research_factory/reports/wave_15_report.md`）** 归档与健康体检，并派发 **Wave 16（45 项：`A10/C11/D10/E14`，已全部在 Mac mini 完赛待收割）**。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 15 全量收割（47/47，累计 313 项）+《Wave 13–15 阶段战报》归档 + 健康体检并派发 Wave 16（45 项：`A10/C11/D10/E14`）**：
  - **Wave 15 核心实证与诊断**：
    1. **Track E 双里程碑**：**`w14_e8` 全数通关 9 项压测**（2D 腿权高原 `+9.84%~+10.32%`、`2x` `+9.78%`、**`3x` `+9.36% / -4.57% / Shp 1.971 / 9/9`**、`100k` `+9.82%`、`1M` `+10.29%`、`2018` `+8.95% / 8/8`）；**`w15_e12`**（`35% w14_d3 + 40% w14_a2 + 25% w14_c3`）刷新全库 Calmar 纪录至 **`2.343`（`+9.64% / -4.11% / Shp 2.103 / 验证 +50.55%`）**；
    2. **Track C `w15_c8` 登顶 Sharpe #1 & `w15_c9` 止跌踩踏**：**`w15_c8`**（`base19 + downside_vol_ratio + turnover_taper`）达 **`+12.64% / -9.42% / Calmar 1.342 / Sharpe 1.499 / Shp(4%) 1.009 / 验证回撤 -5.07%`**；**`w15_c9`**（`panoramic23 + turnover_taper`）将 MaxDD 压至 **`-8.02% / Calmar 1.452`**；`w15_c5`（`st2018` `6/8`）提示加强熊市广度防线；
    3. **Track A & D 强压测 + `w15_d4` 跃迁**：`w14_a2` 过全 5 项压测、`w15_a10`（拥挤+AR守卫）达 **`-4.26% DD / Shp 1.666 / 1Y Shp 3.72 / 11/11`**；`w14_d3` 过全 9 项压测，且 **`w15_d4`（`cov86 + cvar45` @ `2x` 成本）逆势创 `+7.75% / -4.43% / Calmar 1.748 / Shp 2.000 / 363 笔`**；
    4. **健康体检与 Phase 3 诊断**：`w15_c8/e12/e3/a10/d4` 单体均 **`🟢 GREEN`**，但 `--check-legs`（`w14_d3, w15_a10, w15_c9`）仍报 `60d corr=0.732, 120d corr=0.674, AR=0.822` `🟡 YELLOW`（持续高位压低 `AR Z=0.84 < 1.20` 导致 `w15_e13` 未触发）；且 `w15_d12` 与 `w15_d11` 逐比特相同证实 **`px_phase3_etf` 尚未在聚宽导出解压至 Mac mini**；同步优化 `tools/factory_audit.py` `_write_brief` 确保 40+ 项波次下 `BRIEF.md` 恒稳 `< 8 KB`（7.3 KB）；
  - **已派发 Wave 16（45 项：`A10/C11/D10/E14`，68.9% `gen-stress` 压测矩阵 + 14 项新假设，全部 `<= 2025-12-31` & 冻结 Track B）**：
    - 压测闭环（31 项 via `gen-stress`）：`w15_a10`（`target_vol 0.085/0.095 + 2x/3x + 100k/1M + 2018`）、`w15_c8`（`thresh 85 + 2x/3x + 100k/1M + 2018`）& `w15_c9`（`2x/100k`）、`w15_d4`（恢复 `1x` 基线 + `ewma_weight 0.45/0.75 + 2x/3x + 100k/1M + 2018`）、`w15_e12`（`w_core 0.30/0.40 + 2x/3x + 100k/1M + 2018`）& `w15_e13`（`2x/100k`）；
    - 新假设变体（14 项，`track_{a,c,d}_*_v16.py` & `track_e_trileg_portfolio_v15.py`）：重点验证 **连续线性拥挤度衰减（`linear_taper`）**、**Mac mini 仓内已有全球正交资产（`513080 法国 / 513530 港红利 / 561580 央企红利 / 513180 恒生科技 / 513050 中概 / 511010 5Y国债 / 511380 转债`）与 Phase 3 自动探测**、**CVaR+Ulcer 双尾惩罚**、**Track E 三腿全 W15 冠军耦合 + `comm11` 修复 2022**，以及 **动态逆相关跨腿调权（`inv_corr_ar_tilt`）+ OR-门跨腿吸收率守卫**。

## 进行中的运行（runs）
- **Quant Research Factory Wave 16（45 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w16_{a1..a10,c1..c11,d1..d10,e1..e14}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 粘贴 `track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py` 在聚宽开启模拟盘（支持任意交易日首日 09:30 自动建仓、0 噪音日志），持续跟踪真实样本外表现。
2. **[User 可选动作：部署 Phase 3 正交新大类资产包]** 在聚宽研究环境运行 `tools/jq_export/export_phase3_orthogonal.py` 并于 Mac mini 执行 `tar -xzf ~/Downloads/jq_phase3_orthogonal.tar.gz -C ~/jqsim/data/jq/ && rm -rf ~/jqsim/data/jq/.cache`，即可零改码激活公募 REITs、印度、原油、白银与 30Y/公司债。
3. **[收割 Wave 16（45 项）并推进 Wave 17]** 运行 `python3 tools/factory_audit.py ready` → `harvest` → `health --check-legs`，验收 `w15_c8` / `w15_e12` / `w15_a10` / `w15_d4` 压测闭环、`w16_e10..e14` 跨腿逆相关调权与 `9/9` 正年突破，然后派发 Wave 17。
4. **[备选并行对照]** 视 User 需求，可同步将 `core_satellite_v2_jq_standalone.py` 或 `w09_e1` 上聚宽模拟盘双轨实测对照。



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

