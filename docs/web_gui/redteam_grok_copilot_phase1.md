# DeepSeek V4-Pro 量化分析副驾 Phase 1 红队对抗审计（Grok）

## 0. 基线与范围

- 审计基线：`origin/main` = `47f8f34af0a5ee0ff72dccfac74c89fc433084d1`（`[web+worker+tools] 上线 DeepSeek V4-Pro 量化副驾 Phase 1 ... (#175)`）。本地 checkout 从 `344852e` fast-forward 到该提交，与用户所说的 `47f8f34` 一致，无差异。
- 审计方式：逐行阅读下列文件；用 `git diff 344852e 47f8f34 -- <点名文件>` 确认本次改动；本地用 Python 3.13.5 起了一个分块 SSE 测试服务，验证 `urllib` 的读取行为；未部署、未调用线上 DeepSeek、未打印任何密钥。
- `worker/test/copilot.test.ts` 未能运行：`worker/node_modules` 不存在，vitest 启动报 `Cannot find package 'vitest'`。没有执行 `npm ci`（会写入仓库目录）。因此下文所有结论均为静态审查加本地协议实验，不是跑测试得出的。
- 点名文件全部存在，无缺失：
  `worker/migrations/0004_copilot.sql`、`worker/src/index.ts`、`worker/src/types.ts`、`worker/wrangler.toml`、`worker/src/services/copilotAuth.ts`、`worker/src/services/deepseek.ts`、`worker/src/services/copilotTools.ts`、`worker/src/routes/copilot.ts`、`worker/test/copilot.test.ts`、`web/src/App.tsx`、`web/src/components/TopBar.tsx`、`web/src/api/copilot.ts`、`web/src/utils/audioWav.ts`、`web/src/components/CopilotDrawer.tsx`、`web/src/styles/index.css`、`web/src/components/PaperView.tsx`、`web/src/components/TodayMarketView.tsx`、`web/src/components/RealAccountReconciler.tsx`、`runner/local_hub.py`、`.github/workflows/deploy-cloudflare.yml`。
- 额外读取的文件（均为结论依赖的直接引用或协议定义）：
  - `worker/src/middleware/auth.ts`：`constantTimeEqual`、`humanAuth` 的实现。
  - `worker/src/validation.ts`：`isAllowedStrategyPath`、`specSchema`、日期校验。
  - `worker/src/services/paper.ts`：模拟盘 `curve` 的元组格式。
  - `worker/src/routes/public.ts`：`POST /api/jobs`、`POST /api/sweeps` 的校验，以及 `curve.json` 的读取方式。
  - `docs/web_gui/protocol_types.ts`：`CurveArtifact` 的字段定义（协议类型文件，不是其他 AI 的评审或设计文件）。
  - `web/src/utils/reconcile.ts`：`computeRealAccountReconcile`、`normalizeEtfCode`。
  - 未阅读 `docs/` 下其他 AI 的评审或设计文件，未读取任何 2026 封存数据或 vault 结果文件。

## 1. 总结论

**不通过。** 没有发现可以在未登录状态下绕过 `COPILOT_PASSPHRASE` 直接调用 DeepSeek 的路径，封存箱的读取侧拦截也基本成立。但有多个 P1 级的“必现或高概率坏功能”，以及多处费用与口径缺陷：

1. 实盘快照的现金字段名对不上（前端存 `availableCash`，副驾读 `cash`），勾选“附带实盘快照”后现金恒为 0，对账结果必然算错。
2. R2 `curve.json` 实际是 `{dates, total_value, ...}` 列式对象，回撤区间解析只认数组，`get_backtest_detail` 的 Top 3 回撤区间恒为空。
3. 录音 115 秒自动停止调用的是开始录音那次渲染里的旧闭包，`recording` 为 false，自动停止会再开一段新录音，而不是停止并转写。
4. Local Hub 用 `resp_obj.read(4096)` 读取分块 SSE，本地实验证明它会一直等到累计 4096 字节或流结束才返回，经 Mac mini 访问时逐字流式输出失效，客户端断开后的止损也会延迟。

费用侧：`/asr`、`/tts` 从不增加 `req_count`，只受 chat 次数间接限制；`/chat` 在结束时才记账，中断和出错都不记账；并发请求都能通过预检。每日 80 次上限可以被绕开。

统计：P0 = 0，P1 = 11，P2 = 20。

## 2. R1 鉴权 / 会话 / CSRF / Local Hub 信任边界

### 已核查通过

- **未配置口令时关闭**：`ACCESS_ENFORCE=0` 且没有 `COPILOT_PASSPHRASE`/`AI_ACCESS_PASSPHRASE` 时，模式为 `unconfigured`，返回 503（`worker/src/services/copilotAuth.ts:18-25`、`119-127`）。不会匿名放行。
- **口令模式必须带有效 Cookie**：`copilotAuth.ts:160-171` 只认签名通过且未过期的会话 Cookie。`/chat`、`/asr`、`/tts` 都经过 `ensureMutatingAuth`（`worker/src/routes/copilot.ts:54-62`、`223`、`492`、`549`）。没有找到绕过口令的路径。
- **Origin 伪造**：带 `Origin` 且不等于本站时，只有 `X-Local-Hub-Proxy: 1` 加正确的 `X-Runner-Token` 才放行（`copilotAuth.ts:176-189`）。`X-Local-Hub-Proxy` 本身不是凭证。
- **缺少 Origin 的情况**：只有匿名模式、Hub 令牌、或 `Sec-Fetch-Site: same-origin` 才放行（`copilotAuth.ts:191-206`）。现代浏览器的跨站请求会带 `Sec-Fetch-Site: cross-site`，并且 `SameSite=Strict`（`copilotAuth.ts:104`）也不会带上 Cookie，CSRF 风险低。
- **签名比较**：HMAC-SHA256，签名用 `constantTimeEqual` 比较，后者先做 SHA-256 再比较（`copilotAuth.ts:80`，`worker/src/middleware/auth.ts:6-15`），口令比较同样如此（`copilot.ts:143`）。
- **Cookie 属性**：`HttpOnly`、`SameSite=Strict`、`Path=/api/copilot`，HTTPS 下加 `Secure`（`copilotAuth.ts:99-108`）。

