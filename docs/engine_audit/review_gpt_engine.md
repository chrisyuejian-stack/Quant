# GPT 独立引擎审计（2026-12-07）

## 结论摘要与审计边界

**当前引擎不能作为 V2.19 参数优化的可信裁判；补齐 factor 后也不能直接宣布对账通过。** 已确定的优先问题是：第二个交易日起交易价格缓存落后一天；未来数据开关没有实际日期防线；当前只有日线数据不能复现官方样本成交价；缺失因子仍静默按不复权运行。现有对账也没有检查成交数量，无法承担验收闸门。

审计基线：`main ddcc61da7936b2b47493b9543754e005a11a0dbb`。本报告的路径行号均针对该提交，合入后的新增行号不应反向套用。独立阅读任务列出的全部六个模块、补导/原始导出/prepare/setup 链路、V2.19 源码与 API 速查，并运行原函数验证。**完成及提交本报告前未读取 Grok 引擎审计报告，也未读取其审计 PR 说明/讨论。** STATE 中既有项目背景和 Gemini 的修复说明不是独立验证结果。

本次未改 `engine/`、策略、导出脚本或原始数据。合成验证脚本和输出仅放 `/tmp`，关键步骤在本报告内记录；除接管/完成交接元数据外，审计结论只写本文件。没有运行聚宽，也没有把合成样例当作官方真实事件。API 来源沿用 `docs/joinquant/api_reference.md` 的 `[PDF]` / `[SDK]` / `[未核实]` 分级；2018 PDF 不足以证明 2026 撮合语义。

环境：Python 3.12.14、numpy 2.3.5、pandas 2.2.3、pytest 9.2.0。验证结果：

- `/workspace/.venvs/quant-review/bin/python -m pytest -q`：**9 passed**。
- `bash tools/check.sh`：宏观三信号各 176/176、确认重放通过、已有 2023Q1 冒烟成功（输出 6.06%，不代表与聚宽对齐）。
- 独立合成探针：复现以下问题；官方 CSV 的自对账通过；将 519 笔成交数量改错的反例也“通过”，揭示验收缺口。
- 数据目录未提供完整个股行情/估值及全套真实补充 factor；未声称执行全样本修复 A/B、未复现任何修复后预期收益。需要回测验证的事项均在验收方案中列出。

## 十项必查判定

| 项 | 判定 | 独立结论 / 对应发现 |
|---|---|---|
| 1 动态前复权与 float32 | **存在偏差** | `P_h × f_h / f_today` 公式和今日基准合理；clock 缓存破坏实际价格时点，缺因子静默退化。float32 本身不是已证实的主要收益误差来源（P0-01、P0-04）。 |
| 2 公司行动 | **高危 Bug（特定输入）** | factor 比值无法唯一分解 S、D；缩股取整可凭空增值，缺昨收退回错误份额模型（P1-01）。不是认定现存8次红利分红测试失效。 |
| 3 补导链路 | **存在偏差** | 正确文件名能加载、首次加入会失效重建；同大小替换被跳过、失败块无完整性闸门（P1-02、P0-04）。 |
| 4 未来数据 | **高危 Bug** | 显式今天/未来日期、仅 start_date、基本面/估值/成分/表查询没有统一可用时点限制（P0-02）。 |
| 5 撮合/手数/现金 | **存在偏差** | 32笔拒单实证只覆盖不足一手，不能反推全部资金不足都整单拒绝；估价取整与10:30撮合仍未验证（P0-03、P1-03）。 |
| 6 涨跌停/停牌 | **高危 Bug（mid配置）** | mid 直接引入收盘未来信息；open/limit 同存 float32 不足以证明普遍边界错误；成交量上限缺失（P0-02、P1-03）。 |
| 7 T+1/T+0/费用 | **存在偏差** | 按closeable限卖与次日解锁主路径合理；T0清单不是通用品种分类；官方平仓盈亏样本不减卖费，本地减了（P1-04）。 |
| 8 基本面/ST/合成转债 | **存在偏差** | 历史快照/成分向前回退本身不取未来；NULL/不支持表达式可静默错筛；最新证券名和合成券有风险（P1-05）。 |
| 9 指标/对账/产物 | **存在偏差** | 首日收益未进日收益和回撤峰值；对账不检查数量、时序、覆盖完整性；官方持仓解析在 artifacts 当前样本通过，reconcile根本不读持仓（P1-06~08）。 |
| 10 隔离/内存/复现 | **存在偏差** | g/日志/策略命名空间每次重建，顶层jqdata导入后恢复；回调再次import、第三方缓存、随机与并发不保证隔离；缓存缺显式关闭/原子发布（P2-01）。 |

