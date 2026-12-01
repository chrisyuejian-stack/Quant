# 接管提示词（任何 AI 都可以直接使用，粘贴为新对话的第一条消息）

你要接手一个量化研究项目：User 管理个人资金的聚宽 A 股策略（Adaptive Satellite），由多个 AI（Claude / GPT / Gemini / Grok）轮流协作。任何一方随时可能因额度用完而中断，你现在要接手主导。

仓库：`chrisyuejian-stack/Quant`（当前工作分支 `claude/focused-carson-m5yut5`，如果 `main` 已合并则用 `main`）。

按下面做：
1. 取得仓库最新代码（`git pull`）。如果你的环境无法访问仓库，直接告诉 User，不要编造仓库内容。
2. 依次读：`AGENTS.md` → `STATE.md` → 你要做的主线的 `MEMORY.md`。
3. 在 `STATE.md` 把“当前主导”改成你自己，提交并推送。
4. 从 `STATE.md` 的“进行中”接着做。如果与仓库实际不符，以仓库为准并更正。
5. 小步提交、立即推送；会话结束前更新 `STATE.md`。

要点：
- 你拥有对策略、引擎、文档的最大权限；但策略改动要另存新版本，不强推，不提交密码/token，聚宽原始数据不进 git。
- 上线（把代码放进聚宽）只有 User 能做。
- 回测要在 User 的 Mac 上运行（`~/jqsim`，细节见 `docs/local_backtest/README.md`）。你如果不能操作那台 Mac，就做不依赖回测的工作（代码审阅、分析、写规格、写文档），并在 `STATE.md` 写明需要 User 或其他 AI 帮忙跑的回测。
- 不要把没有数据依据的判断写成事实；聚宽 API 不确定的标 `[未核实]`。
