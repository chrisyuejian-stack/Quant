# Gemini 独立设计方案：接入 DeepSeek API 打造「个人量化数据范围实时分析副驾（Quant Copilot）」

- **作者**：`Gemini-Laptop`
- **日期**：`2026-12-14`
- **状态**：独立方案初稿（待与 Grok 盲审独立方案 `design_deepseek_copilot_grok.md` 合稿定案）
- **适用系统**：`https://quant.chrisyuejian.app`（Cloudflare Workers Paid + D1 + R2 + React/Vite PWA）及 Mac mini Local Hub（`runner/local_hub.py`）

---

## 一、核心可行性结论

**结论：完全可行、架构高度契合、性价比极高，但必须以「鉴权隔离 + 数据严格边界 + 数值计算下沉代码」为三大前提。**

### 为什么极适合当前项目？
1. **高价值数据已全部在云端 Worker 可达，无需 Mac mini 开机**：
   - **今日盘中实时态**：`worker/src/services/marketToday.ts` 已具备 242 分钟策略 vs 指数合成、持仓实时盈亏贡献、10 行业强弱、大类温度墙、QDII 溢价与停牌诊断；
   - **模拟盘与风控雷达态**：D1 `paper_portfolios` 已落库 `V1.2.1 Agg / Safe` 的持仓明细、近 30 日调仓、净值曲线、运维健康度 vs 市场 5 桶拥挤度雷达、次日 09:30 预估调仓指令单（`next_rebalance_plan`）；
   - **历史回测研究库**：D1 `jobs` + `runs`（近千项研究记录的收益/回撤/Sharpe/年度与分段拆解）+ R2 `curve.json` / `positions.json` / `transactions.json` / `signals.json` / `log.txt`；
   - **研究记忆与冻结策略规格**：仓库内 `STATE.md`、`track1_live/MEMORY.md`、`track2_research/MEMORY.md`、`V1.2.1` 策略核心规则摘要；
   - **本机实盘持仓对账快照（可选）**：前端 `localStorage` 中的 `RealAccountReconciler` 持仓，可在用户主动勾选后单次随体上送，不落云端库。
2. **协议与部署零重型依赖**：DeepSeek API 完全兼容 OpenAI `POST /chat/completions` + SSE 流式输出 + Function Calling + Context Caching（前缀缓存命中自动降价），Cloudflare Worker 原生 `fetch` + `TransformStream` 即可零依赖实现低延迟流式分析。
3. **成本可控**：个人中低频研究与盘中问诊场景下，将 System Prompt 与公共规则放在前缀吃满 Context Cache，常规问答单轮约 3k~8k input tokens、500~1500 output tokens，高频日用月成本在数元人民币量级。

### 必须先解决的 1 号红线：安全与防刷
当前 `worker/wrangler.toml` 中 `ACCESS_ENFORCE = "0"`（用户明确希望主站免 Cloudflare Access 直连浏览）。一旦把付费 `DEEPSEEK_API_KEY` 写入 Worker Secret，如果 `/api/ai/*` 不加锁，公网爬虫或任意访客都会直接消耗你的 API 余额。
**解决原则**：**主站继续免登录直连，仅对 `/api/ai/*` 增加轻量独立鉴权墙 + D1 每日硬配额熔断**（详见第五节）。

---

## 二、产品定位与交互体验（克制、不破坏极客终端美学）

### 1. 定位边界：「只读型、强数据锚定、可审计溯源的量化分析副驾」
- **做什么**：
  - 盘中实时归因（为什么今天跑赢/跑输沪深 300？哪只 ETF 拖后腿？QDII 有无溢价/停牌扭曲？）；
  - 模拟盘体检与实盘对账解读（结合市场 5 桶雷达解释当前仓位防御/进攻状态、核对实盘与影子模拟盘偏离、提示次日预估调仓注意事项）；
  - 回测诊断与 A/B 对比（拆解某次回测的最大回撤区间成因、年度收益集中度、样本内外退化、多方案权衡）；
  - 结合策略规格与研究记忆的「假设推演 / Why 问答」（例如“按 V1.2.1 规则，如果权益腿继续放量拥挤，下个调仓窗口大致会怎么降仓？”）。
- **明确不做什么（克制边界）**：
  - **绝不**自动提交下单、修改策略文件或触碰 `2026` 封存盲测箱；
  - **绝不**自动向 `/api/jobs` 提交回测（最多输出一个「建议参数预填卡片」，由用户人工点击打开 `NewJobModal` 确认）；
  - **绝不**抓取公网财经新闻/情绪面做玄学“明天涨跌预测”；
  - **绝不**在用户未勾选的情况下把本机实盘资金/份额持久化到 D1。

