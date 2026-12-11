# Grok 独立红队审计：PR #152 脱离聚宽模拟盘（commit `75e5074`）

- 审计基线：`origin/main` = `75e5074155a17726247eff492885371f821b745b`。
- 读取范围：`git show 75e5074`（未读其中的 `STATE.md`），以及直接耦合的局部代码：`engine/data_store.py` L120–132、L205–223、L336–350、L485–531、L659–662、L788–827；`engine/warehouse.py` L191–207；`engine/backtester.py` 主循环 L261–349；`engine/jq_compat.py` 的 `get_extras`/`_safe_date`/下单；`runner/setup_mac.sh` L247–291；`runner/mac_runner.py` L1172–1195；`track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py` 的调度、溢价护栏、硬顶和开盘逻辑。未做全仓扫描，未修改任何代码或测试。
- 下文 S 指 `trileg_etf_v1.2.1_agg_jq_standalone.py`。

## 总裁决：FIX_FIRST

不能把「下个交易日 09:30 预估调仓指令单」当作实盘下单依据。有两个 P0：节假日前 `next_day` 会落在休市日，V1.2.1 按日期判断周/月切换，预估单会漏掉或提前给出周度、月度调仓；预演按 T 日收盘价和 T 日的停牌、涨跌停状态成交，和真实次日开盘不一致。数据同步一侧没有阻断级问题，但净值滞后会被显示成「健康」。

## P0 阻断实盘

### P0-1 节假日前 `next_day` 推成休市日，V1.2.1 的周/月调仓判断随之出错
- 位置：`engine/backtester.py` L546–552。
- 原因：`ds.trade_days` 只包含 `trade_days` 与 `trade_days_auto`，后者只写入已经同步到的日期（`engine/data_store.py` L205–220，`tools/data_sync/sync_daily.py` L763–764），里面没有未来交易日。所以日常运行时 `future_days` 恒为空，代码走 L550–552 的「跳过周末」分支，完全不识别法定节假日。V1.2.1 不用 `run_weekly`/`run_monthly`，它在 `on_daily_open` 里按 `current_dt` 的日期算月键和周键（S1528–1535），而预演把 `current_dt` 设成了 `next_day`（L594）。
- 复现 1（漏单）：2026-09-30 是周三，2026-10-01 至 10-07 国庆休市。9/30 晚上预演得到 `next_day` = 2026-10-01，和 9/30 同一 ISO 周、同一月，于是 `is_new_week=False`、`need_monthly=False`，只做硬顶漂移检查，面板显示 HOLD。真实的下一个交易日是 10-08（周四），属于新的一周，而且进入 10 月，会触发行业腿周调仓和 Core/TSMOM 月调仓。结果是该调仓时显示「无需调仓」。
- 复现 2（提前给单）：2026-10-02 是周五且休市。10-01 不是交易日，不产生新结算；假设最后结算日是 9/30，情况同复现 1。另一个例子：若某周五之后的下周一是节假日（如清明、劳动节调休），周五晚预演的 `next_day` 是那个周一，周键已经翻到新一周，预演给出周调仓单；真实下一个交易日是周二，仍在同一新周，这一条方向一致。但只要休市跨过周末，周键就会错开，出现漏单。
- 最小修复：用交易所日历推算下一个交易日，可以引入含未来日期的交易日历表，或者至少内置当年和次年的休市日表。如果两者都没有，就在面板上把 `next_trade_date` 标成「未校验节假日」，并禁止复制。

