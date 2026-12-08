# 聚宽 (JoinQuant) API 速查

> **来源与可信度标记**（每条都按此标注，引用时请保留）
> - `[PDF]` 官方 API 文档 PDF（cdn.joinquant.com/help/img/JoinQuantAPI.pdf，生成于 2018-02，回测引擎当时为 Python 2.7）
> - `[SDK]` 官方 `jqdatasdk` 1.9.8 源码中的函数签名与 docstring（PyPI，较新）
> - `[未核实]` 来自经验/记忆，未能对照官方页面确认 —— 使用前请在聚宽官网或实际运行中验证
>
> 2026-11-30 采集时，www.joinquant.com 对本云环境返回“当前地区暂不支持访问”，所以无法读取在线最新文档。
> 发现与平台实际行为不符时，请修正本文件，并在 `docs/joinquant/CHANGELOG.md` 记一笔。

---

## 1. 策略程序结构

| 函数 | 何时运行 | 说明 |
|---|---|---|
| `initialize(context)` | 整个回测/模拟生命周期**只运行一次** | 设置基准、费率、滑点、选项和定时任务，初始化 `g` `[PDF]` |
| `process_initialize(context)` | 每次进程启动时（在 initialize 之后运行；模拟盘**每天**重启，所以每天都会运行） | 用来初始化不能 pickle 的对象（如 `query`），变量名用 `g.__xxx` `[PDF]` |
| `after_code_changed(context)` | 模拟盘恢复时，如果发现代码改过就运行；回测里也会在 process_initialize 之后跑一次 | **修改模拟盘的代码后，在这里改 g、重新注册定时任务** `[PDF]` |
| `before_trading_start(context)` | 9:20 | 可选 `[PDF]` |
| `handle_data(context, data)` | 按天回测在 9:30 跑一次；按分钟回测每分钟一次（9:30–14:59，每天 240 次） | 可选；没用到就**不要写空函数**（会拖慢速度） `[PDF]` |
| `after_trading_end(context)` | 15:10，此时未完成的订单已全部撤销 | 可选 `[PDF]` |
| `on_strategy_end(context)` | 回测/模拟正常结束时运行 | 失败或手动关闭时不会运行 `[PDF]` |

同一时间点的执行顺序：`run_xxx` 注册的函数 → `before_trading_start` → `handle_data` → `after_trading_end` `[PDF]`

### 定时运行 `[PDF]`
```python
run_daily(func, time='open', reference_security='000300.XSHG')
run_weekly(func, weekday, time='open', reference_security=...)   # weekday: 第几个交易日，负数表示倒数第几个
run_monthly(func, monthday, time='open', reference_security=...)
unschedule_all()   # 清除所有定时任务（配合 after_code_changed 重新注册）
```
- `time` 可取：`'HH:MM'`、`'every_bar'`（仅 run_daily）、`'open'`(9:30)、`'before_open'`(9:00)、`'after_close'`(15:30)、`'morning'`(8:00)、`'night'`(20:00)，也可以写成 `'open+10m'`、`'close-10m'`、`'open+1h10m'` 这种偏移表达式（base 只能是 open 或 close）。
- `func` 必须是**全局函数**，并且只接收 `context` 一个参数（拿不到 `data`）。
- 函数在这一分钟的第一秒执行，例如 `'14:50'` 就是 14:50:00 执行。
- 日级模拟盘里 `time='open'` 实际在 9:27–9:30 之间运行，但 `context.current_dt` 仍然是 9:30。
- 当月或当周的交易日不够时，会就近找一个交易日执行（例如某周只有 4 个交易日，weekday=5 会在第 4 个交易日执行）。
- 每调用一次就新增一个定时任务；同一个函数可以注册多次。
- 下单函数只能在 `handle_data`，以及 time 为 every_bar/open/morning/night 或盘中具体时刻的定时函数里调用。

## 2. 策略设置（只能在 initialize 中调用）