### R1-1 [P2] 登录失败计数存在读改写竞态，并发请求可突破 5 次锁定

- 位置：`worker/src/services/copilotAuth.ts:209-229`（先查锁定）、`231-261`（读 `fail_count` 后加一再写回）；`worker/src/routes/copilot.ts:126-158`。
- 复现：同一 IP 并发发出 N 个错误口令。所有请求都在任何一次写入之前读到“未锁定”，各自基于同一个旧 `fail_count` 计算，锁定前的尝试次数可以远超 5 次。现有测试只做了串行 5 次（`worker/test/copilot.test.ts:97-127`），覆盖不到并发。
- 影响：取决于口令强度。如果口令较短，爆破速度会明显上升。
- 最小修复：改成单条原子 SQL，例如 `INSERT ... ON CONFLICT DO UPDATE SET fail_count = fail_count + 1` 后再读回判断；或者用 Durable Object 按 IP 串行化。

### R1-2 [P2] 登出不吊销会话，Cookie 被复制后 30 天内一直有效

- 位置：`worker/src/routes/copilot.ts:166-172` 只下发 `Max-Age=0` 清掉浏览器里的 Cookie；令牌本身是无状态的 `v1.exp.nonce.sig`（`copilotAuth.ts:61-67`），服务端没有会话表，`nonce` 不参与校验（`copilotAuth.ts:69-81`）。
- 复现：登录后保存 Cookie，点“锁定副驾会话”，再用保存的 Cookie 调 `/api/copilot/chat`，仍然通过。
- 最小修复：签名载荷里加入一个服务端版本号（存在 D1 或 KV），登出或改口令时递增版本号，旧令牌全部失效。

### R1-3 [P2] Local Hub 默认监听全部网卡，并向任意局域网客户端注入“同源 Origin”和 Runner Token

- 位置：`runner/local_hub.py:1374`、`1380` 默认 `0.0.0.0`；`1119-1125` 代理时固定写入 `Origin: store.cf_api_base` 和 `X-Runner-Token`；`1128-1132` 原样转发浏览器 Cookie。
- 复现：局域网内任意设备向 `http://<Mac-IP>:8787/api/copilot/auth` 发请求。Hub 会把它包装成“来自云端同源、带 Runner Token”的请求，Worker 的 Origin 校验形同虚设（`copilotAuth.ts:177-178` 直接通过）。另外 Hub 在明文 HTTP 上无条件去掉 `Secure`（`local_hub.py:1146-1149`），局域网内可以嗅探到会话 Cookie。
- 影响：口令校验仍然存在，所以这不是直接绕过。但它把 Worker 侧的来源限制退化成“只靠口令和 Cookie”，而局域网明文传输又让 Cookie 更容易泄露。
- 最小修复：Hub 校验入站请求的 `Host`/`Origin` 是否为自身地址，不是则拒绝；Hub 若只给本机使用，默认绑定 `127.0.0.1`；局域网访问建议上 HTTPS 或至少提示风险。

### R1-4 [P2] `getClientIp` 在缺少 `CF-Connecting-IP` 时信任 `X-Forwarded-For`

- 位置：`worker/src/routes/copilot.ts:46-52`。
- 说明：经过 Cloudflare 边缘时 `CF-Connecting-IP` 由边缘写入，客户端无法伪造，线上没有问题。只有在本地 `wrangler dev` 或非 CF 前置场景下，客户端才能伪造 `X-Forwarded-For` 轮换 IP，绕开锁定。
- 最小修复：去掉 `X-Forwarded-For` 回退，缺失时统一记为 `unknown`。

### R1-5 [P2] 会话签名密钥默认由口令和 Runner Token 派生

- 位置：`copilotAuth.ts:27-32`。未配置 `COPILOT_COOKIE_SECRET` 时，密钥为 `口令::RUNNER_TOKEN::copilot-v1`。改口令会让所有会话失效，这一点可以接受；但如果口令弱，拿到一个有效 Cookie 的人可以离线验证口令猜测。`COPILOT_COOKIE_SECRET` 也没有出现在部署工作流同步的 secret 列表里（`.github/workflows/deploy-cloudflare.yml:124-148`）。
- 最小修复：部署时同步一个独立的随机 `COPILOT_COOKIE_SECRET`。

### R1-6 [P2] `access` 模式只检查 JWT 是否为三段，不验签

- 位置：`copilotAuth.ts:132-141`。当前 `ACCESS_ENFORCE = "0"`（`worker/wrangler.toml:32`），这段代码不会执行。一旦将来打开 `ACCESS_ENFORCE=1`，而边缘 Access 没有覆盖某个入口，伪造的 `a.b.c` 就能通过。
- 最小修复：在 Worker 内校验 Access JWT 的签名和 aud，与现有 `humanAuth` 的策略保持一致或更严。

## 3. R2 费用炸弹 / 配额绕过 / 并发 DoS

### R2-1 [P1] `/asr` 与 `/tts` 不计入 `req_count`，每日请求上限对它们基本无效