### P0-2 预演按 T 日收盘价成交，停牌、涨跌停、除权也沿用 T 日状态
- 位置：`engine/jq_compat.py` L223–226（`last_price` 取 T 日 `close`）、L215–218 与 L245–247（`day_open`、`high_limit`、`low_limit` 都取 T 日那一行）；`engine/backtester.py` L556–561（持仓按 T 日收盘估值）、L573–574。对照真实次日开盘：主循环 L322–326 按当日开盘价估值，成交价取当日 `open`。
- 后果 1，股数偏差：`order_target_value` 用 `last_price` 计算目标股数（`engine/jq_compat.py` L1056）。若某 ETF 收盘价 1.000、次日高开 2% 到 1.020，目标金额 28,000 元时，预估买入 28,000 股，真实开盘只能买 27,400 股，偏差约 2%。QDII 和商品 ETF 隔夜跳空 2%–5% 并不少见。
- 后果 2，漏单或反向：**T 日停牌**的标的在预演里 `paused=True`，买卖都会被跳过（`engine/jq_compat.py` L225，S518）；如果它次日复牌，真实开盘会成交。反过来，T 日正常、次日停牌的标的，预估单会给出无法成交的委托。
- 后果 3，涨跌停误判：T 日涨停收盘的 ETF，T 日 `high_limit` 约等于 T 日收盘价，`_is_tradable(side='buy')` 判定不可买（S523–524）；次日的涨停价是 T 日收盘价 × 1.1，开盘通常可以买。T 日跌停同理，会误判为不可卖（S525–526）。
- 后果 4，除权除息：真实次日开盘前会先处理复权因子变化（主循环 L303–319），预演没有这一步（L556–561 只解锁 T+1）。次日若是 ETF 分红除息日或份额拆分日，预演的股数和现金都不对。
- 最小修复：指令单输出「目标股数区间」或直接输出目标权重和目标金额，由人工按开盘价换算；停牌、涨跌停状态标注为「按 T 日状态，开盘需复核」；预演前按已知公告处理次日除权，做不到就给出警示。

## P1 高优先逻辑缺陷

### P1-1 `run_weekly`/`run_monthly` 在桶缺失时退化成 `[next_day]`，每个预演日都会触发
- 位置：`engine/backtester.py` L583–584，对比主循环 L332–333（主循环缺失时返回 `[]`，不会触发）。
- 复现：日常运行时未来一周、未来一月不在 `trade_days` 里。周五之后预演下周一，周桶缺失，退化成 `[next_day]`，于是 `run_weekly(fn, 1)` 和 `run_weekly(fn, -1)` 都会命中。月末之后预演下月第一个交易日，月桶同样缺失，`run_monthly(fn, 1)` 与 `run_monthly(fn, -1)` 都会命中，其中 -1 把下月首日当成了月末。
- 影响范围：V1.2.1 只注册了 `run_daily`（S448–449），不受影响。其他使用周期调度的策略会生成错误的预估单。
- 最小修复：缺失时按 P0-1 的交易日历构造完整的周桶和月桶；拿不到日历时不触发，并在预览里写明原因。

### P1-2 公网净值抓取为空时静默跳过，健康状态仍显示 healthy
- 位置：`tools/data_sync/sync_daily.py` L728–729（返回空表时直接 `continue`，不计入 `nav_quarantined`）；L561–562、L580–581（主接口和 AkShare 的异常都被吞掉）；L815（只有 `nav_quarantined` 非空才降级）。
- 复现：东财接口改版或返回空列表，AkShare 也失败，18 只标的全部 `continue`。`nav_quarantined={}`，`status='healthy'`，`latest_nav_date` 停在旧日期。策略侧溢价数据超过 10 个自然日会被判为陈旧（S549–557），然后走保守降权；但面板上看不出异常。
- 最小修复：空结果记为 `nav_quarantined[code]='empty_nav'`；另外按标的记录最新净值日期。

