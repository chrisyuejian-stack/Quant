# 综合定稿方案：「今日市场」标签页 + 全站 A 股红涨绿跌重构（Gemini × Grok 融合版）

> 综合来源：[`design_today_market_gemini.md`](design_today_market_gemini.md)（PR #167）× [`design_today_market_grok.md`](design_today_market_grok.md)（PR #168）  
> 定稿日期：2026-12-14 | 执行负责：`Gemini-Laptop`

---

## 一、双方案亮点融合决策

| 维度 | 采纳方案 | 理由（取长补短） |
|---|---|---|
| **导航与移动端** | 桌面端 `TopBar` 在「模拟盘」后新增 `#nav-today`（`?view=today`）；手机底部导航由 5 格扩至 6 格（`repeat(6, 1fr)`：队列/详情/对比/模拟盘/今日/新建），`manifest.webmanifest` 增加 `/?view=today` shortcut | 采纳 Grok 实查发现：手机底栏原已占满 5 格，不能挤掉「新建」按钮 |
| **Worker 分时合成接口** | 服务端新增 `GET /api/market/today`，在 Cloudflare Worker 端统一完成持仓对齐、242 分钟合成与停牌检测；前端免下载十几份原始分钟线 | 采纳 Grok 服务端合成架构，手机端 payload 极简且全端单一口径 |
| **上游数据源与避坑** | 主源：腾讯 `day/query`（双域名 `proxy.finance.qq.com` / `web.ifzq.gtimg.cn` 自动切换，一次拿 5 日分钟+`prec` 昨收）+ `qt.gtimg.cn` 单批快照；备源：新浪 1 分钟 K 线；**剔除东财 `push2` 首选依赖** | 采纳 Grok 盘中 curl 实测结论：东财 `push2` 易 302/空，且 **ETF 分钟线为 267 点（含 15:05–15:30 盘后固定价），必须强制截断至 15:00（242 点）** 与指数对齐 |
| **QDII 早盘停牌防误填** | 实测纳指 ETF 等 09:30–10:30 临停期间分钟价=昨收且成交量=0 → **严禁拿 `qt` 今开回填停牌分钟**，按昨收计价并标 `停牌/无成交` | 采纳 Grok 实测防坑，避免早盘虚假跳空 |
| **调仓日持仓切换** | 盘中命中 `meta.next_open_preview.next_trade_date == session_date` 时支持按「预估调仓后持仓」推演（并可切换调仓前口径）；16:45 结算后用 `recent_trades` 当日成交反推真实 `shares_sod` | 采纳 Grok 精确口径，解决开盘调仓与 16:45 结算之间的时间差 |
| **缓存与轮询** | Worker 内采用 **Cache API (`caches.default`) + isolate 内 in-flight 并发合并**（盘中 TTL 20s / 午休与盘后 10m）；前端用 `setTimeout` 非重叠轮询（盘中 20s / 午休 120s / 盘后周末不轮询，后台暂停）；`Asia/Shanghai` 严格北京时间判定 | 采纳 Grok 缓存与防限流工程规范 |
| **可视化内容增强** | 融合 Gemini 视觉亮点 + Grok 克制原则：<br>① 顶部状态条 + **「今日一句话」摘要**（含收盘后 vs `daily_return_pct` 偏差校验）<br>② 策略实时净值抬头卡（`Agg` / `Safe` / 可选叠加本机 `RealAccountReconciler` 实盘）<br>③ 核心分时主图（09:30–15:00 午休分隔线 + 可折叠「相对基准超额 Alpha 副图」，默认 `Agg + Safe + 沪深300 + 中证1000`，`EChartBox` 支持增量合并 `notMerge: false` 防刷新重置 tooltip）<br>④ **五大资产桶当日贡献条** + **个券横向贡献拆解**（点击叠加主图）<br>⑤ **大类宽基指数条 + 10 只主线行业 ETF 强弱条**（行业条全部走**单次 `qt.gtimg.cn` 批量快照，零额外上游 HTTP 请求**，兼顾主题视野与上游零压力）<br>⑥ 持仓实时表（手机端自动卡片化）+ 一行模拟盘指令/对账跳转摘要 | 既满足用户看策略、持仓、大盘与主题强弱的全部诉求，又严格控制上游并发在安全范围内 |
| **全站红涨绿跌重构** | 采纳 Grok 的精确 CSS Token 拆分与 WCAG 高对比度色值：<br>• 涨跌：`--mkt-up: #ff6b7a` / `--mkt-down: #2ebd85`（`.text-up` / `.text-down`）<br>• 状态：`--state-ok: #34d399` / `--state-error: #fb7185`（`.text-ok` / `.text-err` / `.badge-*`）<br>• 买卖：`--trade-buy: var(--mkt-up)` / `--trade-sell: #38bdf8`<br>同步修复 `PaperView.tsx` 现存 `.pos/.neg/.status-*` 未定义导致未着色的隐藏缺陷 | 彻底杜绝系统健康灯/在线状态误反色，全站视觉统一且通过 WCAG AA |

---

## 二、两步 PR 交付计划

1. **PR 1（`feat/global-a-share-red-up-green-down`）**：完成全站 A 股红涨绿跌色彩体系重构（`index.css` Token 拆分 + `chartTheme.ts` + 全站 12 个前端组件 + 修复 `PaperView`/`RealAccountReconciler` 未定义类 + `npm run build` 校验）。
2. **PR 2（`feat/today-market-live-tab`）**：落地 Worker `GET /api/market/today`（含单测）+ 前端 `TodayMarketView` + `EChartBox` 增量合并更新 + 导航与手机 6 格底栏 + PWA shortcut + 更新 `STATE.md`。
