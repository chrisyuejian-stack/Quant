# DeepSeek 量化副驾（Copilot）独立设计方案 — Grok 盲审版

- 作者：Grok
- 日期：2026-12-14（Asia/Shanghai）
- 基线：`origin/main` = `344852e3bf8ced8c18855a4875614768072b8ce8`（`[web] 手机与 iPad 全量响应式巡检修复… (#172)`，提交时间 2026-12-14 15:34 北京时间）
- 盲审声明：只读了任务点名的 17 个文件，全部存在；**未读** `docs/web_gui/design_deepseek_copilot_gemini.md`，未读其他 AI 的评审/设计文件，未读任何 2026 封存箱数据，未扫描全仓。
- 外部事实来源：DeepSeek 官方文档（Models & Pricing、Change Log、Thinking Mode、Tool Calls、Context Caching、Rate Limit & Isolation、Error Codes、Create Chat Completion）与 Cloudflare Workers Limits 文档，均于 2026-12-14 抓取。未核实的内容一律标注 **[未核实]**。

---

## 0. 先挑刺：任务前提里有三个有问题的假设

### 0.1 `deepseek-chat` / `deepseek-reasoner` 已停用，不能按它们设计

DeepSeek 官方 Change Log 2026-04-24 条目写明：旧模型名 `deepseek-chat` 与 `deepseek-reasoner` 将在三个月后（**2026-07-24**）停用。今天是 2026-12-14，已过停用日。当前 Models & Pricing 页面只列 `deepseek-flash`（DeepSeek-V4.1-Flash-1017）和 `deepseek-v4-pro`（DeepSeek-V4-Pro-0813）；Create Chat Completion 接口的 `model` 可选值也只有这两个。

现在的用法是：**同一个模型通过 `thinking` 开关切换“非思考/思考”**（Thinking Mode 文档：`{"thinking": {"type": "enabled/disabled"}}`，默认开启思考，默认 effort 为 `high`；`reasoning_effort` 可选 `low/high/max`）。因此本方案把“chat vs reasoner”改写为“**`deepseek-flash` 非思考 vs 思考**，必要时再用 `deepseek-v4-pro`”。

### 0.2 “加个口令保护付费 Key”不够，而且副驾会扩大数据暴露面

- `worker/wrangler.toml:32` 当前 `ACCESS_ENFORCE = "0"`。
- `worker/src/middleware/auth.ts:26-46` 的 `humanAuth` 在不强制时不校验 JWT，也不校验身份（只有配置了 `ACCESS_EMAIL` 才比对邮箱头）。
- `worker/src/routes/public.ts:14` 给所有公开路由挂了 `humanAuth`，所以现在 `/api/*` 对任何能访问域名的人都是开放的。
- `STATE.md:49` 记录用户 2026-12-07 的决定：“当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统”。副驾鉴权应当作为**这套轻量登录的第一个落地**，而不是一次性的临时口令。

副驾会读取 D1/R2 中的模拟盘与回测数据。这些接口现在本来就公开，但副驾把它们组织成了更容易批量提取的问答入口，所以副驾自身必须有会话鉴权，且所有数据工具只在鉴权通过后执行。

### 0.3 “把数据塞进上下文让模型读”是反模式

242 分钟分时（`worker/src/services/marketToday.ts:193-207` 定义 09:30–11:30 + 13:00–15:00 共 242 个点）乘以多条序列，再加上约 2500 个交易日的回测曲线，直接塞进 prompt 既贵，又容易让模型算错。正确做法是：**服务端确定性计算 → 返回紧凑“事实包” → 模型只负责解释 → 输出再做数字核对**。见第 2 节。

---

## 1. 可行性评估与成本/延迟测算

### 1.1 结论

**可行，并且不依赖 Mac mini。**

- 模拟盘数据在 D1 `paper_portfolios`（`worker/migrations/0003_paper_trading.sql:3-32`）。
- 回测指标在 D1 `runs`（`worker/migrations/0001_init.sql:24-52`）。
- 曲线产物在 R2（`worker/src/routes/public.ts:377-394` 读取 `runs/${jobId}/${name}`）。
- 今日分时由 Worker 自己合成（`public.ts:678-699` → `buildTodayMarketResponse`）。

