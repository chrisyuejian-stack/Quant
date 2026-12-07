# 线上回测 GUI v1 审查（Grok → Gemini 下一轮）

- **作者**：Grok
- **日期**：2026-12-07
- **审查基线**：`main` @ `e36fcad`（`[tools] 加固 Cloudflare TLS ... (#12)`）。这是当时的最新 `main`，包含已上线的 `web/`、`worker/`，以及刚合入的 M2（`c6ff01d`，`engine/artifacts.py`、`runner/cf_client.py`、`runner/mac_runner.py`）。
- **生产**：`https://quant.chrisyuejian.app` 可访问。下面的接口结论都是当天直接请求得到的，不是推测。
- **这份 PR 做什么**：只交付迭代简报。不改策略、不改撮合、不重写 GUI。Gemini 按优先级开小 PR 即可。
- **署名约定**：修某一条时在 `STATE.md` 工作记录里引用本文的编号（如 `P0-2`）。

## 0. 怎么用

1. 先做全部 **P0**。P0 没关掉之前，不要用这个控制台的收益数字做加仓或「对账已通过」的判断。
2. 每一条都给了文件位置和建议改法。可以一条一个 PR，也可以把同一区域的两条并在一个 PR 里，但不要顺手重写第 2 节点名保留的部分。
3. M2 引擎和执行器已经在 `main` 上，而且 Mac mini 已经在打生产心跳。下面有些问题要同时改 `runner/` 和 `web/`，这是为了让已经在跑的链闭合，不是把 M2 推倒重做。
4. Cloudflare Access 要 User 在 Zero Trust 里点一次。代码可以先做成「缺 JWT 就拒绝写操作」，但**先确认 Access 已套上再把开关默认打开**，否则陈会把自己锁在门外。`STATE.md` 里 Gemini 已经把这件事列进队列，本文把它升成 P0，因为生产现在是开的。

## 1. 生产实测（2026-12-07 08:40–08:55 UTC）

桌面队列（约 08:41，当时还是两个排队任务，执行器无心跳）：

![桌面队列：两个任务排队，Mac mini 离线，没有离线告警条](review_assets/2026-12-07-desktop-queue.png)

手机宽度（约 08:52，第三个任务已经卡在上传，KPI 仍显示运行/排队 0/0）：

![手机队列：实时条盖住过期进度，底部导航裁切宽表](review_assets/2026-12-07-mobile-queue.png)

同一时刻接口（无 Cookie、无 Access 头）：

| 探测 | 结果 |
|---|---|
| `GET /` | 200，直接是 SPA HTML，没有跳到 Cloudflare Access 登录 |
| `GET /api/overview`、`GET /api/jobs`、`GET /api/strategies` | 200 JSON |
| `POST /api/jobs`，body `{}`，不带 `Origin` | **400** `INVALID_REQUEST`（请求已经进入业务校验，不是 401） |
| `POST /api/jobs`，带 `Origin: https://evil.example` | 401 `INVALID_ORIGIN`（只挡了跨站 Origin，不挡没有 Origin 的客户端） |
| `POST /api/jobs/does-not-exist/cancel` | **404** `JOB_NOT_FOUND`（取消路由同样没有登录） |
| `POST /api/runner/heartbeat` 无 token | 401 `UNAUTHORIZED`（Runner token 已配置，这条是好的） |
| `POST /api/webhook/github` | 503 `WEBHOOK_DISABLED`（密钥未配时失败关闭，这条是好的） |
| `GET /api/jobs/<id>/artifacts/log.txt` | 200，`content-length` 约 **1.09 MB**，未登录即可下载 |
| `GET .../transactions.json`（已完成任务） | 200，约 100 KB 逐笔成交，未登录即可下载 |

08:52 的队列快照：

