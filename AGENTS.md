# 多 AI 协作规则（Gemini-Mac / Gemini-Laptop / Grok(Cursor) / GPT(Codex) / Claude 共用）

本文件是所有 AI 协作者的**唯一权威规则**。
- `CLAUDE.md`、`GEMINI.md` 指向本文件；
- **Grok（通过 Cursor 调用）**：仓库内已配置 `.cursor/rules/quant.mdc`（`alwaysApply: true`），Cursor 会自动加载本规则；
- **GPT（Codex）**：直接读取本文件；
- **双 Gemini 协同**：User 会在 **Mac mini 上的 Gemini（`Gemini-Mac`）** 与 **笔记本上的 Gemini（`Gemini-Laptop`）** 两个账号之间频繁切换接力，两方地位完全平等，全靠 `STATE.md` 与 GitHub 实时同步无缝衔接。

## 0. 每次开始工作前（必读顺序）
1. 本文件
2. `STATE.md`（当前进度与交接：谁在主导、做到哪一步、下一步做什么）
3. 任务所属主线的 `MEMORY.md`（`track1_live/MEMORY.md` 或 `track2_research/MEMORY.md`）
4. 写或改策略代码时：`docs/joinquant/api_reference.md` 与 `coding_standards.md`
5. 做回测实验时：`docs/experiment_protocol.md`

## 1. 项目与两条主线（文件和记忆严格分开）
这是 User 管理**个人资金**的聚宽策略研究项目，没有保密要求。
| 主线 | 目录 | 内容 |
|---|---|---|
| 主线一：现有策略 | `track1_live/` | 正在运行的策略：代码版本、回测、实盘/模拟盘数据、跟踪分析、优化 |
| 主线二：新想法 | `track2_research/` | 新策略、新因子、新想法的调研与验证，每个想法一个子目录 |

- 一个主线的工作**不要写进另一个主线的 MEMORY.md**。
- 主线二的想法要并入现有策略时：在主线二记“已移交”，在主线一记“已接收”，互相引用路径。
- 共用资料放在 `docs/`、`templates/`、`tools/`、`engine/`、`runner/`、`web/`、`worker/`，不属于任何一条主线。

## 2. 权限：所有 AI 权限相同，且是最大权限
- 每个 AI 都可以修改仓库里的**任何文件**——包括正在运行的策略、回测引擎、数据处理脚本、文档和规则本身。
- 仅有的几条护栏，目的是让任何人任何时候都能**回滚和接手**，不是限制你：
  1. 策略改动**另存新版本文件**（`<名称>_v<版本>.py`），不覆盖旧版本。正在运行的版本记录在 `track1_live/strategy/LIVE.md`。
  2. 不强推、不改写已推送的历史、不删除已有提交。
  3. 不提交账号、密码、token、资金账号。聚宽原始数据不进 git（体积大，且聚宽数据的授权条款未核实）。
  4. 回测结果记录（`runs/`）和 MEMORY 的“决策记录 / 工作日志”**只追加**；不同意别人的结论，在“开放问题”里写明依据，不要改别人的条目。
  5. **上线**（把代码放进聚宽的模拟盘/实盘）只有 User 能做。AI 负责提出变更、写清风险和回测依据。
  6. 修改回测引擎的撮合、复权、费用逻辑后，必须重跑验收测试并记录结果。

