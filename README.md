# Quant — 聚宽 (JoinQuant) 策略研究

多 AI 协作（Claude / GPT / Gemini / Grok）。协作规则见 [AGENTS.md](AGENTS.md)。

```
AGENTS.md                 多 AI 协作规则（权威）；CLAUDE.md / GEMINI.md 指向它
docs/joinquant/           平台知识：API 速查、编写规范、变更记录
templates/                策略代码模板
tools/jq_export/          聚宽研究环境数据导出脚本（本地回测用）
docs/local_backtest/      本地回测环境方案与验收标准
track1_live/              主线一：现有策略的跟踪、分析与优化
  MEMORY.md               主线一记忆
  strategy/               策略代码（按版本保存）
  backtests/              回测原始结果
  live_data/              实盘/模拟盘原始数据（已脱敏）
  analysis/               分析产物
track2_research/          主线二：新想法与新策略
  MEMORY.md               主线二记忆 + 想法索引
  ideas/<ID>_<名称>/      每个想法一个目录（模板见 ideas/_template）
```