- `stats`：`total=3, queued=0, running=0, uploading=1, done=2`
- `runner.online=false`，`last_seen_at=2026-12-07T08:50:10.797Z`，`code_sha=55a5318`。这个短 SHA 在当时的 `origin/main` 和 `origin/runner-results` 上都找不到。
- `overview.runner` 把 D1 行原样展开，响应里同时有 `data_summary` 和原始列 `data_summary_json`，包含 Mac 上的数据目录绝对路径。
- 活跃任务 `2026-12-07_8ca8d107de6c4f94_gui`：`jobs.status=uploading`，`runs.status=running`，`artifact_files=[]`。`job_live` 停在 `seq=5`、`2025-01-09`、`55.94%`，`updated_at=2026-12-07T08:48:48.787Z`。
- 这个任务的 R2 上 **已经有** `curve.json`、`positions.json`、`signals.json`、`log.txt`，**没有** `transactions.json`。`origin/runner-results` 上 **没有任何** 这个 `job_id` 的 `status.json` / `summary.json`。Git 真相源和 D1/R2 已经分叉。
- 两个已完成任务（`2026-12-02_001_v219_reconcile`、`2026-12-07_ff56535996d74a81_gui`）摘要一致：本地收益 **8.07%**，基准 **23.69%**，最大回撤 **-29.58%**，对账 `return_diff_pp=-77.67`（聚宽参考 85.74%），订单召回 77.26% / 精确率 81.84%（401/519）。信号 `raw_act 175/176`、`conf_act 174/176`，不一致日落在 `2025-07-25` 与 `2025-08-01`。这和 `STATE.md` 里 Gemini 写的复权因子结论一致，GUI 没有把它做成一眼能看见的失败。
- `2026-12-07_ff56535996d74a81_gui` 已是 `done`，但 `signals.json` 返回 404。`2026-12-02_001_v219_reconcile` 的 `artifact_files` 里没有 `curve.json`，R2 上却有这份文件。

审查过程没有成功创建或取消任何真实任务。

## 2. 已经扎实，不要推倒重写

这些部分和协议是对齐的，下一轮在上面打补丁，不要换框架、不要换表、不要换路由形状。

- **状态机名字和 D1 五张表**：`queued → running → uploading → done|failed|cancelled`，外加 `commands`。见 `worker/migrations/0001_init.sql`。不要再加一个落库的 `stale_queued`；协议要求离线告警是前端派生态。
- **GitHub-first 创建**：`worker/src/routes/public.ts` 的 `POST /jobs` 先写 `main` 的 `jobs/<id>/spec.json`，成功后再写 D1；GitHub 冲突返回 409；D1 失败返回 503 `JOB_MIRROR_PENDING` 而不是删掉已提交的 spec。这是对的。
- **Runner 鉴权**：`worker/src/middleware/auth.ts` 的 `constantTimeEqual`（先 SHA-256 再 `timingSafeEqual`）和 webhook HMAC。生产上无 token 的心跳确实是 401，未配置 webhook secret 时是 503。
- **产物白名单**：`worker/src/types.ts` 的 `artifacts` 八个文件名，读写都走 `artifactName()`。路径穿越测试在 `worker/test/api.test.ts`。不要改成「允许任意 key」。
- **进度 CAS**：`worker/src/routes/runner.ts` 用 `seq` 比较并 `WHERE job_live.seq=?` 写回，曲线截断 5000 点、日志尾 80 行。方向正确。
- **Claim 互斥**：`INSERT OR IGNORE` + host/pid/code_sha 校验，第二个进程 409。保留。
- **服务端对比对齐**：`GET /api/compare` 按日期并集对齐、缺口填 `null`，只返回有差异的 `params_override`。算法可以留着，问题是 **UI 根本没调用它**（见 P1-1）。
- **前端信息架构**：队列 / 详情 / 对比、新建抽屉、2 秒 live 轮询、净值+回撤双轴、月度热力、6 类堆叠、Kernel `markArea`、成交归因、对账页。这些视图和 `docs/web_gui/design_synthesis_draft.md` 的 V1 范围一致，缺的是状态诚实和对比正确性，不是缺页面。
- **新建任务表单**：日期、资金、`price_mode`、对账开关、参数 JSON 校验，在 `web/src/components/NewJobModal.tsx`。字段集合可以留。
- **M2 的降级**：`CFClient.enabled` 为假时静默 No-Op，回测主线程不直接打网络，`engine/backtester.py` 的 `progress_cb` / `should_cancel` 包在 try 里。这个边界保留。
- **部署骨架**：`workers_dev = false`、自定义域名、`run_worker_first = ["/api/*"]`、CI 三件套（python / worker / web）通过后 squash 合并，再 `workflow_call` 部署。不要拆掉这条链。

## 3. P0

### P0-1 公网可以读写成交和日志，也可以改队列