## 动态前复权与精度的单独结论

`jq_compat.py:537`以current_dt.date()传ref_date，`data_store.py:470-482`按 `P_h f_h/f_ref` 重建。在同日已除权、原历史价30、f_h=1/f_today=3时，昨日历史价应为10，与今日未变动的拆后真实价10比较得到0%，不是-66.7%。合成独立Runtime实际返回10/10，公式方向通过；完整引擎失败点是P0-01的旧cache。当前日期除权因子在开盘可知的具体JQ行为仍需User在研究/回测环境导出核对，不能把合成算例称作平台100%一致。

`data_store.py:285,297,478-479`先存float32、再转float64做比值。正常有限非次正规数的float32单位舍入误差约5.96e-8；一个比值的一阶相对误差约1.2e-7，价格再乘一次约1.8e-7量级。它不是每次查询再连乘全部历史事件，不能简单按分红次数线性放大误差。两只候选分数足够接近或恰好落在0门槛时仍可翻转排序/筛选；需要在真实因子上统计最小margin。因子恒定时同一个float32值相除为1，不能凭量化本身断言必有“假除权”；公司行动判断1e-6阈值与每股现金舍入也要联合测。建议保留factor为float64并对排名/阈值边缘做回归测试，先修大口径/时序问题。`fq=None`不乘调整比例的主路径通过；缺因子退回1的危险另见P0-04。

## 发现与修复验收建议

### [P0-01] current_data 在更新当天时钟之前创建，第二天起使用前一天行情

- **位置**：`engine/backtester.py:250-287,521-528`；`engine/jq_compat.py:515-519,192-218`。
- **现象与机制**：日循环清空 `_current_data_cache` 后，先调用 `CurrentDataProxy_helper(rt,d_str)`。helper忽略传入的d_str，`get_current_data()`却从尚未更新的 `context.current_dt` 取日期。首日是初始化当天09:00，之后是上一交易日15:00；到定时回调才改current_dt，但cache已存在，交易、限价/停牌检查、持仓盘中估值都继续取旧数据。即使空持仓也会创建proxy。
- **数学/复现证据**：4日合成行情，日期01-02/03/06/07，ETF的open=close=10/11/12/13，零费零滑点，每日10:30买100份，回测从01-03开始。应成交11/12/13，实际为 **11/11/12**。这不是分钟价近似问题，是确定的一天错位。拆分日若旧真实价30、当天真实价10且factor从1变3，昨日历史价正确前复权为10，旧cache last_price仍30，盘中回报伪造为 **+200%**。
- **修复建议**：每日日初先把current_dt/log时间设为当天适当开盘前时刻，再清cache；或者CurrentDataProxy显式传入当前日期和价格时间。每个盘中时刻切换均应刷新对应快照，不能只按天cache。验收使用上述单调变化价格、隔夜停牌、涨跌停改变、拆分日；逐笔断言日期和价格，而不是只断言最终净值守恒。

### [P0-02] avoid_future_data 没有生效，mid直接泄露当日收盘