- 位置：`worker/src/routes/copilot.ts:496`、`553` 只检查 `req_count`/`total_tokens`；记账时只写 `asrSeconds`（`531-534`）和 `ttsChars`（`580-583`），没有 `reqCount`。`copilotAuth.ts:361-408` 也只累加传入的字段。
- 复现：登录后循环调用 `POST /api/copilot/asr` 或 `POST /api/copilot/tts`。只要当天 chat 次数没到 80，这些调用就永远不会被请求上限拦住。Token 上限也拦不住，因为 ASR/TTS 不产生 prompt/completion token。唯一的增长是 `est_usd`，而 `est_usd` 不参与任何熔断（`copilot.ts:64-81`）。
- 成本估算：按代码里的估价（`copilotAuth.ts:320-321`），单次 TTS 最多 4000 字（`copilot.ts:44`），约 0.09 美元；单次 ASR 最长约 120 秒，约 0.002 美元。价格本身来自代码注释，[未核实] 是否与当前官方价一致。持续刷一整天，费用没有上限。
- 最小修复：ASR/TTS 成功后 `reqCount: 1`；或者给 ASR 秒数、TTS 字符数、`est_usd` 设独立的每日上限，并在预检里检查。

### R2-2 [P1] `/chat` 结束时才记账，中断或出错的轮次完全不记账；预检与记账之间没有预占

- 位置：记账在正常流程末尾（`copilot.ts:430-438`）；`catch` 分支（`455-465`）不记账；中断分支 `456-457` 同样不记账。预检是一次普通读取（`231`、`64-81`）。
- 复现 A（中断）：发起 `/chat`，收到第一段输出后立刻 abort，然后重复。上游已经消耗的 token 不会进入账本，`req_count` 也不增加。断开后上游是否继续计费，[未核实]。
- 复现 B（并发）：`req_count = 79` 时并发发出 20 个 `/chat`，全部读到 79 并通过预检，最终一天的实际次数可以超过 80 加上并发数。
- 复现 C（出错）：上游在第 2 轮返回 5xx 时进入 `catch`，第 1 轮的 token 不记账。
- 最小修复：请求通过预检后立刻用原子语句 `req_count = req_count + 1` 预占；在 `finally` 中补记已产生的 token；并发上限可以用 Durable Object 或 D1 条件更新 `WHERE req_count < max` 实现。

### R2-3 [P1] 单轮工具调用数量没有上限，联网调用次数也没有上限

- 位置：`copilot.ts:41` 限制最多 4 轮工具，即最多 5 次模型调用（`334`、`379`）；但 `384-415` 会顺序执行模型在一轮里返回的全部 `tool_calls`，没有数量限制。`web_search`/`fetch_url` 只判断开关（`copilotTools.ts:1071`、`1113`），每次成功就加一（`1085`、`1120`），没有单轮或每日上限。
- 最坏情况：一轮里模型返回几十个 `web_search`/`fetch_url`，每个都会调用 DeepSeek 官方接口，并且串行执行，整轮耗时线性增长。`req_count` 只加 1。具体上限取决于模型单次能输出多少工具调用，[未核实]。
- 时间边界：所有上游 `fetch` 都没有超时（`deepseek.ts:110-118`、`307-315`、`342-350`、`379-386`、`418-431`），只有客户端断开时才会 abort。客户端一直连着而上游卡住时，请求会一直挂着，只靠每 10 秒一次的心跳维持（`copilot.ts:296-302`）。Local Hub 的 180 秒是 socket 空闲超时（`local_hub.py:1134`），心跳会不断刷新它，所以也不会触发。
- 最小修复：每轮最多执行 N 个工具调用（例如 4 个），单轮联网调用设上限；给每个上游请求加 `AbortSignal.any([signal, AbortSignal.timeout(...)])`，整轮再设一个总时限。

### R2-4 [P2] 工具结果截断会切断 JSON

- 位置：`worker/src/services/copilotTools.ts:574`，超过 9000 字符直接按字符截断并追加 `...(truncated)`，模型收到的是非法 JSON。`preview` 发给前端的是完整数据（`561`），不受影响。
- 最小修复：按字段裁剪（例如减少持仓或成交条数）后再序列化，保证输出仍是合法 JSON。

## 4. R3 DeepSeek 2026 官方 API 协议

### 已核查通过

- **同一请求内的工具轮次**：思考模式下，assistant 消息会带上 `reasoning_content` 和 `tool_calls`（`copilot.ts:371-377`）。官方 Thinking Mode 文档（https://api-docs.deepseek.com/guides/thinking_mode）写明：请求带 `tools` 时，之前各轮的 `reasoning_content` 必须完整回传，否则返回 400。这里符合要求。测试也断言了这一点（`worker/test/copilot.test.ts:258-260`）。
- **跨用户轮次**：前端会把上一轮最终回答的 `reasoning_content` 一起发送（`CopilotDrawer.tsx:480-487`），Worker 在思考模式下补齐该字段，缺失时填空串（`copilot.ts:263-269`）。历史里不包含上一轮中间的 tool_calls 消息，只保留最终回答。官方要求针对的是“带 tool_calls 的 assistant 消息”，历史里既然没有这类消息，按文档理解不应触发 400。这一点没有实际调用验证，[未核实]。
- **ASR/TTS/Search/Fetch 参数**：与官方文档一致。ASR 用 multipart `file`，上限 8 MiB、120 秒（`deepseek.ts:377-385`，`copilot.ts:43`、`518`），对应 https://api-docs.deepseek.com/guides/asr/ 。TTS 的 `voice_id` 为 `stella`/`tide`，`format: wav`，`filter_markdown: true`（`deepseek.ts:424-429`），对应 https://api-docs.deepseek.com/guides/tts/ 。Search 的 `query` 截到 128 字符，`count` 限制在 1 到 12（`deepseek.ts:296-306`），官方允许 1 到 50，对应 https://api-docs.deepseek.com/guides/search/ 。
- **SSE 解析**：忽略 `:` 开头的注释和心跳行（`deepseek.ts:157`），按行缓冲，能处理跨 chunk 的半行（`234-242`）；前端按空行分帧（`web/src/api/copilot.ts:234-244`）。
- **AbortSignal**：上游请求带 signal（`deepseek.ts:117`），客户端断开时通过 `cancel()`（`copilot.ts:475-477`）和请求自身的 signal（`280-284`）触发 abort。Worker 直连场景下的止损链路是完整的。经 Local Hub 的情况见 R8-1。
- **Context Cache 前缀**：system prompt 和工具定义都是固定内容、固定顺序（`copilotTools.ts:15-27`），动态上下文放在最后一条 user 消息里（`copilot.ts:274-277`），前缀稳定。