- **区域**：security / ops
- **位置**：`worker/src/middleware/auth.ts`（`humanAuth`）、`worker/wrangler.toml` 第 27–30 行注释、`worker/src/index.ts` 的路由挂载。生产域名没有 Access。
- **为什么错**：`humanAuth` 只有在配置了 `ACCESS_EMAIL` 时才比对 `Cf-Access-Authenticated-User-Email`，否则直接放行。仓库是公开的，Worker 自己不校验 `Cf-Access-Jwt-Assertion`。注释里写的 Access 策略并没有生效。生产实测：不带任何身份就能 `GET` 任务、策略、1 MB 日志和逐笔成交；不带 `Origin` 的 `POST /api/jobs` 会进入校验；取消接口同样可达。同源检查只在浏览器带了错误 `Origin` 时有用，挡不住 curl、脚本和「打开这个公开网页再点新建」。
- **后果**：任何人都可以往 `main` 提交 `jobs/*/spec.json`（Worker 的 GitHub token 有 Contents 写权限，提交不走 PR），可以取消陈正在跑的任务，可以在对账产物上来之后把成交明细和日志整份拉走。规格本身会进公开 Git，但 R2 上的 `log.txt` / `transactions.json` **不在 Git 里**，现在却是匿名可读的。
- **建议修复**：
  1. User 在 Cloudflare Zero Trust 给 `quant.chrisyuejian.app/*` 加 Access（邮箱 OTP 即可）。只 Bypass `/api/runner/*` 和 `/api/webhook/github`。不要 Bypass 整个 `/api/*`。
  2. Gemini 在 `humanAuth` 里增加失败关闭：环境变量 `ACCESS_ENFORCE=1` 时，人类路由必须带非空的 `Cf-Access-Jwt-Assertion`。只比对可被调用方伪造的 email 头不够。Access 确认已经套上之后，再把 `wrangler.toml` 的 `[vars]` 设为 `ACCESS_ENFORCE=1` 并部署。在那之前不要默认打开，避免把陈锁在外面。
  3. `GET` 产物和 `POST /api/jobs`、`POST /api/sync`、`POST /api/jobs/:id/cancel` 用同一条规则。读日志和创建任务是同一类风险。
  4. `overview` 不要 `...runner` 把 D1 行摊开。只返回协议里的 `RunnerStatus` 字段，去掉 `data_summary_json` 原文。数据目录这种本机路径没有必要出现在 JSON 里。
- **验收**：未登录 `GET /api/overview` 和 `GET /api/jobs/<id>/artifacts/log.txt` 都是 401；带 Access 会话的浏览器仍能建任务；无 token 的 `/api/runner/heartbeat` 仍是 401。

### P0-2 演示模式会把「85.74% 的官方曲线」装成本地结果

- **区域**：logic / UI
- **位置**：`web/src/api/client.ts` 的 `demoMode`、`getOverview`、`getJobs`、`getJobDetail`；夹具 `web/src/mock/v219Data.json`；横幅文案 `web/src/components/TopBar.tsx`。
- **为什么错**：任意一次 `/api/*` 失败（500、超时、Access 登录页的 HTML、`NOT_JSON_API`）都会把全局 `demoMode` 设为 true，然后返回内存里的三条假任务。其中一条是「运行中」，收益按真实 V2.19 夹具乘上系数；已完成夹具的总收益是 **85.74%**、对账召回 **100%**。这正是聚宽官方数，不是今天本地引擎的 **8.07%**。横幅写的是「当前展示真实 Adaptive Satellite V2.19 回测数据」，读起来像真的。
- **竞态**：`App.refreshAll` 用 `Promise.all([getOverview(), getJobs()])`。`getOverview` 成功会把 `demoMode` 置回 false，`getJobs` 失败会置 true 并返回假列表。两个请求并行时，界面可以是「真的执行器状态 + 假的任务列表」。下一轮轮询再翻回去。
- **建议修复**：删掉「失败就换成夹具」这条生产路径。夹具只允许 `import.meta.env.DEV` 或显式 `?demo=1`。生产上请求失败就显示错误条和重试，列表保持上一次成功的数据或空态，**绝不要填 85.74%**。`getOverview` 和 `getJobs` 不要各写各的 `demoMode` 开关。
- **验收**：把 `/api/jobs` 打成 500 时，页面出现错误，不出现 `2026-12-06_002_confirm_fix_live`，也不出现 85.74%。

### P0-3 一次上传可以把整个执行器卡住，GUI 还在播过期的 56%

- **区域**：logic / UI / ops
- **位置**：
  - `runner/mac_runner.py`：`execute_job` 在回测结束后才上传，`reporter.stop()` 之后主线程不再发心跳；`fcntl` 锁包住整个 `main()`；`safe_push_results` 吞掉 Git 错误。
  - `runner/cf_client.py`：`upload_artifact` 单文件 `timeout=30`、`retries=5`，失败只打印警告并返回 false；`ProgressReporter._maybe_heartbeat` 只在进度线程里、间隔 25 秒，上传阶段线程已经停了。
  - `worker/src/routes/runner.ts`：第一个成功的 `PUT` 就把 `jobs.status` 改成 `uploading`（约第 223–227 行），不改 `runs.status`，也不写 `artifact_files`。
  - `web/src/components/JobDetailView.tsx`：`isRunning` 把 `uploading` 算作实时任务（约第 58 行）。实时视图走 `job_live`，**只有非 running 才去拉 R2**（约第 76–78 行）。
  - `web/src/components/JobsView.tsx`：实时条要求 `active.live`（约第 74 行）；KPI 只显示 `running/queued`（约第 117–121 行），没有 `uploading`。
