# Quant 线上回测 GUI 系统设计方案（Grok 独立稿）

> **作者**：Grok（资深全栈 / 量化基础设施视角）  
> **日期**：2026-12-07（Asia/Shanghai）  
> **仓库锚定**：https://github.com/chrisyuejian-stack/Quant（公开，`main` 已含 `engine/`、`runner/`、`jobs/`）  
> **用途**：与 Antigravity 方案对照、取长补短后定稿；本文件可直接放入仓库 `docs/` 分享给其他 AI。  
> **原则**：第一性原理、复用现有 `jobs/<job_id>/spec.json` 协议、GitHub 仍是多 AI 协作真相源、Cloudflare 做 GUI/实时/大文件、尽量免费或极低成本（建议 Workers Paid $5/月兜底）。

---

## 0. 调研锚定的事实（来自仓库，非臆造）

### 0.1 已读代码与文档

| 路径 | 关键事实 |
|---|---|
| `AGENTS.md` | 「不在仓库里，就等于不存在」；策略另存新版本；`runs/` 大文件不进 Git；主干 `main` |
| `STATE.md` | Mac mini `~/jqsim`；结果分支 `runner-results`；首任务 `2026-12-02_001_v219_reconcile` |
| `jobs/README.md` + `jobs/.../spec.json` | 字段：`job_id, author, strategy, start_date, end_date, initial_cash, benchmark, price_mode, params_override, reconcile_against, notes` |
| `runner/mac_runner.py` | launchd 每 60s `--once`；`fcntl` 单实例锁；写 `status.json`→跑 `run_backtest`→可选 `reconcile`→推 `summary/status/reconcile/index.csv` 到 `runner-results`；大 CSV/log 本地留下 |
| `runner/setup_mac.sh` | `~/jqsim`、venv、`com.quant.jqsim-runner.plist`、`StartInterval=60` |
| `engine/backtester.py` | 按交易日循环；输出 `result.csv / transaction.csv / position.csv / log.txt / summary.json`；`summary` 已含 `annual`、`segments`（`bear_2023_2024` / `bull_2024_2026`）、Sharpe、成交统计 |
| `engine/reconcile.py` | 信号（raw/conf pos/sc/act）、成交 recall/precision、净值 corr / tracking error → `reconcile.json` |
| `docs/experiment_protocol.md` | 单变量；分段：全样本 / 跌 2023-01~2024-09 / 涨 2024-09~2026-08 |
| `track1_live/strategy/README.md` | Adaptive Satellite V2.19：Kernel Layer1 总仓位、Layer2A 小盘/成长、Factor Health；转债 15%；成长腿熔断 |
| `.gitignore` | 忽略 `runs/*/*`，放行 `summary.json / status.json / reconcile.json` |
| 聚宽参考文件体积 | `v2.19_log.txt` ≈1.3MB；`position.csv` ≈634KB；`result.csv` ≈45KB；`transaction.csv` ≈72KB → R2 完全可承受 |

### 0.2 分支现状（调研时）

- `main`、`antigravity/web-gui-design`、`claude/focused-carson-m5yut5`、`codex/review-v2.19`
- **`runner-results` 分支在调研时尚未出现在 `list_branches` 结果中**（协议已约定，但可能尚未首次推送）。方案按协议设计，并处理「分支尚不存在」的冷启动。

### 0.3 性能量级（仓库文档 + 用户陈述）

- 云端容器冒烟：约 6 个月区间 8.7 秒（`STATE.md` / local_backtest 文档）
- 用户陈述：单次约 3.6 年回测 **数十秒到几分钟**
- launchd 拾取延迟：最多约 60 秒（现有设计故意不做每分钟心跳 Git 提交）

### 0.4 明确标注的假设

| 假设 | 说明 |
|---|---|
| H1 | User 已有或可绑定一个 Cloudflare 账号与自定义域名（或 `*.workers.dev`） |
| H2 | Mac mini 可持续出站 HTTPS；家宽 NAT 无入站端口（方案不依赖入站） |
| H3 | 创建 GitHub fine-grained PAT / GitHub App 给 Worker，仅限本仓 `contents:write` + `contents:read` |
| H4 | 实时进度需要改 `backtester.py` 日循环回调；**现有引擎无进度钩子**（已核实） |
| H5 | V1 可不装 `cloudflared`；Tunnel 列为可选增强 |