- **位置**：`engine/jq_compat.py:466-467,521-545,556-599,601-633,511-513,210-218`；`engine/data_store.py:441-455,502-530`。
- **现象与机制**：options只是存储；查询函数不检查avoid_future_data。只有get_price同时没给start/end时默认previous_date；仅给start_date就读到面板末尾。显式当天/未来的日线、未来基本面/估值/成分日期以及run_query全表都能访问。`frequency/skip_paused/fill_paused`参数也未实现，分钟请求实际仍返回日线。mid=(open+15:00 close)/2，在10:30已经使用未来。
- **复现证据**：context=2025-01-03 10:30，previous_date=01-02，四日价格如P0-01。`get_price(...,start_date='2025-01-02')`返回至01-07；显式end_date=01-07返回close=13。同一四日合成基本面为1/2/3/4，未来日期get_fundamentals/get_valuation均返回4；未来成分返回`future-member`；不加日期filter的两融表包含01-07行。把当日open设10、close设20，mid必为15，不能解释成当时可知价格。
- **修复建议**：设统一availability clock；盘中日线只能到previous_date，分钟线要求时间<=current_dt；财务/宏观按公告或可用日期，不能只靠业务日期。关闭防未来时也必须明确研究模式。无分钟数据时拒绝frequency='minute'和用于正式收益的mid，而不是伪装支持。逐个API加当前/未来/仅start_date探针，构造两个只在未来收盘不同的数据集，过去信号/成交必须完全相同。V2.19主信号显式previous_date不会直接触发所有这些漏洞，但这不等于兼容层安全。

### [P0-03] 日线open/mid模型不能复现当前官方10:30成交真值

- **位置**：`engine/jq_compat.py:192-218,673-686,824-841`；`engine/data_store.py:15,271`；`tools/jq_export/export_research_data.py:25,51-59,79-81`。
- **现象与机制**：可选价格只有开盘或事后open/close平均；注册10:30只改变时间标签。即使修好P0-01，仍缺10:30可用价格及对应撮合序列。
- **官方证据**：2023-01-03：159992官方买价0.948，原始open0.936/close0.945；511380买价10.982，open10.957/close11.006；515080买价1.398，open1.387/close1.395。本地默认fund相对滑点0.00246计算后分别约0.937、10.970、1.389，并非官方价格。只靠这些CSV不能证明官方实际取10:29还是10:30，或分辨基础价格与具体滑点；这些细节 **[未核实]**。能够确认的是当前模型未通过价格对账，不能把差异只归给factor。
- **修复建议**：补导/验证实际撮合时间分钟价、涨跌停/停牌和volume口径，先对基准V2.19校准；允许保留open研究近似，但标为不同实验模型，不能许诺复现85.74%。验收对比同一代码、现金、费用、2023-01-03~2026-08-14的委托价格/数量/资产每日差异；先过事件小样本再全期。

### [P0-04] 因子缺失或补导不完整时继续运行，可能把真实拆分当作价格崩跌

- **位置**：`tools/jq_export/export_factor_supplement.py:25-33,41-55`；`engine/data_store.py:231-241,289-297,478-482`；`engine/backtester.py:261-273`。
- **现象与机制**：补导每年每200只一块，异常只print，仍把成功部分写成完整年度文件；没有覆盖率、重复键、正值/有限值校验。覆盖只替换已有键；未覆盖处保留原始factor（目前常为1），缺失/非法值又在查询端退回比例1。公司行动跳变也直接忽略缺因子。新增factor文件不等于完整真实因子数据已就绪。
- **数学证据**：真实1拆3，持仓1000、原价30→10。若factor仍1，保持1000份并损失20000；正确应3000份，价值30000。若只在部分日期补到归一化factor、相邻日期仍是原始1，还可能制造不存在的跳变。float32不能解释这个量级。
- **修复建议**：导出分块失败即整年不发布，保存manifest（请求/成功代码数、日期覆盖、hash和错误清单），临时文件写完校验后原子替换；导入对策略可触达证券和所需暖机区间做coverage验收，不完整/非法factor禁止正式模式启动。年度分块的factor归一化基准是否一致 **[未核实]**，需要相邻年份重叠日期同代码验证，不能跨基准直接拼接。补导get_all_securities默认日期与历史退市覆盖也应核验；当前securities.csv确有过去end_date，不能直接断言已发生幸存者偏差。