### P1-3 `latest_nav_date` 取全表最大值，掩盖 QDII 的 T-1/T-2 滞后
- 位置：`tools/data_sync/sync_daily.py` L774；`web/src/components/PaperView.tsx` L1066–1075（绿色 `status-done` 徽章「独立数据源 · 净值截至 …」）。
- 复现：21:30 境内 ETF 已有 T 日净值，QDII（513100、513500 等）通常只到 T-1 或 T-2。全表最大值是 T，徽章显示「净值截至 T」，看起来全部最新。QDII 的溢价查询本身用 T-2（S568–578），口径上没错，但用户会误以为 QDII 净值也更新到了 T。`verified_nav_symbol_count` 只统计本次校验成功的只数，也不反映日期滞后。
- 另外，`warehouse.py` L191–207 的 `SINGLE_TABLES` 没有 `etf_nav_auto_daily`，用数据仓 SQL 查不到自动同步的净值，人工核对时容易误判为「没有同步」。
- 最小修复：健康文件里按标的写出最新净值日期，徽章显示各标的中最旧的日期，QDII 单独标注；把 `etf_nav_auto_daily` 加进 `SINGLE_TABLES`。

### P1-4 Gate-1.5 在没有重叠样本时直接放行，且只比较单位净值
- 位置：`tools/data_sync/sync_daily.py` L611–630。基准里没有该代码、或者日期没有交集时，不做任何校验就返回 `ok=True`。校验只比较 `unit_nav`。
- 复现：某只 QDII 在基准净值表里缺失，或者公网返回的日期整体错位一天但数值接近（相邻两日净值差通常小于 0.5%），都会通过校验并写入。日期错位一天会让 T-2 溢价实际取到 T-1 或 T-3 的净值。
- 最小修复：没有重叠样本时标记为 `unverified`，不计入 verified；增加日期连续性检查，例如公网最新日期不得早于本地最新日期，也不得晚于 `end_dt`。

### P1-5 `factor_rel_tol` 从 6e-4 放宽到 1.5e-3，会放过小额分红或拆分异常
- 位置：`tools/data_sync/sync_daily.py` L139，判定在 L235。
- 分析：检查的是重叠窗口内「链式对齐后的复权因子」与基准因子的相对误差。一次相对幅度在 0.06%–0.15% 之间的因子跳变，旧阈值会隔离，新阈值会放行。510050 三位小数舍入误差 0.000643 属于这一区间，放宽能消除误隔离；但真实的小额分红（例如价格 3 元、每份分红 0.003 元，约 0.1%）如果外部源漏记，也会被放行。对齐锚定在 `last_jq_day`（L215–225），所以误差不会跨日累积放大，但会作为固定偏差保留在之后的因子上，影响 `use_real_price` 下的前复权价格。拆分或大额分红的幅度远大于 0.15%，不受影响。
- 最小修复：保留 1.5e-3，但只在误差能被「三位或四位小数舍入」解释时放行；或者对 6e-4 到 1.5e-3 之间的偏差写入 `macro_warnings` 一类的告警，供人工复核。

### P1-6 21:30 同步与常驻进程并发读写缓存，没有锁；`.npy` 缓存非原子写入
- 位置：`runner/setup_mac.sh` L259（`sync_daily.py && paper_runner.py`）、L270–283（16:45 与 21:30）；`runner/mac_runner.py` L1172–1195（GUI 请求刷新或首次启动时，在常驻循环里调用 `sync_paper_portfolios`）；`engine/data_store.py` L659–662（`np.save` 直接写 `px_{fld}.npy`，然后写 `px_meta.pkl`）。
- 复现：21:30 同步正在重建缓存，此时 GUI 触发 `mac_runner` 重算模拟盘，`DataStore` 以 mmap 方式读取正在被覆盖的 `.npy`，可能读到半写入的文件或新旧混合的面板，导致该次回测或预览失败或数据错乱。CSV 本身是原子替换（`sync_daily.py` L90–97），不受影响。两个写入者同时写 `data_health.json` 时，因为是 tmp 加 replace，不会损坏文件，但可能互相覆盖。
- Cloudflare 上传：`paper_runner` 按组合逐个上传快照，后写覆盖先写。如果 21:30 的任务和 GUI 触发的重算同时进行，较早生成的快照可能后上传，覆盖掉 21:30 的净值终稿。
- 最小修复：`sync_daily`、`paper_runner`、`mac_runner` 共用一个 `data_dir` 级别的 `fcntl.flock`；缓存 `.npy` 改为临时文件加 `os.replace`。

