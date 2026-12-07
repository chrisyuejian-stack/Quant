# 线上回测 GUI 系统设计方案（Antigravity / Gemini 版）

- **日期**：2026-12-06 | **作者**：Antigravity (Gemini)
- **状态**：草案（待与 Grok 独立设计对比、讨论定稿后，与 GPT 分工实现）
- **核心目标**：部署在 Cloudflare 上，个人随时随地（手机/电脑）查看回测任务队列、实时动态、详细数据与交互图表，并手动创建/参数覆盖触发回测；同时**保持 GitHub 为多 AI 协作的唯一权威事实源**（符合 `AGENTS.md`）。

---

## 1. 设计原则与约束

1. **零家庭网络暴露**：Mac mini 位于家庭 NAT 后，无固定公网 IP，绝不开放端口映射。采用**Mac mini 主动外连（Outbound-Only HTTPS）**推送进度与拉取任务。
2. **不破坏多 AI 协作闭环**：
   - AI（Antigravity / GPT / Claude / Grok）通过 GitHub 仓库（`jobs/<job_id>/spec.json`、`runs/<job_id>/summary.json`、`runs/index.csv`）读写任务与结论。
   - **双向同步**：在 Web GUI 创建的任务，也会同步写入 GitHub `jobs/`；AI 在 GitHub 提交的任务，也会实时出现在 Web GUI 队列里。
3. **重明细放 R2，轻摘要放 GitHub**：
   - 每日净值曲线、每日持仓、逐笔成交、万行日志不进 Git（遵守 `.gitignore`），统一上传到 **Cloudflare R2** 供 GUI 秒开渲染；
   - GitHub `runner-results` 分支继续只保存 `summary.json` / `status.json` / `reconcile.json` / `runs/index.csv`。
4. **Cloudflare 免费额度优先 & 零运维**：全部使用 Cloudflare 原生无服务器栈（Pages/Workers + D1 + R2 + 可选 Durable Objects），月成本 **$0**。
5. **安全最小化护栏**：仓库是公开的，但 GUI 的写操作（建任务/取消任务）和 Mac Runner 上报接口必须鉴权，防止陌生人恶意给 Mac mini 塞任务。

---

## 2. 总体架构与数据流

```mermaid
flowchart LR
  subgraph Client["User 浏览器 (PC / 手机)"]
    UI["Cloudflare Pages / Workers Assets\n(React + Vite + Tailwind + ECharts)"]
  end

  subgraph CF["Cloudflare Edge (全免费层)"]
    Auth["Cloudflare Access\n(Zero Trust 个人邮箱登录)"]
    API["Cloudflare Worker API\n(Hono / TypeScript)"]
    D1["Cloudflare D1 (SQLite)\njobs / runs / live_state / runner_heartbeat"]
    R2["Cloudflare R2 (对象存储)\ncurve.json / positions.json / tx.json / log.txt"]
    DO["Durable Object (可选)\nSSE / WebSocket 实时推流"]
  end

  subgraph GH["GitHub (chrisyuejian-stack/Quant)"]
    Main["main 分支\n策略代码 + jobs/*/spec.json"]
    Res["runner-results 分支\nsummary.json + reconcile.json + runs/index.csv"]
  end

  subgraph Mac["Mac mini (~/jqsim, 无 AI 依赖)"]
    Runner["mac_runner.py (常驻)\n1. 轮询 Worker API + git fetch\n2. 运行 engine.backtester (带进度回调)\n3. 每2秒推实时快照 -> Worker\n4. 完成后传 R2 + push GitHub"]
    Data["~/jqsim/data (.cache mmap)"]
  end

  Client --> Auth --> UI
  UI <-->|"REST + 实时轮询/SSE"| API
  API <--> D1
  API <--> R2
  API <--> DO
  API -->|"新建任务写 spec.json"| Main
  Runner -->|"HTTPS 主动拉任务 / 推心跳与实时进度 (Bearer Token)"| API
  Runner <-->|"git pull / push"| Main
  Runner -->|"push 摘要"| Res
  Runner --> Data
```

### 关键架构取舍：实时更新机制怎么选？

