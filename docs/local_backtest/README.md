# 本地回测环境（方案）

目的：在不依赖聚宽网页回测的前提下，让策略 `.py` **原样**在本地跑，用来做 A/B 实验（两条主线共用）。

## 为什么不直接连聚宽 API（2026-11-30 核对）
- `jqdatasdk` 的认证和数据查询走 Thrift，直连 `39.107.190.114:7000`（`client.py`：`_default_host/_default_port`）；只有“当前最新价”走 HTTPS。
- 云端容器只放行 HTTPS 域名，不能放行 IP 和端口；`www.joinquant.com` 对该地区返回“当前地区暂不支持访问”。
- 账号密码在请求体里，不能通过请求头安全注入。
→ 数据由用户在聚宽研究环境导出（`tools/jq_export/export_research_data.py`），回测引擎在仓库里跑。

## 引擎要模拟的聚宽行为（来自官方 API 文档 PDF，见 `docs/joinquant/api_reference.md`）
按天回测市价单以开盘价±滑点成交、成交量上限、`use_real_price` 下的复权与分红处理、T+1、100 股整数倍、涨跌停与停牌、
`get_price / get_fundamentals / get_index_stocks / get_current_data / run_query` 的最小兼容实现。
策略里用到的数据表：`MAC_LEND_RATE`、`STK_MT_TOTAL`、`CONBOND_DAILY_CONVERT / PRICE`（ETF 代理模式下转债个券只用于日志，不影响成交）。

## 验收标准（先对账，再用）
用 `track1_live/backtests/v2.19_*` 作为标准答案：同一份代码、同一区间，引擎输出需要与聚宽对得上：
1. 成交明细：日期 / 标的 / 方向 / 数量 / 价格逐笔对比，目标是绝大多数一致；
2. 每日净值与持仓；
3. 总收益、最大回撤。
对不上就先查差异来源并记入 `docs/joinquant/CHANGELOG.md`，**对账通过之前不用它做任何结论**。

## 已知待确认（需要用对账来回答）
- 按天回测里 `10:30` 的 `last_price` 和成交价到底取什么（开盘价还是分钟价）。如果是分钟价，导出脚本要补一份 10:30 分钟数据。
- `order_volume_ratio` 未显式设置时的默认值。
- 历史 `name`（含“退”）无法还原，当前只用 `is_st` 近似。
- 研究环境单次取数的行数上限和运行时长（`[未核实]`）。

## 数据与仓库
- 导出结果预计较大（`[未核实]`，估计在百兆级别）；导出脚本会打成 ≤20MB 的分卷，方便经 GitHub 网页上传（单文件约 25MB 上限）。
- 目标位置：`data/jq/`。数据一旦进库就会长期占用仓库空间，是否入库需要 User 确认。

## 进度与实测核对
- 2026-11-30 已收到并入库（`data/jq/`）：`is_st / shibor_1w / margin_total / conbond_daily_median / check_pre_adjusted`。
- 数据验证：`python3 tools/validate_macro_signals.py` — Layer1 的 liquidity / margin / conbond 三个信号在 176 个调仓日上与聚宽回测日志**全部一致（176/176）**。
- **2026-12-02 核对发现（[Antigravity]）**：
  1. `export_research_data.py` 使用 `fq=None` 导出的行情 `factor` 列全部为 `1.0`（`px_index_etf.csv` 0/21138 非1、`px_stock_2025` 0/1346706 非1），无法还原历史分红/前复权；已补写 `tools/jq_export/export_factor_supplement.py` 轻量导出真实 `factor`。
  2. 核对 `v2.19_transaction.csv` 与 `px_index_etf.csv` 确认：聚宽 V2.19 回测在 `10:30` 下单的 ETF 成交价使用 **`10:30` 分钟价±滑点**（如 2023-01-10 买入 `511380.XSHG` 成交 `11.122`，低于当日开盘 `11.148`、高于收盘 `11.100`）。本地引擎先以 `open`（或 `mid`）跑通对账，视对账差距再决定是否补导 `10:30` 分钟价。
- **2026-12-02 引擎与执行器已落地**：`engine/`（兼容层 + mmap 数据面板 + 对账器）、`runner/`（Mac mini `launchd` 自主执行器 + `prepare_data.py` + `setup_mac.sh`）、`jobs/`（任务队列协议）及 `tools/check.sh`。