---

## 1. 总体架构与通信拓扑

### 1.1 一句话架构

> **GitHub 继续当「多 AI 任务与轻量结果」的唯一协作真相源；Cloudflare 当「人机 GUI + 实时态 + 大文件」面；Mac mini 仍是唯一回测算力，只出站、不暴露公网。**

```
┌─────────────┐     git push jobs/*/spec.json      ┌──────────────────────┐
│ AI / GUI    │ ──────────────────────────────────►│ GitHub Quant repo    │
│ (浏览器或   │◄──── fetch runner-results ─────────│ main + runner-results│
│  各 AI)     │                                     └──────────┬───────────┘
└──────▲──────┘                                                │
       │ REST / WS                                             │ git pull/merge
       │                                                       ▼
┌──────┴──────────────────────────────────┐         ┌──────────────────────┐
│ Cloudflare                               │◄─HTTPS─│ Mac mini ~/jqsim     │
│  Pages/Assets  SPA                       │ 推进度  │ launchd + mac_runner │
│  Workers API                             │ 传大文件│ engine.backtester    │
│  D1 索引镜像                             │ 心跳    │ 本地 runs/<job_id>/  │
│  R2 大文件                               │         └──────────────────────┘
│  Durable Object RunnerHub（实时）        │
│  Access 鉴权（人类）                     │
│  Cron：GitHub→D1 对账同步                │
└─────────────────────────────────────────┘
```

### 1.2 Cloudflare 组件选型（对照免费层 / 低成本）

| 组件 | 用途 | 为何选 | 免费层够不够（2026 文档） | 建议 |
|---|---|---|---|---|
| **Workers + Static Assets**（或 Pages Functions） | SPA + API | 一体部署、免运维 | Free：10 万请求/天、**10ms CPU/请求**；Paid：$5/月起，10M 请求含、CPU 默认 30s | **强烈建议 Paid $5**：GitHub Contents API + JSON 解析易顶破 10ms |
| **D1** | jobs/runs 索引、心跳、取消标志 | SQL 查询任务列表、分段指标 | Free：5M 读/天、10 万写/天、5GB | 个人用量绰绰有余 |
| **R2** | `result/position/transaction/log` 等大文件 | 零出站费；替代把大文件塞 Git | Free：10GB、1M Class A、10M Class B/月 | 单次回测产物约数 MB，完全免费层内 |
| **Durable Objects（SQLite）** | 单一 `RunnerHub`：在线态、进度、日志环、WS 广播 | 有状态实时；Hibernation 控成本 | Free：10 万请求/天、13000 GB-s/天 | 个人 1–2 人同时看够用；用 **WebSocket Hibernation** |
| **KV** | 可选：策略路径缓存、短期 nonce | 极简 | Free 有限额 | V1 可不用，省复杂度 |
| **Cron Triggers** | 每 1–2 分钟从 `runner-results` 拉轻量 JSON 对账进 D1 | 防 webhook 漏同步 | Free 账户最多 5 个 Cron | 用 1 个即可 |
| **Cloudflare Access（Zero Trust Free）** | 挡住公开仓库带来的「GUI 也被路人点」 | 邮箱 OTP / GitHub IdP，≤50 用户免费 | Free ≤50 seats | **推荐作为人类入口** |
| **Tunnel (`cloudflared`)** | 可选：让 Worker 主动拉 Mac 本地大文件 / 调试 | NAT 穿透、仅出站 | Zero Trust Free 可用 | **V1 不做**；Mac 主动上传即可 |
| **Queues / Workflows** | 不需要 | 回测不在 CF 跑 | — | 不做 |

**月成本目标**：Workers Paid **$5** + 其余免费 ≈ **$5/月**；若坚持纯 Free，可砍掉 DO、改 2s 轮询，但 GitHub 同步 Worker 仍可能触 10ms CPU 上限——需把同步拆成更小步骤或接受偶发失败。

### 1.3 Mac mini ↔ Cloudflare 通信（NAT 友好）