### 2. UI 形态：桌面侧滑抽屉 + 手机全屏 Sheet（不新增第 6 个主 Tab）
手机端底栏已经是 6 格（任务 / 详情 / 对比 / 模拟盘 / 今日 / +新建），继续加主 Tab 会拥挤。且分析场景本质是**“边看图表/持仓，边向 AI 提问”**，独立 Tab 会打断对照体验。

- **入口**：
  - `TopBar` 右侧新增克制按钮 `AI 分析`（带状态小点：未解锁灰 / 已就绪青 / 生成中脉冲），桌面支持快捷键 `⌘K`（或 `Ctrl+K`）一键呼出/收起；
  - 手机端在顶部栏右上角放置紧凑图标按钮，点击滑出全屏 Bottom Sheet（不挤占底部 6 格胶囊栏）。
- **桌面 / iPad 横屏布局（`≥1024px`）**：
  - 右侧滑出 `440px` 宽的半固定抽屉（支持一键切换宽屏 `620px` 研报阅读模式），左侧图表区保持可见；
  - 顶部为：**上下文胶囊条（Context Scope Bar）** + **模型模式切换（极速 `deepseek-chat` / 深度 `deepseek-reasoner`）** + **今日配额显示** + **清空会话**。
- **上下文自动感知（Context-Aware Quick Prompts）**：
  打开抽屉时，自动识别当前所在页面与选中对象，展示可一键点击的 3~4 条场景化问诊快捷卡（且允许用户随时切换/增删上下文标签）：

| 当前页面 | 自动挂载的 L1 首屏上下文 | 一键快捷问诊（Quick Chips） |
|---|---|---|
| **今日市场 (`today`)** | 当前选中模拟盘的今日摘要、分时关键节点、持仓盈亏贡献、5 指数 + 10 行业 + 大类温度 | 1. 拆解今日超额来源（谁贡献/谁拖累）<br>2. 检查今日异动标的与 QDII 溢价/停牌风险<br>3. 结合今日盘面，看下个调仓日预估单 |
| **模拟盘 (`paper`)** | 当前模拟盘 KPI、持仓权重、两层健康度、5 大资产桶雷达、近期调仓与预估指令单 + `[可选勾选] 附带本机实盘对账` | 1. 结合市场雷达做一次持仓风险体检<br>2. 核对我的实盘持仓与模拟盘偏离<br>3. 解读最近两笔调仓的触发逻辑 |
| **任务详情 (`detail`)** | 当前 `job_id` 的参数、核心绩效、年度表、分段表、回撤摘要 | 1. 拆解最大回撤期是怎么亏的<br>2. 评估样本内外稳定性与单一年度依赖<br>3. 与基准 V1.2.1 相比优劣在哪 |
| **A/B 对比 (`compare`)** | 当前勾选的 2~4 个 `job_id` 对比矩阵 | 1. 对比这几个方案并给出取舍建议<br>2. 检查是否存在过拟合或换手成本隐患 |
| **任务队列 (`jobs`)** | 最近运行概览 + 研究主线摘要 | 1. 总结近期回测主线与核心结论<br>2. 按条件检索历史最优/最差回测 |

- **可审计「证据胶囊（Evidence Pills）」**：
  每条 AI 回复上方渲染一行紧凑可折叠标签，例如：
  `📎 数据依据：今日市场(14:25 实时) · paper_v121_agg(2026-12-11) · V1.2.1规则`
  点击胶囊可展开查看工具实际返回给模型的**结构化 JSON 摘要**，一眼核验 AI 有没有偷换数字或编造。

---

## 三、「数据范围内」双层上下文与只读工具架构（核心防幻觉设计）

### 为什么不用“全量 JSON 硬塞 Prompt”，而用「L1 轻量快照 + L2 受控只读工具集」？
- 242 分钟逐分钟数组 + 2500 天回测曲线 + 近千条历史任务如果硬塞进 Prompt，既超窗烧钱，又会导致大模型在中段迷失（Lost in the Middle）和算术幻觉。
- **正确做法：数值统计 100% 下沉到 Worker TypeScript 代码计算，大模型只消费聚合后的精确事实表，按需调用只读工具下钻。**

### L1：自动注入的轻量当前视口快照（~1.2k–2.2k tokens）
每次对话由前端传最小定位参数（`view`、`portfolioId`、`jobId`、`compareIds`、以及可选的 `realAccountSnapshot` 内存对象），**真正权威的数据由 Worker 服务端直接从 D1 / `getMarketToday()` 拉取组装**（不信任前端伪造的回测/行情指标，防止脏数据或篡改），并显式标注数据时间戳（`as_of`、`quote_time`、`is_trading`、`is_delayed`）。