```python
set_benchmark('000300.XSHG')                    # 默认基准就是沪深300 [PDF]
set_option('use_real_price', True)              # 真实价格（动态复权）。强烈建议开启；实盘会强制开启 [PDF]
set_option('order_volume_ratio', 0.25)          # 单笔成交量不超过当天/当根 bar 成交量的这个比例 [PDF]
set_option('match_with_order_book', True)       # 模拟盘是否用盘口撮合，默认开启 [PDF]
set_option('avoid_future_data', True)           # 防未来函数开关 [未核实：2018 版 PDF 里没有，后续版本新增]
set_order_cost(OrderCost(open_tax=0, close_tax=0.001,
               open_commission=0.0003, close_commission=0.0003,
               close_today_commission=0, min_commission=5), type='stock')  # [PDF] 这是 2018 年的默认值
set_slippage(PriceRelatedSlippage(0.002))       # 默认 PriceRelatedSlippage(0.00246)；也可以用 FixedSlippage(0.02) [PDF]
set_universe([...])                             # 现在只用来给 history() 提供默认股票列表 [PDF]
set_subportfolios([SubPortfolioConfig(cash, type)])  # type: 'stock'/'index_futures'/'futures'/'stock_margin' [PDF]
log.set_level('order', 'error')                 # name: order/history/strategy；level: debug/info/warning/error [PDF]
```
- `set_order_cost` 的 type 可取 `'stock'/'fund'/'index_futures'/'futures'`，`ref` 可以指定单个代码或期货品种 `[PDF]`。
- ⚠️ **印花税**：2023-08-28 起 A 股卖出印花税减半为 **0.05%**。新策略请写 `close_tax=0.0005`，并确认平台当前的默认值 `[未核实：平台默认值]`。
- 滑点规则：买入成交价 = 价格 + 价差/2，卖出成交价 = 价格 − 价差/2 `[PDF]`。

## 3. 行情数据

| API | 签名 | 要点 |
|---|---|---|
| `get_price` | `get_price(security, start_date=None, end_date=None, frequency='daily', fields=None, skip_paused=False, fq='pre', count=None, panel=True, fill_paused=True)` `[SDK]` | count 和 start_date 只能二选一；frequency 支持 `'Xd'/'Xm'`；**传入多只股票时一定要用 `panel=False`**（新版 pandas 已经没有 Panel，返回的是带 `code`、`time` 列的长表）。取分钟数据时如果 end_date 只写日期，不包含当天 |
| `history` ♠ | `history(count, unit='1d', field='avg', security_list=None, df=True, skip_paused=False, fq='pre')` `[PDF]` | 一个字段、多只股票；**取日线时不含当天**（收盘后也一样） |
| `attribute_history` ♠ | `attribute_history(security, count, unit='1d', fields=[...], skip_paused=True, df=True, fq='pre')` `[PDF]` | 一只股票、多个字段；**默认跳过停牌**；不含当天 |
| `get_bars` | `get_bars(security, count=None, unit='1d', fields=('date','open','high','low','close'), include_now=False, end_dt=None, fq_ref_date=None, df=True, start_dt=None, skip_paused=True)` `[SDK]` | unit 可取 1m/5m/15m/30m/60m/120m/1d/1w/1M；`include_now=True` 时包含当前未走完的 bar |
| `get_current_data` ♠ | `get_current_data()` → dict，按需取值 `[PDF]` | 字段：`last_price, high_limit, low_limit, paused, is_st, day_open, name, industry_code`。**只在当天有效，不要跨天缓存** |
| `get_extras` | `get_extras(info, security_list, start_date, end_date, df=True, count=None)` | info 可取 `is_st / acc_net_value / unit_net_value / futures_sett_price / futures_positions` |
| `get_call_auction` | `get_call_auction(security, start_date, end_date, fields=None)` `[SDK]` | 集合竞价的 tick（五档） |
| `get_money_flow` | `get_money_flow(security_list, start_date, end_date, fields, count)` | 主力/超大/大/中/小单净额（单位：万元） |
| `get_mtss` | `get_mtss(security_list, start_date, end_date, fields, count)` | 融资融券数据 |
| `get_billboard_list` | `(stock_list, start_date, end_date, count)` | 龙虎榜 |
| `get_locked_shares` | `(stock_list, start_date, end_date, forward_count)` | 限售股解禁 |

`fields` 可选字段：`open close high low volume money factor high_limit low_limit avg pre_close paused`（X>1 的周期只支持前 6 个）`[PDF]`

**停牌**：默认用停牌前的数据填充，此时 `volume=money=0`、`paused=True`；上市前和退市后的数据为 NaN `[PDF]`。

**复权 `fq`**：`'pre'`（默认）/`None`/`'post'`。开了 `use_real_price` 之后，'pre' 指的是**以当前回测日为基准的前复权**，所以不同日期取到的历史价格可能不一样 → **不要跨日期缓存行情**。要拿真实价格：`close / factor` `[PDF]`。

## 4. 基本面与估值

