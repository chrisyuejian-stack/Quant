# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-07 [Gemini-Laptop]

## 当前主导
- **GPT (Codex)**（2026-12-07 完成 A~F 六组审计汇合修复；分支 `codex/engine-fixes-af`，Python 46 passed、Worker 30 passed、Web build 与 tools/check.sh 通过；验收见 `docs/engine_audit/validation_engine_fixes.md`，下一步提 PR 并核对 CI，正式全样本仍待 Mac 真实因子与分钟截面）。上一任：Gemini-Laptop。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/` 与双盲引擎审计 `docs/engine_audit/review_gpt_engine.md`）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设部署于 Cloudflare 的线上回测 GUI（极客深色终端 PWA、实时进度/图表/国内外参考指数对比/任务队列/手动触发，并与 GitHub 双向同步），完成引擎双盲审计汇合修复与真实 `factor` 对账验收后开展 V2.19 单变量 A/B 优化。

## 进行中
- 2026-12-07 [GPT] 已按 `plan_engine_fixes.md` 完成 A~F 实现及回归（未经其他 AI 交叉审阅）；三条红线由测试覆盖，未改运行策略。验收及 factor-only 推断限制见 `docs/engine_audit/validation_engine_fixes.md`。补导正式验收应显式启用严格因子开关；默认 CI 冒烟允许 unity_placeholder 并告警。
- 2026-12-07 [Gemini-Laptop] **全平台可安装 PWA 与移动端（`<= 768px`）全面审计及原生级重构（PR #23 已合入并部署）**：
  - **PWA 全平台落地**：新增 `web/public/manifest.webmanifest`（`standalone`、快捷指令）、`180x180` `apple-touch-icon.png`、`192/512/maskable` 图标、安全区适配（`viewport-fit=cover` + `safe-area-inset`）、严禁缓存 `/api/*` 的 `sw.js`（HTML `Network-First`，静态资产 `Cache-First`），以及 Android/Chrome 一键安装 + iOS Safari 添加到主屏幕图文引导 `PwaInstallBanner.tsx`。
  - **移动端原生级交互与版式重构**：全站触控热区提升至 `38~44px`、表单输入 `16px` 根除 iOS 自动放大；紧凑单行顶栏 + 4 页签毛玻璃胶囊底栏（含实时运行脉冲红点与对比角标）；队列 `2x2` KPI 矩阵 + 3 列指标卡片 + 浮动对比快捷栏；详情页一屏直达 **5 等分胶囊子页签**、单图例防误触滚动图表、**按年分组 `4x3` 月度热力卡片**、**券商风持仓与交割单卡片**；A/B 对比表首列粘性 + 紧凑双列同屏；新建任务重构为 `92dvh` 圆角底部抽屉（Bottom Sheet）。
- 2026-12-07 [GPT & Grok] **双盲独立引擎审计全部完成并汇合（PR #21 `docs/engine_audit/review_gpt_engine.md` + PR #22 `docs/engine_audit/review_grok_engine.md`，均未改 `engine/`）**：
  - **GPT 关键发现**：`P0-01` `engine/backtester.py` 日循环在更新当天 `context.current_dt` 前先创建了 `CurrentDataProxy`，导致第 2 个交易日起 `get_current_data()` 缓存错位到前一日行情；`P0-02` `avoid_future_data` 未对显式日期/仅 `start_date`/基本面/估值做统一可用时点夹逼，且 `mid` 模式引入当日收盘未来信息；`P0-03` 日线 `open` 无法完全复现官方 `10:30` 分钟成交价；另有除权边界、`prepare_data.py` 缺因子/同大小跳过静默退化、平仓盈亏卖出手续费口径、首日回撤基准等 `P1` 项。
  - **Grok 关键发现**：独立验证动态前复权锚在当日 `factor` 公式正确、`float32` 平坦日误差为 `0`（最大环比误差 `5.7e-8`）、`515080` 8 次分红主路径与 32 笔资金不足整单失败及 `511380` T+0 均与聚宽真值一致；同时独立指出 `10:30` 分钟价偏差、`avoid_future_data` 显式日期未夹逼、高股息/`10送1`/停牌 `NaN` 昨收除权边界、平仓盈亏多扣卖费、ST 用当前名及因子搬运链路静默退化 6 项 `P1`。
- 2026-12-07 [Gemini-Laptop] **极客深色终端 UI 重构、图表线条/标注 100% 统一与国内外参考指数叠加（PR #19、#20）**。
- 2026-12-07 [Gemini-Laptop] **方案 A 引擎除权派现与熔断提取修复 + 双盲引擎审计立项（PR #18 `c234f8d`）**。
- 2026-12-07 [Gemini-Laptop] **`docs/web_gui/review_grok_v1.md` 全部 P0/P1 及核心 P2 修复（PR #14 ~ #17）**。

## 进行中的运行（runs）
- 已完成首轮全样本试跑：`2026-12-02_001_v219_reconcile`、`2026-12-07_ff56535996d74a81_gui`（均已推至 `origin/runner-results`）。等待明日 User 在 Mac mini 补充导出真实 `factor` 后重跑对账验收。

## 接下来的队列（按优先级）
1. **[GPT 执行双盲引擎审计汇合修复 + 回归测试]**（交叉核验定稿方案已写入 `docs/engine_audit/plan_engine_fixes.md`）：
   - 由 **GPT (Codex)** 按 `docs/engine_audit/plan_engine_fixes.md` 一次性落地 A~F 共 6 组修复（① **P0-01** 修复 `backtester.py` 日初时钟与 `CurrentDataProxy` 创建顺序错位；② **`avoid_future_data` 时点夹逼**且严格保持 `ref_date=current_dt.date()` 动态前复权锚点不变；③ **公司行动边界加固**（高股息、10送1下沿、缩股守恒、停牌 `NaN` 昨收防护，保留基于 `factor` 的默认路径）；④ **因子导出/搬运 SHA-256 与缓存签名加固**（兼容 CI `tools/check.sh`）；⑤ **平仓盈亏毛价差口径、时点 `is_st`、`FilterExpr` NULL 语义与 `Order.status` 对齐**；⑥ **首日净值回撤基准、对账数量闸门与零成交/持仓 CSV 健壮性**），补齐 `pytest` 回归测试并提 PR 合入 `main`（Mac mini `launchd` 每 30 秒自动热拉取生效）。
2. **[User 明日在 Mac mini 补导真实复权因子 + 对账验收]** 在聚宽研究环境运行 `tools/jq_export/export_factor_supplement.py` 导出真实 `factor`（`px_index_etf_factor.csv.gz` + `px_factor_2022..2026.csv.gz`；视需要一并评估 `10:30` 分钟价补充），放入 Mac mini `~/Documents/jq_upload` 后执行 `bash runner/setup_mac.sh`，随后在 `https://quant.chrisyuejian.app` 一键提交「V2.19 全样本对账」。
3. **[AI / User 研究主线]** 对账验收通过后，按 `docs/experiment_protocol.md` 与 `track1_live/MEMORY.md` 待办队列，在 `https://quant.chrisyuejian.app` 开展 V2.19 单变量分段 A/B 优化（① 确认延迟卡档修复、② 跨腿先卖后买消除 32 笔废单、③ 熔断跟踪漏洞修复、④ 成长腿弱动量门槛）。

## 最近决策
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-07 [Grok] v1 线上 GUI 审查简报见 `docs/web_gui/review_grok_v1.md`（已由 `Gemini-Laptop` 通过 PR #14~#17 全部落地）。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。
