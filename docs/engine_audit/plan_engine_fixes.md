# 双盲引擎审计汇合修复实施方案（GPT + Grok 交叉核验定稿）

- **制定日期**：2026-12-07
- **交叉审阅方**：`Gemini-Laptop`（汇合 `docs/engine_audit/review_gpt_engine.md` 与 `docs/engine_audit/review_grok_engine.md`）
- **执行主导方**：`GPT (Codex)`
- **目标**：一次性高质量修复双盲审计确认的全部有效引擎与数据搬运链路缺陷，补齐可回归的 `pytest` 用例，且保证 `bash tools/check.sh` 与 GitHub Actions CI 全绿通过（合入 `main` 后 Mac mini `launchd` 将在 30 秒内自动热更新生效）。

---

## 0. 三条绝对红线（修复时严禁踩坑）

1. **严禁破坏 `use_real_price=True` 的当日动态前复权锚点 (`ref_date`)**：
   - 在修复 `avoid_future_data` 时点夹逼（将盘中查询的有效 `end_date` 夹逼至 `<= context.previous_date`）时，**必须保持 `ref_date = context.current_dt.date()` 不变**（`engine/jq_compat.py` -> `DataStore.get_price`）。
   - 原因（Grok 报告第 1 节与 GPT 报告均已证实）：除权/拆分日当天 `10:30` 查截至昨天的历史价格时，必须用**今天**的 `factor` 去缩放昨收（`P_h * f_h / f_today`），否则 `check_growth_circuit_breaker` 会把正常拆分误判为 `-50% ~ -67%` 暴跌熔断。
2. **严禁破坏 GitHub Actions CI (`tools/check.sh`) 在仓库无外部全量 `factor` 文件时的运行**：
   - 仓库 `data/jq/` 按规则不提交大体积聚宽原始补充因子（`px_factor_2022..2026.csv.gz` 仅存在于 Mac mini `~/jqsim/data`），而 CI 每次 PR 都会跑 `bash tools/check.sh`（含 2023Q1 冒烟回测）。
   - 因此：`run_backtest` 默认不要因为缺少 `px_factor_*.csv.gz` 直接抛错崩掉 CI；应在 `DataStore` / `summary.json` 中显式输出 `factor_overlay` 状态（`"full" | "partial" | "unity_placeholder"`）并打印醒目 `WARN`，同时提供可选严格开关（如 `require_real_factors: bool = False` 或环境变量 `JQSIM_REQUIRE_FACTORS=1`）供正式对账启用；而在 `tools/jq_export/export_factor_supplement.py` 和 `runner/prepare_data.py --require-factors` 中则执行严格的完整性失败退出。
3. **严禁废除基于 `factor` 的公司行动默认处理路径**：
   - 明日 User 在 Mac mini 补导的是 `export_factor_supplement.py` 产出的 `px_index_etf_factor.csv.gz` 与 `px_factor_2022..2026.csv.gz`，**没有**额外的外部除权登记日/派现事件 CSV。
   - 可以预留可选的外部公司行动事件表覆盖接口，但**必须保留并加固现有的基于 `factor` 跳变的 `_infer_share_multiplier` + `_apply_corporate_action` 默认主路径**，且确保现有 `515080.XSHG` 8 次真实分红（ETF 免红利税，误差 `0.00` 元）与 `515880` / `159995` 拆分单测继续 100% 通过。

---

## 1. 必做修复清单（按模块划分，共 6 组）

### 修复组 A：`[P0-01]` 日循环时钟更新顺序与盘中 `CurrentDataProxy` 快照刷新
- **依据**：`review_gpt_engine.md` `[P0-01]`。
- **问题**：`engine/backtester.py` 日循环清空 `_current_data_cache` 后，在 `rt.context.current_dt` 仍停留在上一交易日 `15:00`（首日为 `09:00`）时就先调用了 `CurrentDataProxy_helper(rt, d_str)`，而 `get_current_data()` 从 `context.current_dt` 取日期并写入缓存，导致第 2 个交易日起盘中成交价、涨跌停、停牌检查全部错位到前一天行情！
- **修复要求**：
  1. 每日日初先将 `rt.context.current_dt` 推进至当日开盘前（如 `09:00:00`）、清空 `_current_data_cache`，或让 `CurrentDataProxy` 显式绑定传入的 `(date_str, current_dt)`；
  2. 每次定时任务回调切换 `rt.context.current_dt` 时（且 `scheduled_daily` 按时间升序排列执行），同步刷新/失效 `_current_data_cache`；
  3. 预留分钟级截面列支持：若未来面板包含 `px_1030`（或任务指定 `price_mode='10:30'`），`CurrentDataProxy` 在 `10:30` 优先读取该列，缺失时回退 `'open'` 并在 `summary.json` 记录实际使用的价格源。