### P1-7 面板在数据过期、预演失败或 HOLD 时缺少防呆
- 位置：`web/src/components/PaperView.tsx` L1122–1147（`orders.length === 0` 一律显示绿色「无需调仓 / HOLD // 零交易」）、L1086–1110（复制按钮）、L1066–1075（徽章）。
- 复现 1：同步连续失败，`signal_based_on` 停在几天前。面板仍按正常样式显示下一个交易日的指令单，没有比较 `signal_based_on` 与当前日期或 `latest_verified_date`。
- 复现 2：策略当日所有委托都因为停牌或涨跌停被拒，成交列表为空，面板显示 HOLD，看起来像策略决定不调仓。
- 复现 3：复制文本只写了「基于 X 收盘」，没有注明参考价是收盘价、节假日未校验、停牌状态按 T 日。
- 最小修复：`signal_based_on` 早于最新已验证交易日，或 `data_independence.status` 不是 healthy 时，面板改为警示色并禁用复制；HOLD 横幅附上被拒单日志条数。

## P2 体验与边界增强

- **P2-1 预演异常被吞进预览对象。** `engine/backtester.py` L652–655 把异常写进 `next_open_preview.error`，前端能显示（PaperView L1117–1121），但 `paper_runner` 仍照常上传，健康分不体现预演失败。建议预演失败时降低健康标签等级。
- **P2-2 目标权重来源不一致。** `engine/backtester.py` L606–614：有 `g.last_target_combined` 时用它，否则退回成交后的实际权重。非调仓日只做硬顶减仓时，`last_target_combined` 仍是上一次调仓的目标，面板上的「目标权重」可能与本次成交后的实际权重不一致。建议同时输出两者并分别标注。
- **P2-3 手数四舍五入。** PaperView L1095、L1204 用 `Math.round(o.shares / 100)`。清仓时允许卖出零股（`engine/jq_compat.py` L975–977），例如 1,050 股会显示 11 手，复制清单会被误读。建议零股单独标注。
- **P2-4 分页与回退列。** `sync_daily.py` L535 固定 `pageIndex=1&pageSize=60`。当前 `start_fetch` 是最近基准日往前 60 个自然日（L663），大约 40 个交易日，够用；但如果基准长期不更新，窗口超过 60 条就会被截断。L570 在列名不匹配时取第 2 列，可能取错字段。
- **P2-5 AkShare 回退把 `acc_nav` 写成 `unit_nav`**（L578）。策略只用 `unit_net_value`，目前没有影响，但以后若用累计净值会出错。
- **P2-6 成交方向识别。** `engine/backtester.py` L622 把不含「卖」的成交一律当作买入。如果引擎记录了其他类型的流水（如分红），会被显示成买入。
- **P2-7 16:45 的预览使用的是尚未更新的 T 日净值。** 境内基金净值通常在晚上公布，16:45 的指令单基于 T-1 净值。面板没有区分「16:45 初稿」和「21:30 终稿」。

## 已验证通过项

