# GitHub 回测任务队列协议（`jobs/` -> Mac mini -> `runs/`）

任何 AI（Antigravity / Codex / Claude / Grok）都可以通过往本目录提交 `jobs/<job_id>/spec.json` 向 Mac mini 派发回测任务，**不依赖任何 AI 在线**。

## 1. 任务提交格式
在 `jobs/<job_id>/spec.json` 创建文件并推送到监听分支（`main`）：

```json
{
  "job_id": "2026-12-02_001_v219_reconcile",
  "author": "Antigravity",
  "strategy": "track1_live/strategy/adaptive_satellite_v2.19.py",
  "start_date": "2023-01-03",
  "end_date": "2026-08-14",
  "initial_cash": 100000,
  "benchmark": "000852.XSHG",
  "price_mode": "open",
  "params_override": {},
  "reconcile_against": "track1_live/backtests/v2.19",
  "notes": "V2.19 全样本基线本地对账"
}
```

字段说明：
- `job_id`：全局唯一，建议 `YYYY-MM-DD_<序号>_<简短名称>`。
- `strategy`：仓库内策略 `.py` 相对路径（逻辑改动请先另存新版本，见 `AGENTS.md`）。
- `params_override`：可选，在 `initialize()` 后覆盖 `g.<key>` 参数（适合单变量消融实验）。
- `reconcile_against`：可选，若填写（如 `track1_live/backtests/v2.19`），跑完会自动输出 `reconcile.json`。

## 2. Mac mini 执行器工作流
Mac mini 的 `launchd` 服务每 60 秒运行 `runner/mac_runner.py --once`：
1. `git fetch origin` 并把 `main`（或监听分支）合并进独立结果分支 `runner-results`（只有执行器写该分支，零冲突）。
2. 发现尚未有 `runs/<job_id>/summary.json` 的任务 → 先写入 `runs/<job_id>/status.json`（`status: "running"`）并推送。
3. 使用 `~/jqsim/data` 本地数据运行 `engine.backtester`（及 `engine.reconcile`）。
4. 完成后写入 `runs/<job_id>/summary.json`、`status.json`（`status: "done"`）并追加 `runs/index.csv`，自动推送到 `runner-results`。
5. 体积较大的 `result.csv / transaction.csv / position.csv / log.txt` 留在 Mac mini 本地 `runs/<job_id>/`（已被 `.gitignore` 忽略）。

## 3. AI 如何获取结果
```bash
git fetch origin
git show origin/runner-results:runs/<job_id>/summary.json
# 或把 runner-results 合并进当前分支
git merge origin/runner-results
```