**V1 默认：纯出站 HTTPS，不需要 Tunnel、不需要公网 IP。**

1. Mac 持有 `RUNNER_TOKEN`（长随机密钥，存 `~/jqsim/secrets.env`，**永不进 Git**）。
2. 请求一律打到 `https://<gui-host>/api/runner/*`，Header：`Authorization: Bearer <RUNNER_TOKEN>`。
3. 能力：
   - `POST /api/runner/heartbeat`：在线状态（建议 30s）
   - `POST /api/runner/progress`：进度 / 净值点 / 日志尾
   - `POST /api/runner/artifacts`：完成后 multipart 或预签名上传 R2
   - `GET  /api/runner/commands?job_id=`：拉取 `cancel` 等控制命令（短轮询，可与心跳合并）
4. **现有 GitHub 拉任务路径保留不变**（`mac_runner` 仍 `fetch/merge` `main` → 跑 → 推 `runner-results`）。Cloudflare 是加速 GUI 与实时的旁路，不是替换算力调度真相源。

### 1.4 与 GitHub 双向同步：Source-of-Truth 与状态机（核心难点）

#### 1.4.1 写入所有权（防状态分裂 / 防 Git 冲突）

| 数据 | 唯一写入者 | 存储位置 | 镜像 |
|---|---|---|---|
| `jobs/<id>/spec.json` | **人类 GUI Worker** 或 **AI**（经 Git） | GitHub **`main`** | D1 `jobs` |
| `runs/<id>/status.json`、`summary.json`、`reconcile.json`、`runs/index.csv` | **仅 MacRunner** | GitHub **`runner-results`** | D1 `runs` |
| `result.csv` 等大文件 | **仅 MacRunner** | **R2** + Mac 本地 | 不进 Git（与现 `.gitignore` 一致） |
| 实时进度 / 日志环 / 在线 | **仅 MacRunner → DO/D1** | DO / D1 | **不进 Git**（避免每分钟心跳污染仓库——与 `docs/local_backtest` 原决策一致） |
| 取消请求 | GUI → D1 `commands` | D1（+ 可选写 `runs/<id>/cancel.flag` 到 runner-results，见下） | Mac 轮询执行 |

**规则**：GUI **绝不**直接 push `runner-results`；MacRunner **绝不**在 `main` 上改策略/文档；AI **继续只通过 GitHub** 读写，不依赖 Cloudflare 账号。

#### 1.4.2 GUI 创建任务的路径（与 AI 兼容）

1. 用户在 GUI 填表 → `POST /api/jobs`
2. Worker 校验字段（复用现有 spec schema）→ 生成 `job_id`（`YYYY-MM-DD_<序号>_<slug>`，序号用 D1 当日计数或 GitHub 列目录）
3. Worker 用 GitHub Contents API **在 `main` 创建** `jobs/<job_id>/spec.json`（commit message：`[tools] enqueue <job_id> via GUI`，author 可用 bot）
4. 同时 `INSERT` D1，`status=queued`，`source=gui`
5. MacRunner 最多 60s 内 `git fetch` 看到任务 → 现有逻辑启动
6. AI 侧：`git pull` 就能看到同一 `spec.json`——**协议零分叉**

#### 1.4.3 结果回流路径

```
Mac 完成
  ├─ (A) 现有：push status/summary/reconcile/index → origin/runner-results
  ├─ (B) 新增：上传大文件 → R2
  └─ (C) 新增：最终 progress 事件 → DO（status=done）

Cloudflare
  ├─ GitHub webhook（push on runner-results）→ Worker 解析变更文件 → upsert D1
  └─ Cron 兜底：每 2 分钟 list/compare SHA，补漏
```

#### 1.4.4 任务状态机

```
queued ──► claimed/running ──► uploading ──► done
   │              │                            ▲
   │              ├──► failed                  │
   │              └──► cancelled ──────────────┘
   └──► (超时未 claimed) stale_queued → 告警「执行器可能离线」
```

映射现有 `status.json`：
- 无 `status.json` 且无 `summary.json` → `queued`
- `status: running` → `running`
- `status: done` + `summary.json` → `done`
- `status: failed` → `failed`
- D1 `cancel_requested=1` 且进程已停 → `cancelled`