### [P1-01] 公司行动仅凭factor无法辨认真实份额与派现，缩股取整破坏守恒

- **位置**：`engine/backtester.py:420-457,460-518,257-273`。
- **现象与机制/数学证据**：设昨日价P、份额乘数S、每原股现金D，`r = S×P/(P-D)`。只有一个r无法唯一求S、D。现有阈值及阶梯是启发式，不是“精准拆解”：
  - P=10、1000股、纯派现D=1（10%）时r=1.111111，实际函数推为S=1.1、现金100；正确应S=1、现金1000。参考价9下总资产都等于10000，**总资产守恒测试不能证明持股/现金正确**。
  - 真10转2并派0.4/股，r=1.2/0.96=1.25；代码推S=1.25、现金0，正确应1200股+现金400。
  - 缩股r=.995落在未处理的0.98~1区间，100股不变也无现金；参考价10/.995下价值1005.025，而原为1000。
  - 3股、r=.5、P=10，`round(1.5)=2`且负碎股差额被max(0)吃掉：价值从30变40，无现金扣回。
  - 昨收NaN/0时回退`round(shares×r)`，即使纯现金分红也变成加股；丢失所有份额时也没有确定的结算模型。停牌跨日若旧factor缺失，下一日可能再无跳变，事件被永久跳过。
- **修复建议**：采用带除权日/登记日/到账日的公司行动表，S与D分别输入；明确税和新增股可卖日期；未能解构的事件标不支持或中止，不能靠阶梯静默猜测。按平台规则确定碎股份额和现金，独立验收股数、可卖数、成本、现金、总资产。保留8次515080真实样本测试，但新增上述反例及10转1~4、缩股、组合高派息、停牌和缺昨收测试。没有股票真实公司行动导出，税和具体到账时点 **[未核实]**，不要用旧PDF的笼统税率直接套ETF。

### [P1-02] 文件搬运与缓存签名可保留旧factor

- **位置**：`runner/prepare_data.py:73-94,106-129`；`runner/setup_mac.sh:62-66`；`engine/data_store.py:64-96,231-259`。
- **通过部分**：补导文件名`px_factor_2022..2026.csv.gz`匹配`_find_year_files('px_factor')`；`px_index_etf_factor.csv.gz`由`_find_file`显式加载，**不存在ETF文件完全未被查找的问题**。合成首次导入该gz后已缓存factor从1重建成3。setup确实调用prepare_data再构建DataStore。
- **断点实证**：源文件内容`new1`、目的旧文件`old1`，同名`px_factor_2025.csv`且同4字节，`copy_single_files`后目的仍`old1`；它只比较文件大小。已有`.gz`还会使新`.csv`直接跳过。之后签名仅basename/size/整秒mtime，即使直接改目标也可能被同秒同大小覆盖碰撞；不含内容hash、绝对源路径、缓存格式版本。
- **修复建议**：源/目标校验内容hash，确定来源/压缩优先级，原子替换并生成数据版本；缓存签名纳入hash或强manifest、路径与schema版本。单文件亦应校验SHA（当前校验主要用于分卷合并）。验收首次导入、同大小替换、同秒覆盖、csv/gz共存、fallback切换、部分块失败、重跑幂等。补导成功后必须实际检查面板事件日factor及历史调整价格，而非只看READY日志。

### [P1-03] 撮合兼容性边界没有验收，不能从32个不足一手的拒单外推整单拒绝