### R3-1 [P2] 历史消息长度上限可能导致后续提问直接失败

- 位置：`copilot.ts:176-177`，历史 assistant 的 `content` 上限 12000 字符，`reasoning_content` 上限 16000 字符。单次输出上限是 4096 token（`deepseek.ts:101`，`copilot.ts:356`），思考内容也计入输出。英文或 Markdown 表格较长时，字符数可能超过上限，zod 会拒绝整个请求。
- 复现：让副驾输出一篇很长的英文分析，再追问一句，如果上一轮内容超过 12000 字符，请求会失败。是否真的能超过，取决于分词比例，[未核实]。
- 最小修复：前端发送历史前先截断，或者服务端截断而不是拒绝。

### R3-2 [P2] 达到工具轮次上限时，如果模型仍返回 tool_calls，会把这些调用原样写进消息却不执行，然后直接结束

- 位置：`copilot.ts:371-379`。`round === MAX_TOOL_ROUNDS` 时先把带 `tool_calls` 的 assistant 消息推入 `messages`，然后 `break`，没有对应的 tool 结果。此时流程不会再请求上游，所以不会触发协议错误，但 `finalContent` 可能为空，用户看到一条空回答。
- 最小修复：最后一轮不传 `tools`，强制模型给出文字结论；回答为空时返回明确提示。

### R3-3 [P2] 上游错误正文会原样透传给前端

- 位置：`deepseek.ts:121-129`、`316-323`、`351-358`、`387-394`、`432-439` 把上游错误文本截取后拼进 message；`copilot.ts:459`、`539`、`595` 再返回给客户端。一般不会包含 Key，但会暴露上游细节。
- 最小修复：只返回映射后的错误码和固定文案，原文只写日志。

## 5. R4 2026 封存盲测箱与冻结策略

### 已核查通过

- `list_backtests` 在 SQL 层排除 `_rf_vault_`（不区分大小写）以及 `end_date >= 2026-01-01`（`copilotTools.ts:772-775`）。`end_date` 为 NULL 的行因为比较结果为 NULL，也会被排除。
- `get_backtest_detail` 先按 job_id 拦截 vault（`840-845`），读取后再按真实 job_id 和 `end_date` 拦截（`853-858`），拦截发生在读取 R2 之前（`861-863`）。
- `compare_backtests` 同时检查返回记录和请求的 id（`931-937`）。
- `propose_backtest_task` 校验策略路径（`1143`）、日期格式（`1149`）、日期先后（`1155`），并拦截 `end_date >= 2026-01-01`（`1161-1167`）。
- 副驾工具全部只读，没有任何写策略文件或写任务队列的工具。

### R4-1 [P1] 确认派发时前端直接调用 `/api/jobs` 与 `/api/sweeps`，这两个接口不拦截 2026，副驾的封存校验可以被客户端改包绕过

- 位置：`CopilotDrawer.tsx:682-705` 把 `prop.payload` 原样提交；`web/src/api/copilot.ts:290-304` 调 `/api/sweeps`；`CopilotDrawer.tsx:696` 调 `createJob`，即 `/api/jobs`。`worker/src/routes/public.ts:169-214` 与 `230-330` 只做 `specSchema` 校验，日期只要求是合法 ISO 日期且先后正确（`worker/src/validation.ts:6`、`43-46`），没有 2026 限制。`ACCESS_ENFORCE=0` 时 `humanAuth` 不要求身份（`worker/src/middleware/auth.ts:26-38`）。
- 复现：拿到一张合法提案卡片后，在浏览器开发者工具里改写请求，或者直接 `curl` `POST /api/jobs`，把 `end_date` 改成 `2026-06-30`，任务就会进入队列。
- 说明：这个公开写入口在本次改动之前就存在，不是副驾引入的。但副驾新增了“模型生成、用户一键确认”的派发路径，而确认环节完全信任客户端手里的 payload，服务端没有复核提案。副驾界面宣称“硬隔离 2026 封存箱”（`CopilotDrawer.tsx:953`），实际只在提案生成时校验了一次。
- 最小修复：新增 `POST /api/copilot/dispatch`，由服务端保存提案（或对提案签名），派发时重新校验 `end_date <= 2025-12-31`、策略路径和扫描点数；在 `/api/jobs` 与 `/api/sweeps` 层面统一加 2026 拦截，需要用户明确决定是否影响现有手动新建流程。