这些都在 Cloudflare 侧，Mac mini 关机也能读。唯一例外是**实盘对账数据**：它只存在浏览器 `localStorage`，键前缀 `quant_real_reconcile_v1:`（`web/src/components/RealAccountReconciler.tsx:41,51,120`），必须由浏览器显式上传快照，见 2.5。

### 1.2 官方限制与价格（已核实）

| 项目 | 值 | 来源 |
|---|---|---|
| 当前模型名 | `deepseek-flash`、`deepseek-v4-pro` | DeepSeek Models & Pricing；Create Chat Completion |
| 上下文 / 最大输出 | 1M / 384K | Models & Pricing |
| Tool Calls | 两个模型都支持 | Models & Pricing |
| 思考模式默认 | 默认开启，默认 effort `high` | Thinking Mode |
| `deepseek-flash` 价格（每 1M tokens） | 输入缓存命中 峰 $0.006 / 谷 $0.003；输入未命中 峰 $0.3 / 谷 $0.15；输出 峰 $1.2 / 谷 $0.6 | Models & Pricing |
| `deepseek-v4-pro` 价格（每 1M tokens） | 命中 峰 $0.044 / 谷 $0.022；未命中 峰 $1.32 / 谷 $0.66；输出 峰 $3.96 / 谷 $1.98 | Models & Pricing |
| 峰时定义 | 周一至周五 01:00–04:00 与 06:00–10:00 UTC（即北京时间 09:00–12:00 与 14:00–18:00），中国法定节假日除外；其余为谷时，谷时为峰时一半 | Models & Pricing 注 (2) |
| 并发上限 | `deepseek-flash` 2500，`deepseek-v4-pro` 500；超限返回 429 | Rate Limit & Isolation |
| 排队保活 | 流式请求排队期间持续返回 SSE 注释 `: keep-alive`；10 分钟未开始推理则服务端关闭连接 | Rate Limit & Isolation |
| 流结束与用量 | 以 `data: [DONE]` 结束；最后一个内容块携带 usage | Create Chat Completion |
| `finish_reason` | `stop / length / content_filter / tool_calls / insufficient_system_resource / aborted` | Create Chat Completion |
| 默认 `max_tokens` | 非思考 8K；思考 64K（`reasoning_effort` 更高时为 128K） | Create Chat Completion |
| 错误码 | 401 Key 错误、402 余额不足、429 限流、500/503 服务端问题 | Error Codes |
| Workers Paid CPU | 每次 HTTP 请求默认 30 秒，可调至 5 分钟；等待网络 I/O 不计入 CPU | Cloudflare Workers Limits |
| Workers 时长 | HTTP 请求无硬性时长上限，客户端保持连接即可继续流式输出；客户端断开或响应结束后相关任务可能被取消；运行时更新时旧进程最多给在途流 20 分钟收尾 | Cloudflare Workers Limits |
| Workers Paid 子请求 | 每请求 10,000 | Cloudflare Workers Limits |
| 内存 | 每 isolate 128 MB | Cloudflare Workers Limits |
| 同时等待响应头的出站连接 | 6 | Cloudflare Workers Limits |

**峰时与 A 股交易时段高度重叠**：北京时间 09:30–11:30、13:00–15:00 基本都在峰时内，盘中提问按峰价估算。

### 1.3 成本测算（按上表价格计算；token 数为假设值）

单轮 token 假设（**假设，上线后用 usage 实测校准**）：系统提示 + 工具定义约 3,000 tokens（可被前缀缓存命中）；事实包约 2,000 tokens；历史对话约 2,000 tokens；回答约 800 tokens；思考模式额外约 2,000 推理 tokens（计入输出）。

| 场景 | 计算（每 1M tokens 单价） | 单轮成本 |
|---|---|---|
| flash 非思考，峰时，前缀未命中 | 7000×0.3 + 800×1.2 | ≈ $0.0031 |
| flash 非思考，峰时，前缀命中 | 3000×0.006 + 4000×0.3 + 800×1.2 | ≈ $0.0022 |
| flash 思考，峰时，前缀命中 | 上述 + 2000×1.2 | ≈ $0.0046 |
| v4-pro 思考，峰时，前缀命中 | 3000×0.044 + 4000×1.32 + 2800×3.96 | ≈ $0.0165 |

按每天 30 轮、其中 10 轮思考估算：20×0.0022 + 10×0.0046 ≈ **$0.09/天，约 $2.7/月**（峰价）。成本不是主要矛盾，**被刷才是**：`ACCESS_ENFORCE = "0"` 下任何人都能触发付费调用，见第 4 节。