- **生产上已经发生**：`2026-12-07_8ca8d107de6c4f94_gui` 的曲线和日志已经在 R2，成交 JSON 还没有，`job_live` 停在 55.94% / `2025-01-09`，心跳停在 08:50:10，`runner-results` 上没有这个任务。页面会一直画那条半截实时曲线，不会去画已经上传的 `curve.json`。锁还被这个进程拿着的话，后面的任务都不会开始。
- **为什么会这样**：
  1. 全样本回测大约十几秒（`STATE.md` 记了 13.13 秒），而 `ProgressReporter.emit` 对非 `is_final` 的样本做 2 秒节流，并且丢掉的是窗口里**后到的**样本，不是旧样本。所以 live 可以长期停在中段日期。`is_final` 若在 `stop()` 的 3 秒排空窗口里没发出去，就不会再补。
  2. 上传在 `complete_job` 和 `write_status('done')` **之前**。中间任意一个大 CSV（`position.csv`）若碰上 TLS 挂起，心跳、Git 完成提交、D1 `done` 全部停住。`jobs` 已经是 `uploading`，`runs` 仍是 `running`。
  3. 单个文件失败被吃掉，循环继续，所以会出现「done 或 uploading，但 8 个文件缺一口」的现状（`ff5653` 缺 `signals.json`，基线任务的 `artifact_files` 和 R2 不一致）。
  4. `safe_push_results` 失败只打日志。开始执行的 `status.json` 没推上去时，Git 侧就像这个任务不存在；D1 侧却是 uploading。
- **建议修复**（runner 和 UI 都要动，worker 只做很小的状态修补）：
  1. 心跳放到独立定时线程，上传和回测期间都每 15 秒打一次，直到 `finally`。协议里的离线阈值是 90 秒。
  2. 每个产物上传有硬截止时间。失败记入列表，**不要**因为一个文件阻止 `complete_job(status=done)`。`artifact_files` 只列真正传成功的名字。缺文件时 `complete` 的 `error` 或一个明确字段里写上缺失名单，方便 UI 显示「部分产物缺失」，而不是「暂无信号」。
  3. 先把 `summary.json` / `status.json` 推到 `runner-results`，再上传 R2；或者两边都做，但 Git 完成态不能排在所有上传之后。`safe_push_results` 失败至少要留在 `status.json` 的 error 里并走 `complete(failed)`，不能吞掉。
  4. UI：`uploading` 不要独占实时曲线。R2 上已有的 `curve.json` 就画完整曲线，live 只作为补充。`job_live.updated_at` 超过 60 秒且执行器离线时，横幅改成「进度停滞」，不要继续显示「正在实时运行」。
  5. KPI 和状态筛选把 `uploading` 算进去。现在生产是 `uploading=1`，卡片上却是 `0 / 0`。
  6. Worker：`PUT` 成功时不要只改 `jobs.status`。至少让 `runs.status` 跟着变成 `uploading`，避免两张表各说各话。
- **验收**：人为让 `transactions.json` 的 PUT 失败，任务仍能在一分钟内变成 `done` 或带缺失说明的 `failed`，心跳不中断，队列里的下一个任务还能开始；详情页能看到已经在 R2 上的净值曲线。

## 4. P1

### P1-1 对比页没有用已经写好的日期对齐

- **区域**：logic / UI / protocol
- **位置**：`web/src/components/CompareView.tsx` 自己 `getArtifact(curve.json)`，用 `items[0]` 的 `dates` 当 X 轴，其他序列按**下标**贴上去（约第 68–94 行、第 107–114 行）。`web/src/api/client.ts` 没有 `getCompare`。服务端实现在 `worker/src/routes/public.ts` 的 `GET /compare`。
- **为什么错**：协议要求按交易日对齐、缺口为 `null`。下标对齐在两条曲线缺一天或区间不同（全样本 vs 熊市压力）时，会把不同日期的收益画在同一个点上，相对曲线 `(1+r)/(1+r_a)-1` 也是错的。服务端还只 diff `params_override`，开始日、结束日、策略文件、资金、基准、`price_mode` 的差异不会出现。UI 自己又把所有参数键都涂黄，包括两边相同的键。
- **建议修复**：对比页改为调用 `GET /api/compare?ids=`。图用返回的 `dates` 和带 `null` 的序列。参数表用 `params_diff`，并额外列出 strategy / 区间 / cash / benchmark / price_mode 中不相同的项。叠加图加上回撤，不要只有累计收益。基准代码不同时在图例写出来，不要把第一条曲线的基准标成「中证1000」。
- **验收**：一个任务结束于 2024-09-12、另一个结束于 2026-08-14，图上后半段是断点而不是错位；两条都是全样本且参数相同的任务，不出现整行黄色参数。