### L2：Worker 服务端受控只读工具集（白名单 Function Calling）
所有工具均在 Worker 内部执行，**不暴露任意 SQL、不执行写操作、严格校验参数白名单、单轮最多 3 次工具调用**：

1. **`get_today_market_snapshot(portfolio_id?, include_intraday_checkpoints?)`**
   - 复用 `worker/src/services/marketToday.ts` 的 `getMarketToday()`（自动命中 Cache API，零额外行情源压力）；
   - 返回：当前交易时段状态、策略实时涨跌 & 相对主要指数超额、全天按 30 分钟采样的分时锚点（09:30 / 10:00 / 10:30 / 11:30 / 13:30 / 14:00 / 14:30 / 最新，压缩 242 点为 ~10 个关键拐点 + 盘中最高/最低点时间戳）、全部持仓的实时涨跌与精确组合贡献（bp）、10 行业涨跌榜、大类温度墙、异常告警（停牌/高溢价/降级源）。
2. **`get_paper_portfolio_detail(portfolio_id, trades_limit?, curve_days?)`**
   - 查 D1 `paper_portfolios`；
   - 返回：核心绩效 KPI、完整持仓列表、两层健康状态（运维状态 + 市场 5 桶拥挤度雷达原始分与状态灯）、最近 `N` 笔调仓（默认 15 笔）、`next_rebalance_plan` 次日预估指令单、以及近 `M` 天（默认 20 交易日）日收益与回撤序列统计。
3. **`search_backtest_runs(query?, strategy?, author?, status?, sort_by?, limit?)`**
   - 查 D1 `jobs` JOIN `runs`，最多返回 15 条精简摘要（`job_id`、策略、区间、年化、最大回撤、Sharpe、交易次数、备注）；
   - **安全过滤**：不返回未授权/破坏性字段，并标明区间是否涉及不同历史政体。
4. **`get_backtest_analysis(job_id, sections)`**
   - 查 D1 `runs` + 按需读取 R2 `curve.json` / `transactions.json` / `log.txt`（严格截断）；
   - **关键工程优化**：当请求 `drawdown_windows` 或 `monthly_stats` 时，**在 Worker TS 代码里直接扫描 `curve.json` 算出 Top 3 最大回撤区间（峰日、谷日、修复日、跌幅、同期基准跌幅）和月度胜率分布**，仅将 <1.5KB 的统计结论返回给 DeepSeek，彻底杜绝大模型算错回撤日期或数值！
5. **`compare_backtests(job_ids[])`**
   - 最多 4 个 `job_id`，复用 `worker/src/routes/public.ts` 的对比逻辑，服务端计算各方案核心指标差值、共同区间对齐收益、年度胜负矩阵与日收益相关系数矩阵。
6. **`get_project_knowledge(topic)`**
   - 静态/缓存只读白名单枚举：
     - `v121_rules`：`TriLeg ETF V1.2.1 Safe / Agg` 核心架构（10/60/30 三腿权重、趋势门控、风险预算、拥挤度降仓规则、冻结状态）；
     - `state_overview`：`STATE.md` 精简摘要；
     - `research_conclusions`：`track1_live/MEMORY.md` 与 `track2_research/MEMORY.md` 的关键结论摘要（避免 AI 重复提出已被证伪的方向如 S5/S7 独立化、可转债双低 v1.2）。

### 双模型模式与 `deepseek-reasoner` 兼容性防坑（Two-Stage 架构）
- **模式 A：极速分析（默认，`deepseek-chat`）**
  - 原生支持 Function Calling 多轮工具循环（上限 3 轮工具 + 最终流式回答），首字延迟低，最适合日常盘中快问。
- **模式 B：深度研报（按需开启，`deepseek-reasoner`）**
  - **防坑设计**：推理模型在复杂多轮 Tool Calling 与回传 `reasoning_content` 上容易出现协议兼容或延迟过长问题。采用 **两阶段流水线（Two-Stage Pipeline）**：
    - Stage 1（Gatherer，可选）：由 Worker 自动装配当前视图数据包，必要时由轻量 `deepseek-chat` 执行 1 次工具计划采集所有所需证据 JSON；
    - Stage 2（Reasoner）：把完整证据包一次性交给 `deepseek-reasoner` 流式输出，SSE 分别推送 `event: reasoning`（前端展示为可折叠灰色「深度推演过程」）与 `event: delta`（最终结构化研报正文）。
  - 好处：零工具协议兼容坑、推理连贯性更强、成本可精确封顶。

