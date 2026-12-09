# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-09 [Antigravity]

## 当前主导
- **Antigravity**：已完成 Quant Research Factory **Wave 23 全量收割（46/46，零报错零淘汰，累计 675 项：`A:133 / B:48 / C:154 / D:144 / E:196`，Track C `w23_c8` 刷新 Sharpe 至 `1.714 / Calmar 2.041 / ΔShp +0.2106` 并将 `dry_streak` 保持 `0/3`）**、**`health` 健康体检（`w23_c8/c10/c13/c12/e10/d7/a7` 全员 `🟢 GREEN`，`d7+a7+c12` 与 `d7+a7+c8` 三腿 120d 相关性降至 `0.514 / 0.538 < 0.55`）**、**《Wave 24 阶段性战报》**（[`docs/research_factory/reports/wave_24_report.md`](docs/research_factory/reports/wave_24_report.md)），并在严格遵循 `<= 2025-12-31` 信息防火墙、冻结 Track B 与 **`CHARTER.md` 第 7 节红队红线** 下派发 **Wave 24（49 项：`A8/C14/D9/E18`，其中 37 项 / 75.5% 为全维打假压测、2016Q4 债熊检验、3×3 二维高原与 `2x` 成本配对验证 + 3 份精简新版本策略 `a_v22 / d_v22 / e_v23`）**。
- **上一棒 Gemini-Mac（红队交叉审计与 Phase 3 落地）**：已完成 Grok 独立红队盲审交叉复核（[`cross_review_gemini_on_grok.md`](docs/strategy_audit/cross_review_gemini_on_grok.md)，3 项 P0 全部 0 未来函数安全关闭）并将四项 Gen-2 硬红线写入 [`CHARTER.md`](docs/research_factory/CHARTER.md) 第 7 节（奥卡姆剃刀反参数膨胀 + 探索/验证双段同步改善、三腿组合级单券硬上限 `<=0.28~0.30`、2016Q4–17 债熊与 2022 滞胀逆风必检、精确 `T-2` 溢价与 ISO 周号口径）；**User 决策维持 `TriLeg V1.1` 模拟盘不动**，静待满足红队红线的精简 Gen-2 候选。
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
- 2026-12-09 [Antigravity] **「量化自动化研究工厂（Quant Research Factory）」完成 Wave 23 全量收割（46/46，零报错零淘汰，累计 675 项，`dry_streak=0/3`）、发布《Wave 24 阶段战报》并派发 Wave 24（49 项：`A8/C14/D9/E18`，75.5% 压测/高原/配对验证）**：
  - **Wave 23 核心收割实证与 `health` 体检**：
    - **Track C（大幅刷新历史 #1）**：**`w23_c8`**（`hb=0.35, rebal_band=0.12`）以 **`+13.40% / -6.57% / Cal 2.041 / Shp 1.714 / 探索 +84.1% / 验证 +67.6% / 579 笔 / ΔShp +0.2106 / CUSUM 2.5 / 🟢 GREEN`** 登顶 Track C #1；**`w23_c10`**（`hb=0.45, band=0.12`）录 **`+13.19% / -6.36% / Cal 2.076 / Shp 1.684 / 9/9 全正年（2018 +0.30%, 2022 +5.90%） / 🟢 GREEN`**；**`w23_c13`**（行业内部因果 `AR soft_taper`）将 `c9` 回撤压至 **`-6.56%`（Cal `1.923`）**；**`w23_c12`**（`em_phase3`）相关性降至 **`0.466`**；`w22_c9` 通关全 6 维压测（`3x` `Shp 1.453`）；
    - **Track E**：`w22_e10`（`3x Shp 1.974`）与 `w22_e15`（`3x Shp 1.935`）双双通关 **6/6 全维压测**；**`w23_e10`**（`e10 + a6 TSMOM`）以 **`+8.82% / -4.41% / Cal 2.001 / Shp 2.165 / 9/9 / 🟢 GREEN`** 刷出 Wave 23 最高 Sharpe（`2x` `Shp 2.065`）；`w23_e12` 证伪双腿同时叠加 `em_clean` 稀释权益贝塔（`+7.55%`）；
    - **Track D**：`w22_d6` 通关 `2016-10-10` 债熊检验（`+6.44% / -2.22% / Cal 2.895 / Shp 2.237`）；**`w23_d7`**（`rate_ladder + em_clean + crowding85`）提至 **`+6.78% / -2.59% / Cal 2.615 / Shp 2.322 / 2022 +3.42% / 11/11 / 🟢 GREEN`**（`2x` `Shp 2.264`）；
    - **Track A**：`w22_a6` 通关 `3x/100k/1M/st2016/st2018`（`3x` `Shp 1.398 / 11/11`）；**`w23_a7`**（`risk_on soft_taper`）录 **`+6.04% / -4.00% / Shp 1.618 / 11/11 / 🟢 GREEN`**（`st2018` `Shp 1.740`），且 **`d7+a7+c12`** 与 **`d7+a7+c8`** 三腿 120d 相关性降至 **`0.514 / 0.538 (< 0.55)`**。
  - **已派发 Wave 24（49 项：`A8/C14/D9/E18`，75.5% 压测/高原/配对验证 + 3 份精简策略 `a_v22 / d_v22 / e_v23`）**：
    - **Track A `v20/v21/v22`（8 项）**：`a1..a3` 补齐 `w23_a7`（`2x/3x/st2016`）；`a4..a5` 测试 `w22_a6` `rebal_band(0.05/0.08)` 低换手高原；`v22`（`a6..a8`）验证去 `517520` 噪声的纯净拆桶 **`comm17_phase3_em_split`** 与校准后的 `risk_on` 软衰减（`0.46/0.64`, `1x/2x`）；
    - **Track C `v20/v21`（14 项）**：`c1..c6` 为新冠军 `w23_c8` 补齐 6 维压测；`c7..c10` 补齐 `hb(0.35/0.40/0.45)×band(0.12/0.14)` 3×3 高原；`c11..c12` 验证 `c8+ar_softtaper` 与 `c8+em_phase3`；`c13..c14` 补测 `w23_c10`（`9/9` 正年）`2x/st2018`；
    - **Track D `v20/v21/v22`（9 项）**：`d1..d5` 补齐 `w23_d7`（`3x/100k/1M/2016-10-10债熊/st2018`）与 `d6` `w22_d6` `st2018`；`v22`（`d7..d9`）验证无截断全历史 AR 修复（`ar_full_history=True`, `1x/2x`）与 `ar_soft_floor=0.70/bond_bear_rate_cap=0.14`；
    - **Track E `v22/v23`（18 项）**：`e1..e4` 补齐 `w23_e10`（`3x/100k/1M/st2018`）；`e5..e14` 严格单变量将 `w23_c8`/`w23_c10`（`band=0.12`）与 `w22_d6` 纯利率 Core、Sector `em_phase3` 合龙至 `w22_e10` / `w23_e10`（全部 `1x/2x` 配对）；`v23`（`e15..e18`）首次在母组合行业腿激活因果吸收率软衰减（`sector_absorption_guard=True, soft_taper`, `1x/2x`）。

## 进行中的运行（runs）
- **Quant Research Factory Wave 24（49 项，待 Mac mini 自动执行，`<= 2025-12-31`）**：
  - `2026-12-09_rf_w24_{a1..a8,c1..c14,d1..d9,e1..e18}`

## 接下来的队列（按优先级）
1. **[上线模拟盘：`TriLeg ETF V1.1` (`trileg_etf_v1.1_jq_standalone.py`)]** User 维持 `TriLeg V1.1` 模拟盘运行与持续跟踪，静待 Wave 24 三冠军合龙（`e5..e18`）与 `w23_c8/w23_e10/w23_d7` 全压测闭环后评估精简 Gen-2 候选。
2. **[收割 Wave 24（49 项）并检查研究饱和]**：执行 `ready` → `harvest` → `health`，核验 `w23_c8/w23_c10/w23_e10/w23_d7` 全维压测闭环及 `e5..e18` 三冠军合龙结果，按 `CHARTER.md` 推进 Wave 25。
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