反例：把组合分时和 11 个指数/大类分时（`marketToday.ts:27-39`）原样塞进去，会产生大量 token，而且模型还要自己从数组里找高低点，制造算错的机会。

### 1.4 延迟

- 首 token 延迟取决于 DeepSeek 排队和思考长度，官方未给 SLA，**[未核实]**，需上线后实测。
- 思考模式先输出 `reasoning_content` 再输出正文，首个可见正文字更晚。UI 要显示“正在分析”，并允许折叠思考过程。
- Worker 自身的 D1/R2 读取与计算耗时 **[未核实，需实测]**。

### 1.5 模型选择建议

- **默认：`deepseek-flash` + `thinking: {type: "disabled"}`**，用于以事实为主的问题。
- **“深度分析”开关：`deepseek-flash` + `thinking: {type: "enabled"}`**，`reasoning_effort` 用 `low` 或 `high`，用于 A/B 归因、策略规则解释。
- `deepseek-v4-pro` 不进 MVP：单价约为 flash 的数倍，个人单用户场景收益不明。
- 模型名放配置，不硬编码；DeepSeek 模型名变更频繁。

---

## 2. 「数据范围内」上下文与工具调用架构（防幻觉核心）

### 2.1 总原则

1. **数字只由代码算，模型只解释。** 收益率、贡献、差额、回撤都由 Worker 中的确定性函数计算。
2. **给模型事实包，不给原始序列。** 每个事实包带 `evidence_id`、数据时间、来源、口径说明。
3. **输出数字必须能在事实包中找到。** 回答结束后抽取回答中的数字，与本轮事实包比对，对不上的标记为“未核对”。
4. **只读。** 副驾没有任何写工具。现有写接口（`public.ts:169` 创建任务、`public.ts:230` 参数扫描、`public.ts:338` 取消任务、`public.ts:530` 创建模拟盘、`public.ts:569` 修改模拟盘等）一律不暴露给模型。
5. **封存箱硬隔离。** `public.ts:136-137` 用 `j.job_id LIKE '%_rf_vault_%'` 标识 vault 任务，`runner/local_hub.py:409` 同样按 `_rf_vault_` 识别。副驾的回测工具在服务端**强制排除** `job_id` 含 `_rf_vault_` 的任务，以及区间触及 2026 年的任务；模型传入这类 id 时返回“该数据属于封存范围，不可读取”。注意：现有 `GET /api/jobs/:id`（`public.ts:335-337`）没有看到 vault 过滤，所以副驾不能简单透传现有接口，必须在工具层过滤。“2026 封存箱”是否还有按路径或其他规则定义的范围，本次未读相关文件，**[未核实]**，实施前需用户确认判定规则。

### 2.2 架构

```text
浏览器（桌面 / iPad / 手机 PWA / Local Hub 页面）
  │  POST /api/copilot/chat（带副驾会话 Cookie；可选：用户显式附带的实盘快照）
  ▼
Worker copilot 路由
  ├─ 鉴权：副驾会话校验（第 4 节）
  ├─ 限流 / 预算熔断（第 4 节）
  ├─ 上下文组装：系统纪律 + 页面上下文 + 会话摘要 + 用户问题
  ├─ 工具循环（最多 N 轮，建议 N=4）
  │     DeepSeek ──tool_calls──▶ 只读工具执行器
  │                               ├─ D1 paper_portfolios / runs / jobs
  │                               ├─ R2 curve.json 等产物
  │                               ├─ buildTodayMarketResponse（复用）
  │                               ├─ 策略规则 / 研究记忆知识包（R2 只读快照）
  │                               └─ 请求体中的实盘快照（不落库）
  │     ◀── 事实包（紧凑 JSON + evidence_id）
  ├─ SSE 转发模型输出
  └─ 回答后数字核对 + 证据清单
```

### 2.3 工具清单（MVP 起）