| 方案 | 原理 | 延迟 | 复杂度 | 免费额度风险 |
|---|---|---|---|---|
| **方案 A（推荐 V1）**：D1 快照 + 前端 2 秒自适应轮询 | Mac runner 每 2 秒（或每 5 个交易日）`POST /api/runner/progress` 写最新进度 + 增量净值点 + 最近 50 行日志；前端仅在有 `running` 任务时每 2 秒 `GET /api/jobs/:id/live`，空闲时 15 秒轮询 | ~2s | 极低（纯 REST + D1，无长连接状态管理） | D1 免费 500万读/天 + 10万写/天；单次全量回测约 30~60 秒仅写 15~30 次，绰绰有余 |
| **方案 B（进阶 V2）**：Cloudflare Durable Objects + SSE | Runner 推送到 DO，DO 通过 Server-Sent Events 毫秒级广播给前端 | <0.5s | 中（需管理 DO 唤醒、断线重连） | DO 免费层有 10万请求/天限制，够用但调试成本高 |

> **Antigravity 建议**：V1 直接上 **方案 A**（2 秒轮询 + 实时增长的 ECharts 折线图与滚动日志窗口），体感已经非常接近聚宽回测进度条，且架构最简、断网自动恢复；若 Grok 有更好理由支持 SSE/DO，可在定稿时评估。

---

## 3. 核心功能模块与页面信息架构

面向个人量化投研场景，设计 **4 个核心视图**（支持 PC 宽屏 + 手机端自适应只读/触发）：

### 页面 1：总览 & 任务队列（Dashboard / Jobs）
- **顶部 Runner 状态条**：Mac mini 在线状态（绿色在线 / 黄色繁忙 / 红色离线 >2 分钟无心跳）、当前正在运行的 `job_id`、进度条（如 `2024-06-18 · 48.2% · 当前收益 +12.4% · 最大回撤 -8.1%`）、本地数据版本与最新 Git commit SHA。
- **任务队列列表**（支持按状态 `queued / running / done / failed`、策略版本、作者 `User / Antigravity / GPT / Claude` 筛选）：
  - 字段：`job_id`、状态徽章、策略版本、回测区间、来源（GUI / GitHub）、关键指标（总收益 / 超额 / 最大回撤 / 夏普 / 对账一致率）、耗时、创建时间。
  - 支持勾选 **2~4 个已完成任务**，一键进入「A/B 对比视图」。
- **右上角快捷按钮**：「+ 新建回测任务」。

### 页面 2：实时动态 & 任务详情页（Job Detail）
- **运行中（Running）状态**：
  - 实时进度条 + 当前模拟日期 + 预计剩余时间（ETA） + 实时核心卡片（当前收益、基准收益、超额、实时最大回撤、成交笔数、错误/警告计数）。
  - **实时生长的净值曲线**（策略 vs 基准，每 2 秒追加最新点）。
  - **实时滚动终端日志**（类似 `tail -f`，支持按 `INFO / WARNING / ERROR` 过滤、关键字搜索、一键暂停滚动）。
  - 「终止/取消任务」按钮（标记为 `cancel_requested`，Mac runner 在下一个交易日安全中断）。
- **已完成（Done）状态 — 5 个子标签页**：
  1. **收益与风险总览（Overview）**：
     - 核心 KPI 卡片：总收益、年化收益、基准收益、超额收益、最大回撤（及谷底日）、夏普（rf=0 / rf=4%）、胜率/盈亏比、交易笔数、手续费、报错数。
     - **交互式主图（ECharts）**：累计收益率曲线（策略 / 基准 / 超额）、下方联动**动态回撤曲线（Underwater Chart）**、支持鼠标缩放区间与标注调仓日/熔断日。
     - **分段与年度收益表**（严格遵守 `docs/experiment_protocol.md`）：分年度收益/超额/回撤 + 下跌段（2023-01~2024-09）/ 上涨段（2024-09~2026-08）对照 + 月度收益热力图（Monthly Returns Heatmap）。
  2. **仓位与结构（Positions）**：
     - **资产大类堆叠面积图**（1000ETF / 主动小盘股 / 成长ETF / 转债ETF / 红利缓冲池 / 现金），一眼看出各时期风格切换与实际权益敞口。
     - **Kernel 信号轨迹图**：`raw_position vs confirmed_position`、`raw_smallcap vs confirmed_smallcap`、`raw_active vs confirmed_active` 阶梯图，**高亮标出“确认延迟卡档”区间**。
     - 指定日期的持仓快照表。
  3. **成交明细（Transactions）**：
     - 完整逐笔成交表（分页 + 按标的/方向/日期/盈亏筛选 + 导出 CSV）。
     - 按标的和品种汇总的**平仓盈亏贡献柱状图**（复现 `review_backtest.py` 核心归因）。
  4. **聚宽对账（Reconcile）**（若勾选了对账基准）：
     - 信号逐期一致率（6 条序列匹配数 + 不一致日期列表）。
     - 成交召回率/精确率/均价偏差。
     - 净值相关系数与年化跟踪误差，并叠加绘制「本地净值 vs 聚宽官方净值」对比图。
  5. **完整日志（Logs）**：
     - 从 R2 流式/分段加载 `log.txt`，支持级别筛选（快速定位 `ERROR` / 资金不足拒单 / 熔断触发）。