- **必加单测**：4 日单调递增价格 `[10, 11, 12, 13]` 从第 2 日起每日 `10:30` 买入 100 股，断言成交价严格为 `[11, 12, 13]`（而非 `[11, 11, 12]`）；拆分日（昨真价 `30, f=1` → 今真价 `10, f=3`）断言 `get_price` 昨收复权为 `10` 且 `get_current_data()[code].last_price` 为今日 `10`（盘中涨跌幅 `0%`，绝非 `+200%`）。

### 修复组 B：`[P0-02 / P1-2]` `avoid_future_data` 统一可用时点防线与 `mid` 隔离
- **依据**：`review_gpt_engine.md` `[P0-02]`、`review_grok_engine.md` `[P1-2]`。
- **修复要求**：
  1. 当 `rt.options.get('avoid_future_data', False)` 为 `True` 且盘中 `current_dt.time() < 15:00` 时：
     - `get_price`：无论用户是否显式传 `end_date`（如 `end_date=context.current_dt` 或未来日期）或**只传 `start_date` 不传 `end_date`**，均将历史K线查询终点夹逼至 `<= context.previous_date`（若 `start_date > context.previous_date` 则返回空结果）；**同时保持 `use_real_price=True, fq='pre'` 下的 `ref_date = context.current_dt.date()` 不变**！
     - `get_fundamentals` / `get_valuation` / `get_index_stocks`：传入 `date` / `end_date` 晚于 `context.previous_date` 时同样夹逼至 `context.previous_date`（`statDate` 若策略未用可保持兼容，但不得静默泄漏未来日期快照）。
     - `run_query`：对包含 `date` 或 `day` 列的表，在 `avoid_future_data=True` 且 `< 15:00` 时自动过滤 `<= str(context.previous_date)`。
  2. `price_mode='mid'` 含当日 `15:00` 收盘未来信息：当 `avoid_future_data=True` 时拒绝 `price_mode='mid'`（抛 `ValueError` 提示需显式关闭 `avoid_future_data` 才能用于事后研究近似）。
  3. 若调用 `get_price(..., frequency='minute'|'1m')` 而面板仅有日线，显式抛出 `NotImplementedError`/`ValueError` 而非静默返回日线。
- **必加单测**：复现迷你四日面板下「缺省日期 / 显式传今天或未来 / 只传 `start_date` / 未来 `get_fundamentals` / 未来 `run_query`」均不泄漏今日及未来数据，且拆分日动态前复权缩放依然正确。

### 修复组 C：`[P1-01 / P1-3]` 公司行动边界加固（高股息、10送1下沿、缩股守恒、停牌昨收 NaN）
- **依据**：`review_gpt_engine.md` `[P1-01]`、`review_grok_engine.md` `[P1-3]`。
- **修复要求**：
  1. **消除个股 `[1.097, 1.098)` 盲区与高股息误判**：移除 `ratio < 1.098` 的提前截断；个股仅在 `ratio` 极窄贴合标准送转步长（如相对误差 `<= 0.003`）时识别为送转（如 `1.0975 -> 1.10`），其余 `ratio > 1.0`（如 `9% / 10% / 15% / 20%` 高股息纯派现 `ratio = 1.0989 / 1.1111 / 1.1765 / 1.25`？注意对 `1.25` 步长需结合常规 A 股送转步长表 `[1.1, 1.2, 1.3, 1.4, 1.5, 1.8, 2.0]` 审慎设定：A 股常见是 10送/转1,2,3,4,5,8,10，罕见 10送1.5/2.5，去掉 `1.15`/`1.25` 个股步长即可同时让 15% 与 20% 高股息个股保持 `S=1.0` 纯派现，若未来有外部事件表则优先读事件表！）。
  2. **ETF 非标准步长回退**：ETF 当 `ratio >= 1.22` 但不在 `_ETF_SPLIT_STEPS` 邻域内时，返回 `S = 1.0`（绝不返回原始 `ratio` 制造非整数拆股），记 `WARN` 日志。
  3. **缩股 (`ratio < 1.0`) 资产严格守恒**：覆盖 `0.98 <= ratio < 1.0` 区间，且对缩股取整产生的正/负碎股差额使用**有符号**现金结算（`cash_delta = old_shares * prev_close - new_shares * ex_ref_price`，不得用 `max(0.0, ...)` 吞掉向上取整差额导致 `3股@10元` `1并2` 凭空增值到 `40元`；更推荐缩股股数向下取整 `int(math.floor(old_shares * S + 1e-9))` + 碎股退现，既符合证券账户不存在超发半股、又能让 `cash_delta >= 0` 且总资产 `20 + 10 = 30` 严格守恒！）。
  4. **停牌昨收 `NaN`/`<= 0` 回退**：当前一交易日 `close` 为 `NaN` 或 `<= 0` 时，向前查找该标的最近一个有效有限历史 `close`；若整个历史均无有效收盘价，则记录 `WARN` 并保持股数不变（绝不可对纯分红执行 `round(old_shares * ratio)` 虚增零股）。
  5. **红利税保持现状**：ETF 已由 `515080` 真值证实免税（`0.00` 元误差），严禁给 ETF 加扣红利税。
