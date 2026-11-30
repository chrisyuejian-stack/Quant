# 多 AI 协作规则（Claude / GPT / Gemini / Grok 共用）

本文件是所有 AI 协作者的**唯一权威规则**。`CLAUDE.md`、`GEMINI.md` 只是指向本文件的入口。
GPT（Codex 等）会直接读取本文件；Grok 或网页端对话请把本文件和相关的 `MEMORY.md` 一起贴给它。

## 0. 每次开始工作前（必读顺序）
1. 本文件
2. 任务所属主线的 `MEMORY.md`（`track1_live/MEMORY.md` 或 `track2_research/MEMORY.md`）
3. `docs/joinquant/api_reference.md` 与 `coding_standards.md`（写或改策略代码时必读）

## 1. 项目两条主线（文件和记忆严格分开）
| 主线 | 目录 | 内容 |
|---|---|---|
| 主线一：现有策略 | `track1_live/` | 正在运行的策略：代码版本、回测、实盘数据、跟踪分析、优化 |
| 主线二：新想法 | `track2_research/` | 新策略、新因子、新想法的调研与验证，每个想法一个子目录 |

- 一个主线的工作**不要写进另一个主线的 MEMORY.md**。
- 主线二的想法验证通过、要并入现有策略时：在主线二的 MEMORY.md 记“已移交”，在主线一的 MEMORY.md 记“已接收”，各自留一条记录，并互相引用路径。
- 共用资料放在 `docs/`（平台知识）和 `templates/`（模板），不属于任何一条主线。

## 2. 记忆（MEMORY.md）写法
- 每个主线一份 `MEMORY.md`，分为：**当前状态 / 关键结论 / 决策记录 / 待办 / 开放问题 / 工作日志**。
- 条目格式：`- YYYY-MM-DD [作者] 内容（依据：文件路径或数据）`，作者写 `Claude`、`GPT`、`Gemini`、`Grok` 或 `User`。
- “当前状态”和“关键结论”可以改写，保持最新、简洁；“决策记录”和“工作日志”**只追加，不删改别人的条目**。如果不同意某条结论，在“开放问题”里新开一条讨论，写明你的依据。
- 结论必须附依据（回测文件、数据、代码行）。推测要标注“推测”。

## 3. 工作约定
- **数据为准**：回测和实盘的原始数据放在 `backtests/`、`live_data/`，原样保存，不手工修改；分析产物放在 `analysis/`。
- 策略代码遵守 `docs/joinquant/coding_standards.md`，新版本另存新文件，不覆盖旧版本。
- 对聚宽 API 有新的确认或纠正（例如某个 `[未核实]` 项已验证），更新 `docs/joinquant/api_reference.md`，并在 `docs/joinquant/CHANGELOG.md` 记一笔。
- 不提交账户凭证、券商账号、token；实盘数据如果涉及敏感信息（资金账号等），先脱敏。
- 交叉审阅：一个 AI 提出的重要优化（会改动实盘逻辑的），最好由另一个 AI 审阅后再上实盘；审阅结论记在对应主线 MEMORY.md 的“决策记录”里。

## 4. Git
- 提交信息格式：`[track1|track2|docs] 简述`，正文说明改了什么、依据是什么。
- 每个 AI 在自己的分支上工作，通过 PR 合并到 main，由 User 决定是否合并。