**claimed**：Mac 写 `status.json=running` 并成功 push 的那一刻；GUI 以 D1/webhook 为准显示。

#### 1.4.5 冲突与幂等

- `job_id` 全局唯一；创建前 GitHub GET 若已存在则 409。
- `runs/index.csv` 仍由 MacRunner `append`（现有 `existing_ids` 去重）；Worker **只读解析**，不回写 CSV。
- D1 upsert 以 `job_id` 主键；`updated_at` 取较新者；**GitHub 文件内容优先于 D1 推导字段**。
- `runner-results` 冷启动：若不存在，保持现有 `mac_runner.ensure_runner_branch` 从 `main` 建分支；Worker Cron 对 404 视为「尚无结果」。

---

## 2. 实时更新方案

回测在 **家里 Mac mini**，不在 Cloudflare。实时 = Mac 出站推流 + 浏览器订阅。

### 2.1 协议（V1 可先轮询，V1.1 上 WS）

**Progress 事件（JSON，Mac → Worker → DO）**

```json
{
  "job_id": "2026-12-02_001_v219_reconcile",
  "seq": 128,
  "phase": "backtest",
  "current_date": "2024-03-15",
  "days_done": 300,
  "days_total": 880,
  "pct": 34.1,
  "equity": 1.0823,
  "benchmark_equity": 1.0411,
  "drawdown_pct": -4.2,
  "log_lines": ["2024-03-15 10:30 INFO 信号日 ..."],
  "host": "Yuejian-Mac-mini",
  "ts": "2026-12-07T06:12:01Z"
}
```

**上报频率建议**：
- 每 **N 个交易日**（默认 N=5，约每调仓日）或至少每 **2 秒** 节流一次（取较疏者）
- 日志：每次只传增量尾行（≤50 行），DO 内保留 ring buffer（例如最近 2000 行）
- 净值点：每次 progress 带当前累计收益即可；前端用数组追加画曲线

### 2.2 引擎改造点（进度钩子）

在 `engine/backtester.py` 的 `for d in all_days:` 循环末尾调用可选回调：

```python
# 伪代码：保持默认 None，不影响 CLI
if progress_cb and (i % progress_every == 0 or i == len(all_days) - 1):
    progress_cb({
        "current_date": d_str,
        "days_done": i + 1,
        "days_total": len(all_days),
        "equity": tot_val / initial_cash,
        "benchmark_equity": ...,
        "drawdown_pct": ...,
    })
```

`mac_runner.execute_job` 注入回调 → `requests.post(CF_URL/api/runner/progress, ...)`（失败只打本地 log，**不中断回测**）。

### 2.3 前端订阅

| 阶段 | 机制 | 延迟 | 成本 |
|---|---|---|---|
| **V1** | `GET /api/jobs/:id/live` 每 2s 轮询 D1/DO 快照 | 2–4s + Mac 节流 | 请求多但简单；单人看盘 ≪ Free/Paid 限额 |
| **V1.1** | 浏览器 `WebSocket` → `RunnerHub` DO；Hibernation API | 亚秒～2s | WS 建连算 1 次请求；消息按 DO 计费规则折算；闲置可休眠 |

**断线重连 / 弱网**：
- 客户端指数退避（1s→8s），带 `Last-Event-Seq`
- DO/D1 保留 `seq`；重连后 `GET /api/jobs/:id/live?since=seq` 补缺口
- 进度丢失可接受（最终以 `summary.json` 为准）；曲线在 job done 后改为读 R2 `result.csv`

### 2.4 Mac 在线状态

- 心跳 30s → D1 `runners` 表 `last_seen_at`
- GUI：`now - last_seen < 90s` → Online；否则 Offline（黄/红）
- **不做 Git 心跳提交**（与现有文档一致）

### 2.5 取消 / 终止

1. GUI `POST /api/jobs/:id/cancel` → D1 `cancel_requested=1`
2. 心跳响应或 `commands` 返回 `{"cancel":[job_id]}`
3. MacRunner：若当前 job 匹配，向子进程发 SIGTERM（回测若同进程，设 `cancel_flag` 在日循环 `break`）
4. 写 `status.json=cancelled` 并 push `runner-results`；DO 广播结束