- **必加单测**：个股 9%/10%/15%/20% 纯派现、`ratio=1.0975` 的 10送1、ETF `ratio=1.23`、3股缩股 `ratio=0.5` 总资产守恒（=30）、昨收 `NaN` 时的 2% 派现，以及原有 9 项测试全过。

### 修复组 D：`[P0-04 / P1-02 / P1-6]` 因子补导完整性、SHA-256 搬运与缓存签名加固
- **依据**：`review_gpt_engine.md` `[P0-04, P1-02]`、`review_grok_engine.md` `[P1-6]`。
- **修复要求**：
  1. `tools/jq_export/export_factor_supplement.py`：
     - 任一 200 只分块请求抛异常时**立即中止该文件写出并以非 0 退出**（绝不把缺块残本写成正式 `.csv.gz`）；
     - 写出前校验：`factor` 全部有限且 `> 0`、无重复 `(time, code)`；先写 `.tmp.gz` 再 `os.replace` 原子落盘，并顺带生成 `factor_manifest.json`（记录文件 SHA-256、行数、代码覆盖数、起止日期、相邻年份重叠日一致性检查函数）。
  2. `runner/prepare_data.py`：
     - `copy_single_files` 改为对比源文件与目标文件的 **SHA-256 内容哈希**（大小相同时比对哈希，不一致必覆盖；同基名 `.csv.gz` 与 `.csv` 按明确优先级同步清理或统一取最新源，避免旧 `.gz` 遮蔽新 `.csv`）；
     - 新增因子就绪检查（打印醒目的因子覆盖状态，并支持 `--require-factors` 参数供补导后强校验）。
  3. `engine/data_store.py`：
     - `_cache_signature` 纳入缓存 schema 版本号及源文件快速内容指纹（对单文件/因子文件算 SHA-256 或首尾块+size哈希，杜绝同秒同大小覆盖不触发重建）；
     - 统计并暴露 `factor_overlay` 状态（`"full" | "partial" | "unity_placeholder"`）写入回测 `summary.json`；
     - 增加 `DataStore.close()` 显式关闭 `mmap` 句柄，并在 `run_backtest` `finally` 中调用（解决长进程多次回测句柄累积 `[P2-01 / P2-4]`）。