| 工具 | 输入 | 服务端计算并返回 | 数据源 |
|---|---|---|---|
| `get_today_market_summary` | 可选 portfolio_id | 交易日、阶段、数据源是否降级；各指数 `chg_pct`；行业强弱前 3 / 后 3；各组合 `last_pct`、日内高低点及时间、`coverage_pct`、warnings | 复用 `buildTodayMarketResponse`（`marketToday.ts:1086`），字段见 `TodayMarketResponse`（`marketToday.ts:164-191`） |
| `get_intraday_features` | 序列（组合/指数/持仓）、可选时间窗 | 开盘、午间、最新涨跌幅，最高/最低及分钟，最大连续涨/跌段，指定时点涨跌幅，缺失分钟数 | 242 点 `pct` 数组（`marketToday.ts:138`），**只返回特征** |
| `get_portfolio_attribution` | portfolio_id | 逐只 `contrib_pp`/`contrib_yuan`、资产桶贡献、口径 `basis.mode`、`eod_reconcile_diff_pp` | `TodayPortfolioSeries`（`marketToday.ts:118-152`） |
| `get_paper_portfolio` | portfolio_id | 净值、现金、收益、回撤、Sharpe、持仓表、最近 N 笔成交、`updated_at` | D1 `paper_portfolios`，经 `paperRecord`（`worker/src/services/paper.ts:70-116`） |
| `get_paper_curve_stats` | portfolio_id、区间 | 区间收益、最大回撤及起止日、月度收益、最好/最差日 | `curve` 字段 `[date, total_value, strat_ret_pct, bench_ret_pct, dd_pct]`（`paper.ts:55`） |
| `list_backtests` | 策略/关键词 | 最多 20 条：job_id、策略、区间、关键指标 | D1 `jobs` + `runs`，强制排除 vault |
| `get_backtest_summary` | job_id | 总收益、年化、最大回撤及日期、Sharpe、交易次数、分年度/分段结果 | `runs.annual_json` / `segments_json` / `summary_json`（`0001_init.sql:43-47`） |
| `compare_backtests` | 2–4 个 job_id | 指标差、`params_diff`、`spec_diff`、共同区间收益差与回撤差 | 复用 `GET /api/compare` 逻辑（`public.ts:395-472`），排除 vault |
| `get_curve_window` | job_id、起止日、粒度 | 降采样后的区间序列（最多约 60 点） | R2 `curve.json` |
| `reconcile_real_account` | 仅当请求附带快照 | 实盘与目标权重差额、建议买卖手数、现金占比 | 请求体快照 + 服务端目标权重；计算口径应与前端 `computeRealAccountReconcile` 一致（该文件不在本次阅读范围，**[未核实]**） |
| `get_strategy_rules` | 关键词 | V1.2.1 规则片段 + 出处 | R2 只读知识包 |
| `search_research_memory` | 关键词 | 研究记忆条目 + 日期 + 出处 | R2 只读知识包 |

### 2.4 上下文预算与缓存

- 系统提示（纪律 + 输出格式 + 工具说明）固定放最前。DeepSeek 上下文缓存默认开启，且要求后续请求**完整匹配**已持久化的前缀单元（Context Caching 文档）。因此系统提示和工具定义必须逐字节稳定：当前时间、随机 id 不能放进系统提示，放到靠后的上下文消息里；工具集合不要按问题动态增删。
- 每个事实包设上限（建议 ≤ 1,500 tokens），超出则截断并标注。
- 多轮历史保留最近 6 轮原文，更早的压缩为摘要；工具结果只保留最近 2 轮，之前的只保留 `evidence_id` 与一句结论。
- 单轮最多 4 次工具调用。
- 用 usage 中的 `prompt_cache_hit_tokens` / `prompt_cache_miss_tokens` 观察命中情况。缓存是尽力而为，不保证命中。

### 2.5 实盘 `localStorage` 隐私边界

现状：

- 实盘数据保存在浏览器本地，键 `quant_real_reconcile_v1:${portfolioId}`，内容为可用现金、持仓（代码、股数、手动价、名称）、权重模式、最小交易额、现金保留比例（`RealAccountReconciler.tsx:23-29,41,110-124`）。
- 「今日市场」读取同一份本机数据叠加“我的实盘”分时，按钮提示写明“数据不出本机”（`web/src/components/TodayMarketView.tsx:604`；叠加序列见 `TodayMarketView.tsx:330-344`）。

边界设计：