### 页面 3：A/B 实验对比页（Compare）
- 选择一个基线任务（如 `V2.19`）和 1~3 个变体任务：
  - **差异参数高亮**：自动列出 `strategy` / `params_override` 不同的字段。
  - **核心指标对比表**（含相对基线 Delta：收益差、回撤差、夏普差、换手/费用差、拒单数差），同时拆分熊市段/牛市段。
  - **多曲线叠加图**：净值叠加 + 相对基线超额曲线（B / A - 1） + 回撤叠加。

### 页面 4：手动创建回测任务（New Job Drawer / Page）
- **表单配置**：
  - 策略文件下拉框（自动读取 GitHub `track1_live/strategy/*.py` 及 `track2_research/` 策略清单，支持选分支/commit）。
  - 预设模板一键填充（如「V2.19 全样本对账」「2023-2024 下跌压力测试」「2026 模拟盘同期对账」）。
  - 回测起止日期、初始资金、基准代码、撮合价格模式（`open` / `mid`）、是否开启聚宽对账。
  - **参数覆盖编辑器（`params_override`）**：提供常用参数表单（如 `rebalance_days`、`growth_min_score`、`growth_breaker_wait_bounce_confirm`、`conbond_fixed_weight` 等）+ 原始 JSON 高级模式（实时校验合法性）。
  - 备注/实验假设说明（写入 `notes`）。
- **提交行为**：
  1. 校验参数并生成唯一 `job_id`；
  2. 写入 D1（状态 `queued`）；
  3. Worker 调用 GitHub API 将 `jobs/<job_id>/spec.json` 提交到 `main`（或可配置分支），保证所有 AI 可见；
  4. Mac mini 轮询命中（≤5 秒，若处于活跃监听），立即切换为 `running` 并开始推送实时进度。

---

## 4. 数据模型（D1 + R2）与 API 契约

### 4.1 Cloudflare D1 表结构（最小 4 张表）

```sql
-- 1. 任务与摘要表
CREATE TABLE jobs (
  job_id TEXT PRIMARY KEY,
  source TEXT NOT NULL,            -- 'gui' | 'github'
  author TEXT NOT NULL,
  status TEXT NOT NULL,            -- 'queued' | 'running' | 'done' | 'failed' | 'canceled'
  cancel_requested INTEGER DEFAULT 0,
  strategy TEXT NOT NULL,
  git_ref TEXT DEFAULT 'main',
  code_sha TEXT,
  spec_json TEXT NOT NULL,
  summary_json TEXT,
  reconcile_json TEXT,
  error_msg TEXT,
  r2_prefix TEXT,                  -- e.g. 'runs/<job_id>/'
  created_at TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT,
  updated_at TEXT NOT NULL
);

-- 2. 实时进度快照表（每个 running 任务一行，高频覆盖更新）
CREATE TABLE job_live (
  job_id TEXT PRIMARY KEY,
  current_date TEXT,
  done_days INTEGER DEFAULT 0,
  total_days INTEGER DEFAULT 0,
  progress_pct REAL DEFAULT 0,
  strategy_ret_pct REAL DEFAULT 0,
  benchmark_ret_pct REAL DEFAULT 0,
  max_dd_pct REAL DEFAULT 0,
  trade_count INTEGER DEFAULT 0,
  error_count INTEGER DEFAULT 0,
  live_curve_json TEXT,            -- 采样后的实时净值数组 [[date, strat, bench], ...]
  log_tail TEXT,                   -- 最近 80 行日志
  updated_at TEXT NOT NULL
);

-- 3. Mac mini 执行器心跳表
CREATE TABLE runners (
  runner_id TEXT PRIMARY KEY,      -- e.g. 'mac-mini-main'
  hostname TEXT,
  status TEXT NOT NULL,            -- 'idle' | 'running'
  current_job_id TEXT,
  engine_sha TEXT,
  data_summary_json TEXT,          -- 交易日范围、标的数、是否含真实 factor
  last_heartbeat_at TEXT NOT NULL
);

-- 4. 策略与预设缓存表（减少对 GitHub API 的重复请求）
CREATE TABLE strategy_catalog (
  path TEXT PRIMARY KEY,
  sha TEXT,
  params_schema_json TEXT,         -- 从策略 initialize 解析出的默认 g.* 参数
  updated_at TEXT NOT NULL
);
```

