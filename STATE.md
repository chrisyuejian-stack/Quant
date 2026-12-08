# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Laptop]

## 当前主导
- **Gemini-Laptop**：已完成 **Core + Satellite 一体化聚宽直贴单文件 v1（`core_satellite_v1_jq_standalone.py`）** 的 4 项真账户全周期验收（Mac mini `origin/runner-results:d545fd0`，零报错零拒单）及聚宽云端适配优化（PR #50 修复 `from jqdata import *` 覆盖内置 `sum`、PR #51/#52 实现首日冷启动 6 倍提速与转债安全批量预热，已合入 `main` @ `0e3e9ba`）。当前 Mac mini 回测队列清空待命，待聚宽云端平台恢复后由 User 跑 `2023-01-03 ~ 2026-08-14`（25 万）做引擎/数据仓双端对账。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号并行/交替办公，全靠 `STATE.md` 与 GitHub 无缝交接）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **方向 3（课题 005：低利率债熊压力测试与久期/抗通胀结构研究）已完成全部 12 项实证回测 + 3 大合成低利率债熊反事实测试（`origin/runner-results:9f9067d`）**：
  - 发现原版 `HRP v4` 期末 10Y 国债仓位高达 `67.7%`（含 QDII 溢价倒灌），在 `+130bp` 债市急杀情景下左尾达 `-8.77%`；
  - 锁定最优防线 **`B4 长债硬顶 30% → 短融 511360/货币`**：12 年 `+142.17%/-4.41%`（Sharpe `1.854` > 基线 `1.849`，保费仅 `0.29%/年`），把三大债熊左尾直接**砍半**（`-1.84% / -4.55% / -4.12%`），且在 `-1.5%/年` 低息反事实下年化 `7.29%` 反超基线 `7.16%`；
  - 次优抗通胀增厚 **`B6 商品象限扩容`（黄金+豆粕+有色+能化）**：实现 12/12 全正、2022 `+1.2%`、2020–26 现代窗年化 `9.78%`（MaxDD 略扩至 `-5.64%`）；否决 `B7` 非港发达 QDII（`-7.85%`）。
- 2026-12-08 [Gemini-Laptop] **方向 1（`V2.25` 主动小盘防雷与正交多因子升级，PR #55 已合并）**已派发 8 项 10 年全 PIT 单变量消融任务至 Mac mini 执行中。

## 进行中的运行（runs）
- **Track 1 Round 4（方向 1：`adaptive_satellite_v2.25.py`, `2017-01-03 ~ 2026-12-07`, 25万）Mac mini 执行中**：
  - `2026-12-08_t1r4_0_base_10y`（基线 V2.24 UltraSat 对照锚）
  - `2026-12-08_t1r4_1_delist_10y`（新国九条退市防雷：隐含营收≥3亿+ROE>0+净利率>0+负债率≤75%）
  - `2026-12-08_t1r4_2_apr_guard_10y`（4月财报雷季空窗扫入 511880）
  - `2026-12-08_t1r4_3_janapr_guard_10y`（1月下半+4月双财报雷季避险）
  - `2026-12-08_t1r4_4_quality_10y`（质量现金流复合因子 w=0.25）
  - `2026-12-08_t1r4_5_reversal_10y`（20日超跌反转因子 w=0.20）
  - `2026-12-08_t1r4_6_growth_10y`（营收+净利润同比成长因子 w=0.20）
  - `2026-12-08_t1r4_7_lowturn_10y`（低换手拥挤度因子 w=0.20）

## 接下来的队列（按优先级）
1. **[验收方向 1（`t1r4_0..7`）十年单变量消融结果]** 按 `2017~2022` vs `2023~2026` 双政体分段验收，筛选真增量防雷/因子，决定是否合入 `core_satellite_v2_jq_standalone.py`（叠加方向 3 的 `B4 长债硬顶30%→短融`）。
2. **[聚宽云端对账与模拟盘上线]** 待聚宽平台恢复后，User 用最新一体单文件跑 `2023-01-03 ~ 2026-08-14`（25 万），与 Mac mini 对账后挂模拟盘。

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