### 修复组 E：`[P1-04 / P1-05 / P1-5 / P1-7 / P2-1 / P2-4]` 交易盈亏、查询过滤、时点 ST 与撮合细节对齐
- **依据**：`review_gpt_engine.md` `[P1-03, P1-04, P1-05]`、`review_grok_engine.md` `[P1-4, P1-5, P1-7, P2-1, P2-4]`。
- **修复要求**：
  1. **平仓盈亏 (`realized_pnl`) 对齐聚宽官方毛价差口径**：`transaction.csv` 的 `平仓盈亏` 改为 `(exec_px - avg_cost) * shares`（不减卖出 `fee`；现金仍正常扣 `fee`，`avg_cost` 仍不含买入佣金；`summary.json` 的 `trades` 中可同时保留 `realized_pnl` 与 `net_realized_pnl`）。
  2. **时点 `is_st`**：`CurrentDataProxy.is_st` 当 `DataStore` 已加载 `is_st` 数据时仅以时点 `is_st_on(code, cur_date)` 为准，不再用单份 `securities.csv` 的当前名称 `'ST' in display_name` 污染历史未戴帽日期（仅在完全没有 `is_st.csv` 时才回退名称判断）。
  3. **`FilterExpr` SQL NULL 与布尔过滤加固**：修复 `FilterExpr.__ne__` 对 `NaN` 返回 `False`（符合 SQL `NULL != x` 不通过 `WHERE`），对 `.filter(False)` 返回空结果、对未识别非布尔/非表达式对象显式报错而非静默忽略。
  4. **可转债合成表安全边界**：当使用 `MEDIAN.CB` 合成中位数表时，仅服务 Layer1 中位数查询；若日志或个券选券路径检测到仅含 `MEDIAN.CB`，明确提示跳过个券双低清单。
  5. **`order_target_value` 取整与 `Order.status` 枚举**：`order_target_value` 目标手数按 `last_price` 向下取整到 100 股，随后交由 `order()` 按 `exec_px` + 手续费执行现金检查与不足 1 手撤单拒单；`Order.status` 修正为全部成交 `'held'`、部分成交 `'filled'`（与聚宽 API 文档一致，`transaction.csv` 状态列保持 `'全部成交'`）。

### 修复组 F：`[P1-06 / P1-07 / P1-08]` 绩效首日基准、对账数量闸门与空文件健壮性
- **依据**：`review_gpt_engine.md` `[P1-06, P1-07, P1-08]`、`review_grok_engine.md` `[P2-2, P2-3]`。
- **修复要求**：
  1. **首日净值基准纳入回撤与分段收益**：`_compute_metrics` 计算 `max_drawdown_pct`、日收益率序列（首日相对初始本金 `1.0` 的涨跌幅纳入 `daily_ret`）、年度收益/回撤以及固定熊牛分段收益（`bear_2023_2024` / `bull_2024_2026` 以区间首日前一交易日净值或 `1.0` 为分母）时，均显式锚定初始净值 `1.0`（修复两日 `[-10%, -20%]` 最大回撤误算为 `-11.11%` 的问题）。
  2. **对账 (`engine/reconcile.py`) 增加数量/金额/覆盖率闸门**：
     - 除 `(日期, 代码, 买卖方向)` 与价格外，必须对比**成交总股数 (`qty_match_rate` / `max_qty_diff`)、成交金额与手续费**，以及净值日历覆盖率与信号覆盖率；当 519 笔成交数量被篡改为 100 股时，对账必须明确判定 `passed: False`（数量不一致），绝不能虚报 100% 匹配；
     - 补充 `verdict` / `passed` 汇总布尔或枚举状态（同时完全向下兼容现有 `reconcile.json` 字段结构，确保前端 `JobDetailView` / `CompareView` 无需改动即可正常渲染！）。
  3. **零成交与持仓 CSV 解析健壮性**：
     - `backtester.py` 在 0 笔成交时仍写出带标准表头的空 `transaction.csv`；`reconcile.py` 与 `artifacts.py` 对空成交表安全返回 0 笔统计，绝不抛 `EmptyDataError`；
     - `artifacts.py` 的 `_read_position_df` 按逐行字段数（16 列 `Cash` 行 vs 17 列证券行）稳健解析，即使首行是 `Cash` 行也不错列；`positions.json` 的 `latest_snapshot` 以 `curve` 最后一个交易日为准（若末日空仓则返回 `[]`，不拿历史旧持仓冒充期末持仓）。

---

## 2. 验收标准（Definition of Done）

1. 新增/扩展 `tests/` 自动化测试，逐条覆盖上述 A~F 全部最小反例（包括 GPT 报告末尾的 4 个最小复现脚本断言与 Grok 报告第 2 节的边界断言）。
2. 本地全量运行：
   - `pytest -q` 全绿；
   - `bash tools/check.sh` 全绿（宏观信号 176/176、确认函数重放通过、2023Q1 冒烟回测通过）；
   - `(cd worker && npm test)` 与 `(cd web && npm run build)` 不受影响全绿（注意保持 `summary.json` / `reconcile.json` / 4 个 R2 产物 JSON 向下兼容）。
3. 更新 `STATE.md` 与 `track1_live/MEMORY.md`（追加工作日志），推送分支并提 PR 到 `main`。