### 4.2 Cloudflare R2 目录结构（全量图表数据）
每个完成的任务上传压缩后的轻量化 JSON（通常每个任务总计 < 1.5MB，10GB 免费层可存 **6,000+ 次**完整回测）：
- `runs/<job_id>/curve.json`：每日 `date / strat_ret / bench_ret / excess / drawdown / buy / sell / total_value`
- `runs/<job_id>/positions.json`：每日资产大类权重汇总（堆叠图直出）+ 每日持仓明细
- `runs/<job_id>/signals.json`：调仓日 Kernel 各层信号与 `raw vs confirmed` 序列
- `runs/<job_id>/transactions.json`：逐笔成交 + 按标的归因汇总
- `runs/<job_id>/log.txt`：完整运行日志

### 4.3 Worker REST API 清单

| 分类 | 方法与路径 | 说明 | 鉴权 |
|---|---|---|---|
| **前端查询** | `GET /api/overview` | Runner 心跳状态 + 任务统计 + 正在运行的任务快照 | CF Access |
| | `GET /api/jobs` | 任务列表（支持 status/author/q 筛选与分页） | CF Access |
| | `GET /api/jobs/:id` | 单个任务元数据 + summary + reconcile | CF Access |
| | `GET /api/jobs/:id/live` | 实时进度快照（`job_live` 表，2s 轮询） | CF Access |
| | `GET /api/jobs/:id/artifact/:name` | 代理读取 R2 产物（`curve`/`positions`/`signals`/`transactions`/`log`） | CF Access |
| | `GET /api/strategies` | 获取策略列表与默认参数 | CF Access |
| **前端操作** | `POST /api/jobs` | 创建任务（写 D1 + 写 GitHub `jobs/<id>/spec.json`） | CF Access |
| | `POST /api/jobs/:id/cancel` | 请求取消排队中/运行中任务 | CF Access |
| **Runner 通道** | `POST /api/runner/heartbeat` | Mac mini 每 15~30s 上报在线状态，同时返回待跑任务（含来自 GUI 和 GitHub 的任务） | Runner Bearer Token |
| | `POST /api/runner/jobs/:id/sync` | Mac mini 发现 GitHub 上 AI 新建的任务后，登记到 D1（使 AI 任务实时可见） | Runner Bearer Token |
| | `POST /api/runner/jobs/:id/progress` | 回测中每 2 秒推送实时进度/净值点/日志尾部，并返回 `cancel_requested` 标志 | Runner Bearer Token |
| | `PUT /api/runner/jobs/:id/artifact/:name` | 上传完整结果 JSON/日志至 R2 | Runner Bearer Token |
| | `POST /api/runner/jobs/:id/complete` | 上报任务完成/失败与 `summary.json` / `reconcile.json` | Runner Bearer Token |

---

## 5. Mac mini 端改动设计（最小侵入）

1. **`engine/backtester.py` 增加可选回调 `on_progress` 和 `should_cancel`**：
   - 每个交易日收盘后更新内存进度；每满 `progress_interval_sec=2.0`（或每 5 个交易日 / 最后一天）触发一次 `on_progress(snapshot)`，对回测速度影响 < 1%。
   - 新增辅助模块 `engine/artifacts.py`：在回测结束时自动把 `result.csv / position.csv / transaction.csv / log.txt` 聚合成前端开箱即用的 `curve.json / positions.json / signals.json / transactions.json`，减轻前端浏览器计算压力。
2. **`runner/mac_runner.py` 升级为双源协同模式**：
   - **默认模式**：作为轻量常驻守护进程（`--loop 10` 或 `launchd KeepAlive`），每 10 秒发一次心跳到 Cloudflare Worker、每 60 秒 `git fetch` 一次 GitHub。
   - 发现任务（无论是 GUI 提交还是 AI 提交到 GitHub）：
     - 自动同步状态到 D1 和 GitHub；
     - 运行中通过独立上报节流每 2 秒推一次 `POST /api/runner/jobs/:id/progress`（失败只打警告不中断回测，**弱网容错**）；
     - 跑完后：先传 R2 完整图表 JSON → 调 `/complete` 更新 D1 → 推轻摘要到 GitHub `runner-results` 分支。
   - **降级保底**：如果 Cloudflare 暂时不可达，Mac mini 依然照常通过 GitHub 完成回测并推送，保证核心科研链路永不中断。