### P1-2 对账失败被画成普通完成，超额还是绿色

- **区域**：UI
- **位置**：`web/src/components/JobDetailView.tsx` 约第 435–439 行，超额 KPI 的 class 写死 `text-pos`。对账数字在「聚宽官方对账」标签里，默认不打开。信号不一致被 `JSON.stringify` 进 `<pre>`（约第 786–792 行）。`breaker_events` 类型有了，图上没有。
- **为什么错**：今天两条已完成任务的本地收益是 8.07%，相对聚宽差 **-77.67 个百分点**，最大回撤 -29.58%，订单召回 77%。这是研究上的失败，不是一次正常完成。详情页第一眼仍是一排 KPI，超额为负也会是绿色。`raw_act` / `conf_act` 的两天不一致（`2025-07-25`、`2025-08-01`）埋在 JSON 里。下一步若直接在这个 UI 上做 A/B，很容易把「复权因子没导进去」的结果当成策略差异。
- **建议修复**：`reconcile.curve.return_diff_pp` 的绝对值超过一个写死的门槛（建议 1pp，和实验协议里「先对账再谈优化」一致）时，详情顶部用红色条写出「未通过对账：本地 x% vs 参考 y%，差 z pp」，并链到对账标签。超额、总收益按符号上色。信号页把 `*_mismatches` 画成表，而不是一整块 JSON。`signals.breaker_events` 用标记点画在 Kernel 图上。
- **不要改**：复权因子本身的导出和重跑仍按 `STATE.md` 交给 User。GUI 只负责把已经返回的对账结构显示对。

### P1-3 取消在 Git 上不可见，CF 一失败就会照跑

- **区域**：logic / protocol
- **位置**：`worker/src/routes/public.ts` 的 `POST /jobs/:id/cancel`（只写 `commands` 和 `cancel_requested`，排队任务保持 `queued`）。`runner/mac_runner.py` 的 `execute_job`：`claim_job` 抛错时打印警告并**继续本地运行**（约第 205–206 行）。`find_pending_jobs` 只跳过已有 `summary.json` 或 status 为 failed/cancelled/done 的任务。
- **为什么错**：协议把取消放在 D1，不进 Git。这在 Runner 每 15 秒心跳时成立。现在 claim 失败会退回纯 Git 模式，而 Git 上的 spec 没有取消标记，Mac 仍会跑完。排队中的取消在 UI 队列里也看不出来：`JobsView` 的行操作只有「详情 / 复制」，没有取消，badge 也不显示 `cancel_requested`。详情页按钮会变成「取消中...」，一返回队列又像没取消。
- **建议修复**：取消时除了 D1，再写一次 GitHub：给 spec 加上 `"cancel_requested": true`（用 Contents API 带上当前文件 sha，避免盲 PUT）。`find_pending_jobs` 看到这个字段就跳过，并写 `status=cancelled`。claim 失败且 spec 已标记取消时，不要「继续本地运行」。队列行在 `cancel_requested && status==queued` 时显示「取消中」，并提供取消按钮。执行器离线且 `now - created_at > 5min` 时，按协议显示「执行器离线 / 排队等待」，不要只靠顶栏一颗红点。
- **验收**：CF 不可达时，已取消的 spec 不会被 Mac 再跑；在线时，排队取消仍只产生一条 command（现有测试要保持绿）。

### P1-4 同步是全有或全无，而且会无条件覆盖还在排队的任务

- **区域**：logic
- **位置**：`worker/src/services/sync.ts`。坏 spec 直接 `fail(502)`，后面的 run 都不会进 D1。约第 106 行：`UPDATE jobs SET status=? ... WHERE updated_at<=? OR status='queued'`。
- **为什么错**：`OR status='queued'` 是为了让「D1 刚镜像、`updated_at` 是现在、Git 上的完成时间是昨天」的任务能吃到结果，这个动机成立，测试也覆盖了。副作用是：只要 D1 还是 `queued`，**任何** Git 状态都会覆盖它，不比较时间。一个带旧 `status.json` 的同名任务，或一次取消之后又被旧的 `running` 快照扫到，都会把排队任务抬走。另外，任意一个损坏的 `jobs/*/spec.json` 会让 Cron 和 `POST /api/sync` 整次失败，包括本来健康的 run。
- **建议修复**：单个 spec 或单个 run 校验失败时记入返回值的 `errors[]`，继续处理其余文件，不要 502 整次同步。对 `queued` 的覆盖增加条件：Git 时间戳不得早于 `jobs.created_at`；`cancel_requested=1` 时不要被非终态的 Git 状态改回 `running`。
- **验收**：仓库里放一个非法 spec 时，其他任务的 `summary.json` 仍能进 D1；`POST /api/sync` 返回 200 且带错误列表。