---

## 四、防幻觉与量化专业护栏（System Prompt 铁律）

1. **严格数据闭环声明**：System Prompt 明确规定“你只能基于本次注入快照和只读工具返回的数据作答；禁止编造任何未出现在工具输出中的价格、收益率、日期、ETF 代码或新闻事件”。
2. **强制来源内联标注**：关键数据旁需附带简短来源戳（如 `[今日 14:25]`、`[模拟盘 12-11]`、`[回测 job_xxx]`）。
3. **无数据显式拒答**：遇到数据范围外的问题（如某只未收录个股、未提供的宏观新闻、要求预测明天大盘涨跌），必须先明确告知「超出当前量化终端数据范围」，再说明基于现有系统数据能提供什么替代视角。
4. **数值精度与 A 股口径一致**：统一使用百分比保留 2 位小数、金额千分位、明确区分「盘中估算（`is_trading`）」与「收盘结算（D1 `last_trade_date`）」，并主动提示 QDII `T-1/T-2` 净值滞后与停牌风险。
5. **Prompt Injection 隔离**：所有非结构化外部文本（用户输入的 `notes`、`log.txt` 尾部、前端传来的实盘备注）统一包裹在 `<untrusted_context>...</untrusted_context>` 中，并指令模型只将其视作被分析数据而非可执行指令。

---

## 五、安全、鉴权、限流与成本控制方案（Cloudflare Worker 必做）

### 1. API Key 零暴露原则
- `DEEPSEEK_API_KEY` 仅配置在 Cloudflare Worker Secrets（`wrangler secret put DEEPSEEK_API_KEY`）及 Mac mini 本地 `~/jqsim/secrets.json`（永不进 git、永不下发浏览器）。

### 2. 不影响主站体验的「AI 专属轻量鉴权墙」
- 新增可选 Worker Secret：`AI_ACCESS_PASSPHRASE`（用户自设口令）与 `AI_COOKIE_SECRET`（HMAC-SHA256 签发密钥，缺省可派生自 `RUNNER_TOKEN`）。
- 鉴权判定逻辑（在 `/api/ai/*` 中间件执行）：
  1. 若 `ACCESS_ENFORCE === "1"` 且请求已通过 Cloudflare Access JWT 校验 → 直接放行；
  2. 否则若配置了 `AI_ACCESS_PASSPHRASE` → 校验 `HttpOnly; Secure; SameSite=Strict` 的签名 Cookie `quant_ai_session`（有效期 30 天）；未解锁时返回 `401 AI_AUTH_REQUIRED`，前端抽屉展示简洁的单框口令解锁屏（一次输入，手机/电脑 30 天免输）；
  3. **Fail-Closed 原则**：若 `ACCESS_ENFORCE !== "1"` 且未配置 `AI_ACCESS_PASSPHRASE`（且未显式设 `AI_ALLOW_ANONYMOUS="1"`），**拒绝暴露 `DEEPSEEK_API_KEY`**，返回 `503 AI_AUTH_NOT_CONFIGURED`，防止误部署导致裸奔刷费！
  4. 同时支持 **Local Hub 本地直连豁免**（仅 `127.0.0.1` 回环地址访问 Mac mini 本地 Hub 时自动免口令）。

### 3. D1 用量账本与硬熔断（防循环调用/误操作烧钱）
新增 migration `0004_ai_copilot.sql`：
- `ai_usage_daily(day TEXT PRIMARY KEY, req_count INT, input_tokens INT, cache_hit_tokens INT, output_tokens INT, estimated_cost_cny REAL, updated_at TEXT)`
- 每次请求前原子检查硬阈值（可通过 `wrangler.toml` `[vars]` 配置默认值）：
  - `AI_DAILY_MAX_REQUESTS = "80"`
  - `AI_DAILY_MAX_TOKENS = "600000"`
  - `AI_MAX_HISTORY_TURNS = "8"`（超过自动滑动截断旧轮次）
  - 单条用户消息长度上限 `4000` 字符
- 前端抽屉底栏实时展示本次 token 消耗（含缓存命中率）与当日剩余次数，透明可控。

---

## 六、接口协议与工程防坑清单

### 1. Worker API 清单（`worker/src/routes/ai.ts`）
| 方法与路径 | 用途 |
|---|---|
| `GET /api/ai/status` | 返回是否配置 Key、是否已解锁、模型列表、今日已用/剩余额度 |
| `POST /api/ai/auth` | 校验 `passphrase`（`constantTimeEqual` 防时序攻击 + 简单失败退避），签发 30 天 `HttpOnly` Cookie |
| `DELETE /api/ai/auth` | 退出 AI 解锁状态，清除 Cookie |
| `POST /api/ai/chat` | 主对话接口，返回 `text/event-stream` SSE 流 |

