# Quant 线上回测 GUI 系统定稿协议与接口契约（PROTOCOL v1）

- **状态**：已定稿（2026-12-06，User 拍板）
- **访问域名**：`https://quant.chrisyuejian.app`（Cloudflare Workers Paid $5 + Static Assets + D1 + R2 + Access）
- **核心边界**：**100% 回测计算在 Mac mini 本地执行**；Cloudflare 仅承担线上控制界面、API 网关、实时状态中继与图表产物存储（R2）。
- **多 AI 真相源**：GitHub `main`（`jobs/<job_id>/spec.json`）与 `runner-results`（`runs/<job_id>/{status,summary,reconcile}.json`、`runs/index.csv`）保持为所有 AI 的权威数据源。

---

## 1. 系统边界与状态流转

```text
[User 浏览器 @ quant.chrisyuejian.app]
    │  (Cloudflare Access 登录，同源 REST API)
    ▼
[Cloudflare Worker (Hono + Static Assets)] ◄──► [D1: jobs/runs/job_live/runners/commands]
    │                                      ◄──► [R2: runs/<job_id>/{curve,positions,signals,transactions}.json + raw csv/log]
    │  POST /api/jobs: 先写 GitHub main/jobs/<id>/spec.json，成功后再写 D1
    │  Cron (每2分钟) / Webhook: 同步 main/jobs/* 与 runner-results/runs/* -> D1
    ▼
[GitHub: chrisyuejian-stack/Quant]
    ▲
    │  (git fetch main + push runner-results)
    │
[Mac mini ~/jqsim (无 AI 依赖，纯出站 HTTPS)]
    ├─ 每 15s POST /api/runner/heartbeat (携带 Bearer RUNNER_TOKEN，响应返回 pending_commands)
    ├─ 运行回测时后台线程每 2s POST /api/runner/jobs/:id/progress (超时丢弃，绝不阻断回测)
    ├─ 跑完后 engine/artifacts.py 生成前端直出 JSON -> PUT /api/runner/jobs/:id/artifacts/:name -> R2
    └─ POST /api/runner/jobs/:id/complete (D1 置 done) + git push origin runner-results (轻摘要)
```

### 1.1 任务状态机（`jobs.status`）
`queued` → `running` → `uploading` → `done`
- 异常分支：`failed`、`cancelled`
- 派生告警态（前端展示，非落库状态）：当 `status == 'queued'` 且 `now - created_at > 5min` 或 Runner 离线（`now - last_seen_at > 90s`），显示「执行器离线 / 排队等待」。

### 1.2 分支与写入所有权（铁律）
| 数据 | 唯一写入者 | 存储 |
|---|---|---|
| `jobs/<job_id>/spec.json` | Worker（GUI 创建）或 AI（PR 合入 `main`） | GitHub `main`（SoT）→ 镜像 D1 `jobs` |
| `runs/<job_id>/{status,summary,reconcile}.json`、`runs/index.csv` | **仅 MacRunner** | GitHub `runner-results`（SoT）→ 镜像 D1 `runs` |
| 图表 JSON & 原始 CSV/日志 | **仅 MacRunner** | Cloudflare **R2**（SoT）+ Mac 本地副本 |
| 实时进度快照 / 心跳 / 取消命令 | MacRunner / Worker | Cloudflare **D1**（**绝不进 Git**） |

---

## 2. D1 数据库 Schema

完整 SQL 见 `worker/migrations/0001_init.sql`，共 5 张表：
1. `jobs`：任务定义与当前状态（主键 `job_id`）
2. `runs`：运行完成后的汇总指标与对账摘要（主键 `job_id`）
3. `job_live`：运行中任务的实时进度快照、实时曲线采样点与最近 80 行日志（主键 `job_id`）
4. `runners`：Mac mini 执行器心跳、在线状态、数据摘要（主键 `runner_id`）
5. `commands`：控制指令队列（`cancel`），带 `acked_at` 幂等确认

---

## 3. R2 对象存储键规范与预聚合 JSON 格式

Bucket 名称：`quant-artifacts`（绑定名 `ARTIFACTS_BUCKET`）。
每个完成的任务在 Mac mini 端由 `engine/artifacts.py` 生成以下文件并幂等 PUT 至 `runs/<job_id>/`：

### 3.1 预聚合前端直出 JSON（V1 核心，Worker 直接透传零 CPU 开销）
1. **`runs/<job_id>/curve.json`**
```json
{
  "job_id": "2026-12-02_001_v219_reconcile",
  "dates": ["2023-01-03", "2023-01-04"],
  "strategy_ret": [-0.1, 0.73],
  "benchmark_ret": [2.26, 2.22],
  "excess_ret": [-2.31, -1.46],
  "drawdown": [-0.1, 0.0],
  "total_value": [99904.5, 100734.9],
  "daily_buy": [48971.0, 0.0],
  "daily_sell": [0.0, 0.0],
  "ref_strategy_ret": [-0.1, 0.73],
  "monthly_returns": [
    { "year": 2023, "month": 1, "ret_pct": 2.34 }
  ]
}
```
> `ref_strategy_ret` 仅在配置了 `reconcile_against` 时填充（与 `dates` 对齐），用于直接叠加绘制「本地 vs 聚宽官方」净值曲线。