### P1-5 已完成详情把「加载中」和「没有文件」混在一起，日志会整份灌进 DOM

- **区域**：UI
- **位置**：`JobDetailView.tsx` 约第 503–507 行（`curve` 为空就永远显示「正在从 R2 加载净值曲线...」）、成交标签在 `transactions===null` 时是空白、日志标签把 `log.txt` 全部 `map` 成 `<span>`。生产日志约 1.09 MB。
- **为什么错**：`getArtifact` 在 404 时返回 `null`，和「还在请求」无法区分。排队任务、失败任务、缺 `signals.json` 的完成任务都会停在「正在加载」或「暂无信号产物」。后者像策略没有信号，而不是上传缺了文件。1 MB 日志一次性渲染会在手机上卡住。
- **建议修复**：请求结束用 `missing | ready | error` 三态。404 写「R2 上没有 curve.json」。日志默认只渲染尾部（例如 400 行），级别筛选和搜索走这个窗口，完整文件用现成的下载按钮。下载同时提供 `result.csv` / `transaction.csv` / `position.csv` 的链接（协议白名单里有，UI 没有入口）。
- **验收**：打开 `ff5653` 的信号区，看到「signals.json 缺失」，而不是「暂无信号」；打开日志，首屏不插入上万个 DOM 节点。

### P1-6 手机上队列不可用

- **区域**：UI
- **位置**：`web/src/styles/index.css` 约第 656–700 行；`JobsView.tsx` 的 11 列表格；`TopBar.tsx` 在窄屏仍把品牌、离线胶囊、同步按钮排成一行。
- **为什么错**：`@media (max-width: 900px)` 只藏了顶部 tab、改成了底栏。表格仍是桌面列。08:52 的 390px 截图里，底栏盖住表格下沿，状态列被裁切，实时条和 KPI 把「这个任务其实卡在上传」挤没了。研究时用手机看一眼回撤和是否对账失败，是 V1 范围里写过的。
- **建议修复**：窄屏队列改成卡片：job_id、状态、收益、回撤、超额、一行操作（详情 / 取消 / 对比）。隐藏夏普和耗时，放进卡片第二行。顶栏在窄屏只留红点和「新建」。底栏加 `padding-bottom: env(safe-area-inset-bottom)`。实时条在 `uploading` 且进度停滞时不要占半屏。
- **验收**：390px 宽度下不横向滚动也能读完一条任务的收益和回撤，并能点进详情。

### P1-7 新建任务的预设和作者在生产上是另一套

- **区域**：UI / protocol
- **位置**：`worker/src/services/github.ts` 的 `strategies()` 只在找到 `adaptive_satellite_v2.19.py` 时返回一个 `v219_full`。`web/src/api/client.ts` 的 `DEFAULT_STRATEGIES` 还有熊市压力和 2026 模拟盘区间，但 `getStrategies` 在接口成功时直接替换，不会合并。`NewJobModal` 把 `author` 写死为 `"User"`。
- **为什么错**：生产 `GET /api/strategies` 已经核实只有一个预设。本地演示才有三段区间。实验协议要求分段报告，熊市和模拟盘区间应该在真接口里。所有 GUI 任务的作者都是 `User`，队列无法区分是谁提交的。
- **建议修复**：把三个预设挪到 worker 的 `strategies()`（或一个小的静态表），文案与 `NewJobModal` 里原来的描述一致。Access 打开后，作者用 `Cf-Access-Authenticated-User-Email` 的本地部分，缺省再写 `User`。不要继续在客户端放一套会在生产消失的预设。
- **验收**：生产接口返回三个预设；用熊市预设提交的 spec，`end_date` 是 `2024-09-12`。

### P1-8 列表只拿第一页，而且筛选不发给服务端

- **区域**：logic / UI
- **位置**：`web/src/api/client.ts` 的 `getJobs` 不传 `limit`/`offset`。Worker 默认 `limit=50`（`public.ts` 约第 97–98 行）。`JobsView` 在已经取回的数组上做状态、作者和关键词过滤。`total` 被丢掉。
- **为什么错**：A/B 一开始就会超过 50 条。多出来的任务在 UI 里不存在，也没有「还有 N 条」的提示。服务端其实支持 `status`、`author`、`q`。
- **建议修复**：把筛选和分页交给 `/api/jobs`，用返回的 `total` 做「显示 1–50 / 共 N」。对比勾选的 id 可以继续留在前端状态里。
- **验收**：造 60 条任务时能翻到第 2 页；按 `failed` 筛选不会先把 50 条 done 取回来再滤成空。