- **位置**：`engine/jq_compat.py:673-726,753-762,796-841,164-173`。
- **官方实证**：32条ERROR，31条“资金有限”调整后数量均为 **3~97股**，另1条明确剩余可用资金不足（2023-11-02）。逐个日期/代码/买方向与transaction匹配，32次均没有同日买入成交。它支持“不足一手撤单”，不提供“仍可买至少一手”的调整样本，故不足以推翻本地减100股退避成交的机制，也不足以确认其精确取整与费用预留顺序。
- **边界**：目标股数依据带方向滑点的est_px；若恰好跨整手阈值，将影响股数，必须实测JQ而不是凭注释确认为一致。没有volume_ratio成交量上限（order只检查现金、价格和closeable），set_option记录了该参数也没使用。部分成交的Order.status标为'held'，全部成交却为'filled'，与速查[PDF]中held=全成、filled=部分成相反；transaction总写“全部成交”，缺少原始委托/部分成交审计。
- **涨跌停结论**：last_price和limit均来自相同float32面板，相同十进制原值会同样量化，不能仅凭`float32(10.01)=10.010000228881836`证明现有代码把10.01涨停漏掉。原价格若相差一个真实报价单位也远大于常见量化误差；混合精度/涨停边缘、四舍五入后超limit、停牌缺open等仍应增加测试。mid则已经属于P0-02未来信息，不是可接受的实时价格替代。
- **修复建议**：建立固定报价单位的整数价格比较/取整，按配置落实成交量限制，并忠实记录请求量/调整量/成交量/失败原因。请User在聚宽提交跨100股边界、资金足够0/1/多手、有最低佣金和当日限价的微策略，分别验证order、target和target_value；这些尚缺的官方行为标 **[未核实]**。

### [P1-04] 平仓盈亏减卖出费用与官方导出不同；T0清单不能代表全市场

- **位置**：`engine/jq_compat.py:20-21,44-54,670-671,734-762`；`engine/backtester.py:257-260`。
- **官方实证**：英派斯2023-01-03买600股@12.69、买费5；02-21卖600@14.12、卖费13.47，官方平仓盈亏 **858=(14.12−12.69)×600**。本地会记844.53（减卖费）。迪贝电气01-03买700@11.99，01-10卖700@13.08，官方763，本地748.84。红利01-10卖5700股：官方-17.10，本地-17.90。至少这些无复杂加仓的样本说明官方字段是该笔毛价差，本地是扣卖费后；买入佣金未进avg_cost在英派斯首日开仓均价12.69得到支持，不能据测试中的某个含费成本算例反过来断言所有官方avg_cost含买费。
- **影响与建议**：现金里费用仍应扣，收益净值不应因调整展示字段而加回费用；另存gross realized pnl/net realized pnl并让导出字段与官方口径对齐，避免归因报告把两种口径相加。多次加减仓、分红后成本用事件级账本逐日核验。
- **T+0证据边界**：511380在这份transaction没有任何同日同时买卖日，**不能用此样本确认聚宽T0或T1**；2026-07-03半导体/芯片是先卖旧股再买新股，T1也允许，不是T0证据。现有五只T0基金仅小范围白名单，不覆盖所有跨境/债券/货币ETF；个券bond也未自动T0。按交易所品种主数据分类，新增名单或策略品种前核验。close_today_commission已接收但未参与fee计算；特殊当日费率需另测。

### [P1-05] Query兼容层、ST和合成转债的静默降级

- **位置**：`engine/jq_compat.py:202-218,263-295,357-385,556-570,635-653`；`engine/data_store.py:397-413,502-530`。
- **通过部分**：基本面按历史snapshot取值，缺日期只回退不晚于查询日的快照；指数成分也只往前回退。正常显式历史日期的查询没有由这两个回退算法自动穿越到未来。基础`in_`/And/Or在pandas层能组合。
- **偏差证据**：`x != 0`对NaN返回True（SQL NULL应不通过WHERE）；`.filter(False)`被静默忽略而没有返回空结果。statDate形参未实现且被忽略，order_by/limit不支持；不支持表达式不应默认为“没过滤”。证券名来自单份master并对所有日期用`'ST' in name`，会把当前ST名称传播到过去；稀疏is_st缺行被当False，没有区分“明确非ST”和“当日导出缺失”。实际历史影响尚未逐股量化。
- **合成券**：`_synthetic_conbond_table`始终返回跨日期的`MEDIAN.CB`虚拟记录，实际并无“多日个券自动返回空”的保证。对Layer1按天median的替代可合理，但不包含真实可交易代码、流动性、评级等，不能用于个券双低选券或信用筛选。默认V2.19代理执行时主要是候选日志；改为个券模式时必须拒绝合成数据。
- **修复建议**：实现SQL NULL语义，对非FilterExpr/未支持API显式报错，按日期提供名称/ST且验证覆盖。为合成表声明只允许median信号计算，执行/选券路径断言真实数据完整性；API statDate、未来日期均加负测试。