### R4-2 [P2] sweep 提案的参数键名没有按 `/api/sweeps` 的规则校验

- 位置：`copilotTools.ts:1181-1211` 只检查 `axis_x.key` 是字符串，没有检查 `/api/sweeps` 要求的标识符格式（`public.ts:221-228`）。点数按截断前的长度计算（`1189-1190`），提交时却截到 12 个（`1208-1210`），两者可能不一致。
- 影响：用户点确认后才失败，或者实际派发的点数和卡片显示不同。
- 最小修复：提案阶段复用 `sweepAxisSchema`，并在截断后重新计算点数。

## 6. R5 Prompt Injection / SSRF / XSS / 实盘隐私

### 已核查通过

- **SafeMarkdown 的 XSS**：所有文本都作为 React 子节点渲染，没有使用 `dangerouslySetInnerHTML`（`CopilotDrawer.tsx:121-168`、`171-316`）。Markdown 链接只接受 `http/https`（`124`），并带 `rel="noopener noreferrer"`（`147`）。
- **服务端不落库实盘快照**：快照只放在本次请求的工具上下文里（`copilot.ts:308`），没有任何写入 D1 或 R2 的代码。但它会进入发给 DeepSeek 的工具结果，这一点属于用户勾选后的预期行为。
- **误传**：只有勾选后才发送 `real_snapshot`（`CopilotDrawer.tsx:508`）；未附带时工具返回“未附带”（`copilotTools.ts:963-969`）。

### R5-1 [P1] 实盘快照会串组合：App 没有传 `portfolio_id`，读取函数会返回 localStorage 里第一个非空的组合快照

- 位置：`web/src/App.tsx:504-508` 传入的 `pageContext` 只有 `view`、`job_id`、`compare_ids`，没有 `portfolio_id`。`web/src/api/copilot.ts:312-318` 在没有 `portfolioId` 时遍历所有 `quant_real_reconcile_v1:` 键，返回第一个有持仓或现金的快照（`320-345`）。localStorage 的遍历顺序是插入顺序，与当前在模拟盘页选中的组合无关（选中状态在 `PaperView.tsx:148` 的组件内部）。
- 复现：分别在 Agg 和 Safe 两个组合的对账器里录入实盘持仓，打开副驾，勾选“附带实盘快照”，提问对账。上传的是先写入 localStorage 的那个组合，而界面只显示持仓只数（`CopilotDrawer.tsx:883`），不显示组合名，用户无法发现拿错了。
- 最小修复：把 PaperView 当前选中的 `portfolio_id` 提升到 App 并传入；读取时如果指定组合没有快照就返回 null，不要回退到其他组合；勾选框旁显示快照所属的组合名，并允许切换。

### R5-2 [P2] `fetch_url` 的 URL 校验很弱

- 位置：`deepseek.ts:339-341` 只检查以 `http(s)://` 开头且主机部分不含 `@`。`http://127.0.0.1`、`http://169.254.169.254`、`http://localhost`、非标准端口都能通过。Worker 自己不发起抓取，而是交给 DeepSeek 官方 Fetch API，所以不构成对 Cloudflare 内网的 SSRF。DeepSeek 侧是否拦截内网地址，[未核实]。另外，用户问题或持仓信息可能被模型拼进 URL 的查询参数，发给第三方站点。
- 最小修复：解析 URL，只允许 80/443 端口，拒绝 IP 字面量、localhost 和内网域名；只允许抓取本轮 `web_search` 结果里出现过的 URL。

### R5-3 [P2] 提示注入只能靠提示词防御，注入内容可以诱导生成提案卡片

- 位置：任务备注（`copilotTools.ts:823`、`892`）和网页内容（`1093`、`1130`）用 `<untrusted_data>`/`<untrusted_web_content>` 包裹，system prompt 第 6 条要求忽略其中的指令（`copilotTools.ts:24`）。这只是软约束。被注入的模型可以调用 `propose_backtest_task`，生成一张看似正常的卡片。
- 影响：提案不会自动执行，需要用户点击确认（`CopilotDrawer.tsx:1143-1152`），所以不会直接污染队列。但如果卡片标题有误导性，用户可能误点。另外，确认时不展示 `notes` 全文（`1108-1124`）。
- 最小修复：卡片上完整展示 `notes` 和参数；对来自联网内容的轮次，在卡片上标注“本提案生成时参考了外部网页”。

### R5-4 [P2] 证据链接没有校验协议

- 位置：`CopilotDrawer.tsx:1016-1024`，`href={lk.url}` 直接使用搜索结果或抓取结果里的 URL（`copilotTools.ts:1102-1107`、`1132`）。React 会拦截 `javascript:` 链接，但其他协议没有限制。
- 最小修复：渲染前检查 URL 是否以 `http://` 或 `https://` 开头，否则只显示文本。

### R5-5 [P2] 表格紧跟在段落后面时不会被识别为表格

- 位置：`CopilotDrawer.tsx:295-307`。段落收集的停止条件不包含表格行，所以“文字说明”下一行直接接表格时，表格会被并入段落，以纯文本显示。另外，单元格里如果有转义的竖线，按 `|` 拆分会错列（`203-209`）。
- 正则回溯：`124` 和 `201` 的正则都没有嵌套量词，没有发现灾难性回溯。
- 最小修复：段落停止条件加上“下一行是表格分隔行”的判断。

## 7. R6 数值口径与防幻觉

### R6-1 [P1] 实盘快照的现金字段名不一致，现金恒为 0