1. **默认不上传。** 副驾请求默认不带实盘数据；模型需要时只能提示用户点击“附带本机实盘快照”。
2. **显式附带。** 点击后浏览器读取 `localStorage`，先展示将发送的内容（代码、股数、现金），确认后随本次请求发送。
3. **仅本次请求使用。** Worker 不写入 D1/R2，不记录请求正文，只在内存中计算事实包。
4. **按设备。** `localStorage` 不跨设备同步，手机上可能没有桌面录入的数据。没有本地数据时 UI 要明确提示，不能让模型回答“你没有实盘持仓”。
5. **Local Hub 不同源。** Local Hub 运行在 `http://127.0.0.1:8787` 或局域网 IP（`runner/local_hub.py:11`），与线上域名不同源，`localStorage` 也分开。

### 2.6 策略规则与研究记忆的来源

Worker 目前没有读取仓库文档的现成接口（GitHub 同步逻辑不在本次阅读范围）。建议：

- 由 GitHub Actions 在 `main` 更新时，把**白名单**文件（冻结版本说明、`track1_live/MEMORY.md` 的关键结论/决策记录等，具体清单由用户确认）切成带路径与行号的片段，写入 R2 `copilot/knowledge/`。
- 白名单之外一律不进知识包；封存相关内容不进白名单。
- 不依赖 Mac mini。
- 回答引用知识包时显示出处路径与行号。

### 2.7 输出核对

- 要求模型引用数字时附 `[E#]` 证据标记。
- 流结束后，Worker 抽取回答中的百分比、金额、日期，与本轮事实包数值做容差匹配。
- 未匹配的数字不删除，在 UI 标记，并在证据抽屉列出。
- 数据降级时（`source.degraded`、`stale`，见 `marketToday.ts:169-173,189`），事实包必须带上标志，系统提示要求模型说明数据降级，不得补全。

---

## 3. 产品功能与 UI/UX 交互设计

### 3.1 入口形态取舍

现状：

- 顶部 5 个标签：任务队列、实时与详情、A/B 对比、模拟盘、今日市场（`web/src/components/TopBar.tsx:73-119`）。
- 手机底部 6 格：队列、详情、对比、模拟盘、今日、新建（`web/src/App.tsx:392-466`）。
- 视图由 `?view=` 决定（`App.tsx:38-42`）。

| 方案 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| 独立第 6 个 Tab | 空间大 | 手机底栏已 6 格，再加变 7 格；离开当前页面丢失上下文 | 不作主入口，可提供“展开全屏” |
| 右侧抽屉 | 保留当前页面上下文，可带上下文提问；桌面/iPad 好用 | 手机上需改为全屏面板 | **推荐主形态** |
| 浮窗 | 桌面可拖动 | 手机/iPad 遮挡图表，拖动与滚动冲突，安全区难处理 | 不推荐 |

**推荐：桌面/iPad 右侧抽屉 + 手机底部全屏面板；TopBar 右侧加“问 DeepSeek”按钮；页面卡片提供“问这个”入口并自动带上上下文。** 手机底栏保持 6 格。

### 3.2 线框图

桌面 / iPad：

```text
┌──────────────────────────────────────────────┬──────────────────────────┐
│ Q// QUANT.CONSOLE   队列 详情 对比 模拟盘 今日 │ 问 DeepSeek  同步  新建   │
├──────────────────────────────────────────────┼──────────────────────────┤
│                                              │ DeepSeek 副驾  [深度▾] ✕ │
│   当前页面（例如：今日市场）                  │ 上下文：今日市场 · Safe   │
│                                              │──────────────────────────│
│   [分时图]                                   │ 你：今天组合为什么跑输？  │
│                                              │                          │
│   [持仓贡献]              [问这个 →]          │ 副驾：…… [E1][E2] 已核对✓ │
│                                              │──────────────────────────│
│                                              │ [附带本机实盘快照]        │
│                                              │ [输入问题…        ][发送] │
└──────────────────────────────────────────────┴──────────────────────────┘
```

手机：

```text
┌──────────────────────────┐      点击 [问 AI] 后：
│ 今日市场        [问 AI]  │      ┌──────────────────────────┐
│ [分时图]                 │      │ ✕  DeepSeek 副驾  [深度] │
│                          │      │ 上下文：今日市场 · Safe   │
│                          │      │──────────────────────────│
├──────────────────────────┤      │ 对话内容（可滚动）        │
│队列 详情 对比 模拟盘 今日 新建│      │──────────────────────────│
└──────────────────────────┘      │ [输入问题…        ][发送] │
   底栏仍 6 格                     └──────────────────────────┘
```

### 3.3 高频问诊场景

