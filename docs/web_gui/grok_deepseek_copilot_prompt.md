# Grok 独立设计任务书：接入 DeepSeek API 打造「个人量化数据范围实时互动分析助手」

> 说明：本提示词用于交由 **Grok（通过 Cursor 调用）** 独立产出设计方案。**请不要提前阅读 `docs/web_gui/design_deepseek_copilot_gemini.md`**，请直接阅读仓库现有代码，从第一性原理独立设计并输出至 `docs/web_gui/design_deepseek_copilot_grok.md`（提交 PR 或直接回复全文），随后由 Gemini 与 Grok 双方案合稿定案并开工实现。

---

你是资深全栈量化终端架构师 + AI Agent 工程专家，正在参与多 AI 协作的个人量化研究项目 `chrisyuejian-stack/Quant`（线上终端 `https://quant.chrisyuejian.app`，技术栈为 Cloudflare Workers Paid + Hono + D1 + R2 + React/Vite/ECharts PWA，同时支持 Mac mini 本地终端 `runner/local_hub.py`）。

**请先执行 `git pull` 并直接阅读以下仓库代码**（**禁止**参考 `docs/web_gui/design_deepseek_copilot_gemini.md`，保持完全独立的盲审视角）：
- Worker 入口、配置与鉴权：`worker/wrangler.toml`、`worker/src/index.ts`、`worker/src/types.ts`、`worker/src/middleware/auth.ts`
- 现有数据接口与服务：`worker/src/routes/public.ts`、`worker/src/services/marketToday.ts`、`worker/src/services/paper.ts`、`worker/migrations/0001_init.sql`、`worker/migrations/0003_paper_trading.sql`
- 前端结构与页面：`web/src/App.tsx`、`web/src/components/TopBar.tsx`、`web/src/components/PaperView.tsx`、`web/src/components/TodayMarketView.tsx`、`web/src/components/RealAccountReconciler.tsx`
- Mac mini 本地工作台：`runner/local_hub.py`
- 项目现状与纪律：`STATE.md`、`AGENTS.md`

## 一、用户核心诉求

用户计划**接入自己的 DeepSeek API**，希望在**自己的量化数据范围内**（模拟盘持仓与净值、今日盘中实时分时与行业/大类行情、历史回测记录与 A/B 对比、实盘持仓对账差异、以及当前策略规则/研究记忆）与 DeepSeek **实时互动做分析**。

同时需注意项目的真实约束：
- 用户是管理**个人自有资金**的中低频 ETF 配置型投资者（当前运行冻结策略 `TriLeg ETF V1.2.1 Agg / Safe`）；
- 主站目前 `ACCESS_ENFORCE = "0"`（免 Cloudflare Access 直连浏览），且需要在电脑、iPad、手机 PWA 以及 Mac mini 本地 Hub 上都好用；
- 不依赖 Mac mini 开机也要能在 Cloudflare 线上随时提问；
- 绝不能破坏策略研究纪律（不能让 AI 乱改冻结策略、不能触碰 2026 封存盲测箱、不能编造不存在的行情或算错收益/回撤数字）。

## 二、请你独立输出的设计方案内容

请将完整方案写入 `docs/web_gui/design_deepseek_copilot_grok.md`（并给用户简明摘要），重点深入分析以下 6 个维度，**特别欢迎挑刺、指出容易忽略的真坑、给出更有想象力但工程克制的方案**：

1. **可行性评估与成本/延迟测算**：
   - 结合 DeepSeek API（`deepseek-chat` / `deepseek-reasoner`、SSE 流式、Function Calling、Context Caching）与 Cloudflare Workers Paid 的运行限制（CPU、子请求数、流式超时、并发），实事求是评估可行性、典型单轮延迟与月成本估算。
2. **「数据范围内」上下文与工具调用架构（防幻觉核心）**：
   - DeepSeek 到底应该通过什么机制读取你的数据？（直接拼 Prompt vs Function Calling / Tool Use vs 预聚合上下文包 vs 混合方案？请给出清晰取舍与具体工具/Schema 设计）；
   - 如何避免大模型面对 242 分钟分时数组、2500 天净值曲线或上千条历史回测时出现“算错数/编造日期/上下文爆炸”？
   - 如何处理 **本机 `localStorage` 实盘对账数据** 的隐私边界，以及 **策略代码/研究文档** 的知识注入？
3. **产品功能与 UI/UX 交互设计（桌面 + iPad + 手机 PWA）**：
   - 应该做成第 6 个独立 Tab、全局右侧抽屉、还是浮窗/内嵌面板？请结合现有 5 Tab + 手机 6 格底栏给出最优交互形态与线框图；
   - 围绕用户真实高频场景（盘中异动归因、模拟盘/实盘体检、回测诊断、A/B 对比、调仓日预演等），设计具体可落地的功能与「数据证据溯源」交互，同时明确哪些花哨功能应该克制不做。
4. **安全与防刷设计（关键红线）**：
   - 当前主站 `ACCESS_ENFORCE = "0"`，接入付费 `DEEPSEEK_API_KEY` 后如何防止公网匿名刷爆额度？请对比可行方案（轻量口令 Cookie / Cloudflare Access / BYOK / 限流配额等），给出最顺手又绝对安全的落地设计；
   - 如何防范 Prompt Injection（例如回测日志/备注里夹杂异常文本）与越权写操作？
5. **Cloudflare Worker + Local Hub（`runner/local_hub.py`）工程实现细节与真坑清单**：
   - 给出 API 路由、SSE 事件格式、`deepseek-reasoner` 与工具调用混用的坑、移动端断连/取消生成止损、前端 Markdown/表格在 `390px` 手机屏的渲染防坑、以及 `local_hub.py` 如何支持流式转发；
   - 列出最容易踩的 4~6 个工程/模型/安全坑及精确规避办法。
6. **分期 MVP 路线图**：
   - 拆出 Phase 1（最小闭环、1~2 个 PR 可上线）与 Phase 2（进阶分析能力），明确验收测试清单。

> 完成后请提交分支并提 PR（或在对话中输出全文），我们将把你的独立方案与 Gemini 方案合并定稿后再正式开发。