---

## 3. 数据存储与 API 设计

### 3.1 放哪里

| 数据 | D1 | R2 | GitHub | DO |
|---|---|---|---|---|
| spec 全字段 | ✓ 镜像 | | ✓ **SoT (`main`)** | |
| status / summary 指标 / reconcile 摘要 | ✓ 镜像 | | ✓ **SoT (`runner-results`)** | 运行中副本 |
| `runs/index.csv` 行 | ✓ 镜像 | | ✓ SoT | |
| result/position/transaction/log | 元数据指针 | ✓ **SoT** | ✗ | |
| 实时进度、日志环 | 最新快照可选 | | ✗ | ✓ |
| runner 心跳 | ✓ | | ✗ | ✓ |
| 分段/年度指标 | ✓（自 summary JSON 拆列或 JSON 列） | | 在 summary 内 | |

### 3.2 D1 核心表

```sql
-- 任务
CREATE TABLE jobs (
  job_id TEXT PRIMARY KEY,
  author TEXT NOT NULL,
  strategy TEXT NOT NULL,
  start_date TEXT NOT NULL,
  end_date TEXT NOT NULL,
  initial_cash REAL NOT NULL,
  benchmark TEXT,
  price_mode TEXT DEFAULT 'open',
  params_override TEXT,          -- JSON
  reconcile_against TEXT,
  notes TEXT,
  source TEXT,                   -- 'gui' | 'github'
  status TEXT NOT NULL,          -- queued|running|uploading|done|failed|cancelled
  cancel_requested INTEGER DEFAULT 0,
  github_path TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

-- 运行结果摘要（与 summary.json 对齐）
CREATE TABLE runs (
  job_id TEXT PRIMARY KEY,
  status TEXT,
  host TEXT,
  pid INTEGER,
  code_sha TEXT,
  started_at TEXT,
  finished_at TEXT,
  elapsed_seconds REAL,
  total_return_pct REAL,
  benchmark_return_pct REAL,
  excess_return_pct REAL,
  max_drawdown_pct REAL,
  max_drawdown_date TEXT,
  sharpe_rf0 REAL,
  sharpe_rf04 REAL,
  annual_json TEXT,
  segments_json TEXT,
  trades_json TEXT,
  reconcile_json TEXT,
  summary_json TEXT,             -- 完整备份
  artifact_prefix TEXT,          -- r2://bucket/runs/<job_id>/
  error TEXT,
  updated_at TEXT
);

CREATE TABLE runners (
  runner_id TEXT PRIMARY KEY,    -- hostname
  last_seen_at TEXT,
  current_job_id TEXT,
  code_sha TEXT,
  meta_json TEXT
);

CREATE TABLE commands (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id TEXT NOT NULL,
  type TEXT NOT NULL,            -- 'cancel'
  created_at TEXT NOT NULL,
  acked_at TEXT
);

CREATE INDEX idx_jobs_status ON jobs(status);
CREATE INDEX idx_jobs_created ON jobs(created_at DESC);
```

### 3.3 R2 键约定

```
runs/<job_id>/result.csv
runs/<job_id>/position.csv
runs/<job_id>/transaction.csv
runs/<job_id>/log.txt
runs/<job_id>/summary.json          # 可选冗余
runs/<job_id>/reconcile.json        # 可选冗余
```

### 3.4 API 端点