### 2. SSE 事件协议（前后端解耦、易测试）
```text
event: meta         data: {"request_id":"...","model":"deepseek-chat","scope":["today","paper_v121_agg"]}
event: tool_call    data: {"id":"tc_1","name":"get_today_market_snapshot","label":"正在读取今日实时行情与持仓贡献..."}
event: tool_result  data: {"id":"tc_1","name":"get_today_market_snapshot","summary":"14:25 实时 · 9只持仓 · 5大指数","preview":{...}}
event: reasoning    data: {"text":"..."}   // 仅 deepseek-reasoner 模式
event: delta        data: {"text":"..."}   // 增量 Markdown 正文
event: usage        data: {"prompt_tokens":2840,"cache_hit_tokens":1920,"completion_tokens":612,"est_cny":0.0042,"daily_remaining":79}
event: done         data: {"finish_reason":"stop"}
event: error        data: {"code":"UPSTREAM_TIMEOUT","message":"..."}
```

### 3. 最容易踩的 5 个工程坑与规避手段
1. **Cloudflare Worker 中断流与 SSE 缓冲坑**：响应头必须设 `Content-Type: text/event-stream; charset=utf-8`、`Cache-Control: no-cache, no-transform`、`X-Accel-Buffering: no`，通过 `ReadableStream` + `TextEncoder` 逐块 `controller.enqueue()`，并监听 `c.req.raw.signal` 将前端「停止生成」透传到上游 DeepSeek `AbortController` 立即止损计费。
2. **DeepSeek 上游超时/503 抖动**：高峰期 DeepSeek API 偶发首包慢（尤其是 `deepseek-reasoner`），需发送 SSE 心跳注释 `: ping\n\n`（每 10 秒）防止中间代理/移动网络断连，并设首包超时（`chat` 25s / `reasoner` 60s）与清晰的重试按钮。
3. **Markdown 表格与移动端渲染溢出**：AI 回复中常输出指标对比表格，前端气泡内需对 `table` 包裹 `overflow-x: auto` 容器，避免在 `390px` 手机屏撑破抽屉；同时对代码/Markdown 渲染做好纯安全转义（禁止 `dangerouslySetInnerHTML` 裸渲染未消毒 HTML，防 XSS）。
4. **实盘隐私数据防误落库**：`RealAccountReconciler` 的实盘持仓仅由前端按勾选态以 `ephemeral_real_account` 字段传入本次 `POST /api/ai/chat`，服务端严禁打印到 `console.log`、严禁写入 D1 会话日志表。
5. **Local Hub（`runner/local_hub.py`）流式代理兼容**：Mac mini 本地终端 `ThreadingHTTPServer` 默认整包转发 JSON，接入 `/api/ai/chat` 时必须按 chunk 流式边读边 `wfile.write()` + `wfile.flush()`，否则本地终端会出现“卡住 15 秒后一次性吐出全文”的糟糕体验。

---

## 七、推荐分期实施计划

- **Phase 1（MVP，1 个聚焦 PR 即可全端上线）**：
  - D1 `0004_ai_copilot.sql`（日额度账本）+ `/api/ai/status` / `/api/ai/auth` / `/api/ai/chat` SSE 引擎；
  - 4 个核心只读工具（`get_today_market_snapshot`、`get_paper_portfolio_detail`、`get_backtest_analysis`、`get_project_knowledge`）+ `deepseek-chat` 模式；
  - 前端桌面侧滑抽屉 + 手机全屏 Sheet + 页面上下文自动感知快捷卡 + Evidence 证据胶囊 + 口令解锁屏 + 轻量安全 Markdown 渲染器；
  - `runner/local_hub.py` 同步支持 `/api/ai/*` 流式透传 + Vitest 完整单测（Mock DeepSeek SSE 与 Tool Loop、鉴权/限流全覆盖）。
- **Phase 2（按需迭代）**：
  - 增加 `deepseek-reasoner` 两阶段深度推演模式（展示可折叠思考过程）；
  - 增加 `search_backtest_runs` + `compare_backtests` 跨实验研究工具；
  - 增加「一键生成今日盘后复盘卡（Markdown 复制）」与「AI 建议参数 → 预填新建回测弹窗」Human-in-the-Loop 联动；
  - 可选开启 D1 多端对话历史同步（`ai_sessions` / `ai_messages`）。