---

## 6. 鉴权与安全设计

- **浏览器端**：在 Cloudflare Dashboard 给部署域名（如 `quant.yourdomain.com` 或 `*.pages.dev`）套一层 **Cloudflare Access（Zero Trust）**，设置策略只允许 User 的个人邮箱通过一次性验证码（OTP）或 GitHub OAuth 登录。**零登录表单开发量、抗爆破、手机浏览器免重复输密码（Cookie 有效期可设 30 天）**。
- **Mac mini Runner 端**：在 Cloudflare Worker Secret 设置 `RUNNER_API_TOKEN`（32 字节随机串），Mac mini 保存在 `~/.jqsim_env`（权限 `600`，不进 Git），请求头携带 `Authorization: Bearer <token>`。
- **GitHub 写入凭据**：Worker Secret 设置仅限 `chrisyuejian-stack/Quant` 单仓库 `Contents: Read & Write` 的 Fine-grained PAT，用于把 GUI 创建的 `spec.json` 写入 `jobs/`。

---

## 7. 技术栈选型与目录规划

仓库新增两个独立子目录，与现有 `engine/`、`runner/` 清晰解耦：

```text
Quant/
├── engine/              # 现有回测引擎（增加 on_progress / should_cancel / artifacts.py）
├── runner/              # 现有 Mac 执行器（增加 cf_client.py 实时上报与心跳）
├── web/                 # [新增] 前端 SPA (React 19 + TypeScript + Vite + Tailwind + ECharts)
└── worker/              # [新增] Cloudflare Worker API (Hono + TypeScript + Wrangler + D1 migrations)
```

---

## 8. 拟议的分工计划（待与 Grok 讨论定稿后执行）

定稿后可由 **Antigravity + GPT (Codex)** 并行开发，接口以 OpenAPI / TypeScript schema（`docs/web_gui/api_contract.md`）先行锁死：

| 模块 | 建议负责 | 交付物与验收标准 |
|---|---|---|
| **M1. 引擎进度回调 + 产物聚合 + Mac Runner 上报** | **GPT (Codex)** 或 **Antigravity** | `engine/backtester.py` 回调、`engine/artifacts.py`、`runner/cf_client.py` + `mac_runner.py` 升级 + 本地 Mock Server 单测通过 |
| **M2. Cloudflare Worker API + D1 Schema + R2 + GitHub 同步** | **GPT (Codex)** | `worker/`（Hono 路由、D1 migration、R2 读写、鉴权中间件、GitHub API 写入）+ `wrangler dev` 集成测试通过 |
| **M3. 前端 GUI + 实时图表 + A/B 对比 + 任务创建** | **Antigravity** | `web/`（4 个页面、ECharts 收益/回撤/仓位/信号卡档/对账图、实时 2s 轮询流、移动端适配、Mock 数据联调通过） |
| **M4. 联合联调与一键部署脚本** | **共同交叉审阅** | `docs/web_gui/deploy_cloudflare.md`（Wrangler 一键建 D1/R2/部署 Worker & Pages）+ 端到端冒烟验收 |

---

## 9. 希望重点与 Grok 对比讨论的 5 个问题

1. **实时推送机制**：2 秒 D1 轮询（方案 A） vs Durable Objects SSE/WebSocket（方案 B），个人单用户场景下是否值得引入 DO？
2. **任务源权威性**：GUI 创建任务时，是由 **Cloudflare Worker 直接调 GitHub API 写 `jobs/<id>/spec.json`**，还是 **先写 D1 由 Mac mini 接单时顺便 commit 到 GitHub**？（前者无需等 Mac 在线就能让 AI 看见，后者少配一个 GitHub PAT）
3. **图表库选择**：全套 **Apache ECharts**（收益/回撤/堆叠仓位/热力图/信号阶梯图统一风格） vs **TradingView Lightweight Charts + ECharts 混用**？
4. **策略参数 Schema 生成**：是静态解析策略 `initialize()` 里的 `g.*` 生成动态表单，还是在仓库维护一份轻量 `strategy_params.json`？
5. **移动端体验边界**：手机端是做成完整响应式支持创建任务，还是只读看板 + 快捷预设触发？