**人类 / SPA（经 Access 或会话 Cookie）**

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/jobs?status=&author=&q=` | 任务列表 |
| GET | `/api/jobs/:id` | spec + run 摘要 + runner 信息 |
| POST | `/api/jobs` | 创建任务并写 GitHub `main` |
| POST | `/api/jobs/:id/cancel` | 请求取消 |
| GET | `/api/jobs/:id/live` | 进度快照（V1 轮询） |
| GET | `/api/jobs/:id/artifacts/:name` | 鉴权后重定向/代理 R2 |
| GET | `/api/jobs/:id/curve` | 解析 result.csv 或返回预计算 JSON（可缓存） |
| GET | `/api/compare?ids=a,b,c` | 多任务 summary/segments 对比 |
| GET | `/api/strategies` | 扫描 `track1_live/strategy/*.py`（GitHub API 缓存） |
| GET | `/api/runner/status` | Mac 在线与否 |
| WS | `/api/ws` | V1.1 订阅 `job:*` / `runner` |

**POST /api/jobs 请求体**（与 spec 对齐）：

```json
{
  "author": "User",
  "strategy": "track1_live/strategy/adaptive_satellite_v2.19.py",
  "start_date": "2023-01-03",
  "end_date": "2026-08-14",
  "initial_cash": 100000,
  "benchmark": "000852.XSHG",
  "price_mode": "open",
  "params_override": {"confirmation_delay_add": 1},
  "reconcile_against": "track1_live/backtests/v2.19",
  "notes": "GUI 触发的消融实验"
}
```

**响应**：`{ "job_id": "...", "github_commit": "...", "status": "queued" }`

**Runner 专用（Bearer RUNNER_TOKEN）**

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/runner/heartbeat` | `{runner_id, current_job_id?, code_sha}` |
| POST | `/api/runner/progress` | 见 §2.1 |
| POST | `/api/runner/artifacts/:job_id` | multipart 或先 `POST .../presign` |
| GET | `/api/runner/commands` | 未 ack 的 cancel 列表 |

---

## 4. 前端 GUI 页面与可视化

### 4.1 信息架构（面向量化研究员）

1. **总览 Dashboard**
   - Mac 在线灯、当前跑的 job、队列长度
   - 最近完成：收益 / 最大回撤 / 作者 / 策略版本
2. **任务列表**
   - 筛选：状态、作者（Antigravity/Codex/Claude/Grok/User）、策略文件、日期
   - 行内：状态胶囊、区间、`params_override` 摘要、收益、回撤
3. **新建任务**
   - 策略下拉（Git 扫描 `.py`）
   - 日期、资金、benchmark、price_mode
   - `params_override` JSON 编辑器（带常用键模板，如确认延迟）
   - reconcile 开关 + ref 前缀
   - 一键「复制已有 job 为对照」
4. **任务详情（核心诊断台）**
   - Tab：概览 | 曲线 | 分段 | 持仓结构 | Kernel 信号 | 成交归因 | 对账 | 日志
5. **A/B 对比页**
   - 多选 2–4 个 job；并排分段表 + 净值叠加图

### 4.2 图表选型与诊断交互

| 诊断问题 | 可视化 | 交互细节 |
|---|---|---|
| 收益是否只是牛市幻觉 | 净值 vs 基准双轴；分段表（全样本 / `bear_2023_2024` / `bull_2024_2026` / 分年 `annual`） | 默认展示引擎已算好的 `segments`/`annual`；刷选区间重算为 V2 |
| 动态回撤 | 回撤面积图（由 equity 推） | 标注 `max_drawdown_date` |
| 信号卡档（确认延迟） | Kernel：raw vs confirmed 的 position / smallcap / active 时间线 | 从 log 解析（复用 `reconcile._parse_signals` 逻辑）或回测时额外写 `signals.csv`（V2） |
| 风格切换（小盘↔成长） | Layer2A 权重带状图 | 与调仓日对齐 |
| 单标的利润集中 | 成交 `平仓盈亏` 按标的聚合条形图；持仓市值占比 stack | 点选标的高亮其交易 |
| 成长腿熔断 | 日志关键词时间轴 + 当日跌幅 | 过滤 `熔断` |
| 聚宽对账 | `reconcile.json`：信号 match 率、成交 recall/precision、收益差 pp、日收益相关、TE | 红/黄阈值：\|return_diff_pp\|>X 或 recall<Y |
| A/B | 同轴净值；分段差额表 | 固定对照 job（如 V2.19 baseline） |
| 手机 | 底部 Tab：列表 / 详情 / 新建；图表横滑；默认先看分段表再看图 | 触控大按钮取消/刷新 |

**库建议**：Lightweight Charts 或 ECharts（曲线/回撤）；表格用 TanStack Table。SPA 框架任选 React/Svelte；与 Workers Assets 兼容即可。

### 4.3 实时跑批 UI

- 顶栏：进度条 `days_done/days_total` + 当前日 + 已用时
- 主区：实时净值折线（点追加）
- 侧/下：日志 tail（等宽字体，可搜索）
- Offline runner：横幅「Mac mini 离线，任务将积压在 GitHub 队列」

---

## 5. 安全与鉴权

仓库公开 ≠ GUI 可公开触发家里电脑。

| 层 | 方案 |
|---|---|
| 人类访问 GUI | **Cloudflare Access**（Zero Trust Free，≤50 用户）：仅允许 User 邮箱 / GitHub 账号；未登录 302 |
| Runner API | 独立 `RUNNER_TOKEN`（≥32 字节随机）；恒定时间比较；不进仓库 |
| GitHub 写入 | Worker 密文存 `GITHUB_TOKEN`；最小权限；仅操作本仓 |
| CSRF / 来源 | Access 终止后同源 SPA；写操作校验 Origin |
| R2 | 不公共可读；经 Worker 鉴权代理或短时预签名 |
| 审计 | D1 记录 `jobs.source`、创建者、cancel 时间；Git commit 自带历史 |
| 密钥轮换 | `setup_mac.sh` 增补写 `secrets.env`；Access 与 Runner token 分离 |

**不推荐**：仅靠「隐藏 URL」；不推荐把 Runner Token 放进前端。

---

## 6. Mac mini 端改造与工程坑

### 6.1 改造要点（最小侵入）

1. **`engine/backtester.py`**：增加可选 `progress_cb` / `cancel_flag`（默认关闭，CLI 行为不变）。
2. **`runner/mac_runner.py`**：
   - 加载 `~/jqsim/secrets.env`
   - 心跳线程或在 `--once` 开头/结尾打心跳
   - `execute_job` 注入 progress 回调
   - 结束后 `upload_artifacts()`
   - 处理 cancel
3. **`runner/cf_client.py`（新）**：薄封装 heartbeat/progress/upload/commands。
4. **`setup_mac.sh`**：创建 secrets 模板、提示填写 `CF_API_BASE`/`RUNNER_TOKEN`；plist 环境变量增加上述项。
5. **保持**：GitHub `jobs` → `runner-results` 主路径不变，AI 无感。

### 6.2 最容易踩的 5 个坑与规避

| # | 坑 | 规避 |
|---|---|---|
| 1 | **双重真相**：GUI 只写 D1、忘了写 GitHub → AI 看不见任务 | 创建任务 API **先成功写 GitHub 再写 D1**；GitHub 失败则整单失败 |
| 2 | **Git 冲突**：GUI 与 Runner 同时改同一分支 | 严格分支所有权：`main` 任务 / `runner-results` 仅 Runner；GUI 不 push results |
| 3 | **进度上报拖慢或拖垮回测**：同步 HTTP 卡住日循环 | 回调里用队列+后台线程；超时 1s 丢弃；失败不计回测失败 |
| 4 | **大文件上传中断 / 重复** | 按文件名幂等覆盖；multipart；本地保留副本；`uploading` 状态可重试 |
| 5 | **launchd 与长任务**：60s 又起一个进程** | 现有 `fcntl` 锁保留；cancel 只打当前持锁进程；文档标明勿改成无锁 `--loop` 多开 |

**额外注意**：`status.json` 在跑前就 push——弱网下「running」可能延迟；GUI 以心跳+status 综合判断。Worker Free 10ms CPU 不够解析大 JSON 时升级 Paid。

---

## 7. 分阶段实施与多 AI 分工

### 7.1 V1 最小可行（必须：能看、能触发、能看结果；实时可糙）

**范围**：
- Access 保护的 SPA：任务列表 + 新建 + 详情（summary 曲线来自 R2 `result.csv` 或 summary 指标卡）
- Worker：创建 job→GitHub；webhook/cron 同步 runner-results→D1
- Mac：心跳 + 结束后上传大文件到 R2（**可暂无日内 progress**）
- 取消：V1 可先做「标记取消+队列中未开跑的跳过」；跑中终止可紧随

**明确不做（放 V2）**：DO WebSocket 丝滑日志、Kernel 专用图、复杂归因、Tunnel。

### 7.2 模块拆分（Antigravity ∥ GPT）

| 模块 | 建议负责 | 交付物 | 依赖 |
|---|---|---|---|
| M1 协议与 D1 schema / OpenAPI | 任一方先写 ADR | `docs/web_gui/PROTOCOL.md`、SQL migration | 无 |
| M2 Worker API + GitHub 同步 + Access | **GPT/Codex** | `web/` Worker 项目、wrangler.toml、cron、webhook | M1 |
| M3 SPA 列表/新建/详情骨架 | **Antigravity** | 前端路由与组件；先接 mock | M1 |
| M4 Mac runner CF 客户端 + R2 上传 | **GPT** 或 **Grok** | `runner/cf_client.py` 补丁、setup 文档 | M2 的 runner API |
| M5 图表与分段/对账视图 | **Antigravity** | 详情 Tab；读真实 summary/reconcile | M2+M4 |
| M6 进度钩子 + live 轮询 | 并行后期 | backtester 回调 + 前端 live | M4 |
| M7 DO WebSocket | V1.1 | RunnerHub | M2/M6 |

**并行方式**：先合 M1 到 `main`；M2/M3 用 mock 合同；M4 用 wrangler dev 打隧道或 staging worker。

### 7.3 后续版本

| 版本 | 内容 |
|---|---|
| **V1.1** | DO + WS；跑中取消；日志检索 |
| **V2** | Kernel 信号轨、持仓大类 stack、成交归因、A/B 对比页、`signals.csv` 产出 |
| **V3** | 可选 Tunnel/VPC；参数网格只读队列；移动端 PWA；告警到邮箱/Slack |

### 7.4 验收清单（V1）

- [ ] GUI 登录后可见 GitHub 上已有 `jobs/*/spec.json`
- [ ] GUI 新建任务后，`main` 出现同内容 spec，其他 AI `git pull` 可见
- [ ] Mac 跑完后 GUI 显示 summary 指标；可下载/查看 `result.csv` 曲线
- [ ] `runner-results` 仍有 status/summary；大文件不进 Git
- [ ] Runner 关机时 GUI 显示 offline，任务保持 queued
- [ ] 未授权访问被 Access 拒绝；无 token 不能打 runner API

---

## 8. 设计取舍小结（便于与 Antigravity 对照）

1. **不把回测搬上 Cloudflare**（CPU/数据/聚宽兼容都不合适）；CF 只做人机面与存储面。  
2. **不重新发明任务协议**——GUI 是 `jobs/spec.json` 的另一个客户端。  
3. **大文件走 R2，轻结果走 Git**——兼顾 AI 可读与仓库体积。  
4. **实时走旁路，不进 Git**——避免污染协作史。  
5. **Access + Runner Token 双轨**——公开仓下防白嫖算力。  
6. **优先 $5 Workers Paid**——用钱买掉 10ms Free CPU 的隐形坑，仍属极低成本。  
7. **V1 先打通闭环，再磨实时与诊断图**——符合「简洁可靠」。

---

## 附录 A. 与现有文件的衔接清单

| 现有 | GUI 系统动作 |
|---|---|
| `jobs/README.md` | 增补「也可由 Web GUI 创建，字段完全相同」一节 |
| `runner/mac_runner.py` | 增量补丁，不替换 Git 流程 |
| `engine/backtester.py` | 可选进度回调 |
| `runs/index.csv` | 继续由 Runner 追加；D1 镜像 |
| `docs/experiment_protocol.md` | GUI 分段展示直接消费 `summary.segments` / `annual` |
| `AGENTS.md` | 可选增加「Web GUI 地址与 Access 账号由 User 掌握；AI 仍只通过 GitHub」 |

## 附录 B. Cloudflare 配额速查（方案引用，2026-12 文档）

- Workers Free：10 万请求/天，10ms CPU；Paid：$5/月，10M 请求/月含  
- D1 Free：5M 读/天，10 万写/天，5GB  
- R2 Free tier：10GB-月，1M Class A，10M Class B；出站免费  
- DO Free：10 万请求/天，13000 GB-s/天（SQLite backend）  
- Access Free：≤50 users  

---

*本方案为 Grok 独立设计稿，供与 Antigravity 方案合并定稿。实施时以定稿 ADR 为准。*
