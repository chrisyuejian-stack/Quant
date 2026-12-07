# 任务书 M2（Grok / Cursor）：Mac mini 引擎进度回调 + 产物预聚合 + Cloudflare 上报

- **负责方**：Grok（通过 Cursor 调用，自动遵守 `.cursor/rules/quant.mdc`）
- **分支建议**：`cursor/grok-mac-runner-cf`（提 PR 到 `main`，通过 CI 后将由 GitHub Actions 自动合并）
- **权威契约**：`docs/web_gui/PROTOCOL.md`、`docs/web_gui/protocol_types.ts`

## 目标
最小侵入升级 Mac mini 本地回测引擎与执行器，实现实时进度推流、前端直出图表 JSON 预聚合、R2 上传与取消控制，同时**100% 保持纯 GitHub 离线降级保底能力**。

## 交付清单
1. **`engine/backtester.py` 扩展**（保持 CLI 与现有测试 100% 向后兼容）：
   - `run_backtest(...)` 新增可选参数 `progress_cb=None`, `progress_every=5`, `should_cancel=None`。
   - 日循环中每 `progress_every` 天（以及首日/末日）触发 `progress_cb` 传入：`current_date, days_done, total_days, progress_pct, strategy_ret_pct, benchmark_ret_pct, max_dd_pct, trade_count, error_count, curve_point, log_lines`（自上次回调以来的增量日志行，最多 50 行）。
   - 每个交易日检查 `should_cancel()`：若返回 `True`，立即安全退出循环并设置 `summary['cancelled'] = True`。
2. **`engine/artifacts.py`（新增）**：
   - 提供 `build_artifacts(run_dir: str, job_id: str, ref_prefix: Optional[str] = None) -> List[str]`，读取 `result.csv`、`position.csv`、`transaction.csv`、`log.txt`（及可选的 `ref_prefix + '_result.csv'`），严格按照 `docs/web_gui/PROTOCOL.md` 第 3 节格式生成 4 个轻量 JSON 文件到 `run_dir`：
     - `curve.json`（含 `monthly_returns` 及可选 `ref_strategy_ret`）
     - `positions.json`（按 6 大类 `1000ETF / 主动小盘股 / 成长ETF / 转债ETF / 红利 / 现金` 汇总每日占比 + `latest_snapshot`）
     - `signals.json`（复用 `engine/reconcile.py` 与 `track1_live/analysis/review_sim.py` 规则提取 `raw/confirmed` 三条序列、`stuck_spells` 卡档区间与 `breaker_events` 熔断日志）
     - `transactions.json`（含 `summary`、`by_symbol` 归因统计、`items` 明细）
3. **`runner/cf_client.py`（新增）**：
   - 使用 Python 标准库 `urllib.request`（零新增第三方依赖！）封装：
     - `heartbeat(...)` → `POST /api/runner/heartbeat`（返回 `commands`）
     - `claim_job(...)` → `POST /api/runner/jobs/:id/claim`
     - `ProgressReporter`（**独立后台守护线程 + 有界队列，超时 1s 丢弃旧包，失败只打 warn 绝不阻塞或中断回测**，同时更新 `cancel_requested` 标志）
     - `upload_artifact(job_id, name, path)` → `PUT /api/runner/jobs/:id/artifacts/:name`（带 3 次指数退避重试）
     - `complete_job(...)` → `POST /api/runner/jobs/:id/complete`
     - `ack_command(cmd_id)` → `POST /api/runner/commands/:cmd_id/ack`
   - 若环境变量 `CF_API_BASE` 或 `RUNNER_TOKEN` 未配置，自动变为静默 No-Op（纯 GitHub 模式照常运行）。
4. **`runner/mac_runner.py` 与 `runner/setup_mac.sh` 升级**：
   - `mac_runner.py` 读取 `~/jqsim/secrets.env`（如存在）；保留 `fcntl` 排他锁；支持在扫描前发心跳并处理 `cancel` 指令；执行任务时接入 `claim` → `ProgressReporter` → `build_artifacts` → 上传 4 个 JSON + `log.txt` + 3 个 CSV 到 R2 → `complete` → 原样 `git push` 摘要到 `runner-results`。
   - `setup_mac.sh` 增加创建 `~/jqsim/secrets.env.example`（权限 `600`，含 `CF_API_BASE=https://quant.chrisyuejian.app` 与 `RUNNER_TOKEN=` 占位）并在 plist 中安全加载，**绝不把真实 token 提交到 Git**。
5. **自动化验证**：
   - 写 `tests/test_artifacts_and_cf_client.py`（用 `http.server` 启本地 Mock Server 验证：进度回调、取消中断、4 个 JSON 产物 schema 完整性、1s 超时丢弃不阻塞、全链路 `tools/check.sh` 绿色通过）。
   - 不要修改 `worker/` 或 `web/`。