2. **`runs/<job_id>/positions.json`**
```json
{
  "job_id": "...",
  "dates": ["2023-01-03", "2023-01-04"],
  "categories": ["1000ETF", "主动小盘股", "成长ETF", "转债ETF", "红利", "现金"],
  "weights": {
    "1000ETF": [0.0, 0.0],
    "主动小盘股": [16.0, 16.4],
    "成长ETF": [4.63, 4.64],
    "转债ETF": [3.3, 3.29],
    "红利": [24.99, 25.02],
    "现金": [51.08, 50.65]
  },
  "latest_snapshot": [
    {
      "date": "2026-08-14",
      "code": "515080.XSHG",
      "name": "中证红利",
      "category": "红利",
      "shares": 17900,
      "close": 1.54,
      "market_value": 27566.0,
      "avg_cost": 1.398,
      "float_pnl": 2541.8,
      "weight_pct": 14.84
    }
  ]
}
```
> 资产大类归类规则统一复用 `track1_live/analysis/review_backtest.py`：
> - `512100.XSHG` → `1000ETF`
> - `515080.XSHG` → `红利`
> - `511380.XSHG` → `转债ETF`
> - `159915/512480/159995/515880/562500/159992/512660/510300` → `成长ETF`
> - 其他股票 → `主动小盘股`
> - `100 - sum(持仓占比)` → `现金`

3. **`runs/<job_id>/signals.json`**
```json
{
  "job_id": "...",
  "rebalance_dates": ["2023-01-03", "2023-01-10"],
  "series": {
    "total_pos": { "raw": [57.0, 76.0], "confirmed": [57.0, 76.0] },
    "smallcap":  { "raw": [70.0, 70.0], "confirmed": [70.0, 70.0] },
    "active":    { "raw": [100.0, 100.0], "confirmed": [100.0, 100.0] }
  },
  "stuck_spells": [
    { "series": "total_pos", "start_date": "2024-11-21", "end_date": "2025-01-24", "periods": 10, "confirmed_val": 95.0 }
  ],
  "breaker_events": [
    { "date": "2025-04-07", "code": "515880.XSHG", "reason": "单日跌幅触发熔断" }
  ]
}
```
> `stuck_spells` 检测规则复用 `track1_live/analysis/review_sim.py`（连续 ≥4 期 `raw < confirmed` 且未降档）。

4. **`runs/<job_id>/transactions.json`**
```json
{
  "job_id": "...",
  "summary": {
    "total_count": 519,
    "buy_count": 265,
    "sell_count": 254,
    "total_fee": 1949.0,
    "total_realized_pnl": 85368.0
  },
  "by_symbol": [
    { "code": "515880.XSHG", "name": "通信ETF", "asset_type": "基金", "sell_count": 32, "realized_pnl": 43786.41, "win_rate": 0.78, "total_fee": 95.2 }
  ],
  "items": [
    {
      "date": "2023-01-03",
      "time": "10:30:00",
      "asset_type": "基金",
      "code": "515080.XSHG",
      "name": "中证红利",
      "side": "买",
      "shares": 17900,
      "price": 1.398,
      "amount": 25024.2,
      "realized_pnl": 0.0,
      "fee": 2.5
    }
  ]
}
```

5. **原始文本与下载文件**
- `runs/<job_id>/log.txt`（UTF-8 纯文本完整日志）
- `runs/<job_id>/result.csv`、`transaction.csv`、`position.csv`（供下载核验）

---

## 4. REST API 契约（TypeScript 类型见 `docs/web_gui/protocol_types.ts`）

所有响应统一 JSON；错误响应格式：`{ "error": { "code": "STRING_CODE", "message": "可读说明" } }`。