### [P1-06] 指标漏计起始本金这一峰值和首日收益

- **位置**：`engine/backtester.py:95-141,301-305`；`engine/artifacts.py:91-106`。
- **数学实证**：两日累计收益[-10%,-20%]，真实从初始本金1跌到.8最大回撤20%；`_compute_metrics`输出 **-11.11%**（.8/.9−1），首日亏损被当成峰值。progress从initial_cash开始算peak，却会报告20%，和summary/curve.json不一致。`eq.pct_change().dropna()`也去掉首个交易日收益，夏普/对账日收益统计可能失真。年度maxDD同样不纳入上年末起点。固定熊/牛段收益以区间首日收盘为分母，漏计首日交易日收益，不能等同“该段独立运行回报”。
- **修复建议**：为回撤和日收益显式加入起始权益1；分年/分段约定起点前一日权益，返回命名清楚的区间持有收益与独立重跑结果。244日年化是当前假设，不是证实的平台公式；rf=4%线性日摊与复利日摊要注明。基准价格×factor比例的数学方向合理，但仍需实际基准首日前值与总回报/价格指数口径验证。月收益按上一月末/首次1计算的乘法口径通过，不能据此认为所有指标已对齐。

### [P1-07] 对账可在数量全部错误时显示100%，并会在零成交任务崩溃

- **位置**：`engine/reconcile.py:17-38,47-62,65-95,99-126`。
- **复现证据**：将官方四个导出复制到临时run目录，自对账519/519、价格差0；再把全部成交数量改为100股、成交额改1、费用改0，日期/代码/方向/价格保留，输出仍为 **recall=precision=100%、mean/median price_diff=0**。没有数量、现金、持仓、费用匹配！官方2026-07-03的512480卖37800@1.321后买38500@1.325，159995卖9000@2.973后买9200@2.981，当前按方向分组不会把买卖混成一笔，这一点通过；但不检查先后顺序，对同方向多委托又用非数量加权均价，不能代表VWAP或逐笔匹配。
- **其他缺口**：信号只看共同日期，缺一半日期仍可显示剩余全部匹配；缺失字段None==None也可当一致。净值inner join没有完整日历覆盖与重复键检查，不同起始本金归一化无法察觉。对账根本**不读取position.csv**，因此不能宣称其官方持仓错列已经“免疫”。零成交引擎输出`transaction.csv`只有换行，read_csv会直接EmptyDataError；已在临时文件复现。取消在首日前还可能导致空result，需单独状态处理。
- **修复建议**：验收应强制完整日历/信号字段、无重复键、非空合理样本；先按委托时间/方向/序号匹配，再比较数量、金额、费用、VWAP、平仓口径和每日现金/持仓。不能以净数量抵消当日买卖。零成交文件输出固定表头并由对账显式识别；独立断言“通过/未运行/样本不足/失败”，不要仅输出百分比供UI猜测。

### [P1-08] 产物存在空文件、期末空仓和卡档标签边界

