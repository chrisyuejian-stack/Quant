# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-01 [Claude]

## 当前主导
- **Claude**（自 2026-12-01）。上一任：无。

## 一句话目标
搭一个本地回测环境（Mac mini），让策略 `.py` 原样运行，对账通过后，用它做 A/B 实验优化 Adaptive Satellite V2.19；所有 AI 都能接手主导。

## 进行中
1. **搭本地回测环境**（方案见 `docs/local_backtest/README.md`）
   - 状态：**等 User 在 Mac mini 上完成三步**：(1) 把 csv 整理到 `~/jqsim/data`（共 23 个文件）；(2) 在 Claude 桌面版开启 Remote Control 并分享 `~/jqsim`；(3) 回复“好了”。
   - 已完成：导出脚本、数据校验（Layer1 三个宏观信号复算 176/176 一致）、策略源码入库、数据层性能实测。
   - 补充（2026-12-01）：Mac 上 Claude 应用常被关闭 → 回测执行器（launchd 常驻，经仓库接任务）提升为必做；见 `docs/local_backtest/README.md` 模式 B。
   - 下一步（连上 Mac 后）：检查 python/git 环境 → 克隆仓库 → csv 转内存格式并校验 → 写引擎 → 用 `track1_live/backtests/v2.19_*` 对账（519 笔成交、每日净值）。
2. **GPT/Codex 独立复核**（提示词见 `docs/prompts/codex_onboarding.md`）：User 尚未确认已启动。

## 进行中的运行（runs）
（暂无）

## 接下来的队列（按优先级）
1. 对账通过后：做“确认延迟卡档”修复的 A/B 回测（`track1_live/analysis/2026-11-30_strategy_assessment.md` 4.1）
2. 先卖后买 + 缓存改 `g.__` 前缀（执行层修复，不改策略逻辑）
3. 成长腿动量分接近 0 时不单押
4. 缓冲池部分换成短债/货币ETF
5. 同期（2026-08-28~11-30）回测与模拟盘逐笔对比

## 等待 User
- Mac mini 三步（见上）+ 关闭自动睡眠 + 告知 `claude --version` 的结果；确认合并到 `main`；确认 Codex 用的是本地形态（命令行/IDE 扩展）还是 chatgpt.com/codex 云端任务（已知：另一家是 Antigravity，本地 IDE）。

## 最近决策
- 2026-12-01 [User] 所有 AI 对策略拥有最大权限，任何一方可随时主导（防止某方额度用完）。
- 2026-12-01 [User] Mac mini 不关机，但 Claude 应用经常被关；因此回测要由常驻执行器承担，不依赖 AI 应用在线。
- 2026-12-01 [User] 使用的 AI 工具：Claude、Codex、Antigravity。
- 2026-12-01 [User] 个人资金、个人电脑，没有保密要求；流程要简单。
- 2026-11-30 [Claude] 回测环境放在 User 的 Mac 上，聚宽原始数据不进 git。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开）。当前工作分支 `claude/focused-carson-m5yut5`；`main` 上只有初始提交 + 两个误传的数据分卷。
- 云端容器是临时的；Mac mini 工作台目录约定为 `~/jqsim`（`data/` 放原始 csv，`Quant/` 为仓库克隆）。
