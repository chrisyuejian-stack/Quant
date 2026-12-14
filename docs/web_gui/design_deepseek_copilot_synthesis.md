# DeepSeek 量化分析副驾双方案合稿（Gemini PR #173 + Grok PR #174 + 用户需求）

- **日期**：`2026-12-14`
- **合稿基础**：Gemini 独立方案（`design_deepseek_copilot_gemini.md`）+ Grok 盲审独立方案（`design_deepseek_copilot_grok.md`）+ 官方 2026-11/12 DeepSeek API 实测核验 + 用户明确要求（默认 `deepseek-v4-pro`、接入 DeepSeek 官方语音 ASR/TTS 与官方联网 Search/Fetch、窗口内研究并确认派发 Mac mini 任务）

## 一、关键共识与融合决策（Phase 1 已落地）

| 维度 | 最终合稿实现 |
|---|---|
| **默认模型与模式** | 按官方 2026-04/11 变更（`deepseek-chat`/`deepseek-reasoner` 已停用），默认 **`deepseek-v4-pro`**，支持一键切换 `deepseek-flash` 与 `thinking: enabled/disabled`（思考模式下在多轮工具循环中完整回传 `reasoning_content`，杜绝 HTTP 400）。 |
| **DeepSeek 官方联网** | 通过自定义函数工具调用 DeepSeek 官方 **`POST /v1/tools/search`** 与 **`POST /v1/tools/fetch`**，使 **`deepseek-v4-pro`** 与 `deepseek-flash` 均原生具备联网搜索、网页 Markdown 抓取与可点击来源引用卡片（默认开启，可随时一键关闭）。 |
| **DeepSeek 官方语音** | 接入 **`POST /v1/tools/asr`**（前端纯 TS `audioWav.ts` 将 Chrome/Safari/iPad/iPhone 录音统一编码为 16kHz 16-bit PCM WAV，100% 兼容）与 **`POST /v1/tools/tts`**（支持 `stella` 女声 / `tide` 男声与 `filter_markdown: true` 朗读每条回复）。 |
| **数据防幻觉与纪律** | 字节稳定 System Prompt + 工具定义（最大化 Context Cache 命中）；所有收益/超额/回撤区间/实盘差额由 Worker TS 确定性计算；硬隔离 `_rf_vault_` 与 `end_date >= 2026-01-01`；回答后自动做百分比数字核对并展示 `[E#]` 证据胶囊。 |
| **窗口内派发 Mac mini** | `propose_backtest_task` 仅做严格校验（硬拦 2026 与非法路径）并推送 **Human-in-the-Loop 确认卡片**；用户点击「确认派发到 Mac mini」后调用既有 `POST /api/jobs` 或 `POST /api/sweeps`，零 RCE 风险且形成“研究→派发→复盘”闭环。 |
| **安全防刷（主站免登录下）** | `ACCESS_ENFORCE=0` 时强制 Fail-Closed，必须配置 `COPILOT_PASSPHRASE`（30 天 `HttpOnly; SameSite=Strict` 签名 Cookie + IP 5 次错误锁定 15 分钟 + 同源 Origin 校验 + D1 `copilot_usage_daily` 每日请求/Token 熔断）。 |
| **Local Hub 流式代理** | `runner/local_hub.py` 新增 `/api/copilot/*` 流式代理（支持 SSE 逐块 flush、9 MiB ASR 上传、WAV TTS 流、Cookie/Set-Cookie 透传并剥离局域网 HTTP 下的 `Secure` 标志）。 |
| **UI 形态** | 桌面右侧 `460px/680px` 抽屉（`⌘K` 呼出），手机 `100dvh` 全屏面板（保持底部 6 格胶囊栏不动、`16px` 输入框防 iOS 放大、表格横向滚动、纯 TS XSS 安全 Markdown 渲染）。 |
