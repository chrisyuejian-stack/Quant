# Cloudflare 线上回测 GUI：Antigravity vs Grok 对比与综合定稿草案

- **日期**：2026-12-06 | **整理**：Gemini-Mac (Antigravity)
- **来源对比**：
  - Antigravity 独立方案：`docs/web_gui/design_antigravity.md`
  - Grok 独立方案（PR #3）：`docs/web_gui/design_grok.md`
- **目的**：汇总两份独立方案的共识与分歧，供 User 拍板定稿，定稿后输出 `docs/web_gui/PROTOCOL.md`（锁死 API / D1 / R2 契约），由 **Gemini-Mac / Gemini-Laptop / GPT (Codex) / Grok (Cursor)** 分工并行实现。

---

## 1. 两份方案的高度共识（无需再争议，直接定案）

1. **回测永远留在 Mac mini，Cloudflare 只做人机交互面 + 实时旁路 + 大文件存储**。
2. **Mac mini 纯出站 HTTPS 通信**：无需公网 IP、无需端口映射、V1 不强依赖 Cloudflare Tunnel。
3. **GitHub 保持多 AI 协作的唯一权威事实源（SoT）**：
   - `main` 的 `jobs/<job_id>/spec.json` 唯一承载任务定义（GUI 和 AI 共用完全相同的 schema）；
   - `runner-results` 分支**仅允许 MacRunner 写入**（GUI 绝不 push results，彻底防 Git 冲突）；
   - 实时进度和心跳**不进 Git**，只走 Cloudflare。
4. **重产物走 Cloudflare R2，轻摘要走 GitHub + D1**：零出站费，10GB 免费层可存数千次回测。
5. **双轨鉴权**：
   - 人类浏览器入口：**Cloudflare Access**（Zero Trust 免费层，仅允许本人邮箱 / GitHub 登录）；
   - Mac mini 上报接口：独立 `RUNNER_TOKEN`（≥32 字节随机串，存 `~/jqsim/secrets.env`，永不进 Git）。
6. **引擎与 Runner 最小侵入**：`engine/backtester.py` 增加可选 `progress_cb` / `cancel_flag`，默认关闭，不影响 CLI；进度上报失败绝不中断回测。

---

## 2. 关键差异对比与优劣取舍

| 维度 | Antigravity 方案 | Grok 方案（PR #3） | 综合建议（取两者之长） |
|---|---|---|---|
| **1. GitHub ↔ D1 写入顺序与同步** | Worker 写 D1 + 写 GitHub；Mac 发现 GitHub 新任务时登记回 D1 | **强制先成功写 GitHub `main` 再写 D1**（GitHub 失败则整单失败）；结果回流加 **GitHub Webhook + 2 分钟 Cron 兜底** | **采纳 Grok**：先写 GitHub 再写 D1 杜绝双重真相；Webhook + 2 分钟 Cron 兜底确保 AI 提的任务和 Mac 跑完的摘要永不漏同步 |
| **2. R2 存储格式与 Worker CPU 风险** | 引擎端用 `engine/artifacts.py` 预聚合轻量 JSON（`curve.json` / `positions.json` / `signals.json` / `transactions.json`）上传 R2 | R2 存原始 CSV（`result.csv` 等），Worker 解析或前端下载；同时敏锐指出 **Workers Free 10ms CPU 限制**，建议上 $5 Paid | **结合两者（最佳）**：R2 同时存原始 CSV（便于下载复查）+ **由 Mac 端 `engine/artifacts.py` 预计算好的轻量 JSON**（直接给前端画图，Worker 只做透传/代理，CPU 耗时 <2ms，能最大化留在免费层，若仍受限再无缝切 $5 Paid） |
| **3. 实时推流协议** | V1 纯 D1 `job_live` 快照 + 前端 2s 自适应轮询；V2 可选 DO | V1 2s 轮询；**V1.1 上 Durable Object `RunnerHub` + WebSocket Hibernation** + `seq` 增量补缺口；Mac 端进度上报必须走**独立后台线程队列（超时 1s 丢弃）** | **采纳合并**：**V1 先用 D1 `job_live` + 2s 轮询**快速跑通；**V1.1 升级 DO + WS**；Mac 端严格采纳 Grok 的**后台线程队列 + 1s 超时丢弃**，杜绝网络卡慢拖垮回测循环 |
| **4. 取消任务机制** | `job_live` 响应带 `cancel_requested` | 独立 D1 `commands` 表 + `/api/runner/commands` + 区分 `queued` 跳过与运行中 `cancel_flag` 中断，状态机增加 `uploading` / `stale_queued` | **采纳 Grok**：状态机更完整（`queued → running → uploading → done/failed/cancelled` + `stale_queued` 离线告警），`commands` 表扩展性更好 |
| **5. 前端框架、图表与诊断体验** | React + Vite + Tailwind + **全套 Apache ECharts**；强调开箱即用的量化诊断视图（6 类资产堆叠图、Kernel 卡档高亮、预设模板、可视化参数表单） | React/Svelte + Workers Static Assets 一体部署；Lightweight Charts 或 ECharts + TanStack Table；强调**「一键复制已有 job 为对照」**、手机端底部 Tab 先看分段表 | **结合两者**：**Cloudflare Workers Static Assets 一体部署（前端 + API 同源零 CORS 烦恼）** + React/Vite/Tailwind + **统一 ECharts** + TanStack Table + 保留「一键复制 job 为对照」、预设模板、Kernel 卡档高亮与手机底部 Tab |
| **6. 节奏与上线路径** | 一次规划完整 4 页 | **明确分 V1（极速闭环）→ V1.1（丝滑实时 WS + 跑中取消）→ V2（高级诊断图 + A/B 对比）** | **采纳 Grok 的分期节奏**：先把 V1 跑通上线能看能用（1~2 轮迭代），紧接着补齐 V1.1 实时流和 V2 高级诊断与 A/B 对比 |

