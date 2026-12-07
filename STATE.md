# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-07 [Grok]

## 当前主导
- **Grok**（2026-12-07 完成双盲引擎审计：报告 `docs/engine_audit/review_grok_engine.md`，未改 `engine/` 与导出实现，未读 GPT 报告）。上一任：Gemini-Laptop。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`；待领双盲引擎审计 `docs/engine_audit/task_engine_audit.md` → `review_gpt_engine.md`）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设部署于 Cloudflare 的线上回测 GUI（极客深色终端、实时进度/图表/国内外参考指数对比/任务队列/手动触发，并与 GitHub 双向同步），完成引擎双盲审计与真实 `factor` 对账验收后开展 V2.19 单变量 A/B 优化。

## 进行中
- 2026-12-07 [Grok] **双盲独立引擎审计（文档 PR，不改 `engine/`）**：按 `docs/engine_audit/task_engine_audit.md` 审完数据层、兼容层、日循环除权、对账、4 JSON 产物与 `export_factor_supplement.py` 搬运链路。报告在 `docs/engine_audit/review_grok_engine.md`。十项清单无 P0；P1 为 10:30 价被开盘价代替、`avoid_future_data` 不夹显式日期、除权边界（高股息 / `10送1` 下沿 / NaN 昨收）、平仓盈亏多扣卖出费用、ST 用当前名称、因子文件缺失或同大小覆盖时静默保持 `factor=1`。动态前复权公式、`float32`、`515080` 分红主路径、32 条资金不足整单失败、`511380` T+0、基准与几何超额、持仓 17 列解析已与 `v2.19_*` 核对。`pytest` 9 passed。下一步：与 GPT 报告交叉后一次性改引擎，不在本 PR 里改代码。
- 2026-12-07 [Gemini-Laptop] **极客深色终端 UI 重构、图表线条/标注 100% 统一与国内外参考指数叠加（PR #19）**：
  - **深色极客量化终端主题（`web/src/styles/index.css`、`TopBar.tsx`、`JobsView.tsx`）**：全站切换为深邃黑曜石/碳灰分层面板 + 1px 结构细边框 + `JetBrains Mono` 等宽遥测指标（含 `MAC-MINI // ONLINE · #<sha>` 节点状态胶囊、深色原生滚动条与控件、深色红绿月度热力图）。
  - **彻底根除图表线条与图例/标注颜色不一致 Bug（`web/src/utils/chartTheme.ts`、`ChartLegendBar.tsx`、`JobDetailView.tsx`、`CompareView.tsx`）**：此前 ECharts `series` 仅设置了 `lineStyle.color` 未同步设置顶层 `color` 与 `itemStyle.color`，导致图例圆点与悬浮提示色块掉回 ECharts 默认调色盘；现全站所有图表统一绑定 `color` + `itemStyle.color` + `lineStyle.color`，并在图表上方新增**显式线型图例条**（实线 `━━` / 虚线 `┅┅` / 点线 `┈┈` / 面积 `▂▄` + 精确配色 + 区间终点收益直显），与悬浮暗色十字准星提示框 100% 一致。
  - **新增 14 个国内外核心参考指数叠加（`worker/src/services/reference.ts`、`GET /api/market/reference`、`JobDetailView.tsx`、`CompareView.tsx`）**：回测总览图与 A/B 对比图均支持一键叠加国内指数（沪深300、中证500、中证1000、上证50、上证综指、创业板指、科创50）或国际/港股指数（标普500、纳斯达克100、纳斯达克综指、道琼斯工业、恒生指数、日经225、欧洲斯托克50），Worker 边缘缓存 1 小时，前端按回测首日前一收盘归一化并自动跨中美港节假日对齐。
- 2026-12-07 [Gemini-Laptop] **方案 A 引擎除权派现与熔断提取修复 + 双盲引擎审计立项（PR #18 已合入 `main` `c234f8d`）**：
  - **精准拆解 `-77.67 pp` 对账差异**：2026 年 3 只拆分 ETF（`515880` 1拆3+1拆2 差 `-37,211` 元、`512480` 1拆2 差 `-17,689` 元、`159995` 1拆2 差 `-9,821` 元）合计占 `-64,721` 元；13 次现金分红共 `+4,470.33` 元未入账。
  - **修复 `engine/backtester.py` 现金分红 vs 份额拆分混淆**：新增 `_infer_share_multiplier` 与 `_apply_corporate_action`，纯现金分红保持整手股数不变、派现直入 `available_cash`、开仓均价下调（消除 `float32` `factor` 量化误差，与聚宽官方 `515080.XSHG` 全部 8 次真实分红误差 `0.00` 元）；拆分/送转/组合派现/缩股严格总资产守恒。
  - **修复 `engine/artifacts.py` 熔断提取**：补充匹配 `熔断触发`，V2.19 全样本完整提取 15 次 `breaker_events`。
  - **发布双盲独立引擎审计任务书**：`docs/engine_audit/task_engine_audit.md`。
- 2026-12-07 [Gemini-Laptop] **`docs/web_gui/review_grok_v1.md` 全部 P0/P1 及核心 P2 修复（PR #14 ~ #17 已合入并部署）**。

## 进行中的运行（runs）
- 已完成首轮全样本试跑：`2026-12-02_001_v219_reconcile`、`2026-12-07_ff56535996d74a81_gui`（均已推至 `origin/runner-results`）。等待明日 User 在 Mac mini 补充导出真实 `factor` 后重跑对账验收。

## 接下来的队列（按优先级）
1. **[Grok 报告已交，等 GPT 报告后交叉修复]**：Grok 的双盲报告在 `docs/engine_audit/review_grok_engine.md`（无 P0；P1 见该文件第 2 节）。GPT 仍按任务书写入 `docs/engine_audit/review_gpt_engine.md`。两份都进 `main` 之后，交叉核验再一次性改 `engine/` 并补测试（Mac mini `launchd` 每 30 秒会从 GitHub `main` 热拉取最新 `engine/`）。建议顺序：先做因子文件静默失败（P1-6）和未来函数夹逼（P1-2，夹日期时不要动 `ref_date`），再改除权边界（P1-3）与平仓盈亏口径（P1-4）。10:30 成交价（P1-1）要新的分钟导出，不阻塞前几条。
2. **[User 明日在 Mac mini 补导真实复权因子 + 对账验收]** 在聚宽研究环境运行 `tools/jq_export/export_factor_supplement.py` 导出真实 `factor`（`px_index_etf_factor.csv.gz` + `px_factor_2022..2026.csv.gz`），放入 Mac mini `~/Documents/jq_upload` 后执行 `bash runner/setup_mac.sh`，随后在 `https://quant.chrisyuejian.app` 一键提交「V2.19 全样本对账」，验证收益收敛至聚宽官方 `85.74%`（顶部对账红条消失）。
3. **[AI / User 研究主线]** 对账验收通过后，按 `docs/experiment_protocol.md` 与 `track1_live/MEMORY.md` 待办队列，在 `https://quant.chrisyuejian.app` 开展 V2.19 单变量分段 A/B 优化（① 确认延迟卡档修复、② 跨腿先卖后买消除 32 笔废单、③ 熔断跟踪漏洞修复、④ 成长腿弱动量门槛）。

## 最近决策
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-07 [Grok] v1 线上 GUI 审查简报见 `docs/web_gui/review_grok_v1.md`（已由 `Gemini-Laptop` 通过 PR #14~#17 全部落地）。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。
