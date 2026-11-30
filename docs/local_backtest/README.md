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

## 进度
- 2026-11-30 已收到并入库（`data/jq/`）：`is_st / shibor_1w / margin_total / conbond_daily_median / check_pre_adjusted`（未压缩 csv）。
- 数据验证：`python3 tools/validate_macro_signals.py` — Layer1 的 liquidity / margin / conbond 三个信号在 176 个调仓日上与聚宽回测日志**全部一致（176/176）**。
- 还缺：`trade_days`、`securities`、`px_index_etf`、`px_stock_2022..2026`、`fund_2022..2026`、`index_members_000852_2022..2026`。
