# 任务书：本地回测引擎双盲独立审计（Grok vs GPT）

- **发起方**：User / Gemini-Laptop（2026-12-07）
- **审计对象**：
  - [`engine/data_store.py`](../../engine/data_store.py)（面板构建、缓存签名、`factor` 覆盖、动态前复权 `fq='pre'` / `ref_date`、指数成分股与基本面 `pit` 查询）
  - [`engine/jq_compat.py`](../../engine/jq_compat.py)（聚宽 API 兼容层、`avoid_future_data`、`use_real_price`、T+1/T+0 解锁、滑点/费率/涨跌停约束、`order_target_value` 手数取整与资金不足退避）
  - [`engine/backtester.py`](../../engine/backtester.py)（日循环时序、除权除息/份额拆分/现金分红派现、基准复权、净值/回撤/夏普/分段指标计算）
  - [`engine/reconcile.py`](../../engine/reconcile.py)（6 路信号对账、委托匹配与均价偏差、净值跟踪误差统计）
  - [`engine/artifacts.py`](../../engine/artifacts.py)（前端 4 JSON 产物预聚合：净值/月度热力图、6 大类仓位堆叠、卡档与熔断提取、单标的盈亏归因）
  - [`tools/jq_export/export_factor_supplement.py`](../../tools/jq_export/export_factor_supplement.py)（聚宽研究环境补充导出真实 `factor` 的脚本口径）
- **对照权威基线**：
  - 策略源码：[`track1_live/strategy/adaptive_satellite_v2.19.py`](../../track1_live/strategy/adaptive_satellite_v2.19.py)
  - 聚宽官方真值：[`track1_live/backtests/v2.19_result.csv`](../../track1_live/backtests/v2.19_result.csv)、[`v2.19_position.csv`](../../track1_live/backtests/v2.19_position.csv)、[`v2.19_transaction.csv`](../../track1_live/backtests/v2.19_transaction.csv)、[`v2.19_log.txt`](../../track1_live/backtests/v2.19_log.txt)
  - 聚宽复权样本：[`data/jq/check_pre_adjusted.csv`](../../data/jq/check_pre_adjusted.csv)、[`data/jq/px_index_etf.csv`](../../data/jq/px_index_etf.csv)
  - API 规范：[`docs/joinquant/api_reference.md`](../joinquant/api_reference.md)

---

## 1. 双盲独立铁律（防互相锚定）

1. **Grok (Cursor)**：
   - 切分支 `grok/engine-audit`，独立审阅上述全部文件并可运行只读验证脚本 / `pytest`；
   - 将完整审计报告**仅写入** `docs/engine_audit/review_grok_engine.md`，提 PR 到 `main`；
   - **禁止**在完成自身报告前阅读 `review_gpt_engine.md`；本轮**不直接修改** `engine/` 代码（避免双分支冲突，待双盲报告汇合后统一交叉核验落地）。
2. **GPT (Codex)**：
   - 切分支 `codex/engine-audit`，独立审阅上述全部文件并可运行只读验证脚本 / `pytest`；
   - 将完整审计报告**仅写入** `docs/engine_audit/review_gpt_engine.md`，提 PR 到 `main`；
   - **禁止**在完成自身报告前阅读 `review_grok_engine.md`；本轮**不直接修改** `engine/` 代码。

---

## 2. 重点必查清单（但不限于以下 10 项）

请逐项给出 **「通过 / 存在偏差 / 高危 Bug」** 判定，并附上**精确文件行号 + 数学推导或官方真值 CSV 复现证据**：

1. **动态前复权（`use_real_price=True` + `fq='pre'`）与 `float32` 精度**：
   - `jq_compat.py:get_price` 传入 `ref_date` 的时点语义（盘中 `10:30` 调仓未传 `end_date` 时，`end_date = previous_date` 但 `ref_date = current_dt.date()`：若**今日恰好是除权/拆分日**，昨日及之前的历史收盘价是否应当按今日 `factor` 前复权？与聚宽 `use_real_price=True` 的行为是否 100% 一致？策略内 `check_etf_circuit_breaker` 用昨日 `get_price` + 今日 `get_current_data()[etf].last_price` 算盘中涨跌幅时，若今日拆分会发生什么？）。
   - `data_store.py` 将 `open/close/factor` 存为 `np.float32` 面板后，`f_mat / f_ref` 在多轮分红或拆分后是否会引入足以改变动量排序或触发假除权的舍入误差？
