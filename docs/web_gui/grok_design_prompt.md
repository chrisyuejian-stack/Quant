# Grok 独立设计提示词（线上回测 GUI 系统 — Cloudflare 部署）

> 说明：直接将本文件全文复制粘贴给 Grok，让它**独立**输出设计方案（故意不包含 Antigravity 的方案，以便真正做方案对比与互补）。拿到 Grok 的方案后贴回给 Antigravity，我们一起综合定稿。

---

你是一个资深全栈架构师 + 量化基础设施工程师，正在参与一个多 AI 协作的个人量化研究项目（队友有 Antigravity/Gemini、GPT/Codex、Claude）。现在需要你**独立设计**一套部署在 **Cloudflare** 上的线上回测 GUI 系统。稍后我们会把你的方案和另一位 AI（Antigravity）的方案放在一起对比、取长补短、定稿，再由 AI 团队分工实现。

## 1. 现有系统背景（事实）
- **仓库**：GitHub 公开仓库 `chrisyuejian-stack/Quant`（管理个人资金的聚宽 A 股多资产轮动策略 Adaptive Satellite V2.19 及后续版本，无保密要求，追求简洁可靠）。
- **现有本地回测体系（已跑通）**：
  - 回测在用户家里的 **Mac mini** 上运行（`~/jqsim`，Python 3 + numpy/pandas，无公网固定 IP，不依赖任何 AI 在线）。
  - 引擎目录 `engine/`：`backtester.py` 加载策略 `.py` 原样运行，单次 3.6 年回测大约需要数十秒到几分钟；`reconcile.py` 可与聚宽官方回测（`track1_live/backtests/v2.19_*`）做逐笔/信号/净值对账。
  - 任务队列协议 `jobs/<job_id>/spec.json`：包含 `job_id, author, strategy, start_date, end_date, initial_cash, benchmark, price_mode, params_override, reconcile_against, notes`。
  - 现有执行器 `runner/mac_runner.py`：由 macOS `launchd` 调度，从 GitHub 拉取任务、本地跑完后把轻量的 `summary.json / status.json / reconcile.json / runs/index.csv` 推到 `runner-results` 分支；大文件（`result.csv / position.csv / transaction.csv / log.txt`）目前留在 Mac mini 本地，不进 Git。
- **多 AI 协作核心规则**：
  - 多个 AI（Antigravity / GPT / Claude / Grok）轮流接手，**所有 AI 都只能通过 GitHub 获取任务和结果**（“不在仓库里，就等于不存在”）。
  - 策略改动另存新版本，不覆盖旧版本；A/B 实验需要分段报告（全样本 / 下跌段 2023-01~2024-09 / 上涨段 2024-09~2026-08 / 分年度）。

## 2. 用户核心需求
1. **部署在 Cloudflare 上**（希望尽量用免费层 / 极低成本、免维护）。
2. **随时随地访问**（电脑 + 手机浏览器），能看到：
   - **回测任务列表**（排队中 / 运行中 / 已完成 / 失败，以及 Mac mini 在线状态）。
   - **实时回测动态**（正在跑的回测能实时看到跑到哪一天、进度百分比、实时净值/回撤曲线变化、实时日志输出）。
   - **详细的回测任务数据和交互图表**（收益曲线 vs 基准、动态回撤、分年度/分段收益、持仓资产大类变化、Kernel 信号状态、逐笔成交与盈亏归因、聚宽对账结果、日志检索、多任务 A/B 对比）。
   - **手动设置任务并触发回测**（在网页里选策略版本、区间、资金、覆盖参数 `params_override`、是否对账等，点一下就能让家里的 Mac mini 开跑，并能取消/终止任务）。
3. **保留多 AI 通过 GitHub 协作的能力**：AI 在 GitHub 提交的任务也要能在 GUI 里看到；在 GUI 里手动创建的任务和结果也要能让其他 AI 从 GitHub 读到。

## 3. 请你独立输出的设计方案内容
请从第一性原理出发，给出你的完整技术与产品方案（注重实用、防坑、清晰可落地，不要泛泛而谈）：
1. **总体架构与通信拓扑**：Cloudflare 选哪些组件（Pages / Workers / D1 / R2 / KV / Durable Objects / Tunnel / Access 等）？Mac mini 如何在家里的 NAT 后面与 Cloudflare 安全通信？如何和 GitHub 双向同步而不产生状态分裂或 Git 冲突？
2. **实时更新方案**：具体设计“实时看到回测进度、实时曲线、实时日志”的协议与前后端实现（分析延迟、成本、断线重连和弱网容错）。
3. **数据存储与 API 设计**：哪些数据放数据库、哪些放对象存储、哪些同步回 GitHub？列出核心表结构与 API 端点。
4. **前端 GUI 页面与核心可视化设计**：面向量化策略研究员，设计信息架构、图表选型与交互细节（特别关注：如何直观诊断策略问题，例如信号卡档、风格切换、单标的利润集中、A/B 对照、手机端体验）。
5. **安全与鉴权方案**：仓库公开前提下，如何防止外人访问或触发 Mac mini 跑任务？
6. **Mac mini 端改造要点与风险坑点**：现有 Python 引擎和 `mac_runner.py` 需要怎么改？你认为最容易踩的 3~5 个工程坑是什么，如何规避？
7. **分阶段实施与多 AI 分工建议**：如何拆成清晰模块，方便两个 AI（Antigravity + GPT）并行开发并快速上线 V1？