- 位置：对账器持久化的字段是 `availableCash`（`RealAccountReconciler.tsx:113-120`，读取处 `56`）。副驾读取的是 `parsed?.cash`（`web/src/api/copilot.ts:335`），没有兼容 `availableCash`。
- 复现：在对账器里录入现金 100000 和若干持仓，副驾勾选“附带实盘快照”。请求里的 `cash` 为 0。`reconcile_real_account` 用 `cash + holdingsVal` 作为总资产（`copilotTools.ts:1011-1012`），总资产被低估，实际权重（`1021`）、目标金额（`1023`）和差额（`1024`）全部偏移。如果用户只录了现金、没有持仓，`holdings.length > 0 || cash > 0` 为 false（`copilot.ts:336`，此处指 `web/src/api/copilot.ts:336`），快照直接被判定为不存在。
- 最小修复：`cash: Number(parsed?.availableCash ?? parsed?.cash) || 0`。

### R6-2 [P1] `extractCurveDrawdownWindows` 无法解析 R2 `curve.json` 的真实格式，回撤区间恒为空

- 位置：`worker/src/routes/public.ts:408` 把 `runs/<jobId>/curve.json` 当作 `CurveArtifact` 读取，并使用 `curve.dates`（`411`、`416`）。`docs/web_gui/protocol_types.ts:170-178` 定义它是列式对象：`dates`、`strategy_ret`、`total_value`、`drawdown` 等并列数组。
- 解析逻辑：`copilotTools.ts:865-872` 只接受顶层数组，或者 `points`、`curve` 数组，否则为 `[]`。`413-428` 也只处理行数组或行对象。
- 结果：`get_backtest_detail` 的 `top_drawdown_windows` 恒为 `[]`（`907`），而且不会报错。模型可能据此说“没有明显回撤”，或者凭 `max_drawdown_pct` 自行描述区间。工具描述却承诺“精确计算 Top 3 最大回撤区间”（`102`）。
- 模拟盘路径不受影响：`paper.ts` 中的 curve 是 `[date, total_value, strat_ret_pct, bench_ret_pct, dd_pct]` 元组（`worker/src/services/paper.ts:55`），`row[1]` 是 total_value（`copilotTools.ts:414-419`），这部分已核查通过。
- 最小修复：如果 `parsed.dates` 和 `parsed.total_value` 都是数组，就按下标组装成行；结果为空时返回 `drawdown_windows_unavailable: true`，不要静默返回空数组。

### R6-3 [P1] `reconcile_real_account` 与前端对账器的计算口径不一致

- 位置与差异：
  - 目标权重：前端按 `weightMode` 选择 `strategy_target_weights` 或 `target_weights`，都没有时才退回当前持仓权重（`RealAccountReconciler.tsx:153-167`）。副驾固定使用 `paper.holdings` 的 `weight_pct`（`copilotTools.ts:1018-1020`），完全忽略快照里的 `weight_mode`（`worker/src/routes/copilot.ts:198` 接收了该字段但没有使用）。
  - 价格优先级：前端是实时行情优先，手动价只在没有其他价格时使用（`RealAccountReconciler.tsx:170-200`）。副驾是手动价优先（`copilotTools.ts:1005-1006`），而且实时价来自今日市场持仓，不含用户额外添加的代码。
  - 代码规范化：前端用 `normalizeEtfCode` 把 `510300`、`510300.SH` 统一成 `510300.XSHG`（`web/src/utils/reconcile.ts:64-76`，`RealAccountReconciler.tsx:208`）。副驾直接用原始字符串比较（`copilotTools.ts:1002`、`1018`），代码写法不同就会被当成两只标的，一只显示“未持有”，一只显示“目标为 0”。
  - 手数：副驾用 `Math.round(diffYuan / (px * 100))`（`1025`）。前端卖出向下取整到手，并受最小交易额限制（`web/src/utils/reconcile.ts:211-215`），清仓时卖出全部份额（`203-210`）。
  - 现金：见 R6-1。
- 影响：同一个账户，副驾给出的偏离和手数可能与页面对账器不同，用户会按错误的数字下单。
- 最小修复：Worker 侧复用同一套口径。至少要做到：规范化代码、按 `weight_mode` 选择目标权重、价格优先级与前端一致、手数向下取整并处理清仓。同时在结果里注明口径。

### R6-4 [P2] `verifyResponseNumbers` 盲区较多，界面上的“数字已核对”容易误导

- 位置：`copilotTools.ts:351-383`。
  - 只检查带 `%` 的数字（`358`），金额、净值、手数、日期都不检查。
  - 跳过 0、10、20、30、50、60、80、100（`369`）。
  - 允许绝对值相等（`375`），符号写反也能通过。
  - 允许乘以 100 匹配（`374`），小数形式和百分比形式会被混为一谈。
  - 数字池收集工具返回的全部数字，也包括网页内容里的数字（`553`），外部数字可以为内部数字“背书”。
  - 没有调用任何工具时数字池为空，直接返回 `checked_count: 0`（`355-357`），前端此时不显示任何核对结果（`CopilotDrawer.tsx:1209`）。完全凭空编造的回答反而不会被标记。
- 最小修复：没有证据时显示“未引用数据证据”；核对时区分正负号；数字池排除网页来源；文案改成“百分比抽查”。

### R6-5 [P2] `get_today_market_summary` 与 `get_paper_portfolio` 的数据取舍