```python
q = query(valuation.code, valuation.market_cap, indicator.roe)\
      .filter(valuation.code.in_(stocks), valuation.market_cap > 100)\
      .order_by(valuation.market_cap.desc()).limit(100)
df = get_fundamentals(q, date=None)          # 回测中默认取 context.current_dt 的前一天 [PDF]
df = get_fundamentals(q, statDate='2024q3')  # ⚠️ 按报告期查询，有未来函数风险 [PDF]
get_fundamentals_continuously(q, end_date=None, count=1, panel=False)   # [SDK]
get_valuation(security_list, start_date=None, end_date=None, fields=None, count=None)   # [SDK]
get_history_fundamentals(security, fields, watch_date=None, stat_date=None, count=1, interval='1q', stat_by_year=False)  # [SDK]
```
- 表：`valuation`（市值表，**每天更新**）、`balance`、`income`、`cash_flow`、`indicator`，以及银行/券商/保险的专项表 `[PDF]`。
- 常用 valuation 字段：`pe_ratio`(TTM)、`pb_ratio`、`ps_ratio`、`pcf_ratio`、`market_cap`(亿元)、`circulating_market_cap`(亿元)、`capitalization`(万股)、`circulating_cap`、`turnover_ratio`(%)、`pe_ratio_lyr`、`dividend_ratio` `[SDK]`。
- 过滤用 `.in_()`，不能用 `in`；“或”条件用 `sqlalchemy.sql.expression.or_` `[PDF]`。
- 每次最多返回 **10000 行**（jy/gta/macro 的 run_query 是 3000 行）`[PDF]`。
- `query` 对象不能 pickle → 不要存进普通的 `g` 变量里（见第 7 节）。

## 5. 证券池与元数据

```python
get_all_securities(types=['stock'], date=None)   # 返回 DataFrame: display_name,name,start_date,end_date,type
get_security_info(code, date=None)               # 返回对象，属性有 .start_date / .end_date / .type / .display_name
get_index_stocks('000300.XSHG', date=None)       # 回测中默认取 context.current_dt，历史成分股不含未来信息
get_index_weights(index_id, date=None)           # [SDK]
get_industry_stocks('I64', date=None); get_industry(security, date=None)   # 行业代码见聚宽数据字典
get_concept_stocks('GN036', date=None); get_concept(security, date)
get_trade_days(start_date=None, end_date=None, count=None); get_all_trade_days()
normalize_code('000001') -> '000001.XSHE'
get_factor_values(securities, factors, start_date=None, end_date=None, count=None)  # jqfactor 因子库 [SDK]
```
- 代码格式：上交所用 `.XSHG`，深交所用 `.XSHE`；中金所 `.CCFX`，大商所 `.XDCE`，上期所 `.XSGE`，郑商所 `.XZCE`；主力连续合约为 `品种+9999`，例如 `AG9999.XSGE` `[PDF]`。
- 北交所股票的后缀 `[未核实]`。

## 6. 下单 `[PDF]`

```python
order(security, amount, style=None, side='long', pindex=0)          # amount 为负表示卖出
order_target(security, amount, style=None, side='long', pindex=0)
order_value(security, value, style=None, side='long', pindex=0)
order_target_value(security, value, style=None, side='long', pindex=0)
cancel_order(order_or_id); get_open_orders(); get_orders(order_id=None, security=None, status=None); get_trades()
style: MarketOrderStyle() | LimitOrderStyle(limit_price)
```
- 返回 `Order` 对象；**下单失败时返回 `None`**，可能的原因：调整后数量为 0、停牌、未上市或已退市、股票不存在（会直接抛异常）。
- 数量会自动调整：买入受现金限制；卖出受持仓限制；**按 100 股的整数倍下单**，只有清仓时可以有零股。科创板最低 200 股的规则平台怎么处理 `[未核实]`。
- **T+1**：只能卖 `closeable_amount` 的部分；当天买入的记在 `today_amount`。
- 涨停时买单、跌停时卖单不会成交：**市价单直接撤销**（日志里有警告），限价单挂着等成交。
- **收盘后撤销所有未完成订单**；每天最多下 10000 笔。

### 撮合规则（回测 vs 模拟）`[PDF]`
- **按天回测，市价单**：以**开盘价±滑点**成交；成交量 ≤ 当天成交量 × order_volume_ratio；下单后 portfolio **立即**变化。
- **分钟回测，市价单**：以上一分钟最后价±滑点成交。
- **限价单**：委托价比 最新价+滑点 更优时按市价单处理；否则挂单，等 bar 结束后撮合；portfolio 不会立即变化；**按天的模拟盘不支持限价单（会自动转成市价单）**。
- **模拟盘**默认按盘口撮合：按五档成交、算加权均价，五档之后剩余部分撤销；**不考虑当天成交量的限制** → 和回测结果会有差异。

## 7. 对象