---

## 3. 综合定稿草案（分阶段交付）

### Phase V1（极速上线：端到端闭环，随时随地看列表/建任务/看结果与主图）
- **部署形态**：单一 Cloudflare Worker（`worker/` 承载 API + 托管 `web/dist` Static Assets）+ D1 + R2 + Access。
- **能力**：
  1. Access 登录保护 + Mac mini 在线心跳灯；
  2. 任务列表（自动同步 GitHub 上已有 `jobs/` 和 `runner-results`，支持状态/作者/策略筛选）；
  3. 手动新建任务（策略下拉、预设模板、一键复制已有任务、`params_override` 编辑、先写 GitHub `main` 再写 D1）；
  4. Mac mini 端：`engine/backtester.py` 加非阻塞进度回调 + `engine/artifacts.py` 预生成图表 JSON + `runner/cf_client.py`（后台线程推 2s 进度到 D1 `job_live`、跑完传 R2、推轻摘要到 GitHub）；
  5. 任务详情页：实时 2s 轮询进度条/实时净值折线/实时日志尾 + 完成后展示 KPI 卡片、净值 vs 基准 & 回撤联动图（ECharts）、熊牛/分年度分段表、聚宽对账摘要、日志查看。

### Phase V1.1（实时体验打磨 & 任务控制）
- 引入 Durable Object `RunnerHub` + WebSocket Hibernation（亚秒级推送 + `seq` 断线补包）；
- 运行中安全取消（`commands` 表 + `cancel_flag`）与大文件上传断点重试。

### Phase V2（深度策略诊断台）
- 6 大类资产堆叠面积图、Kernel `raw vs confirmed` 阶梯图（高亮确认延迟卡档区间）、成长腿熔断标注；
- 逐笔成交筛选表 + 单标的盈亏归因柱状图；
- 多任务（2~4 个）A/B 对比页（差异参数高亮、熊牛分段 Delta 表、相对超额曲线）。

---

## 4. 拟议多 AI 分工（定稿后即刻并行启动）

先由 **Gemini-Mac** 产出锁死接口的 `docs/web_gui/PROTOCOL.md`（D1 SQL migration + API TypeScript/JSON Schema + R2 产物格式），合入 `main` 后并行开工：

| 模块 | 建议负责 | 核心产出 | 验收方式 |
|---|---|---|---|
| **M0. 接口契约（PROTOCOL.md）** | **Gemini-Mac / Gemini-Laptop** | D1 schema、REST API 契约、R2 JSON 格式 | Grok + GPT 交叉审阅后合入 `main` |
| **M1. Cloudflare Worker + D1/R2 + GitHub 同步** | **GPT (Codex)** | `worker/`（Hono + Static Assets + D1 + R2 + GitHub Contents API + Cron/Webhook + 鉴权） | `wrangler dev` 自动化接口测试 |
| **M2. Mac mini 引擎回调 + 产物聚合 + CF 上报** | **Grok (Cursor)** | `engine/backtester.py` 回调、`engine/artifacts.py`、`runner/cf_client.py`、`runner/mac_runner.py` 集成、`setup_mac.sh` 升级 | 本地 Mock Server 端到端单测 + `tools/check.sh` |
| **M3. 前端 SPA + 实时动态 + 量化图表** | **Gemini-Mac & Gemini-Laptop** | `web/`（React + Vite + Tailwind + ECharts + TanStack Table，先对接 Mock 契约，后接真实 Worker） | 桌面 + 手机端实测 + 构建零报错 |

---

## 5. 需要 User 拍板的 4 个小决定（确认后立刻锁契约开工）

1. **Cloudflare 套餐预算**：默认尽量控制在 **Free 免费层**（靠 Mac 预计算 JSON 让 Worker CPU <2ms），还是直接接受 **Workers Paid \$5/月**（完全免除 10ms CPU 焦虑且未来直接上 Durable Objects WebSocket）？
2. **域名**：是否已有托管在 Cloudflare 的自定义域名（如 `quant.xxx.com`），还是先直接用 Cloudflare 自带的 `*.workers.dev`？
3. **V1 范围确认**：是否按上面 **V1（含 2s 轮询实时进度 + 实时曲线 + 实时日志 + 手动建任务 + 主图表/对账）→ V1.1（WS + 跑中取消）→ V2（Kernel 卡档/堆叠仓位/A-B 对比）** 三步走，还是想把 V2 的 A/B 对比和仓位堆叠图直接拉进 V1？
4. **上面四方分工（Gemini 双账号前端 & 契约 / GPT 后端 Worker / Grok Mac 端上报与聚合）** 是否符合你的预期？