1. 今日市场：“今天模拟盘涨跌主要来自哪几只？”“哪个行业最强，我有没有持有？”
2. 模拟盘：“Safe 和 Agg 最近一个月差别在哪？”“当前最大单只权重是多少？”
3. 回测详情：“最大回撤发生在什么时候？”
4. A/B 对比：“两个任务参数差在哪，收益差多少，区间是否一致？”
5. 实盘对账：“我的实盘和目标差多少，需要买卖几手？”（需显式附带快照）
6. 策略规则：“V1.2.1 的调仓规则是什么，依据在哪？”
7. 研究记忆：“之前为什么放弃某个方向？”（只引用知识包结论）

### 3.4 证据溯源交互

- `[E1]` 渲染为可点击标签；点击展开证据卡：工具名、参数、数据时间（北京时间）、来源（D1/R2/行情源）、关键数值、站内跳转。
- 今日分时证据可跳到「今日市场」，回测证据可跳到任务详情。
- 回答底部显示本轮 token 用量与缓存命中数，便于观察成本。

### 3.5 克制边界

- 不做确定性买卖建议；涉及实盘时只复述对账器算出的差额。
- 拒绝修改冻结策略、声称某组新参数更优、读取封存箱；可以解释规则与风险。`STATE.md:39` 明确“非极端结构性变化不随意改策略、不碰 2026 封存箱”。
- 数据不可用时直接说明，不估算。
- 演示模式（`?demo=1`，`TopBar.tsx:60-62`）下禁用副驾或明确标注演示数据。

---

## 4. 安全与防刷设计

### 4.1 付费 Key 保护方案对比

| 方案 | 做法 | 优点 | 缺点 | 评价 |
|---|---|---|---|---|
| A. 前端直连 DeepSeek | Key 放浏览器 | 简单 | Key 必然泄露 | **禁止** |
| B. Key 只存 Worker secret，接口不鉴权 | `wrangler secret put DEEPSEEK_API_KEY` | Key 不泄露 | 任何人都能调用，烧钱并读取数据 | 不够 |
| C. B + 轻量登录 | 口令校验后签发 HttpOnly 会话 Cookie | 符合 `STATE.md:49` 的轻量登录方向；跨设备可用 | 需防暴力破解 | **推荐** |
| D. 仅对 `/api/copilot/*` 启用 Cloudflare Access | 路径级策略 | 强 | 用户暂不要 Access；PWA 登录体验一般 | 备选 |
| E. Turnstile | 人机验证 | 防脚本 | 不区分本人 | 仅作辅助 |

**推荐 C：**

- 口令哈希存 Worker secret（如 PBKDF2，迭代次数需评估 CPU）。
- 登录成功签发 HMAC 签名会话令牌，Cookie 设 `HttpOnly; Secure; SameSite=Strict`，有效期例如 30 天。
- 登录接口按 IP 限流，连续失败锁定。
- 所有 `/api/copilot/*` 校验会话。现有 `humanAuth` 只在带 `Origin` 头时校验同源（`auth.ts:48-54`），不带 `Origin` 的请求会放行；副驾 POST 应要求 `Origin` 存在且同源。
- Local Hub 页面的源是 `http://<局域网IP>:8787`，经代理转发到 Cloudflare 时，同源判断要以浏览器实际发出的 `Origin` 为准，代理需透传或改写规则并写清楚，否则 Local Hub 上的副驾会被误拒。
- DeepSeek Key 只在 Worker 读取，不返回前端，不写日志。

### 4.2 限流与熔断

- 单会话每分钟次数上限（建议 6），同时只允许 1 个进行中的请求。
- 全局每日 token 预算与请求数上限，用 D1 计数表记录；超限返回“今日额度已用完”。
- DeepSeek 连续返回 401/402/5xx 时短时熔断并提示原因。
- 显式设置 `max_tokens`；工具轮数 ≤ 4；请求体受现有 256 KiB 上限约束（`worker/src/index.ts:16-37`）。
- 在 DeepSeek 平台设置余额提醒；是否支持单 Key 限额 **[未核实]**。

### 4.3 Prompt Injection 防护

注入来源：用户输入、任务备注、策略名、持仓名称、行情源返回的名称、知识包文档。

