# Grok 独立设计任务书：「今日市场」实时标签页 + 全站 A 股红涨绿跌统一

> 说明：本提示词用于交由 **Grok（通过 Cursor 调用）** 独立产出设计方案。**故意不附带 Gemini 的方案细节**，请 Grok 自行阅读仓库现有代码后从第一性原理独立设计，并输出至 `docs/web_gui/design_today_market_grok.md`（或直接输出全文），随后由 Gemini 与 Grok 方案综合定稿并立即开工。

---

你是资深全栈量化终端架构师 + UI/UX 设计师，正在参与多 AI 协作的个人量化研究项目 `chrisyuejian-stack/Quant`（部署在 Cloudflare Workers + D1 + R2，域名 `https://quant.chrisyuejian.app`，深色极客金融终端风格）。

**请先执行 `git pull` 并直接阅读现有代码**（不要提前参考 `docs/web_gui/design_today_market_gemini.md`，保持独立视角）：
- 前端入口与导航：`web/src/App.tsx`、`web/src/components/TopBar.tsx`、`web/src/styles/index.css`
- 现有模拟盘与实盘对账/雷达：`web/src/components/PaperView.tsx`、`web/src/components/RealAccountReconciler.tsx`、`web/src/components/MarketRegimeRadar.tsx`
- 后端 Worker 与实时行情代理：`worker/src/routes/public.ts`、`worker/src/services/paper.ts`、`worker/src/services/reference.ts`

## 一、用户核心需求

1. **在「模拟盘」之后新增一级标签页「今日市场」**：
   - 展示**正在运行的模拟盘策略**（当前核心为冻结的纯 ETF 策略 `TriLeg ETF V1.2.1 Agg` 与 `V1.2.1 Safe`）与**市场主要指数**的**当日分钟线与实时数据**；
   - 让用户盘中随时能一眼看到：**今日策略实时表现、持仓实时情况、以及与主要指数的实时对比**；
   - 兼顾桌面端与手机端 PWA 体验，且在盘后/周末打开时也有清晰可用的展示（不能是空白页面）；
   - 用户明确欢迎你提出**额外的高价值产品/可视化/工程建议**。
2. **全站统一 A 股习惯的「红涨绿跌」配色**：
   - 不只是「今日市场」，现有全部页面（`任务队列`、`实时与详情`、`A/B 对比`、`模拟盘` 及所有图表/热力图/明细表）都要统一调整为 A 股习惯的**红涨绿跌**；
   - 注意排查哪些元素属于“系统运维/健康/在线状态”（不应被误改色），给出清晰的色彩规范与防漏改清单。

## 二、请你独立输出的设计方案内容

请将完整方案写入 `docs/web_gui/design_today_market_grok.md`（并可直接在对话中给用户摘要），重点覆盖以下 6 项，力求具体、可落地、挑出别人容易忽略的真坑：

1. **信息架构与 UI 视觉布局**：
   - 给出桌面端与手机端 PWA 的页面线框图与信息层级（从首屏最重要信息往下排）；
   - 明确「今日市场」与「模拟盘」的职责边界，避免功能重复或视觉拥挤。
2. **核心交互与可视化设计**：
   - 「策略实时分时线 vs 主要指数分时线」的图表交互设计（如何合成策略分钟线、时间轴/午休断点处理、多指数对比方式、悬停 Tooltip 信息、是否有更直观的辅助视图如超额曲线/贡献拆解/行业强弱等）；
   - 持仓实时表格与盘中信息密度设计（包括如何与现有 `RealAccountReconciler` 实盘持仓或 `next_rebalance_plan` 联动）。
3. **Cloudflare Worker 实时分钟线数据架构与防坑**：
   - 结合 Cloudflare Workers 的 CPU/子请求限制与国内公网行情源（腾讯/东财/新浪等）的限流特性，设计接口协议、多源容灾、缓存策略、交易时段/盘后复盘判定与前端轮询节流；
   - 明确**不依赖 Mac mini 开机**前提下的精确估值算法与边界情况处理（如：停牌 ETF、QDII 净值滞后/溢价、开盘前 5 分钟缺点、调仓日持仓切换期）。
4. **全站「红涨绿跌」色彩重构规范**：
   - 检查现有 `web/src/styles/index.css` 与各组件/ECharts 图表，给出明确的 CSS Token 拆分方案（涨跌语义 vs 运维健康语义）、暗色背景下的红绿高对比度无障碍色值建议，以及需要逐一检查的文件清单。
5. **额外高价值建议（2~4 条）**：
   - 面向个人中低频 ETF 配置实盘用户，有哪些真正省心、能提升盘中决策质量的小功能值得加上？哪些花哨功能应该克制不做？
6. **最容易踩的 3~5 个工程坑 & 推荐实施拆分**：
   - 列出前后端联调、数据时区、渲染性能（ECharts 频繁刷新卡顿/内存泄漏）等关键风险点及规避手段。

> 完成后请提交并推送（或在对话中直接输出方案文本），我们将把你的独立方案与 Gemini 方案合并定稿，随后立即开工实现并自动部署到 `https://quant.chrisyuejian.app`。
