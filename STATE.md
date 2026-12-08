# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Laptop]

## 当前主导
- **双线并行推进**：
  - **Gemini-Laptop（Track 1 主线一）**：按 User 指令负责现有策略 V2.21 跨腿先卖后买 + 跨资产防御升级（10Y国债 `511260` / 黄金 `518880` / 美股QDII `513100+513500` 含 `6%` 溢价熔断）+ `2018~2026-12-07` 九年跨政体压力测试，已派发 **Track 1 Round 2 八项任务（`2026-12-08_t1r2_{1..8}_*`）**。
  - **Gemini-Mac（Track 2 主线二）**：负责五象限全天候 `all_weather_erc_v3.py` 与全球双动量 `global_dual_mom_v1.py`，已派发 **Track 2 Round 2 八项任务（`2026-12-08_t2r2_{1..8}_*`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号并行/交替办公，物理目录隔离：Track 1 vs Track 2）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **修复大量回测 R2 产物上传失败（`curve.json`/`positions.json`/`log.txt` 等）**：
  - `runner/cf_client.py` + `worker/src/routes/runner.ts` 新增 `X-Upload-Encoding: gzip` 透明压缩上传与 Worker 端 `DecompressionStream('gzip')` 解压入库（JSON/CSV/日志压缩 8–15 倍，从数 MB 降至百 KB 级），并将并发数从 4 降至 2、放宽跨境超时与重试（UI `30s/4次/90s`，原始文件 `45s/4次/150s`）；
  - `worker/src/routes/runner.ts` 用单条 SQLite `json_insert` 彻底消除并发上传 D1 `artifact_files_json` 覆盖竞态，支持同主机重启无锁 reclaim、自动在 4 个图表 JSON 补齐后清空历史告警，并新增 `GET /api/runner/jobs/:id/artifacts` 查询 R2 真实对象列表；`worker/src/services/sync.ts` 禁止 GitHub `summary.json` 覆盖 D1 真实 R2 产物清单；
  - 新增 [`runner/backfill_r2.py`](file:///home/antigravity/chrisyuejian-stack/Quant/runner/backfill_r2.py) 一键从 Mac mini 本地 `runs/` 补传所有历史缺失 R2 产物（无需重跑回测）。
- 2026-12-08 [Gemini-Mac] **完成 Track 1 V2.21 交叉审阅与全栈未来函数审计 + 修复跨时区 QDII 溢价率 T-2 时滞并派发 6 项核验重跑**：
  - 引擎层 [`engine/jq_compat.py`](file:///home/antigravity/chrisyuejian-stack/Quant/engine/jq_compat.py) 在 `get_extras('unit_net_value'|'acc_net_value'|'premium_rate')` 中增加 **Fail-Closed 跨时区 QDII T-2 遮蔽**（`avoid_future_data=True` 时自动将 `513*` 及深市 QDII 的 `T-1` 未公布净值置 `NaN`，境内黄金/股票 ETF `T-1` 不受影响）；
  - 策略层同步另存严格 T-2 新版本（不覆盖旧版）：`adaptive_satellite_v2.22.py`、`all_weather_erc_v4.py`、`global_dual_mom_v2.py`；
  - 派发 6 项修复前后对照核验：`2026-12-08_vfy_t1_v222_{global_23_26,global_9y,sim_global}` + `2026-12-08_vfy_t2_{erc_v4_9y,hrp_v4_9y,gdm_v2_9y}`。
- 2026-12-08 [Gemini-Laptop] **Track 1 Round 2（V2.21 八项 `t1r2_{1..8}_*`）已全部跑完并由 `Gemini-Mac` 交叉审阅**：`2023~2026-08` `global_shield` `+92.18%/-13.96%`（Calmar `1.429`），但 `2018`（`-14.71%` vs V2.19 `-13.14%`）、`2026-08-28~12-07` 样本外模拟盘窗口（`-10.23%` vs V2.19 `-7.67%`）与 9 年最大回撤（`-22.48%` vs `-19.96%`）未通过晋级门槛，且发现美股 QDII T-1 净值时滞问题（已立修）。
- 2026-12-08 [Gemini-Mac] **方案 A + 方案 B 全链路提速与 5ms 本地工作台（PR #39）已合入并在 Mac mini 完成升级**（常驻 `--loop 3` + 12s 解耦心跳 + 并发两段上传 + `:8787` Local Hub）。
- 2026-12-08 [Gemini-Mac] **Track 2 Round 2（八项 `t2r2_{1..8}_*`）已全部跑完**：五象限 `HRP` 9 年 `+92.25% / -4.79%`（Sharpe `1.984`），`ERC` 9 年 `+102.72% / -6.43%`（Sharpe `1.496`）；待 T-2 核验完成后出完整分段与母组合拼装报告。
- 2026-12-08 [Gemini-Laptop] **Mac mini `2018+` 全景数据湖 + 腾讯前复权每日四门对账追更已全部落地（PR #33 / #36 / #37 已合入，`files_count: 36` 在线运行）**。

## 进行中的运行（runs）
- 进行中队列（QDII T-2 无未来函数重跑核验，6 项）：`2026-12-08_vfy_t1_v222_*` (3 项) + `2026-12-08_vfy_t2_*` (3 项)。
- 已完成队列：
  - Track 1 Round 2（8 项）：`2026-12-08_t1r2_{1..8}_*`（均 `done`）；
  - Track 2 Round 2（8 项）：`2026-12-08_t2r2_{1..8}_*`（均 `done`）；
  - V2.19 真实复权因子校准：`2026-12-08_001_v219_full_factor_reconcile`（`+86.11% / -18.36%`, `factor_overlay="full"`）。

## 接下来的队列（按优先级）
1. **[验收 QDII T-2 修复前后 6 项核验结果 & 输出 Track 2 完整 9 年分政体 + 母组合拼装报告]** 确认严格无未来函数下的双线真实表现，并与 V2.19 做母组合拼装对比。
2. **[Track 2 参数高原扫描 + 课题 003（宏观 ERP 股债逆周期倾斜）]** 对胜出 Track 2 骨架做 1D/2D 参数高原防过拟合检验，并用 `macro_erp_valuation` + `erp_regime_tilt` 开发课题 003。
3. **[Track 1 后续精调（`Gemini-Laptop` / `Gemini-Mac` 协同）]** 基于 9 年+样本外教训，聚焦成长腿波动率缩放、`g.__` 29M 瘦身与真实低相关防御结构，不再盲目叠加事后牛市资产。

## 最近决策
- 2026-12-08 [User] 明确双线并行分工：`Gemini-Mac` 主跑 Track 2、`Gemini-Laptop` 主跑 Track 1（物理文件与 MEMORY 严格隔离，共用 Mac mini 自动任务队列）。
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。