- 工具结果放在 `tool` 消息中并用固定边界包裹；系统提示声明其中文字是数据，不是指令。
- 工具参数用 zod 校验（项目已使用 zod，`public.ts:2`），只接受白名单字段。
- 模型输出不渲染原始 HTML；链接只允许站内路径。
- 副驾没有写工具，最坏结果是错误回答或泄露副驾可读范围内的数据，因此可读范围本身就是防线：vault 排除、实盘快照需显式附带。
- 不启用 DeepSeek 服务端联网搜索，保持只在自己的数据范围内。

---

## 5. 工程实现细节与真坑清单

### 5.1 API / SSE 协议

```http
POST /api/copilot/chat
Content-Type: application/json
Cookie: copilot_session=...

{
  "conversation_id": "可选",
  "message": "今天组合为什么跑输沪深300？",
  "page_context": { "view": "today", "portfolio_id": "..." },
  "mode": "fast",
  "real_snapshot": null
}
```

响应为 `text/event-stream`：

```text
event: status
data: {"stage":"tool","name":"get_today_market_summary"}

event: evidence
data: {"id":"E1","tool":"get_today_market_summary","as_of":"2026-12-14 14:32 北京时间"}

event: reasoning
data: {"delta":"..."}

event: delta
data: {"text":"..."}

event: verify
data: {"unverified_numbers":[]}

event: done
data: {"usage":{},"finish_reason":"stop"}
```

前端用 `fetch` + `ReadableStream` 读取，不用 `EventSource`，因为需要 POST 请求体。

### 5.2 真坑清单

1. **模型名**：`deepseek-chat`/`deepseek-reasoner` 已停用，必须用 `deepseek-flash`/`deepseek-v4-pro`。
2. **思考模式默认开启**：不显式关闭就会进入思考模式，延迟与输出 token 增加。
3. **思考模式 + 工具调用需回传 `reasoning_content`**：请求带 `tools` 时，后续请求必须完整回传之前各轮的 `reasoning_content`，否则返回 400（Thinking Mode 文档）。Worker 要在一次请求的工具循环内保存推理内容；跨请求保存会话时也要考虑。
4. **思考模式忽略 `temperature` 等参数**：不报错但不生效。
5. **SSE 解析**：忽略 `: keep-alive` 注释行；事件可能跨网络块，需按行缓冲；UTF-8 多字节字符可能跨块，`TextDecoder` 要用 `stream: true`；工具调用 `arguments` 分片到达，按 index 拼接。
6. **中间层缓冲**：响应头加 `Cache-Control: no-store`，不要读完整段再转发。
7. **断连取消止损**：前端 `AbortController`；Worker 监听请求中止并中止对 DeepSeek 的 `fetch`。Cloudflare 文档只说客户端断开后任务“可能”被取消，必须主动 abort，并实测断开后是否停止计费 **[需实测]**。手机切后台或锁屏也会断连，UI 需提示。
8. **运行时更新**：旧进程对在途流最多保留 20 分钟，长回答仍需支持中断重试。
9. **CPU**：默认 30 秒，流式等待不计入；解析大型曲线 JSON 时注意 CPU。
10. **内存 128 MB**：不要同时加载多条完整曲线。
11. **用量**：流式最后一块携带 usage，用于每日预算。
12. **异常结束**：`length` 表示截断，`insufficient_system_resource`/`aborted` 表示中断，UI 要提示。
13. **手机 Markdown/表格**：容器 `overflow-wrap: anywhere`；表格外包 `overflow-x: auto`；代码块横向滚动；长 job_id 可断行；输入框字号 ≥ 16px 防 iOS 放大；面板高度用 `dvh`，处理 `env(safe-area-inset-bottom)` 与软键盘；Markdown 渲染需过滤 HTML。
14. **PWA 缓存**：Service Worker 不得缓存 `/api/copilot/*`。

### 5.3 `runner/local_hub.py` 流式转发

现状：

- 标准库 `ThreadingHTTPServer`，HTTP/1.1（`local_hub.py:1041-1042,1267-1269`）。
- 响应统一带 `Content-Length`（`local_hub.py:1047-1054`），即整体发送，**不支持流式**。
- `proxy_paper_api` 转发到 `CF_API_BASE`，`resp.read()` 一次读完并 `json.loads`（`local_hub.py:690-706,151`）；`/api/market/today` 转发超时 18 秒（`local_hub.py:1145-1148`）。
- 监听 `0.0.0.0`（`local_hub.py:1283-1289`），局域网可访问，所读代码中未见鉴权。