- `get_today_market_summary`：只返回约 30 分钟一个点的 checkpoints（`copilotTools.ts:390-401`、`601-608`），不返回 242 分钟的完整分时。这是控制上下文长度的取舍，可以接受，但用户问具体分钟时模型拿不到数据，需要在工具结果里说明是采样值。
- `get_paper_portfolio`：指定 `portfolio_id` 时不过滤 `enabled`（`693-698`），不指定时只取最近更新的 6 个启用组合（`699-701`）。`recent_20d_return_pct` 用 `curve[1]`（total_value）计算（`723-726`），如果期间有出入金，这个数字会失真。[未核实] 模拟盘是否存在出入金。
- 回撤区间的 `duration_days` 用的是数组下标差（`457`、`482`），是交易日数，字段名容易被理解成自然日。

## 8. R7 前端真机（iPhone Safari PWA / iPad / 桌面 + 语音）

### R7-1 [P1] 录音 115 秒自动停止会因为旧闭包而重新开始录音

- 位置：`CopilotDrawer.tsx:622-630`。定时器在“开始录音”那次调用中创建，回调里调用 `handleToggleVoiceRecord`。这个函数来自开始录音时的那次渲染，当时 `recording` 还是 `false`（`348`）。定时器创建后不会更新，所以 115 秒后执行的仍是旧闭包。
- 复现：开始录音后不做任何操作，等到 115 秒。`recording && recorderRef.current`（`592`）为 false，于是走到 `617-619`，调用 `startWavRecording()` 新开一段录音，覆盖 `recorderRef.current`。原来的 `MediaStream` 没有停止，麦克风一直占用；原来的定时器也没有清除，`recordTimerRef` 被新定时器覆盖，界面仍显示“录音中”。用户再点麦克风时，停止的是第二段录音。
- 另外，`setRecordSec` 的更新函数里有副作用（`623-628`），在 React StrictMode 下可能被调用两次。
- 最小修复：用 `recorderRef` 判断是否在录音，不依赖 `recording` 状态；或者把停止逻辑放进 ref，每次渲染都更新；副作用移出状态更新函数。

### R7-2 [P1] iOS Safari 上 TTS 在异步请求之后调用 `audio.play()`，很可能被自动播放策略拦截

- 位置：`CopilotDrawer.tsx:659` 先 `await synthesizeCopilotSpeech`，然后才创建 `new Audio(url)` 并 `await audio.play()`（`663`、`672`）。
- 说明：iOS Safari 要求播放由用户手势直接触发，经过网络等待后，手势授权通常已经失效，`play()` 会 reject，进入 `673-677` 显示错误。这一点是根据平台规则推断的，[未核实] 真机表现。
- 最小修复：在点击事件里同步创建并解锁一个 `Audio` 元素（先播放静音），请求返回后再替换 `src` 并播放；失败时给出“点此播放”按钮。

### R7-3 `pageContext` 缺少 `portfolio_id`

- 位置：`App.tsx:504-508`。后果与分级见 R5-1（P1）。另外，服务端会把 `active_portfolio_id` 写进上下文（`worker/src/routes/copilot.ts:249`），但前端从来不传，这个字段恒为 null，模型无法知道用户当前看的是哪个模拟盘。

### R7-4 [P2] 其他语音与设备问题

- `audioWav.ts:99-101`：浏览器不支持 `MediaRecorder` 时会直接抛出异常。iOS 14.3 之前没有 `MediaRecorder`，这类设备无法录音。[未核实] 当前用户设备版本。
- `audioWav.ts:138-143`：在停止录音之后才创建 `AudioContext` 并调用 `decodeAudioData`。iOS 对 mp4 录音的解码兼容性需要真机验证，[未核实]。
- `audioWav.ts:124-134`：等待 `onstop` 没有超时。如果 `stop()` 后没有触发 `onstop`，界面会一直停在“识别中”。
- 大小：16kHz 单声道 16 位、120 秒约 3.84 MB，低于 8 MiB，正常情况下不会超限。已核查通过。
- 关闭抽屉会卸载组件（`App.tsx:499`），对话记录随之清空；卸载时会中止请求（`CopilotDrawer.tsx:419-426`）。属于体验问题。
- 抽屉头部没有 `safe-area-inset-top`（`web/src/styles/index.css:4020-4028`），输入区有底部安全区（`4616`）。iPhone PWA 全屏时，头部可能被刘海遮挡。[未核实] 真机表现。

### R7-5 [P2] TopBar 新增按钮的布局风险（静态判断）

- 位置：`TopBar.tsx:154-166` 新增按钮；`index.css:3959-3968` 设置 `flex-shrink: 0` 和 `white-space: nowrap`；`3977-3984` 在宽度不超过 1120px 时隐藏文字，只保留图标；901 到 1220px 之间已有紧凑样式（`3845-3861`）。
- 判断：`topbar-inner` 是 `space-between` 布局（`144-152`），`nav-tabs` 不收缩（`211`）。1221 到 1360px 之间，品牌副标题已隐藏（`232-236`），新增一个按钮，在 1221px 附近可能挤压。390px 手机上导航标签隐藏（`1322-1324`），按钮只显示图标，风险较低。没有做真机或浏览器截图，[未核实]。
- 最小修复：在 1221 到 1360px 之间也隐藏按钮文字，或者允许品牌区收缩。

## 9. R8 Mac mini Local Hub 流式代理

### R8-1 [P1] `resp_obj.read(4096)` 读取分块响应时会攒够数据才返回，流式输出失效，断开止损延迟