### 4.1 人类前端接口（默认公开免鉴权，`ACCESS_ENFORCE="0"`；未来可按需加轻量账号密码登录）

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/api/overview` | 返回 `{ runner, stats, active_job, recent_jobs }` |
| `GET` | `/api/jobs` | Query: `status`, `author`, `strategy`, `q`, `limit=50`, `offset=0` → `{ items, total }` |
| `GET` | `/api/jobs/:id` | 返回 `{ job, run, live }`（含完整 `spec`, `summary`, `reconcile`） |
| `POST` | `/api/jobs` | 创建任务：**先调 GitHub Contents API 写 `main` 分支 `jobs/<job_id>/spec.json`，成功后再写 D1** → `201 { job, github_commit_sha }` |
| `POST` | `/api/jobs/:id/cancel` | 写入 `commands`（`type='cancel'`）并置 `jobs.cancel_requested=1`，同时写回 GitHub `spec.json` |
| `GET` | `/api/jobs/:id/live` | 返回 `job_live` 最新实时快照（2s 轮询，支持 `?since_seq=N`） |
| `GET` | `/api/jobs/:id/artifacts/:name` | 允许白名单：`curve.json`, `positions.json`, `signals.json`, `transactions.json`, `log.txt`, `result.csv`, `transaction.csv`, `position.csv`；直接流式透传 R2 对象 |
| `GET` | `/api/compare` | Query: `ids=id1,id2,id3`（最多 4 个）→ 返回各任务 `job` + `run` + 对齐后的 `curves`、`params_diff` 与 `spec_diff` |
| `GET` | `/api/strategies` | 扫描 GitHub `track1_live/strategy/*.py` 及 `track2_research/**/strategy*.py`（带内存/D1 短期缓存），返回策略列表与推荐预设模板 |
| `GET` | `/api/market/reference` | Query: `code=CSI300\|SPX\|NDX\|HSI...`（不传返回 14 个国内外参考指数目录）→ 返回边缘缓存 1h 的日线收盘序列 `{ code, name, ticker, group, points }` 供前端图表叠加 |
| `POST` | `/api/sync` | 手动触发一次 GitHub → D1 同步（同 Cron 逻辑，方便立刻刷出 AI 新建任务） |

### 4.2 Mac mini Runner 专用接口（必须携带 `Authorization: Bearer <RUNNER_TOKEN>`）

| 方法 | 路径 | 请求/响应说明 |
|---|---|---|
| `POST` | `/api/runner/heartbeat` | Body: `{ runner_id, hostname, status, current_job_id, code_sha, data_summary }` → 返回 `{ ok: true, server_time, commands: [{ id, job_id, type }] }` |
| `POST` | `/api/runner/jobs/:id/claim` | Body: `{ runner_id, host, pid, code_sha, spec }` → upsert `jobs(status='running')` & `runs`，若该任务来自 GitHub（D1 尚未同步）则自动补建记录 |
| `POST` | `/api/runner/jobs/:id/progress` | Body: `{ seq, current_date, days_done, total_days, progress_pct, strategy_ret_pct, benchmark_ret_pct, max_dd_pct, trade_count, error_count, curve_point, log_lines }` → upsert `job_live`，返回 `{ ok: true, cancel_requested: boolean }` |
| `PUT` | `/api/runner/jobs/:id/artifacts/:name` | 原始二进制/JSON body，Header `Content-Type`，幂等写入 R2 `runs/<id>/<name>` |
| `POST` | `/api/runner/jobs/:id/complete` | Body: `{ status: 'done'|'failed'|'cancelled', summary, reconcile, error, finished_at, artifact_files }` → 更新 `jobs` 与 `runs`，清理 `job_live` 终态 |
| `POST` | `/api/runner/commands/:cmd_id/ack` | 确认已处理取消指令 |

---

## 5. `engine/backtester.py` 扩展契约

`run_backtest(...)` 新增 3 个可选参数（默认值保持 CLI 100% 向后兼容）：
```python
def run_backtest(
    ...,
    progress_cb=None,          # Callable[[dict], None]
    progress_every: int = 5,   # 每 N 个交易日触发一次（首日与末日必触发）
    should_cancel=None,        # Callable[[], bool]，返回 True 时在日循环安全中止并标记 cancelled
) -> Dict[str, Any]:
```
当 `should_cancel()` 返回 `True` 时，安全跳出循环并返回 `summary['cancelled'] = True`。

---

## 6. 全自动 GitHub Actions 与 Cloudflare 部署配置

### 6.1 仓库 Secrets（User 仅需在 GitHub Settings → Secrets 配置一次）
- `CLOUDFLARE_API_TOKEN`（含 Workers Scripts Edit + D1 Edit + R2 Edit 权限）
- `CLOUDFLARE_ACCOUNT_ID`

### 6.2 Cloudflare Worker Runtime Secrets（`wrangler secret put` 配置一次）
- `RUNNER_TOKEN`（≥32 字节随机串，同时写入 Mac mini `~/jqsim/secrets.env`）
- `GITHUB_TOKEN`（仅限 `chrisyuejian-stack/Quant` 单仓库 `Contents: Read & Write` 的 Fine-grained PAT）
- `GITHUB_WEBHOOK_SECRET`（可选，用于校验 GitHub push webhook）

### 6.3 域名路由（`worker/wrangler.toml`）
- 自定义域名：`quant.chrisyuejian.app`（`routes = [{ pattern = "quant.chrisyuejian.app", custom_domain = true }]`）
- Cloudflare Access 策略：保护 `quant.chrisyuejian.app/*`，**Bypass 规则**放行 `/api/runner/*`（由 Worker 自行校验 `RUNNER_TOKEN`）和 `/api/webhook/github`（校验 HMAC 签名）。