- **正常回测零污染：基本成立。** 预演在 `result.csv`、`transaction.csv`、`position.csv`、`log.txt`、`records.json` 写完之后才执行（L494–538 对比 L540–542），指标在 L470 已经算完。默认 `preview_next_open=False`（L211）。唯一差别是 `summary.json` 在预演之后才写（L658–660），开启预演时会多出 `next_open_preview` 字段，指标本身不变。预演会修改内存中的 `g`、持仓和 `rt.transactions`，但此后不再写任何回测产物。
- **`previous_date` 对齐：** 预演设 `previous_date = last_day`（L572），等于真实次日开盘时的前一交易日。`attribute_history` 以 `previous_date` 为终点，历史窗口与真实次日一致。
- **QDII T-2 护栏：** `get_extras` 的跨时区 QDII 上限取 `_safe_date(None)` 往前两个交易日中较早的那个（`engine/jq_compat.py` L631–635）。预演时 09:30 早于 15:00，上限等于 `previous_date` 的前一交易日，也就是相对 next_day 的 T-2，和真实次日开盘一致。
- **T+1 解锁：** 预演把 `closeable_amount` 设为 `total_amount`（L557），与真实次日开盘的解锁（L301）一致。
- **14:55 任务不进入预演：** 只执行时间不晚于 10:30 的 `run_daily`（L579），V1.2.1 的 14:55 审计（S449）不会在预演中运行。
- **净值二进制缓存：** 净值不走 `.cache` 的 `.npy` 面板，`_load_etf_nav` 每次新建 `DataStore` 时直接读文件（`engine/data_store.py` L336–350）。`paper_runner` 每次运行都会新建 `DataStore`，所以 21:30 写入的 `etf_nav_auto_daily` 会被重新加载，不存在净值命中旧缓存的问题。价格面板的签名包含文件哈希（L160–168），文件变化后会重建。
- **溢价公式口径：** 新同步的 `premium_rate_pct = (close / unit_nav - 1) × 100`（L637），与原有写法（L270–272）一致，单位是百分数，和策略主路径算出的百分数一致（S591）。前提是 `close` 为不复权价，这一点沿用原有数据口径。
- **同日两次同步的合并：** 已有的 `etf_nav_auto_daily` 先拼接，再 `drop_duplicates(keep='last')`（L767–771），所以 21:30 的新值会覆盖 16:45 的旧值，不会丢失历史增量。读取时基准 `etf_nav_daily` 优先（`data_store.py` L345–347），自动表只补充基准没有的日期。
- **同步失败不连带结算：** launchd 命令用 `&&` 连接（`setup_mac.sh` L259），`sync_daily.py` 失败时不会继续跑 `paper_runner`。

## 测试覆盖缺口（`tests/test_jq_independent_paper.py`）

1. 交易日历只到周五 2026-12-11（L49），下一个交易日恰好是周一，覆盖不到节假日、长假跨周、月末跨月（P0-1）。
2. 测试策略用 `run_daily`，没有 `run_weekly`/`run_monthly` 用例，覆盖不到桶缺失退化（P1-1）。
3. 合成行情里开盘价和收盘价接近，没有次日跳空、T 日停牌、次日复牌、T 日涨跌停、次日除权的用例（P0-2）。
4. 零污染只比较了两个收益指标和三个 CSV（L110–114），没有比较 `summary.json`、`records.json`、`log.txt`。
5. 净值测试只覆盖有重叠样本的正常和异常两种情况（L13–42），没有覆盖：无重叠放行、抓取为空、QDII 滞后时 `latest_nav_date` 的取值、日期错位一天。
6. 没有测试 16:45 与 21:30 连续两次同步的合并结果，也没有测试并发读写缓存。
7. 没有测试 `factor_rel_tol=1.5e-3` 的边界，例如 0.0643% 的舍入误差和 0.10% 的真实小额分红。
8. 没有前端测试覆盖数据过期、预演报错、HOLD 与被拒单的区分。
9. 没有用真实的 V1.2.1 策略做预演，测试策略不包含溢价护栏、交错半仓和硬顶逻辑。

## 结论

- 实盘前必须修复 P0-1 和 P0-2。在修好之前，指令单只能作为参考，开盘时必须人工核对下一个交易日、开盘价、停牌和涨跌停状态。
- P1-2、P1-3、P1-7 会让面板在数据滞后或缺失时显得正常，建议和 P0 一起修。
- 公网净值同步的主体逻辑（增量合并、基准优先、溢价公式）没有发现问题。