- **位置**：`engine/artifacts.py:138-156,159-218,222-246,249-310,313-385`。
- **已通过**：当前官方持仓首行16列header/17列body，`_read_position_df`正确插入总资产；首行英派斯股数/均价/仓位7.58%未错位，红利前三日权重24.99/25.02/25.01。当前官方原始行不是简单的“尾逗号应直接丢弃”，真正缺的是总资产表头。熔断提取得到**15次**，SHG/SHE代码均保留；按类别汇总及现金余量规则在当前样本可用。reconcile未读持仓不能与此结论混为一谈。
- **边界**：没有持仓行的最后一个交易日，`latest_snapshot`取`p['日期'].max()`会返回早先非空仓日的“期末”持仓；权重却可为当日100%现金。`_find_stuck_spells`只看raw<confirmed，没有确认confirmed恒定，confirmed逐步下降时仍可能标“未降档”；不能把它直接当因果损失标签。空transaction只有换行时_build_transactions同样会EmptyDataError，检查filesize==0防不住。用字符串split(',')探测CSV列数不支持带引号逗号的名称；当前真值通过不意味着通用健壮。按行倒序成交列表假定源CSV时间升序，没有显式排序。
- **修复建议**：latest_snapshot以curve最后日期为准，当天空仓返回空数组；卡档定义明确拆分“低于confirmed”和“confirmed没降”两类区间，加入confirmed变动反例；规范CSV reader、空文件固定schema，避免把读错/缺数据直接渲染成确定的0或100%现金。资金归因引用的realized_pnl需同步修复P1-04。

### [P2-01] 运行隔离与缓存资源未形成可复现契约

- **位置**：`engine/backtester.py:73-92,185-215,282-287,399-410,531-537`；`engine/data_store.py:243-309,319-377`。
- **通过与限制**：每次创建新Runtime/g/log/策略ModuleType，顶层import期间finally恢复原jqdata，顺序运行V2.19没有由这些机制必然继承g的证据。可是回调中再次`from jqdata import ...`发生在模块恢复后，可能ModuleNotFound或拿到宿主旧模块；其他helper模块的sys.modules缓存不会重建。没有随机种子记录/统一初始化、没有并发运行时隔离承诺。定时任务按注册顺序、不按时间排序；`_parse_time_str`未识别值直接变10:30，生命周期回调不完整，baseline只注册一次10:30所以没有覆盖这些差异。
- **性能风险（非已测OOM）**：加载时保留每年DataFrame+concat全表+面板+float转换中间物；mmap不等于构建过程零内存。例1650日×6000代码×8字段×4字节≈317 MB价格面板，另1100×5500×9×4≈218 MB基本面，还不含pandas峰值与策略缓存。无显式close/context manager、面板直接np.save覆盖且meta非原子写，多个进程同目录构建会有竞争。当前Runner串行不能证明并发已安全。
- **建议/验收**：隔离运行子进程，生命周期内注入/恢复jqdata并区分helper缓存；manifest记录代码、数据hash、seed、参数与依赖版本，复跑同任务比较数值/CSV（排除elapsed_seconds）。缓存加schema版本、锁和临时目录原子发布，明确mmap关闭与峰值内存测量。加随机策略连续双跑、回调import、多次释放、乱序注册定时任务的验证；不要未经测量宣称泄漏或OOM已发生。

## 修复顺序与下一轮验收

1. 合并双方独立报告后先交叉核验问题，修P0-01时钟与cache，建立能失败的价格日期测试；同步落实availability防线和mid隔离。
2. 用户补导前先补manifest/完整性闸门、同大小替换校验；公司行动以真实S/D事件表取代启发式，未支持事件明确拒绝。
3. 对账先增强，再用同版本、同数据运行原V2.19；优先覆盖官方真实515080八次派息、515880/512480/159995拆分、2026-07-03卖后重买、资金不足32笔及零成交/停牌事件。净值、信号、成交、现金、持仓分别给差异；错误数量反例必须判失败。
4. 修复引擎本身的每项改动单独记录基线/候选版本、数据版本，比较2023-01-03~2026-08-14全样本及预先约定的分段、逐日最大资产偏差/费用/成交匹配；**需要回测验证**，不能仅以总收益接近85.74%验收。逐项改动先不混入策略参数优化。
5. 通过引擎验收后才允许策略A/B；同一历史段已反复参与V2.13~V2.19选择，不再当未见样本外。未来冻结参数的前瞻模拟/未参与选择的区间才提供新增样本外证据。

