# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-02 [Antigravity]

## 当前主导
- **Antigravity (Gemini)**（自 2026-12-02，接替额度耗尽的 Claude）。上一任：Claude。

## 一句话目标
在 Mac mini 上运行不依赖任何 AI 的本地回测引擎 + `launchd` 自动执行器，通过 GitHub（`jobs/` → `runner-results`）收发任务与结果，完成 V2.19 对账后做 A/B 实验优化策略。

## 进行中
1. **本地回测引擎 + Mac mini 自动执行器**（代码已就绪，分支 `antigravity/local-backtest`）
   - 已完成：
     - 合并 `claude/focused-carson-m5yut5` 与 `codex/review-v2.19`；
     - 实现本地回测引擎 `engine/`（`data_store.py` 面板 mmap 缓存 + `jq_compat.py` 全部 18 个聚宽 API + `backtester.py` + `reconcile.py`），在云端容器 6 个月冒烟测试耗时 8.7 秒跑通；
     - 实现 GitHub 任务队列 `jobs/` 与 Mac mini 执行器 `runner/mac_runner.py`、`runner/prepare_data.py`、`runner/setup_mac.sh`、`tools/check.sh`；
     - 入队首个全样本对账任务 `jobs/2026-12-02_001_v219_reconcile/spec.json`；
     - 发现关键数据缺口：已导出的 `fq=None` 行情中 `factor` 列全为 `1.0`（无法还原 `515080.XSHG` 等历史分红/前复权），已补写轻量导出脚本 `tools/jq_export/export_factor_supplement.py`。
   - **等待 User 在 Mac mini 上执行一键安装**：合并分支进 `main` 后，在 Mac mini 终端运行 `bash runner/setup_mac.sh`（自动安装 Python/venv、整理 `~/Documents/jq_upload` 到 `~/jqsim/data`、启动 `launchd` 服务并跑首轮全样本对账）。
2. **GPT/Codex 独立复核**：已完成并合并（`track1_live/analysis/gpt_review_2026-12-01.md`），新增 2 个高危执行/风控漏洞复现（熔断卖出失败丢失跟踪、反弹豁免屏蔽三日熔断）。

## 进行中的运行（runs）
- `2026-12-02_001_v219_reconcile`（已提交 `jobs/2026-12-02_001_v219_reconcile/spec.json`，待 Mac mini 执行器拾取并推送结果到 `runner-results`）。

## 接下来的队列（按优先级）
1. 在 Mac mini 跑通 `2026-12-02_001_v219_reconcile`，查看 `origin/runner-results` 的逐笔对账报告；必要时让 User 跑 `export_factor_supplement.py` 补全复权因子（以及评估是否补 `10:30` 分钟价）。
2. 对账通过后，按单变量 A/B 队列依次提交 `jobs/` 实验：
   - 修复确认延迟卡档（`apply_confirmation_delay_online`）
   - 修复 Codex 发现的两个高危漏洞（熔断卖出失败保留跟踪 + 三日熔断不被反弹豁免屏蔽）
   - 先卖后买 + 缓存改 `g.__` 前缀
   - 成长腿低分单押控制 / 缓冲池部分换短债/货币 ETF
3. 同期（2026-08-28~11-30）回测与模拟盘逐笔对比。

## 等待 User
- 将 `antigravity/local-backtest`（及 PR #1）合并到 `main`，并在 Mac mini 运行 `bash runner/setup_mac.sh`。
- 下次登录聚宽研究环境时运行 `tools/jq_export/export_factor_supplement.py` 补导复权因子。

## 最近决策
- 2026-12-02 [User] 优先在 Mac mini 搭建完全不依赖任何 AI 的本地回测模型与自动推送机制，几个 AI 统一通过 GitHub 分配和获取任务。
- 2026-12-01 [User] 所有 AI 对策略拥有最大权限，任何一方可随时主导（防止某方额度用完）。
- 2026-12-01 [User] Mac mini 不关机，但 Claude 应用经常被关；因此回测要由常驻执行器承担，不依赖 AI 应用在线。
- 2026-12-01 [User] 使用的 AI 工具：Claude、Codex、Antigravity。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开）。本轮已将 `claude/focused-carson-m5yut5` 与 `codex/review-v2.19` 合并至 `antigravity/local-backtest`，待合并进 `main`。
- Mac mini 原始数据位于 `~/Documents/jq_upload`，执行器整理至 `~/jqsim/data`；结果推送分支为 `runner-results`。
