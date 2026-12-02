# 聚宽策略编写规范

适用于本仓库内所有在聚宽上运行的策略代码（回测 / 模拟 / 实盘）。API 细节见 `api_reference.md`。

## 1. 文件与结构
1. 每个策略是一个**单文件** `.py`，可以直接粘贴到聚宽编辑器里运行（聚宽策略不能 import 仓库里的其他文件）。如果确实需要共享库，放在聚宽研究根目录，并在文件头注明依赖。
2. 文件头部的 docstring 必须写明：策略名、版本号、作者（人或 AI）、日期、核心逻辑一句话、调仓频率、股票池、关键参数。
3. 代码顺序固定为：imports → 参数区（`g.xxx` 默认值）→ `initialize` → `process_initialize` → `after_code_changed` → 定时任务函数 → 工具函数。
4. **所有可调参数**都集中在 `initialize` 的参数区里（`g.` 前缀），不要在逻辑里写死数字。
5. 兼容 Python 3（平台当前版本以聚宽为准；不要用 Python 2 的 `print x` 语法）。

## 2. initialize 必写项
```python
set_benchmark('000300.XSHG')            # 或选与策略风格匹配的基准
set_option('use_real_price', True)      # 必须开启
set_option('avoid_future_data', True)   # 防未来函数（如果平台不支持就删掉这一行，并在 api_reference.md 记录）
set_order_cost(OrderCost(open_tax=0, close_tax=0.0005, open_commission=0.00025,
               close_commission=0.00025, close_today_commission=0, min_commission=5), type='stock')
set_slippage(PriceRelatedSlippage(0.002))   # 按实盘的实际成交情况校准
log.set_level('order', 'error')
```
费率和滑点要和**实盘券商的实际费率**一致；校准依据写在策略的 `track1_live/strategy/README.md` 里。

## 3. 防未来函数清单（必须逐条自查）
- [ ] 选股和信号只用 `context.previous_date` 及更早的数据；需要当天开盘价时，用 `get_current_data()[s].day_open`。
- [ ] `get_fundamentals` 用 `date=`（默认值就安全），**不用 `statDate=`**；如果必须用，要按公告日期过滤。
- [ ] `get_price` 的 `end_date` 不晚于 `context.previous_date`（日线），或不晚于 `context.current_dt`（分钟线）。
- [ ] 指数、行业成分股用历史日期查询（回测里的默认值就是安全的）。
- [ ] 不跨日期缓存行情（真实价格模式下，前复权的基准每天都会变）。

## 4. 交易健壮性
- 下单前过滤：停牌（`paused`）、ST（`is_st` 或名字含 ST/*ST/退）、涨停不买（`last_price >= high_limit`）、跌停不卖、上市不满 N 天的次新股、退市整理期。
- 卖出只能卖 `closeable_amount`（T+1）；判断持仓用 `s in context.portfolio.positions`。
- **先卖后买**；买入金额按 `available_cash` 计算，并预留手续费。
- 检查下单的返回值：`None` 表示失败，要记日志；对“该卖未卖”的持仓（跌停、停牌）要有次日重试逻辑。
- 定时任务只用 `run_daily/weekly/monthly`，不用空的 `handle_data`。

## 5. 模拟盘/实盘安全
- `g` 里只放可以 pickle 的基础类型（数值、字符串、list、dict、set、date）。
- query 对象、DataFrame 缓存等放在 `g.__xxx`，并在 `process_initialize` 里重建。
- 修改正在运行的模拟盘代码时，**必须**写 `after_code_changed`：先 `unschedule_all()`，再重新注册定时任务，补上新增的 `g` 参数。
- 关键事件（调仓、下单失败、异常）用 `log.info`/`log.warn` 输出，格式统一为 `[模块] 事件 | key=value`，方便之后解析日志。
- 每次调仓用 `record()` 记录仓位数、现金比例等核心状态。

## 6. 版本与命名
- 策略文件命名：`<策略简称>_v<主>.<次>.py`，例如 `smallcap_v1.3.py`。旧版本保留，不覆盖。
- 回测结果命名：`<策略简称>_v<版本>_<起始>_<结束>_<频率>.csv/.md`，并附上回测参数（初始资金、费率、滑点、频率）。
- 任何参数或逻辑改动都要在所属主线的 `MEMORY.md` 里记一条决策记录。

## 7. 评估口径（与平台一致）
年化收益、最大回撤、夏普（无风险利率按平台默认的 4%）、Alpha/Beta、胜率、盈亏比、换手率。**回测和实盘做对比时，必须拆分出滑点、费用和未成交的影响。**