## 3. 主导与接管（随时跨账号 / 跨模型切换）
- **“主导”没有固定人选**：User 此刻在和谁对话，谁就是主导。
- **开工暗号（重要）**：每当 User 进来说 **“我是陈”**（无论在 `Gemini-Mac`、`Gemini-Laptop`、`Grok` 还是 `GPT`），立刻执行 `git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读 `STATE.md` → **无需再寒暄或反问确认，直接沿 `STATE.md` 里的下一步继续开工推进并小步提交推送**。
- **接管三步**：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读 `STATE.md` → 把“当前主导”改成自己（如 `Gemini-Mac` / `Gemini-Laptop` / `Grok` / `GPT` / `Claude`）并提交，然后继续。
- **双 Gemini 切换铁律**：`Gemini-Mac` 与 `Gemini-Laptop` 之间没有任何共享会话记忆，**不在仓库里，就等于不存在**。每完成一个小步骤或准备换机前，必须立刻提交推送，并在 `STATE.md` 写明“当前停在哪一行/分支、下一步直接做什么”。
- **小步提交、立即推送、自动合并部署**：同仓库 PR 只要通过 `.github/workflows/ci-automerge.yml` 检查，GitHub Actions 会自动 squash 合并进 `main`；`web/` 或 `worker/` 合入 `main` 后，`.github/workflows/deploy-cloudflare.yml` 会自动构建并部署到 `https://quant.chrisyuejian.app`。
- **随时更新 `STATE.md`**，会话结束前必须更新。它是交接的唯一入口。
- **长时间任务**（回测）要把输出写到 `runs/<run_id>/`，并登记在 `STATE.md` 的“进行中”。接手的人可以直接读结果，不需要重跑。
- STATE.md 与仓库实际不符时（例如写着进行中但没有对应提交），以仓库实际为准，并在 STATE.md 里更正。
- **交叉审阅**：重要改动最好由另一个 AI 审阅。只剩一个 AI 在工作时可以先做，但在决策记录里标注“未经交叉审阅”，之后补审。

## 4. 记忆（MEMORY.md）写法
- 每个主线一份 `MEMORY.md`：**当前状态 / 关键结论 / 决策记录 / 待办 / 开放问题 / 工作日志**。
- 条目格式：`- YYYY-MM-DD [作者] 内容（依据：文件路径或数据）`，作者写 `Gemini-Mac`、`Gemini-Laptop`、`Grok`、`GPT`、`Claude` 或 `User`。
- “当前状态”“关键结论”“待办”可以改写，保持最新简洁；“决策记录”和“工作日志”只追加。
- 结论必须附依据（回测文件、数据、代码行）。推测要标注“推测”。聚宽 API 不确定的细节标 `[未核实]`。

## 5. 工作约定
- **数据为准**：回测和实盘的原始导出放在 `backtests/`、`live_data/`，原样保存；分析产物放在 `analysis/`。
- 策略代码遵守 `docs/joinquant/coding_standards.md`。
- 对聚宽 API 有新的确认或纠正，更新 `docs/joinquant/api_reference.md` 并在 `CHANGELOG.md` 记一笔。
- 回测实验遵守 `docs/experiment_protocol.md`：每次只改一个变量，必须分段报告，所有试过的变体都登记。

## 6. Git
- **主干是 `main`。** 任何 AI 都可以把自己的工作通过 PR 合并进 `main`：先 rebase/merge 最新的 `main`，跑通检查，再推送，不强推。
- **分支所有权**：`runner-results` 分支只允许 Mac mini 上的 `MacRunner` 写入，任何 AI 禁止向 `runner-results` 推送。
- 提交信息格式：`[track1|track2|docs|tools|web|worker] 简述`，正文说明改了什么、依据是什么。
- **作者署名**：每个 AI / 账号提交时使用自己的作者名（`Gemini-Mac` / `Gemini-Laptop` / `Grok` / `Codex` / `Claude` / `MacRunner`），在各自工作副本设置 `git config user.name`，方便历史追踪。
- **回测输出不要全部提交**：只提交 `runs/index.csv` 和每次运行的 `summary.json` / `status.json` / `reconcile.json`；成交、持仓、日志等大文件留在本地或上传 Cloudflare R2（已在 `.gitignore` 中忽略）。
- 同一台电脑上的多个 AI 用 `git worktree` 各自一个工作副本，共用同一份 `.git`，彼此的本地提交立即可见；推送到 GitHub 是为了让云端会话和其他机器接上，也是备份。