## 可直接复制的关键最小复现（不改仓库数据）

仓库根目录运行下面脚本；临时数据、策略和输出只写入`TemporaryDirectory`。它验证时钟问题、公司行动反例、指标首日问题与519笔数量错配的假阳性。其他发现的原函数入口与输入已在对应条目列明。

```python
import tempfile, pathlib, shutil
import pandas as pd
from engine.backtester import run_backtest, _apply_corporate_action, _compute_metrics
from engine.jq_compat import JQRuntime, Portfolio, Position
from engine.artifacts import _read_position_df
from engine.reconcile import reconcile

with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp); data = root / 'data'; data.mkdir()
    days = ['2025-01-02','2025-01-03','2025-01-06','2025-01-07']
    pd.DataFrame({'date': days}).to_csv(data/'trade_days.csv', index=False)
    codes = [('515880.XSHG','etf'), ('000852.XSHG','index')]
    pd.DataFrame([dict(code=c, type=t, display_name='test', name='test',
        start_date='2000-01-01', end_date='2200-01-01') for c,t in codes]
    ).to_csv(data/'securities.csv', index=False)
    rows=[]
    for i,d in enumerate(days):
        for c,t in codes:
            px = 10+i if t=='etf' else 100
            rows.append(dict(time=d, code=c, open=px, close=px, volume=10000,
                money=100000, high_limit=px*1.1, low_limit=px*.9, paused=0, factor=1))
    pd.DataFrame(rows).to_csv(data/'px_index_etf.csv', index=False)
    strategy=root/'mini.py'
    strategy.write_text('''from jqdata import *
def initialize(c):
    set_benchmark('000852.XSHG')
    set_slippage(FixedSlippage(0), type='all')
    set_order_cost(OrderCost(open_tax=0, close_tax=0, open_commission=0,
        close_commission=0, min_commission=0), type='fund')
    run_daily(trade, time='10:30')
def trade(c):
    order('515880.XSHG', 100)
''', encoding='utf-8')
    out=root/'run'
    run_backtest(str(strategy), days[1], days[-1], data_dir=str(data), out_dir=str(out))
    prices=pd.read_csv(out/'transaction.csv')['成交价'].tolist()
    print('actual', prices, 'expected', [11,12,13])  # actual [11,11,12]

    pf=Portfolio(0); pos=Position('x'); pos.total_amount=3; pos.avg_cost=10
    pf.positions['x']=pos
    _apply_corporate_action('x',pos,pf,.5,10,'fund')
    print('reverse split value',pos.total_amount*20+pf.available_cash,'expected',30)
    r=pd.DataFrame({'策略收益':[-10,-20], '基准收益':[0,0]},
        index=pd.to_datetime(['2025-01-03','2025-01-06']))
    rt=type('Runtime',(),{'log':type('Log',(),{'error_count':0,'warn_count':0})()})()
    print('DD',_compute_metrics(r,pd.DataFrame(),100000,rt)['max_drawdown_pct'], 'expected',-20)

    ref='track1_live/backtests/v2.19'; truth=root/'truth'; truth.mkdir()
    for name in ['result','transaction','position']:
        shutil.copy(ref+'_'+name+'.csv',truth/(name+'.csv'))
    shutil.copy(ref+'_log.txt',truth/'log.txt')
    print('identity',reconcile(str(truth),ref)['transactions'])
    tx=pd.read_csv(truth/'transaction.csv')
    tx['成交数量']='100股'; tx['成交额']=1; tx['手续费']=0
    tx.to_csv(truth/'transaction.csv',index=False)
    print('wrong quantities',reconcile(str(truth),ref)['transactions'])  # still 100%, 0 price diff
```