- 位置：`runner/local_hub.py:1154-1158`。
- 实证：本地起了一个 `Transfer-Encoding: chunked` 的 SSE 服务，每 1 秒发送一个约 36 字节的事件，共 4 个。用 `read(4096)` 读取时，只在第 4.0 秒流结束时一次性返回全部 144 字节；用 `read1(4096)` 则在 0、1、2、3 秒分别返回。原因是 CPython 3.13 的 `HTTPResponse._read_chunked(amt)` 会循环读取，直到凑满 amt 字节或响应结束。
- 影响：经 Mac mini 访问时，回答不会逐字出现，而是长时间没有输出，最后整段出现。用户点“停止”或关闭页面后，Hub 正阻塞在 `read(4096)` 中，要等到上游继续发出足够的数据或结束，才会执行写入并发现连接已断开（`1159-1160`）。在此之前，Worker 与 DeepSeek 之间的连接不会被关闭，止损延迟。Hub 是多线程的（`1358-1359`），不会阻塞其他请求，但每个流都会占用一个线程。
- 最小修复：改用 `resp_obj.read1(4096)`；客户端断开后主动 `resp_obj.close()`，让上游感知断开。

### R8-2 [P2] 代理的其他问题

- 响应头：没有转发 `Content-Length`，使用 `Connection: close`（`local_hub.py:1143-1147`），客户端读到连接关闭为止，对 SSE 和 WAV 都可以。已核查通过。
- `Set-Cookie` 无条件去掉 `Secure`（`1146-1149`），见 R1-3。
- 请求体：非 ASR 请求上限 512 KiB（`1106`），Worker 对 JSON 的上限是 256 KiB（`worker/src/index.ts:21-25`），不一致，但不构成漏洞。
- 没有请求体长度时按 0 处理（`1109-1113`），chunked 上传的请求体会丢失。浏览器 `fetch` 一般会带 `Content-Length`，影响有限。
- 上游异常时把异常文本返回给客户端（`1174`），会暴露内部地址信息。

## 10. 部署流

- `.github/workflows/deploy-cloudflare.yml:104-111` 会应用 D1 迁移，`0004_copilot.sql` 会被执行。已核查通过。
- `:122-148` 在部署之后才同步 `DEEPSEEK_API_KEY` 与 `COPILOT_PASSPHRASE`。首次部署时，从部署完成到 secret 写入之间有一小段时间处于 `unconfigured` 状态，此时接口返回 503，是安全的。secret 为空时不会覆盖已有值。已核查通过。
- `COPILOT_COOKIE_SECRET` 没有被同步，见 R1-5。

## 11. 建议追加的红队回归测试用例

1. 并发 20 个错误口令，断言失败计数和锁定不会被竞态绕过。
2. 登录、登出后，用登出前保存的 Cookie 调 `/chat`，断言返回 401（在实现吊销之后）。
3. 缺少 `Origin` 且 `Sec-Fetch-Site: cross-site` 时调用 `/chat`，断言 401；伪造 `X-Local-Hub-Proxy: 1` 但不带正确 Runner Token，断言 401。
4. 连续调用 `/asr` 或 `/tts` 超过每日上限，断言被 429 拦截。
5. `req_count = max - 1` 时并发发出多个 `/chat`，断言实际执行次数不超过上限。
6. `/chat` 在输出中途 abort，断言已经产生的用量被记账。
7. 模拟模型一轮返回 20 个 `web_search`，断言实际执行数量受到上限约束。
8. 模拟上游一直不返回，断言在设定的超时后返回错误事件。
9. 用 `{dates: [...], total_value: [...]}` 格式的 `curve.json` 调用 `get_backtest_detail`，断言 `top_drawdown_windows` 非空，且最大回撤与 `max_drawdown_pct` 接近。
10. localStorage 中存入 `{availableCash: "100000", holdings: [...]}`，断言 `loadLocalRealSnapshot` 返回的 `cash` 为 100000。
11. localStorage 中存入两个组合的快照，并指定 `portfolio_id`，断言只返回该组合的快照；未指定时不应返回其他组合。
12. 同一份实盘输入分别经过前端 `computeRealAccountReconcile` 和 `reconcile_real_account`，断言总资产、权重差、建议手数一致；代码写成 `510300` 与 `510300.XSHG` 时也应一致。
13. 通过派发接口提交 `end_date = 2026-06-30` 的提案 payload，断言被拒绝（在实现服务端复核之后）。
14. `propose_backtest_task` 的 sweep 使用非法参数键名，断言在提案阶段就被拒绝。
15. 不调用任何工具、直接输出带百分比的回答，断言前端显示“未引用数据证据”，而不是不显示。
16. 前端组件测试：录音开始后推进定时器到 116 秒，断言录音被停止并进入转写，而不是新建录音会话。
17. 历史 assistant 内容超过 12000 字符时追问，断言请求不会因为校验失败而中断。
18. Local Hub 代理测试：上游每秒发送一个 SSE 事件，断言客户端在 1.5 秒内收到第一个事件；客户端中途断开，断言上游连接在 1 秒内被关闭。
19. 通过 Local Hub 发送 `Origin: http://evil.lan` 的请求，断言 Hub 拒绝（在实现 Hub 来源校验之后）。
20. 视口宽度分别为 1221、1280、1360、390px 时截图，断言 TopBar 没有横向溢出。

## 12. 未能核实的事项

- `worker/test/copilot.test.ts` 没有运行（依赖未安装）。
- 没有调用线上 DeepSeek，跨轮历史省略中间 tool_calls 消息是否会触发 400，只能依据官方文档推断。
- iOS 真机上的 TTS 自动播放、`decodeAudioData` 兼容性、刘海遮挡，以及 TopBar 在各宽度下的溢出，都没有真机验证。
- 客户端断开后 DeepSeek 是否停止计费。
- DeepSeek Fetch API 是否拦截内网地址。
- 代码中使用的 ASR/TTS/搜索单价是否与当前官方价格一致。