## 5. P2

每一条都值得修，但不要挡在 P0/P1 前面。

| ID | 区域 | 位置 | 问题 | 建议 |
|---|---|---|---|---|
| P2-1 | protocol | `docs/web_gui/PROTOCOL.md` 第 27–29 行的 ASCII 图 | 图上写的是 `POST /api/runner/progress` 和 `PUT /api/runner/artifacts/:job_id/:name`。真正的契约在第 4.2 节，也是代码在用的路径：`/api/runner/jobs/:id/progress` 和 `/api/runner/jobs/:id/artifacts/:name` | 改图，不要改路由 |
| P2-2 | logic | `runner/cf_client.py` `ProgressReporter.emit` | 2 秒窗口里保留的是第一个样本。快回测（十几秒）的 live 曲线会跳很大一截，终态点依赖 `is_final` 恰好发出 | 窗口内保留最新样本，`stop()` 排空时至少再同步发送一次最后一条 |
| P2-3 | logic | `cf_client.py` `_maybe_heartbeat` | 间隔 25 秒，而且卡在 `send_progress` 的重试上时不会打心跳。协议是 15 秒。`launchd --once` 退出后要等下一分钟才有心跳，90 秒阈值下顶栏会闪离线 | 独立 15 秒心跳，进程活着就不要离线 |
| P2-4 | ops | `.github/workflows/deploy-cloudflare.yml` | `push` 到 main 和 `workflow_call` 都会部署，`concurrency.cancel-in-progress=false`，一次合并可能跑两遍。`wrangler r2 bucket create ... \|\| true` 会把真失败吞掉。`d1 migrations apply DB` 用的是 binding 名，靠 Wrangler 4 恰好接受 | 只保留一条触发；R2 已存在时按退出码区分；命令改成数据库名 `quant` 并在日志里断言 |
| P2-5 | logic | `worker/src/index.ts` bodyLimit 256 KiB | 挂在所有非 PUT 的 `/api/*` 上，包括 GitHub webhook。大的 push payload 会 413，只能等 2 分钟 Cron。`complete` 若以后把大段 traceback 放进 JSON，也会 413，任务就停在 uploading | webhook 单独放宽或改成只收 ping + 自己去拉 Git；complete 的错误文本继续截断到已经在做的 20 KB |
| P2-6 | logic | `sync.ts` 第 27 行 | `github_commit_sha` 存的是 **main HEAD**，不是 blob sha。main 上任意一次新提交都会重新下载每一个 spec | 改存 blob sha，HEAD 没变到该文件就跳过 |
| P2-7 | UI | `JobDetailView.tsx` 标题 badge | 队列用中文「排队中」，详情 badge 直接渲染英文 `job.status` | 复用 `STATUS_LABEL` |
| P2-8 | UI | `JobsView.tsx` 收益单元格 | `(run?.total_return_pct ?? 0) >= 0` 把缺失值涂成绿色，旁边却显示「—」 | 只在数值存在时上色 |
| P2-9 | UI | `CompareView.tsx` | 没选满 2 个时悄悄用「最新的两个 done」；选择器只渲染前 8 个完成任务 | 不足 2 个就显示空态；选择器覆盖全部 done，或沿用队列里的勾选 |
| P2-10 | UI | `NewJobModal.tsx` | 占位符写 `YYYY-MM-DD_NNN`，服务端实际是 `YYYY-MM-DD_<16 hex>_gui`。备注写「记录至 runs/index.csv」，那是 Mac 追加 index 时才会发生 | 改文案，和 `public.ts` 的 id 生成一致 |
| P2-11 | logic | `public.ts` `GET /jobs` 和 `/overview` | 每个任务再打 3 次 `detail()`。50 条就是 150 次 D1 往返 | 一条 SQL 把 jobs/runs/job_live 左连接出来 |
| P2-12 | logic | `runner.ts` `ack` | 测试认为重复 ack 是 200。实现依赖 `meta.changes`。SQLite 对「写成原值」可能报 0 行，第二次 ack 会 404。现在的 workerd 测试是绿的，不要为了「修」它去改语义 | 显式处理「已 acked 也返回 200」，不要只看 changes |
| P2-13 | ops | 心跳 `code_sha` | 生产上报 `55a5318`，审查时 `origin/main` 与 `origin/runner-results` 都没有这个对象。GUI 无法把这次运行对应到共享历史 | 心跳继续上报即可，UI 在 SHA 无法在界面上解释时不要把它展示成「当前 main」。Mac 侧确认跑的是已推送的 `main` |