**`g`**：全局对象。模拟盘每天收盘后会用 pickle 保存，次日恢复。`g.__xxx`（双下划线开头）的变量不保存；不能 pickle 的对象（query、文件、网络连接）**会导致保存失败或恢复后丢失**；序列化后超过 30MB 会失败（超过 20MB 会警告）`[PDF]`。
**恢复流程**：执行模块级代码 → 恢复 g、context 和全局变量 → `process_initialize` → （代码有改动时）`after_code_changed`。**`initialize` 不会再执行**。

**Context** `[PDF]`：`portfolio`, `subportfolios`, `current_dt`（datetime；按天回测为 9:30）, `previous_date`（date）, `universe`, `run_params`（`.start_date/.end_date/.type ∈ {simple_backtest, full_backtest, sim_trade}/.frequency ∈ {day, minute, tick}`）。

**Portfolio** `[PDF]`：`available_cash`, `transferable_cash`, `locked_cash`, `total_value`, `positions_value`, `returns`, `starting_cash`, `inout_cash`, `positions`（=`long_positions`）, `short_positions`。已过时的写法：`cash`→available_cash，`portfolio_value`→total_value。

**Position** `[PDF]`：`security`, `price`, `avg_cost`（卖出时不变）, `hold_cost`, `init_time`, `transact_time`, `total_amount`, `closeable_amount`, `today_amount`, `locked_amount`, `value`, `side`, `pindex`。已过时：`amount`/`sellable_amount` 等同于 closeable_amount。
⚠️ 访问 `context.portfolio.positions[s]` 时，如果 s 不在持仓里 `[未核实：可能返回一个空 Position，也可能报 KeyError]`，所以先判断 `s in positions`。

**Order** `[PDF]`：`status`(OrderStatus), `add_time`, `is_buy`, `amount`, `filled`, `security`, `order_id`, `price`（成交均价）, `avg_cost`, `side`, `action`(open/close)。
**OrderStatus**：`new=8, open=0, filled=1`（部分成交）`, canceled=2, rejected=3, held=4`（全部成交）`, pending_cancel=9`（只在实盘出现）。
**Trade**：`time, amount, price, trade_id, order_id`。

## 8. 其他 `[PDF]`
- `record(**kwargs)`：在收益图上画曲线；分钟回测时每天取最后一次记录的值。
- `log.info/warn/error/debug`；`print` 的输出等同于 info。
- `send_message(msg, channel='weixin')`：只在模拟交易里有效，需要开启微信通知，每天最多 5 条 `[PDF；条数上限可能已调整，未核实]`。
- `write_file(path, content, append=False)` / `read_file(path)`：读写研究环境根目录下的文件（可以用来在模拟盘和研究之间交换数据）。
- 自定义库：把 `.py` 文件放在研究根目录，策略里直接 import；库内要用策略 API 时，加 `from kuanke.user_space_api import *`。
- 研究环境：`create_backtest(algorithm_id, start_date, end_date, frequency='day', initial_cash=..., extras={...})`，`get_backtest(id).get_results()/get_positions()/get_orders()/get_risk()/get_period_risks()/get_records()` —— **用来批量导出回测结果给我们分析**。
- 沙盒限制：不能写或执行文件、不能开进程或线程；网络带宽有限制；`handle_data` 运行超过 30 分钟会被终止。
- 风险指标每天收盘后计算一次（盘中回撤可能体现不到最大回撤里）。
- 分红：回测和模拟统一按 20% 扣红利税。
- ⚠️ **内置函数被 `jqdata` / `numpy` 覆盖（2026-12-08 聚宽云端实测确认）**：策略顶部执行 `from jqdata import *` 后，聚宽云端会将内置 `sum` 覆盖为 `numpy.sum`（调用 `sum(d.values())` 会直接返回 `dict_values` 对象导致 `TypeError: unsupported operand type(s) for -: 'float' and 'dict_values'`）。凡需上传聚宽运行的策略，务必在 `from jqdata import *` 之后显式恢复 `import builtins as _builtins; sum = _builtins.sum; min = _builtins.min; max = _builtins.max; abs = _builtins.abs; round = _builtins.round`。

## 9. 研究环境 / jqdatasdk
- 研究环境（Jupyter）可以用 `jqdata` 的全部函数，但**不能用带 ♠ 的函数**（`history`、`attribute_history`、`get_current_data`、`order*`、`run_*`、`record` 等）。
- 本地 `jqdatasdk`：需要先 `auth(user, pwd)`，按账户权限计算流量；函数签名和上面基本一致（get_price/get_bars/get_fundamentals/...）。**本仓库不保存账户凭证。**