## 性能实测（2026-12-01，云端容器：4 核 / 15GB 内存 / 约 60GB 空闲磁盘，Python 3.13，pandas 3.0.5）
脚本：`tools/bench_data_layer.py`。数据：px_stock_2025 + px_stock_2026 部分（392 个交易日 × 5542 只股票，217 万行）。
| 项目 | 实测 |
|---|---|
| `read_csv`（两个 gz 文件，217 万行） | 2.3 秒，峰值内存 460MB |
| 转成 8 个字段的 (日期×代码) float32 面板 | 0.4 秒，合计 70MB |
| `np.save` 8 个面板 / mmap 载入 + 取 80 天×430 只 | 0.02 秒 / 0.003 秒 |
| 策略每个调仓日的取数 + 算收益/波动（80×430） | 约 0.2 毫秒/次 |
| `get_base_stock_pool` 同款循环（5542 只逐个 `.loc`） | 0.14 秒 |
| `filter_trade_status` 同款循环（5542 只轻量对象） | 0.01 秒 |
外推到完整的 2022-01~2026-08（约 1150 个交易日）：行情面板约 0.2GB，估值/财务快照约 0.25GB，合计内存不到 1GB。
**这只是数据层，不含策略自身的 pandas 逐股计算和接口模拟开销，整段回测的耗时要等引擎能跑起来后用 cProfile 实测。**

## 工作台与多 AI 接入（2026-12-01 设计）
目标：任何一个 AI 都能随时接手并运行回测，不依赖某一个 AI 的额度。
- **工作台 = User 的 Mac mini，目录 `~/jqsim`**：`data/` 放聚宽原始 csv（不进 git），`Quant/` 是仓库克隆，回测输出写到 `Quant/runs/<run_id>/`。
- **模式 A（推荐，零额外基础设施）**：每个 AI 的**本地形态**直接在 Mac mini 上、在自己的工作副本里工作，共用同一个引擎和同一份数据（`JQ_DATA_DIR=~/jqsim/data`，只读）：
  - **Claude**：云端会话通过桌面版 Remote Control 接入 `~/jqsim`。
  - **Antigravity**（Google 的本地 IDE，User 使用）：装在 Mac mini 上，工作区打开自己的工作副本。它是否原生读取 `AGENTS.md` / `GEMINI.md` `[未核实]`；读不到就把 `docs/prompts/takeover.md` 粘给它。
  - **Codex**（User 使用）：**要装在 Mac mini 上的本地形态**（命令行或 IDE 扩展）才能直接跑回测。如果 User 用的是 chatgpt.com/codex 的云端任务，它碰不到 Mac，只能做审阅、分析、写代码，回测要走下面的模式 B `[未核实 云端任务的联网限制]`。
- **模式 B（回测执行器，已提升为必做）**：Mac 上一个 launchd 常驻小脚本，每分钟 `git fetch`，发现新的任务文件（`jobs/<id>/spec.*`）就在固定提交上运行，把摘要推到结果分支 `runner-results`（执行器是该分支唯一的写入者，避免冲突）。开始跑时先写一条“运行中”；提交者几分钟内没看到“运行中”就视为执行器掉线，写进 `STATE.md` 等 User 处理。**不做每分钟心跳提交。** 原因：Mac 上的 Claude 应用经常被关闭，远程控制随之断开，回测不能依赖任何一个 AI 应用在线；任何 AI（含云端会话、Codex 网页版）都可以通过仓库提交任务、读取结果。
- **并发**：通常是依次接力。同时有两个 AI 在 Mac 上工作时，各自用 `git worktree`（`~/jqsim/wt/<AI名>`），数据只读共用，各自的 run 写到自己的 `runs/<run_id>/`，通过 git 合并，不共用同一个工作目录。
- **进行中的回测**写进 `STATE.md` 的“进行中的运行”（run_id、启动时间、进程号），后继者直接读结果。
- **接手自检**（引擎完成后补一个 `tools/check.sh`）：Python 与 pandas 版本、数据文件校验码、对账测试是否通过，输出“可用 / 不可用”。
- **远程控制保活**：官方说明里除桌面应用外，也可用终端的 `claude remote-control` 提供连接；可做成 launchd 服务开机自启、退出自动重启。稳定性与登录状态保持时长 `[未核实]`。Mac 需关闭自动睡眠、开启自动登录（FileVault 开启时自动登录不可用）。
- **搭建顺序**：先靠桌面版连上一次 → 搭引擎并对账 → 装 `claude remote-control` 守护 + 回测执行器。