2. **除权除息与份额拆分处理（`backtester.py:_apply_corporate_action`）**：
   - 刚合入的“现金分红派现 vs ETF 拆分 / A 股高送转（含送转+派现组合 / 缩股）”推断边界是否存在极端漏判或误判场景（例如特殊高股息个股单次分红率 > 9.8%、`10转1..10转4` 边界、停牌跨日复权因子跳变、除权日 `prev_close` 取值遇停牌为 `NaN` 或 `0` 时的回退）？
3. **`export_factor_supplement.py` 补充导出脚本核查**：
   - 明天 User 将在聚宽研究环境运行 `tools/jq_export/export_factor_supplement.py` 导出真实 `factor` 并放入 Mac mini `~/Documents/jq_upload` 执行 `bash runner/setup_mac.sh`。请核查：导出字段、文件名模式、`runner/prepare_data.py` 搬运规则、`data_store.py` 的 `_find_year_files('factor')` 与 `.cache` 签名失效重建链路是否**严丝合缝**，有无任何会导致缓存未刷新或 ETF `px_index_etf_factor.csv.gz` 未被加载的断点？
4. **未来函数防护（`avoid_future_data=True`）**：
   - 当策略显式传入 `end_date = context.current_dt` 或当日字符串时，`get_price`、`get_fundamentals`、`get_valuation`、`get_index_stocks`、`run_query` 是否可能泄露当日 `15:00` 收盘价或盘后才披露的数据？
5. **下单撮合、手数取整与现金不足处理（`jq_compat.py`）**：
   - `order_target_value` 按 `est_px` 估算 `target_shares = int(target_val / est_px / 100) * 100` 与聚宽官方 `OrderTargetValue` 的取整/滑点方向是否一致？
   - 买入资金不足时，`jq_compat.py:716-726` 自动每次 `-100` 股降手数成交（仅当 `<100` 股才撤单报错），对比聚宽 `v2.19_log.txt` 中 32 条 `ERROR - 因为资金有限，下单数量调整为 XX`（聚宽是调整到最大可买整手成交，还是不足 100 股撤单，或是整单失败？请用 `v2.19_log.txt` + `v2.19_transaction.csv` 同日委托实证核对！）。
6. **涨跌停与停牌判定**：
   - `cd.last_price >= cd.high_limit` 浮点比较是否存在 `float32` 精度毛刺（如 `10.0100002` vs `10.01`）导致非涨停误判涨停，或涨停漏判？
   - `price_mode='mid'` 时 `(open + close) / 2` 对盘中实时价、涨跌停封板/炸板的近似是否有隐患？
7. **T+1 / T+0 品种识别与费用模型**：
   - `DEFAULT_T0_FUNDS` 名单是否完整覆盖策略可能触达的债券/货币/跨境 ETF（如 `511380.XSHG` 转债 ETF 在聚宽回测中是 T+0 还是 T+1？用 `v2.19_transaction.csv` 核实是否存在同日先买后卖）。
   - 平仓盈亏 `realized_pnl` 与 `avg_cost` 在多次加减仓、分红除息后的计算是否与聚宽 `v2.19_transaction.csv` / `v2.19_position.csv` 口径一致（买入佣金是否计入 `avg_cost`？）。
8. **基本面、ST 与可转债合成表兼容性**：
   - `get_fundamentals` / `FilterExpr` 对复杂筛选（`or_`、`in_`、`NaN` 比较）的边界行为；
   - `_synthetic_conbond_table` 在启用可转债个券双低选券（而非仅 Layer1 中位数）时的行为提醒。
9. **净值指标与对账统计（`backtester.py` & `reconcile.py` & `artifacts.py`）**：
   - `reconcile.py` 对同一天同一标的先卖后买（如 `2026-07-03` 熔断清仓后重买）的匹配与均价计算是否合理；
   - `v2.19_position.csv` 官方导出行尾多逗号导致 `pd.read_csv` 默认错列的问题，在 `reconcile.py` 和 `artifacts.py` 中是否已全部免疫？
10. **性能、内存与可复现性**：
    - 跨多次任务运行时的随机种子、全局状态隔离（`sys.modules['jqdata']`、策略模块全局变量污染）、内存映射句柄释放。

---

## 3. 报告输出格式要求

每个发现的问题请按以下结构编号（`P0` 会导致回测净值/信号/成交显著失真或崩溃；`P1` 特定场景偏差；`P2` 代码健壮性与改进建议）：

- **`[P0/P1/P2-编号] 标题`**
  - **位置**：`文件路径:起止行号`
  - **现象与机制**：清晰说明触发条件与当前代码实际行为
  - **聚宽真值 / 数学证据**：引用 `v2.19_*` 具体日期的数据或最小复现算例
  - **修复建议**：给出可直接落地的精确改法与验收测试点