## 6. 协议、Worker、UI、Runner 对照

| 协议要求 | Worker | UI | Runner（M2） | 结论 |
|---|---|---|---|---|
| 人类接口由 Access 保护 | 不强制 JWT | 假定同源 JSON 一定是真 API | 不相关 | **P0-1**，生产未保护 |
| 取消：D1 command；排队则 Runner 跳过 | 只置 `cancel_requested`，状态保持 `queued` | 详情有按钮；队列行没有，也没有「取消中」 | claim 失败则照跑；Git spec 无取消位 | **P1-3** |
| 排队超过 5 分钟或 90 秒无心跳 →「执行器离线 / 排队等待」 | 只在 overview 里算 `online` | 顶栏红点，队列没有这句话 | 上传和 `--once` 间隙心跳会断 | **P1-3 / P0-3** |
| `GET /api/compare` 按日期对齐 | 已实现 | 未调用，按下标对齐 | 不相关 | **P1-1** |
| 2 秒拉 `GET /live?since_seq=` | `since_seq` 未变时 204 | 每 2 秒拉全量，不传 `since_seq`；204 会被 `fetchJson` 当成失败 | 2 秒节流且可能丢掉终态点 | **P2-2**，204 不要在加上 since 之后被当成错误 |
| 八个产物都能下载 | 白名单透传，完成任务 `private, max-age=300`（生产已核对） | 只在内存里下载 `log.txt` | 上传失败被跳过，列表和 R2 不一致 | **P1-5 / P0-3** |
| `uploading` 是正式状态 | PUT 时写入 jobs，不写 runs | KPI 和筛选忽略它，详情把它当实时回测 | 上传期间无心跳 | **P0-3** |
| 策略扫描 + 预设 | 只有 V2.19 全样本一个预设 | 演示模式另有两个预设 | 不相关 | **P1-7** |
| 图：回撤、卡档、熔断、仓位、归因、对账 | 不计算，只透传 | 回撤双轴、卡档 `markArea`、堆叠、归因都有；熔断点没有；对账失败不升到顶部 | `artifacts.py` 会写 `breaker_events` 和 `stuck_spells` | 图的骨架保留，补 **P1-2** |
| 创建先写 Git 再写 D1 | 符合 | 失败会抛到抽屉里的红字，这是好的 | 从 Git spec 领取 | 保留 |
| Runner 路径以第 4.2 节为准 | 符合第 4.2 节 | 不直接叫 Runner | `cf_client.py` 符合第 4.2 节 | ASCII 图是错的，**P2-1** |

## 7. 建议的落地顺序

1. **User**：给 `quant.chrisyuejian.app` 套上 Access，只放行 `/api/runner/*` 和 `/api/webhook/github`。然后 Gemini 提交 `ACCESS_ENFORCE`（P0-1）。在 Access 生效前，不要把开关默认设为 1。
2. **Gemini，一个 PR**：关掉生产演示回退（P0-2）。这是防止把 85.74% 读成本地结果的最小改动。
3. **Gemini，一个 PR**：上传不再堵住队列（P0-3 的 runner 部分）+ 详情页在 `uploading` 时展示已有曲线和停滞提示（P0-3 的 UI 部分）。顺手把 `runs.status` 和 KPI 的 uploading 补上。
4. **Gemini**：对比页改走 `/api/compare`（P1-1），详情顶栏加上对账失败条（P1-2）。这两项直接决定下一轮 A/B 能不能看。
5. **Gemini**：Git 可见的取消 + 队列行的取消态（P1-3），同步改为单文件失败不拖垮整次（P1-4）。
6. 其余 P1（日志、手机卡片、预设、分页）可以跟在后面。P2 有空再做。
7. 复权因子补导和「重跑到接近 85.74%」仍然是 User / 研究队列的事，见 `STATE.md`。GUI 修完 P0 和 P1-2 之前，不要把控制台上的 8.07% 当成策略结论。

## 8. 本轮明确不做

- 不改 `engine/backtester.py` 的撮合、费用、复权。收益差的根因 Gemini 已经记在 `STATE.md`（ETF 拆分因子为 1.0），不是这次 GUI 审查要修的计算。
- 不重写 ECharts 配置、不换图表库、不换 Hono/D1 表结构。
- 不把 `runner-results` 上的结果合并进 `main`。那是 MacRunner 的分支。
- 不在这份 PR 里改 `worker/` 或 `web/` 的行为。上面每一条都留给 Gemini 的下一轮。