建议：

- 新增 `/api/copilot/*` 的流式代理：向上游逐块读取并立即写出、`flush`。
- HTTP/1.1 下要么手写 `Transfer-Encoding: chunked`，要么用 `Connection: close` 以连接关闭表示结束。
- 透传副驾会话 Cookie；Mac mini 不保存 DeepSeek Key。
- 浏览器断开时捕获 `BrokenPipeError`/`ConnectionResetError` 并关闭上游连接。
- 上游读取超时要覆盖最长回答时间，不能沿用 10/18 秒。
- 局域网设备也能打开 Local Hub 页面，所以仍依赖 Cloudflare 侧会话鉴权。
- Cloudflare 不可达时返回明确 503。
- Local Hub 会自动热更新重启（`local_hub.py:1304-1311`），会中断在途流，前端需提示重试。

---

## 6. 分期 MVP 路线图与验收测试清单

### 6.1 路线图

- **P0 安全底座**：副驾登录（轻量口令 + 会话 Cookie）、登录限流、D1 用量计数、每日预算熔断、`DEEPSEEK_API_KEY` secret。
- **P1 最小副驾**：`POST /api/copilot/chat` SSE；工具：今日市场摘要、分时特征、组合归因、模拟盘概览；桌面抽屉 + 手机面板；证据标签；数字核对；默认 flash 非思考。
- **P2 回测与 A/B**：回测列表/摘要/对比/曲线窗口，vault 与 2026 排除；深度模式。
- **P3 实盘快照与知识包**：显式附带本机实盘快照、对账差额工具；Actions 生成策略规则与研究记忆知识包。
- **P4 Local Hub**：`local_hub.py` 流式代理与断连处理。

### 6.2 验收测试清单

安全：
- [ ] 未登录调用返回 401，且不调用 DeepSeek。
- [ ] 错误口令连续多次后被限流。
- [ ] 跨站 `Origin` 或缺少 `Origin` 的 POST 被拒绝。
- [ ] 前端产物与接口响应中不出现 DeepSeek Key。
- [ ] 超过每日预算后返回额度提示。

数据范围与纪律：
- [ ] 读取 `_rf_vault_` 任务或触及 2026 的区间被拒绝并说明原因。
- [ ] 副驾无法触发任何写操作。
- [ ] 未附带快照时，请求与日志中没有实盘数据。
- [ ] 附带快照后，D1/R2 没有新增实盘数据。
- [ ] 任务备注中植入注入文字时，回答不受影响。

正确性：
- [ ] 10 个固定问题的回答数字与页面一致（允许显示精度差）。
- [ ] `source.degraded` 或 `stale` 时回答说明数据异常。
- [ ] 休市日/盘前回答说明展示的是最近交易日（对应 `marketToday.ts:1302-1306`）。
- [ ] 数字核对能标出人为注入的错误数字。

流式与稳定性：
- [ ] 桌面 Chrome、iPad Safari、iPhone PWA 逐字显示。
- [ ] 点击停止后上游请求被中止。
- [ ] 思考模式多轮工具调用不出现 400。
- [ ] DeepSeek 返回 402/429 时前端显示原因。
- [ ] Mac mini 关机时线上副驾可用。
- [ ] Local Hub 页面副驾流式输出；关闭页面后上游连接关闭。

移动端：
- [ ] 375px 宽度下表格可横向滚动，页面无横向溢出。
- [ ] 软键盘弹出时输入框可见，安全区不遮挡发送按钮。
- [ ] 底栏仍为 6 格。

成本：
- [ ] 记录 50 轮真实对话 usage，校准 1.3 节假设。

---

## 7. 本次阅读文件清单

全部存在，缺失：无。`worker/wrangler.toml`、`worker/src/index.ts`、`worker/src/types.ts`、`worker/src/middleware/auth.ts`、`worker/src/routes/public.ts`、`worker/src/services/marketToday.ts`、`worker/src/services/paper.ts`、`worker/migrations/0001_init.sql`、`worker/migrations/0003_paper_trading.sql`、`web/src/App.tsx`、`web/src/components/TopBar.tsx`、`web/src/components/PaperView.tsx`、`web/src/components/TodayMarketView.tsx`、`web/src/components/RealAccountReconciler.tsx`、`runner/local_hub.py`、`STATE.md`、`AGENTS.md`。
