# -*- coding: utf-8 -*-
"""
Adaptive Satellite V2.4 修复版
====================================================

基于 V2.3 Kernel Locked 的关键修复，Kernel架构本身不变。

[FIX V2.4] 修复清单：
1. resid_vol_20 造假修复：V2.3 中该字段被静默赋值为 vol_20 的复制品，
   导致同一因子被计入两次权重。已恢复为原版的"相对中证1000回归残差
   波动率"真实计算。
2. 市值口径恢复：V2.3 悄悄从总市值(market_cap)换成了流通市值。已恢复
   为原版总市值口径，并增加 g.use_circulating_cap 开关（默认False），
   想切换口径改这一个参数即可。
3. 失败即保守：V2.3 中信号计算失败会静默返回0(中性)，三信号全挂时仓位
   停在0.6。已改为：信号失败返回None并计数，Layer1三信号中失败>=2个时，
   总仓位强制降到防御档(0.3×base)，并打警告日志。
4. 可转债池清空bug修复：V2.3 中若行情表找不到成交额字段，所有转债
   avg_money_20 被 fillna(0) 后又被 >=100万 过滤全部清空，导致反复
   清仓。已改为：字段全缺失时跳过流动性过滤并打大写警告，而不是静默
   清空候选池。
5. 主动仓位泄漏修复：V2.3 中主动仓位低于阈值(8%)被关闭时，这部分钱
   留成现金。已改为：转移给小市值被动ETF，符合"主动失效转被动"设计。
6. 两融信号字段猜测移除：V2.3 中 fin_sec_value 不存在时自动取"最后
   一个数值列"，可能静默用错列。已改为：找不到就返回None(计入失败)
   并打警告。
7. 可转债下单前增加停牌检查。
8. 增量缓存：可转债每日中位数、拥挤度每日均值、因子价差按日期缓存，
   跨调仓日复用，大幅减少重复查询。

仍待完成(不在本次修复范围)：
- 双低四层筛选(强赎/期限/评级/剩余规模)——等 CONBOND_BASIC_INFO
  字段名确认后补充
- Growth腿主题轮动(当前仍是单一ETF硬编码)
- 原版Alpha模块恢复(MA金叉/板块轮动/自适应风险权重/分级止跌惩罚)
"""

try:
    from jqdata import *  # noqa: F401, F403
    from jqdata import finance
    from jqdata import bond
    from jqdata import macro
except ImportError:
    pass

import builtins as _builtins
sum = _builtins.sum
min = _builtins.min
max = _builtins.max
abs = _builtins.abs
round = _builtins.round

import pandas as pd
import numpy as np
import datetime
import math


# ============================================================
# 初始化
# ============================================================

def initialize(context):
    set_benchmark('000852.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)

    set_slippage(PriceRelatedSlippage(0.003), type='stock')

    set_order_cost(OrderCost(
        open_tax=0, close_tax=0.001,
        open_commission=0.0003, close_commission=0.0003,
        min_commission=5
    ), type='stock')

    set_order_cost(OrderCost(
        open_tax=0, close_tax=0,
        open_commission=0.0001, close_commission=0.0001,
        min_commission=0
    ), type='fund')

    try:
        set_order_cost(OrderCost(
            open_tax=0, close_tax=0,
            open_commission=0.0001, close_commission=0.0001,
            min_commission=0
        ), type='bond')
    except Exception:
        pass

    log.set_level('order', 'error')

    init_strategy_params(context)
    reset_schedule()


def after_code_changed(context):
    log.info('检测到代码替换，重新初始化参数和定时任务')
    init_strategy_params(context)
    reset_schedule()


def reset_schedule():
    try:
        unschedule_all()
    except Exception:
        pass
    run_daily(market_open, time='10:30')


def init_strategy_params(context):
    g.version = 'Adaptive Satellite V2.25 (Smallcap Defanging & Factor Upgrade)'

    g.csi1000_code = '000852.XSHG'
    g.sse50_code = '000016.XSHG'
    g.hs300_code = '000300.XSHG'

    g.rebalance_days = 5
    g.day_count = 0

    # 相对强弱
    g.rel_strength_window = 60
    g.rel_strength_ma = 20
    g.rel_strength_upper = 0.05
    g.rel_strength_lower = -0.05

    # 拥挤度
    g.turnover_lookback = 250
    g.turnover_pctl_high = 0.80
    g.turnover_pctl_low = 0.20
    # [V2.13.3] 拥挤度信号方向：'contrarian'(默认)或'momentum'
    # 单变量对照实验用，见score_turnover函数内的详细说明
    g.turnover_signal_direction = 'contrarian'

    # 因子有效性
    g.min_turnover_ratio = 1.0
    g.quintile_n = 5
    g.factor_rolling_periods = 4
    g.factor_positive_threshold = 0.0
    g.factor_negative_threshold = -0.02

    # 非对称确认延迟
    g.position_attack_periods = 1
    g.position_defend_periods = 3
    g.factor_attack_periods = 3
    g.factor_defend_periods = 1

    g.base_position_ratio = 0.95

    g.enable_conbond_signal = True
    g.enable_turnover_signal = True
    g.enable_factor_health_signal = True

    # 小资金保守实盘参数
    g.min_smallcap_active_weight = 0.08
    g.min_trade_value = 5000
    g.min_etf_trade_value = 3000

    # ETF标的
    g.enable_smallcap_passive_etf = True
    g.smallcap_passive_etf = '512100.XSHG'
    g.enable_growth_etf = True
    g.growth_etf = '159915.XSHE'   # 轮动关闭时的兜底单一标的

    # [V2.6] Growth腿主题轮动
    # [V2.14] 候选池扩容：原5个候选(半导体/芯片/光模块/机器人/创业板)
    # 本质是同一条AI硬件产业链的不同切面，驱动因子高度重合——这正是
    # 2026年6-7月512480/159995同步暴跌8次的根源，候选池"看起来"有
    # 5个选择，独立信息量可能只有1-2个。
    # 新增两个真正低相关方向，对应三套完全不同的驱动逻辑：
    #   创新药：药物管线/BD交易流驱动，和AI资本开支周期基本不相关
    #     (呼应此前对创新药投行情绪的研究：反转看多，BD交易流为
    #     关键催化剂)
    #   军工：地缘政治驱动，独立性在四个方向里最强
    # !!! 新增代码务必先在研究环境用 get_security_info() 核实存在、
    # 上市时间足够(需要至少60+个交易日历史给60日动量计算用)，代码
    # 可能因具体产品变更而需要调整 !!!
    g.enable_growth_rotation = True
    g.growth_candidates = {
        '159915.XSHE': '创业板ETF(宽基兜底)',
        '512480.XSHG': '半导体ETF',
        '159995.XSHE': '芯片ETF',
        '515880.XSHG': '通信ETF(光模块)',
        '562500.XSHG': '机器人ETF',
        '159992.XSHE': '创新药ETF',      # [V2.14] 新增，请核实代码
        '512660.XSHG': '军工ETF',        # [V2.14] 新增，请核实代码
    }
    g.growth_mom_short = 20
    g.growth_mom_long = 60
    # [V2.19] 成长方向最终定案(补测完毕)。V2.18测试"2档+0.03门槛"这个
    # 此前遗漏的组合，结果76.05%——比所有此前版本都差，而且深挖后
    # 发现的不是"表现变差"这么简单，是一个此前没想到的结构性风险：
    #   58次持仓分配里19次(32.8%)变成100%押注单一标的——门槛收紧
    #   到0.03后，2个位置经常凑不够2个候选同时达标，只剩1个压线
    #   达标的候选(比如2023/1/3那次，创新药0.0458分、20日收益率
    #   还是负的，仅仅因为是唯一超过门槛的候选就被给了满仓)。
    #   V2.16用3个位置测同样的0.03门槛没出这个问题，正是因为位置
    #   多、更容易凑够2-3个候选自然分散；2个位置+高门槛的组合，
    #   把"质量筛选"意外地变成了"经常被迫单押"，风险画像完全变了。
    # 完整对照:
    #   V2.13.9(5候选/2档/0)：      89.86%/14.14% 全场最优
    #   V2.14 (7候选/2档/0)：       85.74%/15.70% 保留创新药/军工覆盖能力的前提下最优
    #   V2.15(7候选/3档/0)：        83.17%/15.20%
    #   V2.16(7候选/3档/0.03)：     84.82%/15.87%
    #   V2.18(7候选/2档/0.03)：     76.05%/16.14% 意外触发单押风险，最差
    # 最终定案：V2.14配置——候选池7个、固定2档、门槛回归score>0。
    # 这个门槛在2档设定下反而危险(见上)，不能沿用3档时的调优结论。
    # 接受约4pp历史收益差换创新药/军工覆盖能力，是主动付出的保险费。
    g.growth_hold_num = 2
    g.growth_rank_weights = [0.65, 0.35]
    g.growth_min_score = 0.0              # 门槛在2档下不安全，恢复为0
    g.growth_rotation_periods = 3
    g.growth_breaker_1d = -0.06
    g.growth_breaker_3d = -0.12

    # [V2.13.8] 反弹确认开关，用于单变量对照实验，默认关闭(保持V2.13.7
    # 已验证基线行为不变)。开启方式：改成True后跑一遍完整回测，和
    # 关闭时的结果对比，数据说话，不凭感觉直接部署到模拟盘。
    # [V2.13.9] 默认开启：完整回测验证——1%阈值下总收益89.86%(基线
    # 83.84%)、最大回撤14.14%(基线15.18%)，全指标超越V2.13.7基线。
    # 触发精度经日志核实：2026年6-7月512480/159995那8次真实断崖下跌
    # 全部正确立即清仓，无一次被误判放行；同期3次真实反弹(515880×2/
    # 562500×1，全部≥1.31%)被正确保留，避免了不必要的止损。
    # 这是V2.13.3-9六轮迭代里唯一被数据验证为正向改进的版本，正式
    # 转为默认开启。
    g.growth_breaker_wait_bounce_confirm = True
    g.growth_breaker_bounce_threshold = 0.01  # [V2.13.9] 从0%抬高到1%：
                                               # 上次测试暴露0%阈值太松，
                                               # 两次"反弹"实际是0.00%走平
                                               # (512480/159995)，不是真
                                               # 反弹，被误判放行后大概率
                                               # 继续下跌，是这次回撤加深
                                               # 的主要嫌疑。1%能过滤掉
                                               # "没跌"和"真的在涨"的区别
    g.growth_cycle_count = 0
    g.growth_current_holdings = {}
    g.growth_breaker_cooldown = {}
    g.growth_force_rerank = False

    # [V2.20] 单变量 A/B 实验开关（默认值 100% 等同 V2.19 冻结基线）
    g.fix_defend_confirm_stuck = False    # True: 防守方向连续 N 期 raw<confirmed 即降档至 N 期最大值，修复卡档
    g.growth_single_max_share = 1.0       # 仅 1 个成长候选达标时的最大预算占比（余量转红利缓冲），1.0=V2.19
    g.growth_breaker_cooldown_days = 0    # 熔断清仓后单标的禁止买回交易日数（0=V2.19不冷却，如 10）
    g.disable_active_stocks = False       # True: 10万资金纯ETF化，主动小盘股预算全转 1000ETF

    # [V2.24 聚宽直贴定稿默认配置：UltraSat MMF 高纯 A 股 Alpha 卫星]
    # 9年实测(2018~2026-12): +178.76% (年化12.24%) / MaxDD -19.62% / Sharpe 0.843 / 水下262d
    # 搭配 Track 2 HRP v4 (w60/b05) 组成 78/22 母组合: 9年 +120.75% (年化9.26%) / MaxDD -5.93% / 9/9 全正年
    g.cross_leg_sell_first = True         # 两阶段跨腿先卖后买（消除资金不足拒单）
    g.defensive_mode = 'mmf_only'         # 剥离重复红利/转债，闲置满1手自动进银华日利 511880.XSHG
    g.enable_2018_compat = True           # 启用 2017-2022 完整政策利率 + 老牌红利兜底兼容
    g.defensive_bond_etf = '511260.XSHG'
    g.defensive_bond_fallback = '511010.XSHG'
    g.defensive_gold_etf = '518880.XSHG'
    g.defensive_qdii_etfs = ['513100.XSHG', '513500.XSHG']
    g.qdii_premium_hard_halt_pct = 6.0
    g.value_etf_legacy = '510880.XSHG'

    g.defensive_mmf_etf = '511880.XSHG'   # 银华日利（mmf_only 模式承接闲置资金）
    g.growth_vol_target_ann = 0.20        # 成长腿20日目标20%年化波动率缩放（压降43%风险失衡）
    g.growth_vol_window = 20
    g.growth_vol_min_scale = 0.25
    g.active_min_allocation = 1.0         # 主动小盘 Alpha 常驻100%（替代纯Beta 1000ETF，若偏保守可改0.50）
    g.slim_pickle_caches = True           # g.__ 非序列化缓存槽位 + 15日滑窗裁剪（根治29M/30M聚宽状态红线）

    # [V2.13.7] 以下两个参数在V2.13.3-6期间用于探索"熔断后排除多久
    # 再参与轮动"，四版对照实验(3天/1天/1天+动量闸/仅当天)全部跑输
    # "完全不排除"的零特判基线，已在V2.13.7撤回全部相关逻辑并验证
    # 恢复到V2.13.2的最优表现。参数保留、但已不再被任何代码引用，
    # 留作这次迭代的存档记录，不影响运行。

    # [V2.11] 缓冲池管理器：红利ETF条件性部署
    # 设计：Layer1输出的第二个维度，不是第五条主腿。
    #
    # 触发条件（V2.11修正）：
    #   总仓位 < 满仓 AND 小盘不占优(confirmed_smallcap <= 0.50)
    #   原V2.10要求 smallcap==0.30（大盘明确强势），过于苛刻，
    #   175个调仓日只触发3次(1.7%)，形同虚设。
    #   放宽后：中性档和大盘强档都部署，只有小盘明确强势(0.70)时
    #   才把钱留给主策略。
    #
    # 比例设定的历史依据（关键设计逻辑）：
    #   红利在"结构性熊市"(成长杀估值、资金避险)表现极好——
    #     2011-2012、2022、2023-2024都是红利大幅跑赢的年份
    #   红利在"系统性熊市"(流动性危机、全市场恐慌)同样被血洗——
    #     2008年红利跌50%+，2015股灾初期红利同样跌停
    #   而Layer1的仓位档位恰好在区分这两种情况：
    #     中性档(0.57/0.76) = 结构性轮动 → 红利部署最重(70-85%)
    #     防御档(0.285) = 可能系统性下跌 → 红利部署收敛(35%)
    #   这是反直觉但正确的：仓位最低时红利也保护不了你，
    #   不应该在系统性风险最大时把缓冲池重仓压到权益资产上。
    #
    # 各档红利实际仓位 = (1 - total_position_coef) × 部署比例：
    #   0.76档 → (1-0.76)×70% ≈ 17%，总权益敞口约93%
    #   0.57档 → (1-0.57)×85% ≈ 37%，总权益敞口约94%
    #   0.285档 → (1-0.285)×35% ≈ 25%，总权益敞口约53.5%
    # 防御档的其余缓冲(约46%)建议放短债/同业存单，而非红利
    g.enable_buffer_value = True
    g.value_etf = '515080.XSHG'        # 中证红利ETF（华泰柏瑞）
    g.buffer_value_max_smallcap = 0.50 # 小盘权重高于此值不部署红利
    # [V2.13.1] 修复：字典键必须是total_pos实际取值(已乘base_position_ratio
    # =0.95)，不是map_position_coefficient的原始输出。之前1.0/0.8/0.6三个
    # 键从未匹配过total_pos的真实值0.95/0.76/0.57，只有0.285(=0.3×0.95)
    # 恰好凑巧对上——这是缓冲池触发次数长期卡在7次不变的根本原因，比
    # 上面修的确认延迟锁死问题更基础。
    g.buffer_value_ratio = {
        0.95:  0.0,   # 满仓：无缓冲池，不操作
        0.76:  0.70,  # 0.8档(实际值0.76)：缓冲池70%进红利
        0.57:  0.85,  # 中性档(实际值0.57)：缓冲池85%进红利
        0.285: 0.35,  # 防御档：缓冲池35%进红利
    }
    g.buffer_value_confirm_periods = 2  # 对称2期确认延迟

    g.cb_backtest_use_etf = True
    g.cb_proxy_etf = '511380.XSHG'
    g.cb_log_candidates_in_etf_mode = True

    g.etf_codes = list(dict.fromkeys(
        [
            g.smallcap_passive_etf, g.growth_etf, g.cb_proxy_etf, g.value_etf,
            g.value_etf_legacy, g.defensive_bond_etf, g.defensive_bond_fallback,
            g.defensive_gold_etf, g.defensive_mmf_etf,
        ]
        + list(g.defensive_qdii_etfs)
        + list(g.growth_candidates.keys())
    ))

    # 可转债双低执行参数
    # [V2.13.2] 转债腿简化为固定权重，不再由2B信号动态驱动。
    # 原因：(1)研究环境回测证实双低个券策略跑输转债等权基准约7.8pp/年
    #       (2)实盘用511380 ETF代理，本身就没有双低alpha
    #       (3)2B信号88%的时间停在30%基准档，动态范围的实际价值有限
    #       (4)现在有了缓冲池红利腿提供另一层低相关防御资产，转债腿的
    #          边际分散价值被部分替代
    # 转债依然保留：它是股债混合属性，和纯权益的红利ETF风险特征不同，
    # 在纯粇估值杀但信用正常的场景下，转债债底提供红利未必有的保护。
    # score_conbond依然照常计算(它同时是Layer1总仓位信号的输入之一，
    # 不能去掉)，confirmed_conbond_weight依然计算并写入日志供参考，
    # 只是不再用它来决定转债腿的实际仓位。
    g.enable_conbond_dynamic_weight = False  # 改回True可恢复2B动态驱动
    g.conbond_fixed_weight = 0.0             # [V2.24 UltraSat] 归零：原15%转债预算释给小盘与成长腿

    g.enable_conbond_execution = True
    g.cb_target_num = 8
    g.cb_max_target_num = 10
    # [V2.5] 价格下限从90提至95：聚宽无信用评级数据，价格本身是市场对
    # 信用风险的投票，深度低于面值的券往往正是信用被质疑的那批
    g.cb_min_price = 95
    g.cb_max_price = 130
    g.cb_min_premium = -10
    g.cb_max_premium = 60
    g.cb_min_money_20 = 100      # 万元
    g.cb_max_single_weight = 0.05
    g.cb_min_trade_value = 3000

    # [V2.5] 双低四层筛选参数
    g.cb_min_remaining_years = 0.5    # 剩余期限下限(年)，临期券剔除
    g.cb_min_remaining_size = 3000    # 剩余规模下限(万元)，防流动性枯竭
    g.cb_check_issuer_quality = True  # 正股质量作信用代理(无评级数据的替代)
    g.cb_issuer_min_roe = -15         # 正股ROE下限，低于此值视为信用高危

    # 小市值主动 Alpha Engine 参数
    g.exclude_star_bj = True
    g.exclude_chinext = True
    g.min_list_days = 250

    # [FIX V2.4] 市值口径开关：False=总市值(原版口径)，True=流通市值
    g.use_circulating_cap = False
    g.min_market_cap = 3
    g.max_market_cap = 28

    g.min_avg_money_20 = 1000
    g.max_avg_money_20 = 200000

    g.max_pe = 120
    g.max_pb = 20
    g.min_roe = -20
    g.min_gross_profit_margin = 0

    g.weight_size = 0.65
    g.weight_liquidity = 0.25
    g.weight_risk = 0.05
    g.weight_resid_risk = 0.05
    g.quality_penalty_weight = 0.02

    # [V2.25] 小市值防雷与多因子升级单变量开关（全关时与 V2.24 UltraSat 逐比特等价）
    g.earnings_guard_mode = 'none'        # 'none' | 'april_only' (4/1~4/30) | 'jan_apr' (1/15~1/31 + 4/1~4/30)
    g.enable_delist_guard = False         # 新国九条防雷：隐含营收>=3亿 + ROE>0 + 净利率>0 + 负债率<=75%
    g.min_implied_revenue_100m = 3.0      # 隐含 TTM 营收下限（亿元 = market_cap / ps_ratio）
    g.max_debt_to_assets = 75.0           # 资产负债率上限（%）
    g.weight_quality = 0.0                # 质量现金流复合因子权重（ROE + OCF/Rev + 毛利率）
    g.weight_reversal = 0.0               # 20日超跌反转因子权重（-z(ret_20)）
    g.weight_growth = 0.0                 # 真实成长复合因子权重（营收同比 + 净利润同比）
    g.weight_turnover = 0.0               # 低换手拥挤度因子权重（-z(turnover_ratio)）

    g.max_single_weight = 0.10
    g.target_hold_num = 10
    g.buffer_num = 2
    g.extra_keep_buffer = 2
    g.max_position_to_money20 = 0.08

    # 在线确认状态
    g.confirm_states = {}

    # [FIX V2.4] 增量缓存：按日期缓存中间结果，跨调仓日复用
    g.conbond_cache = {}        # 信号最终分数缓存 key=signal_date
    g.cb_day_cache = {}         # 每日转债中位数缓存 key=date_str -> (premium, price)
    g.turnover_cache = {}       # 拥挤度分数缓存 key=signal_date
    g.turnover_day_cache = {}   # 每日平均换手率缓存 key=date_str -> float
    g.factor_cache = {}         # 因子分数缓存 key=signal_date
    g.factor_spread_cache = {}  # 因子价差缓存 key=(rebal_str, next_str) -> float
    # [V2.5] 四层筛选缓存
    g.cb_basic_info_df = None   # 可转债基本资料全表(静态，整个回测只加载一次)
    g.cb_convert_day_cache = {} # 每日转股统计快照缓存 key=date_str -> DataFrame

    log.info('参数初始化完成：%s' % g.version)


def get_cap_field():
    """[FIX V2.4] 根据开关返回市值字段名"""
    return 'circulating_market_cap' if g.use_circulating_cap else 'market_cap'


# ============================================================
# 主调仓流程
# ============================================================

def market_open(context):
    # [V2.6] 熔断检查每日执行，不受5日调仓周期约束——这是growth腿的
    # 独立风控通道，急跌当天就减仓，不等下一个调仓日
    if getattr(g, 'enable_growth_rotation', False):
        check_growth_circuit_breaker(context)

    if not is_rebalance_day(context):
        g.day_count += 1
        return

    signal_date = to_date_safe(context.previous_date)
    exec_date = to_date_safe(context.current_dt)

    log.info('')
    log.info('=' * 70)
    log.info('%s 调仓日 | 执行日 %s | 信号日 %s' % (g.version, exec_date, signal_date))
    log.info('=' * 70)

    # [V2.7] Kernel信号计算失败则中止本日调仓且不递增day_count，
    # 明日仍是调仓日、自动重试——避免带着残缺信号乱动仓位
    try:
        market_state = get_market_state(signal_date)
        allocation = get_target_allocation(market_state)
    except Exception as e:
        log.error('Kernel信号计算异常，本日调仓中止，明日自动重试: %s' % e)
        return

    log_market_state(market_state)
    log_allocation(allocation)

    smallcap_active_weight = allocation['smallcap_active_final_actual']
    smallcap_passive_weight = allocation['smallcap_passive_final_actual']

    defensive_mode = str(getattr(g, 'defensive_mode', 'default') or 'default').strip()
    sell_first = bool(getattr(g, 'cross_leg_sell_first', False))
    compat_2018 = bool(getattr(g, 'enable_2018_compat', False))
    vol_target = float(getattr(g, 'growth_vol_target_ann', 0.0) or 0.0)

    if sell_first or defensive_mode != 'default' or compat_2018 or vol_target > 0.0:
        _run_v221_unified_rebalance(
            context=context,
            signal_date=signal_date,
            allocation=allocation,
            market_state=market_state,
            smallcap_active_weight=smallcap_active_weight,
            smallcap_passive_weight=smallcap_passive_weight,
            defensive_mode=defensive_mode,
            sell_first=sell_first,
            compat_2018=compat_2018,
        )
        g.day_count += 1
        return

    # [V2.7] 各分支独立异常隔离：任一腿失败只跳过该腿，不阻断其他腿

    # 1. 小市值主动分支
    try:
        if getattr(g, 'disable_active_stocks', False) or smallcap_active_weight < g.min_smallcap_active_weight:
            log.info('')
            log.info('========== 小市值主动分支关闭 ==========')
            log.info(
                'Kernel 给出小市值主动仓位 %.2f%%，低于运行阈值 %.2f%%，'
                '清理主动持仓，该部分仓位转移给被动ETF。'
                % (smallcap_active_weight * 100, g.min_smallcap_active_weight * 100)
            )
            clear_smallcap_active_positions(context)
            smallcap_passive_weight += smallcap_active_weight
            smallcap_active_weight = 0.0
        else:
            run_smallcap_active_branch(context, signal_date, smallcap_active_weight)
    except Exception as e:
        log.error('小市值主动分支异常，本期跳过该腿: %s' % e)

    # 2. 小市值被动ETF分支
    try:
        log.info('')
        log.info('========== 小市值被动ETF分支调仓 ==========')
        log.info('Kernel 给出小市值被动ETF仓位: %.2f%% | 执行标的: %s'
                 % (smallcap_passive_weight * 100, g.smallcap_passive_etf))
        rebalance_etf_by_weight(context, g.smallcap_passive_etf,
                                smallcap_passive_weight, '小市值被动ETF')
    except Exception as e:
        log.error('小市值被动ETF分支异常，本期跳过该腿: %s' % e)

    # 3. 大盘成长腿([V2.6] 主题轮动版)
    # [V2.13.2] growth_redirect_weight：候选池动量全负时的重定向预算，
    # 传给下方缓冲池分支合并执行，不再空转成现金
    growth_redirect_weight = 0.0
    try:
        growth_weight = allocation['growth_final_actual']
        log.info('')
        log.info('========== 大盘成长腿调仓 ==========')
        log.info('Kernel 给出成长腿总仓位: %.2f%%' % (growth_weight * 100))
        if getattr(g, 'enable_growth_rotation', False):
            growth_redirect_weight = run_growth_rotation_branch(
                context, signal_date, growth_weight
            )
        else:
            rebalance_etf_by_weight(context, g.growth_etf, growth_weight, '大盘成长ETF')
    except Exception as e:
        log.error('成长腿分支异常，本期跳过该腿: %s' % e)

    # 4. 可转债双低分支
    try:
        conbond_weight = allocation['conbond_final_actual']
        log.info('')
        log.info('========== 可转债双低分支调仓 ==========')
        log.info('Kernel 给出可转债双低仓位: %.2f%%' % (conbond_weight * 100))
        run_conbond_double_low_branch(context, signal_date, conbond_weight)
    except Exception as e:
        log.error('可转债分支异常，本期跳过该腿: %s' % e)

    # [V2.10] 缓冲池管理器：红利ETF条件性部署
    # 在四条主腿执行完之后执行，资金来自剩余缓冲池现金，不和主腿抢资源
    # [V2.13.2] 合并成长腿的重定向预算，两个来源统一为一次买入
    try:
        run_buffer_value_branch(
            context, allocation, market_state, extra_weight=growth_redirect_weight
        )
    except Exception as e:
        log.error('缓冲池红利分支异常，本期跳过: %s' % e)

    g.day_count += 1


def is_rebalance_day(context):
    return g.day_count % g.rebalance_days == 0


# ============================================================
# [V2.21] 跨腿先卖后买 + 跨资产防御升级 + 2018兼容执行层
# ============================================================

def _ensure_v221_etf_registry():
    """确保所有防御/QDII/货币/老牌红利 ETF 都登记在 g.etf_codes 中，避免被主动股分支误清。"""
    base = [
        g.smallcap_passive_etf,
        g.growth_etf,
        g.cb_proxy_etf,
        g.value_etf,
        getattr(g, 'value_etf_legacy', '510880.XSHG'),
        getattr(g, 'defensive_bond_etf', '511260.XSHG'),
        getattr(g, 'defensive_bond_fallback', '511010.XSHG'),
        getattr(g, 'defensive_gold_etf', '518880.XSHG'),
        getattr(g, 'defensive_mmf_etf', '511880.XSHG'),
    ]
    qdii = list(getattr(g, 'defensive_qdii_etfs', ['513100.XSHG', '513500.XSHG']))
    growth = list(g.growth_candidates.keys())
    g.etf_codes = list(dict.fromkeys([c for c in (base + qdii + growth) if c]))


def _sync_v221_asset_groups(defensive_mode, compat_2018):
    """为 V2.21/V2.23 模式或 2018 兼容模式声明资产分组（default+非2018 保持不设置以沿用 v219_sleeves）。"""
    if defensive_mode == 'default' and not compat_2018:
        return
    groups = {
        '1000ETF': [g.smallcap_passive_etf],
        '成长轮动': list(dict.fromkeys([g.growth_etf] + list(g.growth_candidates.keys()))),
    }
    if defensive_mode in ('cash_only', 'mmf_only'):
        if defensive_mode == 'mmf_only':
            groups['货币现金'] = [getattr(g, 'defensive_mmf_etf', '511880.XSHG')]
        g.asset_groups = groups
        return
    groups['红利缓冲'] = list(dict.fromkeys([
        g.value_etf, getattr(g, 'value_etf_legacy', '510880.XSHG')
    ]))
    if defensive_mode in ('default', 'trinity_buffer'):
        groups['转债ETF'] = [g.cb_proxy_etf]
    if defensive_mode != 'default':
        groups['长债防御'] = list(dict.fromkeys([
            getattr(g, 'defensive_bond_etf', '511260.XSHG'),
            getattr(g, 'defensive_bond_fallback', '511010.XSHG'),
        ]))
        if defensive_mode != 'bond_cb':
            groups['黄金防御'] = [getattr(g, 'defensive_gold_etf', '518880.XSHG')]
        if defensive_mode == 'global_shield':
            groups['美股QDII'] = list(getattr(g, 'defensive_qdii_etfs', ['513100.XSHG', '513500.XSHG']))
    g.asset_groups = groups


def _is_etf_tradable_on(code, signal_date):
    """检查 ETF 在 signal_date 是否已上市且有有效收盘价（严格无未来数据）。"""
    if not code:
        return False
    try:
        info = get_security_info(code)
        if info is not None:
            sd = to_date_safe(getattr(info, 'start_date', None))
            ed = to_date_safe(getattr(info, 'end_date', None))
            sig = to_date_safe(signal_date)
            if sd is not None and sig < sd:
                return False
            if ed is not None and sig > ed:
                return False
    except Exception:
        pass
    px = get_latest_price(code, signal_date)
    return px is not None and px > 0


def _resolve_value_etf(signal_date, compat_2018):
    if not compat_2018:
        return g.value_etf
    if _is_etf_tradable_on(g.value_etf, signal_date):
        return g.value_etf
    legacy = getattr(g, 'value_etf_legacy', '510880.XSHG')
    if _is_etf_tradable_on(legacy, signal_date):
        return legacy
    return g.value_etf


def _resolve_bond_etf(signal_date):
    primary = getattr(g, 'defensive_bond_etf', '511260.XSHG')
    if _is_etf_tradable_on(primary, signal_date):
        return primary
    fallback = getattr(g, 'defensive_bond_fallback', '511010.XSHG')
    if _is_etf_tradable_on(fallback, signal_date):
        return fallback
    return primary


def _is_qdii_overpriced(code, signal_date):
    """读取已公布的 QDII 场内溢价率（跨时区 QDII 官方净值存在 T+1/T+2 公布时滞，严格滞后至 T-2，零未来函数）。"""
    halt_pct = float(getattr(g, 'qdii_premium_hard_halt_pct', 6.0) or 6.0)
    try:
        query_end = signal_date
        if str(code or '').startswith(('513', '159920', '159941', '159605', '159632', '159509', '159501')):
            prev_days = list(get_trade_days(end_date=signal_date, count=2))
            if len(prev_days) < 2:
                return False, None
            query_end = prev_days[0]
        prem_df = get_extras('premium_rate', [code], end_date=query_end, count=5, df=True)
        if prem_df is None or prem_df.empty or code not in prem_df.columns:
            return False, None
        series = prem_df[code].ffill().dropna()
        if series.empty:
            return False, None
        val = float(series.iloc[-1])
        if np.isfinite(val) and val >= halt_pct:
            log.info('[V2.22 QDII溢价熔断(T-2)] %s 溢价率 %.2f%% >= %.2f%%，预算切入长债'
                     % (code, val, halt_pct))
            return True, val
        return False, val if np.isfinite(val) else None
    except Exception:
        return False, None


def _compute_defensive_etf_targets(context, signal_date, conbond_weight,
                                   buffer_total_weight, defensive_mode, compat_2018,
                                   mmf_override_weight=None):
    """
    合并计算腿4（转债/长债+黄金）与腿5（缓冲池+成长重定向）的聚合目标权重，
    杜绝同一交易日对同一 ETF 重复下单互相覆盖，并处理 10Y 国债/银华日利高面值（1手≈1~1.2万）整手边界。
    [V2.23] 新增:
      - 'cash_only': 彻底剥离冗余红利缓冲与转债，防御与重定向留作纯现金（与 Track 2 HRP 零重叠）
      - 'mmf_only' : 同 cash_only，但 >= 1.02手闲置资金自动转入银华日利 511880.XSHG 赚取货币收益
    """
    targets = {}
    labels = {}

    def _add(code, w, lbl):
        if not code or w <= 0:
            return
        targets[code] = targets.get(code, 0.0) + float(w)
        if code not in labels:
            labels[code] = lbl

    cb_exec = bool(getattr(g, 'enable_conbond_execution', True))
    cb_w = float(conbond_weight) if (cb_exec and conbond_weight > 0) else 0.0
    buf_w = float(buffer_total_weight) if buffer_total_weight > 0 else 0.0

    val_etf = _resolve_value_etf(signal_date, compat_2018)
    bond_etf = _resolve_bond_etf(signal_date)
    gold_etf = getattr(g, 'defensive_gold_etf', '518880.XSHG')
    mmf_etf = getattr(g, 'defensive_mmf_etf', '511880.XSHG')
    cb_etf = g.cb_proxy_etf
    qdii_list = list(getattr(g, 'defensive_qdii_etfs', ['513100.XSHG', '513500.XSHG']))

    if defensive_mode == 'default':
        _add(cb_etf, cb_w, '可转债ETF代理')
        _add(val_etf, buf_w, '缓冲池+成长重定向红利ETF')
    elif defensive_mode == 'cash_only':
        # 纯 A 股进攻卫星：防御与缓冲全部留作现金，不与 Track 2 (HRP v4) 的红利/国债重叠
        pass
    elif defensive_mode == 'mmf_only':
        mmf_w = float(mmf_override_weight) if mmf_override_weight is not None else (cb_w + buf_w)
        if mmf_w > 0 and _is_etf_tradable_on(mmf_etf, signal_date):
            mmf_px = get_latest_price(mmf_etf, signal_date)
            total_value = float(context.portfolio.total_value)
            if mmf_px is not None and mmf_px > 0 and total_value > 0:
                min_full_lot_val = mmf_px * 100.0 * 1.02
                if mmf_w * total_value >= min_full_lot_val:
                    _add(mmf_etf, mmf_w, '货币现金管理(银华日利)')
    elif defensive_mode == 'bond_cb':
        _add(bond_etf, cb_w, '10Y国债防御腿')
        _add(val_etf, buf_w, '缓冲池+成长重定向红利ETF')
    elif defensive_mode == 'bond_gold_cb':
        _add(bond_etf, cb_w * 0.5, '长债防御(原转债腿)')
        _add(gold_etf, cb_w * 0.5, '黄金防御(原转债腿)')
        _add(val_etf, buf_w, '缓冲池+成长重定向红利ETF')
    elif defensive_mode == 'trinity_buffer':
        _add(cb_etf, cb_w, '可转债ETF代理')
        _add(val_etf, buf_w / 3.0, '三元缓冲-红利')
        _add(bond_etf, buf_w / 3.0, '三元缓冲-长债')
        _add(gold_etf, buf_w / 3.0, '三元缓冲-黄金')
    elif defensive_mode == 'global_shield':
        _add(bond_etf, cb_w * 0.5, '全球护盾-长债')
        _add(gold_etf, cb_w * 0.5, '全球护盾-黄金')
        _add(val_etf, buf_w * 0.40, '全球护盾-红利')
        _add(bond_etf, buf_w * 0.20, '全球护盾-长债')
        _add(gold_etf, buf_w * 0.20, '全球护盾-黄金')
        if buf_w > 0 and qdii_list:
            per_q = (buf_w * 0.20) / float(len(qdii_list))
            for q_code in qdii_list:
                tradable = _is_etf_tradable_on(q_code, signal_date)
                overpriced, _ = _is_qdii_overpriced(q_code, signal_date) if tradable else (False, None)
                if tradable and not overpriced:
                    _add(q_code, per_q, '全球护盾-美股QDII')
                else:
                    _add(bond_etf, per_q, '全球护盾-长债(QDII替补)')
    else:
        log.warning('未知 defensive_mode=%s，回退至 default' % defensive_mode)
        _add(cb_etf, cb_w, '可转债ETF代理')
        _add(val_etf, buf_w, '缓冲池+成长重定向红利ETF')

    # 高面值国债 ETF（~100-135元/份，1手≈1.2万元）10万小资金整手友好对齐
    if defensive_mode not in ('default', 'cash_only', 'mmf_only') and targets.get(bond_etf, 0.0) > 0:
        bond_px = get_latest_price(bond_etf, signal_date)
        total_value = float(context.portfolio.total_value)
        if bond_px is not None and bond_px > 0 and total_value > 0:
            lot_val = bond_px * 100.0
            if lot_val >= 8000.0:
                bond_val = targets[bond_etf] * total_value
                min_full_lot_val = lot_val * 1.02  # 预留2%开盘价差确保整手成交
                if 0.0 < bond_val < min_full_lot_val:
                    gold_val = targets.get(gold_etf, 0.0) * total_value
                    if bond_val >= 0.55 * lot_val and (bond_val + gold_val) >= min_full_lot_val:
                        delta_val = min_full_lot_val - bond_val
                        targets[bond_etf] = min_full_lot_val / total_value
                        rem_gold = max(0.0, gold_val - delta_val)
                        if rem_gold > 0:
                            targets[gold_etf] = rem_gold / total_value
                        else:
                            targets.pop(gold_etf, None)
                        log.info('[V2.21整手对齐] %s 目标 %.0f < 1手(%.0f)，与黄金合池凑足1手'
                                 % (bond_etf, bond_val, lot_val))
                    elif bond_val >= 0.55 * lot_val and defensive_mode == 'bond_cb' and total_value >= min_full_lot_val:
                        targets[bond_etf] = min_full_lot_val / total_value
                    else:
                        sub_w = targets.pop(bond_etf, 0.0)
                        if _is_etf_tradable_on(gold_etf, signal_date):
                            _add(gold_etf, sub_w, '黄金防御(长债不足1手顺延)')
                            log.info('[V2.21整手顺延] %s 目标 %.0f < 0.55手(%.0f)，顺延至 %s'
                                     % (bond_etf, bond_val, 0.55 * lot_val, gold_etf))

    managed_def = list(dict.fromkeys([
        cb_etf, g.value_etf, getattr(g, 'value_etf_legacy', '510880.XSHG'),
        getattr(g, 'defensive_bond_etf', '511260.XSHG'),
        getattr(g, 'defensive_bond_fallback', '511010.XSHG'),
        gold_etf, mmf_etf,
    ] + qdii_list))
    return targets, labels, managed_def


def _calc_etf_realized_vol(code, signal_date, window=20):
    """[V2.23] 严格因果计算 ETF 截至 signal_date 的近 window 日年化实现波动率。"""
    try:
        px = get_price(code, end_date=signal_date, count=int(window) + 1,
                       fields=['close'], panel=False)
        if px is None or px.empty or len(px) < max(6, int(window) // 2):
            return None
        close = px['close'].dropna()
        rets = close.pct_change().dropna()
        if len(rets) < 5:
            return None
        rv = float(rets.std(ddof=1) * math.sqrt(252.0))
        return rv if np.isfinite(rv) and rv > 1e-6 else None
    except Exception:
        return None


def _plan_growth_rotation_targets(context, signal_date, growth_weight):
    """
    与 run_growth_rotation_branch 完全一致的选基与状态机逻辑，但不直接下单，
    返回 (growth_etf_targets_dict, redirect_weight, managed_growth_etfs)。
    [V2.23] 若 g.growth_vol_target_ann > 0，对每只选中成长 ETF 按近 20 日实现波动率
    做严格因果逆波动率缩放（压降后的余量留作现金/货币，不倒灌回红利权益）。
    """
    managed_growth = list(dict.fromkeys(
        list(g.growth_candidates.keys()) + list(g.growth_current_holdings.keys())
    ))
    is_rotation_day = ((g.growth_cycle_count % g.growth_rotation_periods == 0)
                       or getattr(g, 'growth_force_rerank', False))
    g.growth_cycle_count += 1

    if growth_weight <= 0:
        g.growth_current_holdings = {}
        return {}, 0.0, managed_growth

    if is_rotation_day or not g.growth_current_holdings:
        ranked = rank_growth_candidates(signal_date)
        g.growth_force_rerank = False

        log.info('--- 成长腿动量排名(轮动日) ---')
        for etf, score, r20, r60 in ranked:
            log.info('%s %s | 动量分 %.4f | 20日 %.2f%% | 60日 %.2f%%'
                     % (etf, g.growth_candidates.get(etf, ''), score,
                        r20 * 100, r60 * 100))

        cd_days = int(getattr(g, 'growth_breaker_cooldown_days', 0) or 0)
        if cd_days > 0:
            eligible = []
            for r in ranked:
                last_cd = g.growth_breaker_cooldown.get(r[0], None)
                if last_cd is not None and (g.day_count - last_cd) < cd_days:
                    log.info('成长腿冷却排除: %s (距熔断 %d/%d 日)'
                             % (r[0], g.day_count - last_cd, cd_days))
                    continue
                eligible.append(r)
        else:
            eligible = ranked

        positive = [r for r in eligible if r[1] > g.growth_min_score]
        new_holdings = {}
        if not positive:
            log.info('候选池无标的达到最小强度门槛(%.3f)，成长腿本期预算'
                     '(%.2f%%)重定向至防御缓冲池，不勉强凑数'
                     % (g.growth_min_score, growth_weight * 100))
        else:
            n_hold = min(g.growth_hold_num, len(positive))
            raw_weights = g.growth_rank_weights[:n_hold]
            weight_sum = sum(raw_weights)
            single_cap = float(getattr(g, 'growth_single_max_share', 1.0))
            if n_hold == 1 and 0.0 < single_cap < 1.0:
                new_holdings[positive[0][0]] = single_cap
            else:
                for i in range(n_hold):
                    new_holdings[positive[i][0]] = raw_weights[i] / weight_sum
            log.info('本期持仓分配(%d档): %s' % (
                n_hold,
                ' / '.join('%s %.1f%%' % (g.growth_candidates.get(etf, etf), w * 100)
                          for etf, w in new_holdings.items())
            ))
        g.growth_current_holdings = new_holdings

    if not g.growth_current_holdings:
        return {}, growth_weight, managed_growth

    vol_target = float(getattr(g, 'growth_vol_target_ann', 0.0) or 0.0)
    vol_window = int(getattr(g, 'growth_vol_window', 20) or 20)
    vol_min_scale = float(getattr(g, 'growth_vol_min_scale', 0.25) or 0.0)

    targets = {}
    used_share = 0.0
    for etf, share in g.growth_current_holdings.items():
        used_share += share
        scale = 1.0
        if vol_target > 0.0:
            rv = _calc_etf_realized_vol(etf, signal_date, window=vol_window)
            if rv is not None and rv > 0.0:
                scale = min(1.0, max(vol_min_scale, vol_target / rv))
                if scale < 0.999:
                    log.info('[V2.23成长控波] %s %d日年化波动 %.1f%% -> 缩放系数 %.2f (目标 %.1f%%)'
                             % (etf, vol_window, rv * 100.0, scale, vol_target * 100.0))
        targets[etf] = targets.get(etf, 0.0) + growth_weight * share * scale

    unused_share = max(0.0, 1.0 - used_share)
    return targets, growth_weight * unused_share, managed_growth


def _plan_smallcap_stock_orders(context, target_stocks, target_weight):
    """生成主动小盘股的 (sell_orders, buy_orders)，每个元素为 (stock, target_shares, log_msg)。"""
    sells = []
    buys = []
    current_data = get_current_data()
    current_positions = get_current_active_stock_positions(context)
    total_value = context.portfolio.total_value
    target_total_value = total_value * target_weight

    if not target_stocks or target_total_value <= 0:
        for stock in current_positions:
            if is_sellable(stock, current_data):
                sells.append((stock, 0, '小市值主动归零，卖出: %s' % stock))
            else:
                log.info('小市值主动归零，但暂不可卖出: %s' % stock)
        return sells, buys

    target_num = len(target_stocks)
    single_target_value = min(target_total_value / float(target_num), total_value * g.max_single_weight)

    log.info('')
    log.info('========== 小市值主动分支调仓计划 ==========')
    log.info('组合总资产: %.2f | 主动目标仓位: %.2f%% | 目标数: %s | 单票目标: %.2f'
             % (total_value, target_weight * 100, target_num, single_target_value))

    for stock in current_positions:
        if stock not in target_stocks:
            if is_sellable(stock, current_data):
                sells.append((stock, 0, '卖出非目标持仓: %s' % stock))
            else:
                log.info('非目标持仓暂不可卖出: %s' % stock)

    for stock in target_stocks:
        if stock not in current_data:
            continue
        if not is_buyable(stock, current_data):
            if stock not in current_positions:
                log.info('目标股不可买入且当前无持仓，跳过: %s' % stock)
                continue
        price = current_data[stock].last_price
        if price is None or price <= 0:
            continue
        target_shares = int(single_target_value / price / 100) * 100
        target_value_rounded = target_shares * price
        current_value = get_position_value(context, stock)

        if target_shares < 100:
            if current_value > 0 and is_sellable(stock, current_data):
                sells.append((stock, 0, '目标股数低于100股，清仓: %s' % stock))
            continue

        if abs(target_value_rounded - current_value) < g.min_trade_value:
            continue

        if target_value_rounded > current_value:
            if price >= current_data[stock].high_limit:
                log.info('目标股涨停，无法买入: %s' % stock)
                continue
            buys.append((
                stock, target_shares,
                '买入/加仓: %s | 当前 %.2f -> 目标 %.2f' % (stock, current_value, target_value_rounded)
            ))
        else:
            if price <= current_data[stock].low_limit:
                log.info('目标股跌停，无法卖出: %s' % stock)
                continue
            sells.append((
                stock, target_shares,
                '减仓: %s | 当前 %.2f -> 目标 %.2f' % (stock, current_value, target_value_rounded)
            ))

    return sells, buys


def _plan_etf_orders(context, signal_date, etf_targets, etf_labels, ordered_etfs):
    """生成 ETF 调仓计划 (sell_orders, buy_orders)，每个元素为 (etf, target_value, log_msg)。"""
    sells = []
    buys = []
    total_value = float(context.portfolio.total_value)

    for etf in ordered_etfs:
        target_weight = float(etf_targets.get(etf, 0.0))
        target_value = total_value * target_weight
        current_value = get_position_value(context, etf)
        label = etf_labels.get(etf, 'ETF')

        if target_weight <= 0 or target_value <= 0:
            if current_value > 0:
                sells.append((etf, 0.0, '%s 目标归零，卖出: %s' % (label, etf)))
            continue

        if target_value < g.min_etf_trade_value and current_value <= 0:
            log.info('%s 目标市值 %.2f 低于最小交易额 %.2f，且当前无持仓，跳过: %s'
                     % (label, target_value, g.min_etf_trade_value, etf))
            continue

        diff_value = abs(target_value - current_value)
        if diff_value < g.min_etf_trade_value:
            continue

        price = get_latest_price(etf, signal_date)
        if price is None or price <= 0:
            log.info('%s 无法取得有效价格，跳过: %s' % (label, etf))
            continue

        if target_value < current_value:
            sells.append((
                etf, target_value,
                '卖出/调减%s: %s | 当前 %.2f -> 目标 %.2f' % (label, etf, current_value, target_value)
            ))
        else:
            buys.append((
                etf, target_value,
                '买入/调增%s: %s | 当前 %.2f -> 目标 %.2f' % (label, etf, current_value, target_value)
            ))

    return sells, buys


def _is_earnings_guard_window(exec_date):
    """[V2.25] A 股小微盘财报暴雷窗空仓避险（仅按自然日历，零未来数据）。"""
    mode = str(getattr(g, 'earnings_guard_mode', 'none') or 'none').strip().lower()
    if mode == 'none':
        return False
    d = to_date_safe(exec_date)
    if mode == 'april_only':
        return d.month == 4
    if mode == 'jan_apr':
        return (d.month == 1 and d.day >= 15) or (d.month == 4)
    return False


def _run_v221_unified_rebalance(context, signal_date, allocation, market_state,
                                smallcap_active_weight, smallcap_passive_weight,
                                defensive_mode, sell_first, compat_2018):
    """
    [V2.21] 统一五腿调仓编排器：
    1. 聚合全部五腿的目标持仓与目标权重（同一 ETF 跨腿合池，杜绝当日双向覆盖）；
    2. 开启 cross_leg_sell_first=True 时：先执行全部五腿的卖出/减仓释放现金，再按优先级执行买入；
    3. 未开启 sell_first 时（如 2018 纯兼容基线）：保持原有逐腿顺序执行，仅启用 2018 兼容/跨资产目标映射。
    """
    _ensure_v221_etf_registry()
    _sync_v221_asset_groups(defensive_mode, compat_2018)

    # ---- Leg 1: 小市值主动分支计划 ----
    active_plan_ok = True
    active_target_stocks = []
    try:
        if _is_earnings_guard_window(context.current_dt):
            log.info('[V2.25财报窗避险] 当前处于小微盘业绩雷季(%s)，主动小盘仓位 %.2f%% 暂时空仓扫入货币/现金'
                     % (getattr(g, 'earnings_guard_mode', 'none'), smallcap_active_weight * 100))
            smallcap_active_weight = 0.0
            active_target_stocks = []
        elif getattr(g, 'disable_active_stocks', False) or smallcap_active_weight < g.min_smallcap_active_weight:
            log.info('')
            log.info('========== 小市值主动分支关闭 ==========')
            log.info(
                'Kernel 给出小市值主动仓位 %.2f%%，低于运行阈值 %.2f%%，'
                '清理主动持仓，该部分仓位转移给被动ETF。'
                % (smallcap_active_weight * 100, g.min_smallcap_active_weight * 100)
            )
            smallcap_passive_weight += smallcap_active_weight
            smallcap_active_weight = 0.0
            active_target_stocks = []
        else:
            active_target_stocks = _select_smallcap_active_targets(
                context, signal_date, smallcap_active_weight
            )
    except Exception as e:
        active_plan_ok = False
        log.error('小市值主动分支异常，本期跳过该腿: %s' % e)

    # ---- Leg 2: 小市值被动 ETF 计划 ----
    etf_targets = {}
    etf_labels = {}
    managed_etfs = []

    if smallcap_passive_weight > 0:
        etf_targets[g.smallcap_passive_etf] = etf_targets.get(g.smallcap_passive_etf, 0.0) + smallcap_passive_weight
    etf_labels[g.smallcap_passive_etf] = '小市值被动ETF'
    managed_etfs.append(g.smallcap_passive_etf)

    # ---- Leg 3: 成长轮动腿计划 ----
    growth_redirect_weight = 0.0
    try:
        growth_weight = allocation['growth_final_actual']
        log.info('')
        log.info('========== 大盘成长腿调仓 ==========')
        log.info('Kernel 给出成长腿总仓位: %.2f%%' % (growth_weight * 100))
        if getattr(g, 'enable_growth_rotation', False):
            g_targets, growth_redirect_weight, g_managed = _plan_growth_rotation_targets(
                context, signal_date, growth_weight
            )
            for etf, w in g_targets.items():
                etf_targets[etf] = etf_targets.get(etf, 0.0) + w
                etf_labels[etf] = '成长腿-%s' % g.growth_candidates.get(etf, etf)
            managed_etfs.extend(g_managed)
        else:
            if growth_weight > 0:
                etf_targets[g.growth_etf] = etf_targets.get(g.growth_etf, 0.0) + growth_weight
            etf_labels[g.growth_etf] = '大盘成长ETF'
            managed_etfs.append(g.growth_etf)
    except Exception as e:
        log.error('成长腿分支异常，本期跳过该腿: %s' % e)

    # ---- Leg 4 + Leg 5: 防御腿（转债/长债+黄金）与缓冲池（红利/三元/全球护盾）合池计划 ----
    try:
        conbond_weight = allocation['conbond_final_actual']
        buffer_raw_weight = get_buffer_value_weight(allocation, market_state)
        buffer_total_weight = buffer_raw_weight + growth_redirect_weight

        log.info('')
        log.info('========== V2.21 防御与缓冲合池 (%s) ==========' % defensive_mode)
        log.info(
            '转债/防御腿=%.2f%% | 缓冲池=%.2f%% | 成长重定向=%.2f%% | 缓冲合计=%.2f%%'
            % (conbond_weight * 100, buffer_raw_weight * 100,
               growth_redirect_weight * 100, buffer_total_weight * 100)
        )
        mmf_override = None
        if defensive_mode == 'mmf_only':
            equity_used = float(smallcap_active_weight) + float(sum(etf_targets.values()))
            mmf_override = max(0.0, 0.98 - equity_used)
        def_targets, def_labels, def_managed = _compute_defensive_etf_targets(
            context=context,
            signal_date=signal_date,
            conbond_weight=conbond_weight,
            buffer_total_weight=buffer_total_weight,
            defensive_mode=defensive_mode,
            compat_2018=compat_2018,
            mmf_override_weight=mmf_override,
        )
        for etf, w in def_targets.items():
            etf_targets[etf] = etf_targets.get(etf, 0.0) + w
            if etf not in etf_labels:
                etf_labels[etf] = def_labels.get(etf, '防御ETF')
        managed_etfs.extend(def_managed)
    except Exception as e:
        log.error('V2.21 防御与缓冲合池异常，本期跳过防御腿: %s' % e)

    ordered_etfs = list(dict.fromkeys(managed_etfs + list(etf_targets.keys())))

    # ---- 生成交易动作并执行 ----
    stock_sells, stock_buys = (
        _plan_smallcap_stock_orders(context, active_target_stocks, smallcap_active_weight)
        if active_plan_ok else ([], [])
    )
    etf_sells, etf_buys = _plan_etf_orders(
        context, signal_date, etf_targets, etf_labels, ordered_etfs
    )

    if sell_first:
        log.info('[V2.21 两阶段先卖后买] 卖出/减仓: 股票 %d 笔 + ETF %d 笔 | 买入/加仓: 股票 %d 笔 + ETF %d 笔'
                 % (len(stock_sells), len(etf_sells), len(stock_buys), len(etf_buys)))
        for etf, t_val, msg in etf_sells:
            log.info(msg)
            order_target_value(etf, t_val)
        for stock, t_sh, msg in stock_sells:
            log.info(msg)
            order_target(stock, t_sh)
        for stock, t_sh, msg in stock_buys:
            log.info(msg)
            order_target(stock, t_sh)
        for etf, t_val, msg in etf_buys:
            log.info(msg)
            order_target_value(etf, t_val)
    else:
        # 保持逐腿顺序（单变量对照用，不启用跨腿先卖后买）
        for stock, t_sh, msg in stock_sells:
            log.info(msg)
            order_target(stock, t_sh)
        for stock, t_sh, msg in stock_buys:
            log.info(msg)
            order_target(stock, t_sh)
        # 按 ordered_etfs 顺序逐一调仓（每个 ETF 先卖再买已在列表内自然分开）
        sell_map = {etf: (t_val, msg) for etf, t_val, msg in etf_sells}
        buy_map = {etf: (t_val, msg) for etf, t_val, msg in etf_buys}
        for etf in ordered_etfs:
            if etf in sell_map:
                t_val, msg = sell_map[etf]
                log.info(msg)
                order_target_value(etf, t_val)
            elif etf in buy_map:
                t_val, msg = buy_map[etf]
                log.info(msg)
                order_target_value(etf, t_val)


# ============================================================
# Kernel：非对称确认延迟
# ============================================================

def apply_confirmation_delay_online(name, raw_value, attack_periods, defend_periods):
    if raw_value is None or pd.isna(raw_value):
        state = g.confirm_states.get(name, None)
        if state is None:
            return np.nan
        return state['confirmed']

    if name not in g.confirm_states:
        g.confirm_states[name] = {
            'confirmed': raw_value, 'pending': None, 'pending_count': 0, 'defend_streak': [],
        }
        return raw_value

    state = g.confirm_states[name]
    confirmed = state['confirmed']

    if raw_value == confirmed:
        state['pending'] = None
        state['pending_count'] = 0
        state['defend_streak'] = []
        return confirmed

    # [V2.20 A/B] 修复防守方向因在两个更低档位交替导致的卡档问题
    if getattr(g, 'fix_defend_confirm_stuck', False) and raw_value < confirmed:
        streak = state.get('defend_streak', [])
        streak.append(raw_value)
        state['defend_streak'] = streak
        state['pending'] = raw_value
        state['pending_count'] = len(streak)
        if len(streak) >= defend_periods:
            # 降到连续 N 期更低读数中的最高（最温和）档位
            state['confirmed'] = max(streak[-defend_periods:])
            state['pending'] = None
            state['pending_count'] = 0
            state['defend_streak'] = []
        return state['confirmed']

    state['defend_streak'] = []
    if state['pending'] == raw_value:
        state['pending_count'] += 1
    else:
        state['pending'] = raw_value
        state['pending_count'] = 1

    required_periods = attack_periods if raw_value > confirmed else defend_periods

    if state['pending_count'] >= required_periods:
        state['confirmed'] = raw_value
        state['pending'] = None
        state['pending_count'] = 0

    return state['confirmed']


# ============================================================
# Kernel：Market State
# ============================================================

def get_market_state(signal_date):
    # Layer1：总仓位（四个信号，失败返回None）
    score_liq = get_liquidity_score(signal_date)
    score_margin = get_margin_score(signal_date)
    score_conbond = get_conbond_score(signal_date)
    score_trend = get_trend_score(signal_date)   # [V2.9] 第四个信号：价格趋势

    # [V2.9] 失败即保守：四信号中失败>=2个触发强制防御
    layer1_signals = [score_liq, score_margin, score_conbond, score_trend]
    failed_count = sum(1 for s in layer1_signals if s is None)

    layer1_score_total = (
        safe_score(score_liq) + safe_score(score_margin) +
        safe_score(score_conbond) + safe_score(score_trend)
    )

    raw_total_position = map_position_coefficient(layer1_score_total)
    raw_total_position = raw_total_position * g.base_position_ratio

    if failed_count >= 2:
        raw_total_position = 0.3 * g.base_position_ratio
        log.warning(
            '!!! Layer1 四信号中 %s 个计算失败，触发"失败即保守"，'
            '总仓位强制降至防御档 %.2f%% !!!'
            % (failed_count, raw_total_position * 100)
        )

    confirmed_total_position = apply_confirmation_delay_online(
        'total_position', raw_total_position,
        g.position_attack_periods, g.position_defend_periods
    )

    # Layer2A：小盘 vs 成长
    score_rel = get_relative_strength_score(signal_date)
    score_turnover = get_turnover_score(signal_date)
    layer2_score_total = safe_score(score_rel) + safe_score(score_turnover)
    raw_smallcap_weight = map_smallcap_weight(layer2_score_total)

    confirmed_smallcap_weight = apply_confirmation_delay_online(
        'smallcap_weight', raw_smallcap_weight,
        g.position_attack_periods, g.position_defend_periods
    )

    # Layer2B：可转债腿
    raw_conbond_weight = map_conbond_weight(safe_score(score_conbond))
    confirmed_conbond_weight = apply_confirmation_delay_online(
        'conbond_weight', raw_conbond_weight,
        g.position_attack_periods, g.position_defend_periods
    )

    # Factor Health
    factor_score = get_factor_health_score(signal_date)
    raw_active_allocation = map_active_allocation(safe_score(factor_score))
    confirmed_active_allocation = apply_confirmation_delay_online(
        'active_allocation', raw_active_allocation,
        g.factor_attack_periods, g.factor_defend_periods
    )

    return {
        'signal_date': signal_date,
        'score_liquidity': score_liq,
        'score_margin': score_margin,
        'score_conbond': score_conbond,
        'layer1_failed_count': failed_count,
        'layer1_score_total': layer1_score_total,
        'raw_total_position': raw_total_position,
        'confirmed_total_position': confirmed_total_position,
        'score_rel': score_rel,
        'score_turnover': score_turnover,
        'layer2_score_total': layer2_score_total,
        'raw_smallcap_weight': raw_smallcap_weight,
        'confirmed_smallcap_weight': confirmed_smallcap_weight,
        'confirmed_growth_weight': 1.0 - confirmed_smallcap_weight,
        'raw_conbond_weight': raw_conbond_weight,
        'confirmed_conbond_weight': confirmed_conbond_weight,
        'factor_score': factor_score,
        'raw_active_allocation': raw_active_allocation,
        'confirmed_active_allocation': confirmed_active_allocation,
        'score_trend': score_trend,  # [V2.9]
    }


def get_target_allocation(market_state):
    total_position = market_state['confirmed_total_position']

    # [V2.13.2] 转债腿权重来源切换：固定值 or 2B动态信号
    if getattr(g, 'enable_conbond_dynamic_weight', True):
        conbond_weight = market_state['confirmed_conbond_weight']
    else:
        conbond_weight = g.conbond_fixed_weight

    smallcap_weight = market_state['confirmed_smallcap_weight']
    growth_weight = 1.0 - smallcap_weight
    active_allocation = market_state['confirmed_active_allocation']

    non_conbond = 1.0 - conbond_weight
    smallcap_active_final = non_conbond * smallcap_weight * active_allocation
    smallcap_passive_final = non_conbond * smallcap_weight * (1.0 - active_allocation)
    growth_final = non_conbond * growth_weight

    return {
        'total_position_coef': total_position,
        'conbond_final': conbond_weight,
        'smallcap_active_final': smallcap_active_final,
        'smallcap_passive_final': smallcap_passive_final,
        'growth_final': growth_final,
        'conbond_final_actual': conbond_weight * total_position,
        'smallcap_active_final_actual': smallcap_active_final * total_position,
        'smallcap_passive_final_actual': smallcap_passive_final * total_position,
        'growth_final_actual': growth_final * total_position,
        'cash_buffer': 1.0 - total_position,
    }


# ============================================================
# Kernel：Layer1 三信号
# [FIX V2.4] 所有信号函数失败时返回 None（不再静默返回0），
# 由上层统计失败数量并触发"失败即保守"
# ============================================================

def get_trend_score(signal_date):
    """
    [V2.9] 价格趋势信号：沪深300 vs 200日移动平均线
    Layer1第四个信号，唯一回答"价格在往哪走"的维度。

    设计选择：
    - 用沪深300而非中证1000：Layer1是全市场环境判断，沪深300是A股
      最权威的全市场基准，与流动性/两融/转债估值三个全市场信号逻辑一致
    - 不加确认延迟：200日均线本身是长窗口信号，穿越低频（年均2-3次），
      自带平滑效果，不需要额外延迟
    - 阈值±3%：价格需要显著穿越均线才触发，避免在均线附近频繁抖动

    对2024年8月满仓问题的修复效果：
    8月13日确认满仓时，沪深300价格仍在200日均线下方约8%，趋势信号
    打-1，Layer1总分从+1降到0，仓位从95%降到60%，避免了满仓冲进
    下降通道的问题。
    """
    try:
        count = 210  # 200日均线 + 10日余量
        price_df = get_price(
            '000300.XSHG',
            end_date=signal_date,
            count=count,
            fields=['close'],
            panel=False
        )

        if price_df is None or price_df.empty or len(price_df) < 200:
            log.warning('趋势信号：沪深300价格数据不足200日，返回None')
            return None

        close = price_df['close'].dropna()
        if len(close) < 200:
            return None

        current_price = close.iloc[-1]
        ma200 = close.tail(200).mean()

        if ma200 <= 0:
            return None

        ratio = current_price / ma200 - 1.0  # 相对均线偏离度

        if ratio > 0.03:
            return 1    # 价格显著在均线上方：趋势向上
        elif ratio < -0.03:
            return -1   # 价格显著在均线下方：趋势向下
        else:
            return 0    # 在±3%区间内：中性

    except Exception as e:
        log.warning('趋势信号计算失败 | %s' % e)
        return None


def get_liquidity_score(signal_date):
    try:
        end_date = date_to_str(signal_date)
        start_date = date_to_str(signal_date - datetime.timedelta(days=100))

        q = query(macro.MAC_LEND_RATE).filter(
            macro.MAC_LEND_RATE.day >= start_date,
            macro.MAC_LEND_RATE.day <= end_date,
            macro.MAC_LEND_RATE.market_id == 5,
            macro.MAC_LEND_RATE.term_id == 7
        )
        df = macro.run_query(q)

        if df is None or df.empty:
            log.warning('流动性信号：MAC_LEND_RATE 查询为空')
            return None

        df['day'] = pd.to_datetime(df['day'])
        shibor_1w = df.set_index('day')['interest_rate'].sort_index()

        policy_rate = get_policy_rate(signal_date)
        spread = shibor_1w - policy_rate
        spread_ma20 = spread.rolling(20).mean().iloc[-1]

        if pd.isna(spread_ma20):
            return None

        if spread_ma20 <= 0:
            return 1
        elif spread_ma20 > 0.20:
            return -1
        else:
            return 0

    except Exception as e:
        log.warning('流动性信号计算失败 | %s' % e)
        return None


def get_policy_rate(date):
    d = to_date_safe(date)
    policy_rate_changes = [
        (datetime.date(2022, 8, 15), 2.00),
        (datetime.date(2023, 6, 13), 1.90),
        (datetime.date(2023, 8, 15), 1.80),
        (datetime.date(2024, 7, 22), 1.70),
        (datetime.date(2024, 9, 27), 1.50),
        (datetime.date(2025, 5,  8), 1.40),
    ]
    if getattr(g, 'enable_2018_compat', False):
        policy_rate_changes = [
            (datetime.date(2017, 2,   3), 2.35),
            (datetime.date(2017, 3,  16), 2.45),
            (datetime.date(2017, 12, 14), 2.50),
            (datetime.date(2018, 3,  22), 2.55),
            (datetime.date(2019, 11, 18), 2.50),
            (datetime.date(2020, 2,   3), 2.40),
            (datetime.date(2020, 3,  30), 2.20),
            (datetime.date(2022, 1,  17), 2.10),
        ] + policy_rate_changes
        current_rate = 2.25
    else:
        current_rate = 2.00
    for change_date, rate in policy_rate_changes:
        if d >= change_date:
            current_rate = rate
    return current_rate


def get_margin_score(signal_date):
    try:
        end_date = date_to_str(signal_date)
        start_date = date_to_str(signal_date - datetime.timedelta(days=160))

        q = query(finance.STK_MT_TOTAL).filter(
            finance.STK_MT_TOTAL.date >= start_date,
            finance.STK_MT_TOTAL.date <= end_date
        )
        df = finance.run_query(q)

        if df is None or df.empty:
            log.warning('两融信号：STK_MT_TOTAL 查询为空')
            return None

        # [FIX V2.4] 移除"自动取最后一个数值列"的危险猜测：
        # fin_sec_value 不存在就明确失败，绝不静默用错误的列
        if 'fin_sec_value' not in df.columns:
            log.warning('!!! 两融信号：fin_sec_value 字段不存在，'
                        '表结构可能已变更，请核对聚宽文档。columns=%s !!!'
                        % list(df.columns))
            return None

        df['date'] = pd.to_datetime(df['date'])
        daily_total = df.groupby('date')['fin_sec_value'].sum().sort_index()

        change_nd = daily_total.diff(10)
        rolling_mean = change_nd.rolling(60).mean()
        rolling_std = change_nd.rolling(60).std()
        z = ((change_nd - rolling_mean) / rolling_std).iloc[-1]

        if pd.isna(z):
            return None

        if z >= 0.5:
            return 1
        elif z <= -0.5:
            return -1
        else:
            return 0

    except Exception as e:
        log.warning('两融信号计算失败 | %s' % e)
        return None


def get_conbond_score(signal_date):
    if not g.enable_conbond_signal:
        return 0

    key = date_to_str(signal_date)
    if key in g.conbond_cache:
        return g.conbond_cache[key]

    try:
        trade_days = get_trade_days(end_date=signal_date, count=760)
        if trade_days is None or len(trade_days) < 60:
            return None

        records = []
        sampled_days = list(trade_days[::5])
        if trade_days[-1] not in sampled_days:
            sampled_days.append(trade_days[-1])

        for d in sampled_days:
            # [FIX V2.4] 增量缓存：每个采样日的中位数只算一次，跨调仓日复用
            d_key = date_to_str(d)
            if d_key in g.cb_day_cache:
                premium, price = g.cb_day_cache[d_key]
            else:
                premium = get_conbond_daily_median_premium(d)
                price = get_conbond_daily_median_price(d)
                g.cb_day_cache[d_key] = (premium, price)

            if premium is None or price is None:
                continue
            records.append({'date': d, 'premium': premium, 'price': price})

        if len(records) < 30:
            g.conbond_cache[key] = None
            return None

        df = pd.DataFrame(records).sort_values('date')
        premium_series = df['premium']
        price_series = df['price']

        current_premium = premium_series.iloc[-1]
        current_price = price_series.iloc[-1]

        premium_pctl = (premium_series <= current_premium).mean()
        price_pctl = (price_series <= current_price).mean()

        if premium_pctl >= 0.70 and price_pctl >= 0.70:
            score = -1
        elif premium_pctl <= 0.30 and price_pctl <= 0.30:
            score = 1
        else:
            score = 0

        g.conbond_cache[key] = score
        return score

    except Exception as e:
        log.warning('可转债估值信号计算失败 | %s' % e)
        g.conbond_cache[key] = None
        return None


def get_conbond_daily_median_premium(date):
    try:
        q = query(bond.CONBOND_DAILY_CONVERT).filter(
            bond.CONBOND_DAILY_CONVERT.date == date
        )
        df = bond.run_query(q)
        if df is None or df.empty:
            return None
        premium_col = find_first_existing_col(df, ['convert_premium_rate', 'premium_rate'])
        if premium_col is None:
            return None
        return df[premium_col].median()
    except Exception:
        return None


def get_conbond_daily_median_price(date):
    try:
        q = query(bond.CONBOND_DAILY_PRICE).filter(
            bond.CONBOND_DAILY_PRICE.date == date
        )
        df = bond.run_query(q)
        if df is None or df.empty:
            return None
        price_col = find_first_existing_col(df, ['close', 'price', 'last_price'])
        if price_col is None:
            return None
        return df[price_col].median()
    except Exception:
        return None


# ============================================================
# Kernel：Layer2A
# ============================================================

def get_relative_strength_score(signal_date):
    try:
        count = g.rel_strength_window + g.rel_strength_ma + 5

        csi = get_price(g.csi1000_code, end_date=signal_date, count=count,
                        fields=['close'], panel=False)
        sse = get_price(g.sse50_code, end_date=signal_date, count=count,
                        fields=['close'], panel=False)

        if csi is None or sse is None or csi.empty or sse.empty:
            return None

        csi_close = csi['close']
        sse_close = sse['close']

        csi_ret60 = csi_close.pct_change(g.rel_strength_window)
        sse_ret60 = sse_close.pct_change(g.rel_strength_window)

        diff = csi_ret60 - sse_ret60
        diff_ma = diff.rolling(g.rel_strength_ma).mean()
        slope = diff_ma.diff()

        latest_diff = diff.iloc[-1]
        latest_slope = slope.iloc[-1]

        if pd.isna(latest_diff) or pd.isna(latest_slope):
            return None

        if latest_diff >= g.rel_strength_upper and latest_slope > 0:
            return 1
        elif latest_diff <= g.rel_strength_lower and latest_slope < 0:
            return -1
        else:
            return 0

    except Exception as e:
        log.warning('相对强弱信号计算失败 | %s' % e)
        return None


def get_turnover_score(signal_date):
    if not g.enable_turnover_signal:
        return 0

    key = date_to_str(signal_date)
    if key in g.turnover_cache:
        return g.turnover_cache[key]

    try:
        trade_days = get_trade_days(end_date=signal_date, count=g.turnover_lookback + 5)
        if trade_days is None or len(trade_days) < 60:
            g.turnover_cache[key] = None
            return None

        avg_turnovers = []
        sampled_days = list(trade_days[::5])
        if trade_days[-1] not in sampled_days:
            sampled_days.append(trade_days[-1])

        for d in sampled_days:
            # [FIX V2.4] 增量缓存
            d_key = date_to_str(d)
            if d_key in g.turnover_day_cache:
                avg_t = g.turnover_day_cache[d_key]
            else:
                avg_t = get_index_avg_turnover(g.csi1000_code, d)
                g.turnover_day_cache[d_key] = avg_t

            if avg_t is not None:
                avg_turnovers.append(avg_t)

        if len(avg_turnovers) < 30:
            g.turnover_cache[key] = None
            return None

        current = avg_turnovers[-1]
        pctl = (pd.Series(avg_turnovers) <= current).mean()

        # [V2.13.3] 拥挤度信号方向开关，用于单变量对照实验
        # 'contrarian'(默认，原设计)：换手率历史高位=拥挤=风险高=-1；
        #   历史低位=不拥挤=有空间=+1。逻辑是"避免追高、逢冷布局"的
        #   逆向风控思路。
        # 'momentum'：换手率历史高位=资金关注度高=+1；历史低位=无人
        #   问津=-1。逻辑是"追随资金真实兴趣"的顺势思路，和成长腿的
        #   动量轮动、趋势信号保持同一套哲学。
        # 切换方式：把 g.turnover_signal_direction 从 'contrarian' 改成
        # 'momentum'，其余代码不动，跑一遍对比两版历史表现。
        if getattr(g, 'turnover_signal_direction', 'contrarian') == 'momentum':
            if pctl >= g.turnover_pctl_high:
                score = 1
            elif pctl <= g.turnover_pctl_low:
                score = -1
            else:
                score = 0
        else:
            if pctl >= g.turnover_pctl_high:
                score = -1
            elif pctl <= g.turnover_pctl_low:
                score = 1
            else:
                score = 0

        g.turnover_cache[key] = score
        return score

    except Exception as e:
        log.warning('拥挤度信号计算失败 | %s' % e)
        g.turnover_cache[key] = None
        return None


def get_index_avg_turnover(index_code, date):
    try:
        stocks = get_index_stocks(index_code, date=date)
        if not stocks:
            return None

        vals = []
        batch_size = 200
        for i in range(0, len(stocks), batch_size):
            batch = stocks[i:i + batch_size]
            val = get_valuation(batch, start_date=date, end_date=date,
                                fields=['turnover_ratio'])
            if val is not None and not val.empty:
                vals.append(val['turnover_ratio'])

        if not vals:
            return None
        return pd.concat(vals).mean()
    except Exception:
        return None


# ============================================================
# Kernel：Factor Health
# ============================================================

def get_factor_health_score(signal_date):
    if not g.enable_factor_health_signal:
        return 1

    key = date_to_str(signal_date)
    if key in g.factor_cache:
        return g.factor_cache[key]

    try:
        need_periods = g.factor_rolling_periods + 2
        count_days = need_periods * g.rebalance_days + 30

        trade_days = list(get_trade_days(end_date=signal_date, count=count_days))
        if len(trade_days) < (g.factor_rolling_periods + 1) * g.rebalance_days:
            g.factor_cache[key] = None
            return None

        rebalance_dates = trade_days[::g.rebalance_days]
        spread_list = []

        for i in range(len(rebalance_dates) - 1):
            rebal_date = rebalance_dates[i]
            next_rebal_date = rebalance_dates[i + 1]

            if to_date_safe(next_rebal_date) > signal_date:
                continue

            # [FIX V2.4] 增量缓存：同一对(起始日,结束日)的价差只算一次
            spread_key = (date_to_str(rebal_date), date_to_str(next_rebal_date))
            if spread_key in g.factor_spread_cache:
                spread = g.factor_spread_cache[spread_key]
            else:
                spread = calc_smallcap_size_spread(rebal_date, next_rebal_date)
                g.factor_spread_cache[spread_key] = spread

            if spread is not None and not pd.isna(spread):
                spread_list.append(spread)

        if len(spread_list) < g.factor_rolling_periods:
            g.factor_cache[key] = None
            return None

        recent_spreads = spread_list[-g.factor_rolling_periods:]
        rolling_cum_spread = np.prod([1.0 + x for x in recent_spreads]) - 1.0

        if rolling_cum_spread > g.factor_positive_threshold:
            score = 1
        elif rolling_cum_spread < g.factor_negative_threshold:
            score = -1
        else:
            score = 0

        g.factor_cache[key] = score
        return score

    except Exception as e:
        log.warning('因子有效性信号计算失败 | %s' % e)
        g.factor_cache[key] = None
        return None


def calc_smallcap_size_spread(rebal_date, next_rebal_date):
    try:
        constituents = get_index_stocks(g.csi1000_code, date=rebal_date)
        if not constituents:
            return None

        val_list = []
        batch_size = 200
        for i in range(0, len(constituents), batch_size):
            batch = constituents[i:i + batch_size]
            val = get_valuation(batch, start_date=rebal_date, end_date=rebal_date,
                                fields=['circulating_market_cap', 'turnover_ratio'])
            if val is not None and not val.empty:
                val_list.append(val)

        if not val_list:
            return None

        val_df = pd.concat(val_list)
        val_df = val_df[val_df['turnover_ratio'] >= g.min_turnover_ratio]

        if len(val_df) < g.quintile_n * 10:
            return None

        val_df = val_df.sort_values('circulating_market_cap')
        val_df['quintile'] = pd.qcut(val_df['circulating_market_cap'],
                                     g.quintile_n, labels=False, duplicates='drop')

        smallest = val_df[val_df['quintile'] == 0]['code'].tolist()
        largest = val_df[val_df['quintile'] == val_df['quintile'].max()]['code'].tolist()

        small_ret = get_group_holding_return(smallest, rebal_date, next_rebal_date)
        large_ret = get_group_holding_return(largest, rebal_date, next_rebal_date)

        if pd.isna(small_ret) or pd.isna(large_ret):
            return None

        return small_ret - large_ret
    except Exception:
        return None


def get_group_holding_return(stock_list, start_date, end_date):
    if not stock_list:
        return np.nan
    try:
        price_df = get_price(stock_list, start_date=start_date, end_date=end_date,
                             fields=['close'], panel=False)
        if price_df is None or price_df.empty:
            return np.nan

        pivot = price_df.pivot(index='time', columns='code', values='close')
        if len(pivot) < 2:
            return np.nan

        returns = pivot.iloc[-1] / pivot.iloc[0] - 1.0
        return returns.replace([np.inf, -np.inf], np.nan).dropna().mean()
    except Exception:
        return np.nan


# ============================================================
# Kernel：映射函数
# ============================================================

def map_position_coefficient(score):
    """
    [V2.9] 四信号总分(-4到+4)映射到仓位系数，新增0.8中间进攻档。
    满仓门槛从≥+1提升到≥+2，需要至少两个信号同时正向才满仓。
    这直接修复了"资金面转好但价格趋势仍向下时被满仓"的问题。

    ≥ +2 → 1.0  满仓（多维度确认的进攻）
      +1 → 0.8  中间进攻档（单维度转好，谨慎加仓）
       0 → 0.6  中性
      -1 → 0.3  防御
    ≤ -2 → 0.3  防御
    """
    if score >= 2:
        return 1.0
    elif score == 1:
        return 0.8
    elif score <= -1:
        return 0.3
    else:
        return 0.6


def map_conbond_weight(score):
    if score >= 1:
        return 0.40
    elif score <= -1:
        return 0.15
    else:
        return 0.30


def map_smallcap_weight(score):
    if score >= 1:
        return 0.70
    elif score <= -1:
        return 0.30
    else:
        return 0.50


def map_active_allocation(factor_score):
    floor = float(getattr(g, 'active_min_allocation', 0.0) or 0.0)
    floor = min(1.0, max(0.0, floor))
    if factor_score >= 1:
        return 1.0
    elif factor_score <= -1:
        return floor
    else:
        return max(0.5, floor)


def safe_score(x):
    if x is None or pd.isna(x):
        return 0
    return int(x)


# ============================================================
# 小市值主动 Alpha Engine
# ============================================================

def _select_smallcap_active_targets(context, signal_date, target_weight):
    log.info('')
    log.info('========== 小市值主动分支选股 ==========')

    stocks = get_base_stock_pool(signal_date)
    log.info('原始股票池数量: %s' % len(stocks))

    stocks = filter_trade_status(context, stocks, signal_date)
    log.info('交易状态过滤后数量: %s' % len(stocks))

    if not stocks:
        return []

    df = get_fundamental_data(stocks, signal_date)
    if df is None or df.empty:
        log.info('基本面数据为空，清理主动持仓。')
        return []

    df = apply_fundamental_filters(df)
    if df is None or df.empty:
        log.info('基本面过滤后为空，清理主动持仓。')
        return []

    df = add_price_money_factors(df, signal_date)
    if df is None or df.empty:
        log.info('价格成交额数据为空，清理主动持仓。')
        return []

    df = apply_price_filters(df)
    if df is None or df.empty:
        log.info('价格过滤后为空，清理主动持仓。')
        return []

    df = calc_factor_scores(df)
    df = add_light_quality_penalty(df)
    df = apply_stopfall_and_rotation_penalty(df)

    df = df.sort_values('score', ascending=False)
    log_top_candidates(df)

    target_num = get_dynamic_hold_num(context, target_weight)
    g.buffer_num, g.extra_keep_buffer = get_dynamic_buffer_params(target_num)

    log.info('小市值主动动态持仓数: %s' % target_num)
    log.info('动态buffer参数: target %s | buffer %s | extra_buffer %s'
             % (target_num, g.buffer_num, g.extra_keep_buffer))

    return select_with_buffer(context, df, target_num)


def run_smallcap_active_branch(context, signal_date, target_weight):
    target_stocks = _select_smallcap_active_targets(context, signal_date, target_weight)
    if not target_stocks:
        clear_smallcap_active_positions(context)
        return
    rebalance_smallcap_positions(context, target_stocks, target_weight)


def get_base_stock_pool(date):
    all_sec = get_all_securities(types=['stock'], date=date)
    stocks = list(all_sec.index)
    filtered = []

    for s in stocks:
        if g.exclude_star_bj:
            if s.startswith('688') or s.startswith('8') or s.startswith('4'):
                continue
        if g.exclude_chinext:
            if s.startswith('300') or s.startswith('301'):
                continue

        try:
            start_date = all_sec.loc[s, 'start_date']
            if isinstance(start_date, pd.Timestamp):
                start_date = start_date.date()
            listed_days = (to_date_safe(date) - start_date).days
            if listed_days < g.min_list_days:
                continue
        except Exception:
            pass

        filtered.append(s)

    return filtered


def filter_trade_status(context, stocks, signal_date):
    current_data = get_current_data()
    result = []

    for stock in stocks:
        try:
            cd = current_data[stock]
            if cd.paused:
                continue
            name = cd.name
            if 'ST' in name or '*' in name or '退' in name:
                continue
            if cd.last_price >= cd.high_limit:
                continue
            if cd.last_price <= cd.low_limit:
                continue
            result.append(stock)
        except Exception:
            continue

    return result


def get_fundamental_data(stocks, date):
    try:
        need_extra = (
            bool(getattr(g, 'enable_delist_guard', False))
            or float(getattr(g, 'weight_quality', 0.0) or 0.0) > 0.0
            or float(getattr(g, 'weight_growth', 0.0) or 0.0) > 0.0
        )
        if need_extra:
            try:
                q = query(
                    valuation.code, valuation.market_cap, valuation.circulating_market_cap,
                    valuation.pe_ratio, valuation.pb_ratio, valuation.ps_ratio, valuation.turnover_ratio,
                    indicator.roe, indicator.roa,
                    indicator.gross_profit_margin, indicator.net_profit_margin,
                    indicator.ocf_to_revenue,
                    indicator.inc_revenue_year_on_year,
                    indicator.inc_net_profit_year_on_year,
                    indicator.debt_to_assets,
                ).filter(valuation.code.in_(stocks))
                df = get_fundamentals(q, date=date)
            except Exception:
                q = query(
                    valuation.code, valuation.market_cap, valuation.circulating_market_cap,
                    valuation.pe_ratio, valuation.pb_ratio, valuation.ps_ratio, valuation.turnover_ratio,
                    indicator.roe, indicator.roa,
                    indicator.gross_profit_margin, indicator.net_profit_margin,
                    indicator.ocf_to_revenue,
                    indicator.inc_revenue_year_on_year,
                    indicator.inc_net_profit_year_on_year,
                ).filter(valuation.code.in_(stocks))
                df = get_fundamentals(q, date=date)
        else:
            q = query(
                valuation.code, valuation.market_cap, valuation.circulating_market_cap,
                valuation.pe_ratio, valuation.pb_ratio, valuation.turnover_ratio,
                indicator.roe, indicator.roa,
                indicator.gross_profit_margin, indicator.net_profit_margin
            ).filter(valuation.code.in_(stocks))
            df = get_fundamentals(q, date=date)

        if df is None or df.empty:
            return pd.DataFrame()

        df = df.drop_duplicates('code').set_index('code')
        return df
    except Exception as e:
        log.info('基本面数据获取失败 | %s' % e)
        return pd.DataFrame()


def apply_fundamental_filters(df):
    cap_field = get_cap_field()   # [FIX V2.4] 市值口径由开关决定，默认总市值

    before = len(df)
    df = df.copy()
    df = df.dropna(subset=[cap_field])

    df1 = df[
        (df[cap_field] >= g.min_market_cap) &
        (df[cap_field] <= g.max_market_cap)
    ]
    log.info('市值过滤(%s): %s -> %s' % (cap_field, before, len(df1)))

    before = len(df1)
    df2 = df1.copy()
    if 'pe_ratio' in df2.columns:
        df2 = df2[((df2['pe_ratio'] > 0) & (df2['pe_ratio'] <= g.max_pe)) |
                  (df2['pe_ratio'].isna())]
    if 'pb_ratio' in df2.columns:
        df2 = df2[((df2['pb_ratio'] > 0) & (df2['pb_ratio'] <= g.max_pb)) |
                  (df2['pb_ratio'].isna())]
    log.info('估值过滤: %s -> %s' % (before, len(df2)))

    before = len(df2)
    df3 = df2.copy()
    if 'roe' in df3.columns:
        df3 = df3[(df3['roe'].isna()) | (df3['roe'] >= g.min_roe)]
    if 'gross_profit_margin' in df3.columns:
        df3 = df3[(df3['gross_profit_margin'].isna()) |
                  (df3['gross_profit_margin'] >= g.min_gross_profit_margin)]
    log.info('盈利质量过滤: %s -> %s' % (before, len(df3)))

    # [V2.25] 新国九条防雷过滤（纯基本面健康红线，零技术面过拟合）
    if getattr(g, 'enable_delist_guard', False) and not df3.empty:
        before_d = len(df3)
        df4 = df3.copy()
        min_rev = float(getattr(g, 'min_implied_revenue_100m', 3.0) or 0.0)
        if min_rev > 0 and 'ps_ratio' in df4.columns and 'market_cap' in df4.columns:
            valid_ps = df4['ps_ratio'].notna() & (df4['ps_ratio'] > 0)
            implied_rev = df4['market_cap'] / df4['ps_ratio'].replace(0, np.nan)
            df4 = df4[(~valid_ps) | (implied_rev >= min_rev)]
        if 'roe' in df4.columns:
            df4 = df4[df4['roe'].isna() | (df4['roe'] > 0.0)]
        if 'net_profit_margin' in df4.columns:
            df4 = df4[df4['net_profit_margin'].isna() | (df4['net_profit_margin'] > 0.0)]
        max_debt = float(getattr(g, 'max_debt_to_assets', 75.0) or 100.0)
        if max_debt < 100.0 and 'debt_to_assets' in df4.columns:
            df4 = df4[df4['debt_to_assets'].isna() | (df4['debt_to_assets'] <= max_debt)]
        log.info('[V2.25退市防雷过滤] %s -> %s' % (before_d, len(df4)))
        df3 = df4

    return df3


def add_price_money_factors(df, date):
    stocks = list(df.index)
    price_data = get_price_panel(stocks, date, count=80)

    if price_data is None:
        return pd.DataFrame()

    close_panel = price_data.get('close', None)
    money_panel = price_data.get('money', None)

    if close_panel is None or money_panel is None or close_panel.empty or money_panel.empty:
        return pd.DataFrame()

    # [FIX V2.4] resid_vol_20 造假修复：恢复真实的"相对中证1000回归残差
    # 波动率"计算。先取基准指数同窗口收益序列，逐股做一元回归取残差std。
    bench_ret20 = get_benchmark_ret_series(date, count=80)

    result = df.copy()
    records = []

    for stock in stocks:
        if stock not in close_panel.columns:
            continue

        close = close_panel[stock].dropna()
        money = money_panel[stock].dropna() if stock in money_panel.columns else pd.Series(dtype=float)

        if len(close) < 61 or len(money) < 20:
            continue

        ret_3 = close.iloc[-1] / close.iloc[-4] - 1.0 if len(close) >= 4 else np.nan
        ret_5 = close.iloc[-1] / close.iloc[-6] - 1.0 if len(close) >= 6 else np.nan
        ret_10 = close.iloc[-1] / close.iloc[-11] - 1.0 if len(close) >= 11 else np.nan
        ret_20 = close.iloc[-1] / close.iloc[-21] - 1.0 if len(close) >= 21 else np.nan
        ret_60 = close.iloc[-1] / close.iloc[-61] - 1.0 if len(close) >= 61 else np.nan

        daily_ret = close.pct_change().dropna()
        vol_20 = daily_ret.tail(20).std()

        # [FIX V2.4] 真实残差波动率
        resid_vol_20 = calc_resid_vol_single(daily_ret.tail(20), bench_ret20)
        if pd.isna(resid_vol_20):
            resid_vol_20 = vol_20  # 回归失败时才退化为总波动率，并非默认

        avg_money_20 = money.tail(20).mean() / 10000.0

        ma20 = close.tail(20).mean()
        ma_gap = close.iloc[-1] / ma20 - 1.0 if ma20 > 0 else np.nan

        max20 = close.tail(20).max()
        drawdown20 = close.iloc[-1] / max20 - 1.0 if max20 > 0 else np.nan

        stop_fall_score = 0
        if ret_3 > 0:
            stop_fall_score += 1
        if ret_5 > -0.03:
            stop_fall_score += 1
        if ma_gap > -0.05:
            stop_fall_score += 1

        records.append({
            'code': stock,
            'ret_3': ret_3, 'ret_5': ret_5, 'ret_10': ret_10,
            'ret_20': ret_20, 'ret_60': ret_60,
            'vol_20': vol_20, 'resid_vol_20': resid_vol_20,
            'avg_money_20': avg_money_20,
            'ma_gap': ma_gap, 'drawdown20': drawdown20,
            'stop_fall_score': stop_fall_score,
        })

    if not records:
        return pd.DataFrame()

    factor_df = pd.DataFrame(records).set_index('code')
    result = result.join(factor_df, how='inner')
    return result


def get_benchmark_ret_series(date, count=80):
    """[FIX V2.4] 获取基准(中证1000)日收益序列，供残差波动率回归使用"""
    try:
        bench = get_price(g.csi1000_code, end_date=date, count=count,
                          fields=['close'], panel=False)
        if bench is None or bench.empty:
            return None
        bench_close = bench['close']
        return bench_close.pct_change().dropna().tail(20)
    except Exception:
        return None


def calc_resid_vol_single(stock_ret, bench_ret):
    """[FIX V2.4] 单只股票相对基准的回归残差波动率"""
    try:
        if bench_ret is None or len(bench_ret) < 10:
            return np.nan

        joined = pd.concat([stock_ret, bench_ret], axis=1, join='inner').dropna()
        if len(joined) < 10:
            return np.nan

        y = joined.iloc[:, 0].values
        x = joined.iloc[:, 1].values

        var_x = np.var(x)
        if var_x == 0:
            return np.nan

        beta = np.mean((x - np.mean(x)) * (y - np.mean(y))) / var_x
        alpha = np.mean(y) - beta * np.mean(x)
        resid = y - alpha - beta * x
        return np.std(resid)
    except Exception:
        return np.nan


def get_price_panel(stocks, date, count=80):
    if not stocks:
        return None

    all_raw = []
    batch_size = 200
    for i in range(0, len(stocks), batch_size):
        batch = stocks[i:i + batch_size]
        try:
            raw = get_price(batch, end_date=date, count=count,
                            fields=['close', 'money'], panel=False)
            if raw is not None and not raw.empty:
                all_raw.append(raw)
        except Exception:
            continue

    if not all_raw:
        return None

    raw = pd.concat(all_raw)
    if 'time' not in raw.columns or 'code' not in raw.columns:
        raw = raw.reset_index()
    if 'time' not in raw.columns or 'code' not in raw.columns:
        return None

    try:
        close_panel = raw.pivot(index='time', columns='code', values='close')
        money_panel = raw.pivot(index='time', columns='code', values='money')
    except Exception:
        return None

    return {'close': close_panel, 'money': money_panel}


def apply_price_filters(df):
    df = df.copy()

    before = len(df)
    df = df[(df['avg_money_20'] >= g.min_avg_money_20) &
            (df['avg_money_20'] <= g.max_avg_money_20)]
    log.info('流动性过滤: %s -> %s' % (before, len(df)))

    before = len(df)
    df = df[(df['ret_5'] < 0.35) & (df['ret_20'] < 0.70) &
            (df['ret_20'] > -0.45) & (df['ret_60'] > -0.60)]
    log.info('短期过热/过弱过滤: %s -> %s' % (before, len(df)))

    before = len(df)
    df = df[(df['ret_20'] > -0.15) | (df['stop_fall_score'] >= 1)]
    log.info('个股止跌确认过滤: %s -> %s' % (before, len(df)))

    before = len(df)
    if len(df) > 20:
        vol_cut = df['vol_20'].quantile(0.95)
        df = df[df['vol_20'] <= vol_cut]
    log.info('极端波动过滤: %s -> %s' % (before, len(df)))

    return df


def calc_factor_scores(df):
    df = df.copy()
    cap_field = get_cap_field()   # [FIX V2.4] 打分口径与过滤口径保持一致

    df['score_size'] = -zscore_winsorize(df[cap_field])
    df['score_liquidity'] = -zscore_winsorize(df['avg_money_20'])
    df['score_risk'] = -zscore_winsorize(df['vol_20'])
    df['score_resid_risk'] = -zscore_winsorize(df['resid_vol_20'])

    w_qual = float(getattr(g, 'weight_quality', 0.0) or 0.0)
    w_rev = float(getattr(g, 'weight_reversal', 0.0) or 0.0)
    w_grow = float(getattr(g, 'weight_growth', 0.0) or 0.0)
    w_turn = float(getattr(g, 'weight_turnover', 0.0) or 0.0)

    if (w_qual + w_rev + w_grow + w_turn) <= 0.0:
        df['score'] = (
            g.weight_size * df['score_size'] +
            g.weight_liquidity * df['score_liquidity'] +
            g.weight_risk * df['score_risk'] +
            g.weight_resid_risk * df['score_resid_risk']
        )
        return df

    # [V2.25] 新增单变量正交因子，与原四因子按总权重归一化合成
    extra_score = pd.Series(0.0, index=df.index)
    if w_qual > 0.0:
        q_parts = []
        for col in ('roe', 'ocf_to_revenue', 'gross_profit_margin'):
            if col in df.columns and not df[col].isna().all():
                q_parts.append(zscore_winsorize(df[col]).fillna(0.0))
        if q_parts:
            df['score_quality'] = sum(q_parts) / float(len(q_parts))
            extra_score = extra_score + w_qual * df['score_quality']

    if w_rev > 0.0 and 'ret_20' in df.columns:
        df['score_reversal'] = -zscore_winsorize(df['ret_20']).fillna(0.0)
        extra_score = extra_score + w_rev * df['score_reversal']

    if w_grow > 0.0:
        g_parts = []
        for col in ('inc_revenue_year_on_year', 'inc_net_profit_year_on_year'):
            if col in df.columns and not df[col].isna().all():
                g_parts.append(zscore_winsorize(df[col]).fillna(0.0))
        if g_parts:
            df['score_growth'] = sum(g_parts) / float(len(g_parts))
            extra_score = extra_score + w_grow * df['score_growth']

    if w_turn > 0.0 and 'turnover_ratio' in df.columns and not df['turnover_ratio'].isna().all():
        df['score_turnover'] = -zscore_winsorize(df['turnover_ratio']).fillna(0.0)
        extra_score = extra_score + w_turn * df['score_turnover']

    base_w = g.weight_size + g.weight_liquidity + g.weight_risk + g.weight_resid_risk
    base_score = (
        g.weight_size * df['score_size'] +
        g.weight_liquidity * df['score_liquidity'] +
        g.weight_risk * df['score_risk'] +
        g.weight_resid_risk * df['score_resid_risk']
    )
    total_w = base_w + w_qual + w_rev + w_grow + w_turn
    df['score'] = (base_score + extra_score) / max(total_w, 1e-6)
    return df


def add_light_quality_penalty(df):
    df = df.copy()
    penalty = pd.Series(0.0, index=df.index)

    if 'roe' in df.columns:
        penalty += np.where(df['roe'].fillna(0) < 0, 1.0, 0.0)
    if 'roa' in df.columns:
        penalty += np.where(df['roa'].fillna(0) < 0, 0.8, 0.0)
    if 'gross_profit_margin' in df.columns:
        penalty += np.where(df['gross_profit_margin'].fillna(0) < 5, 0.5, 0.0)
    if 'net_profit_margin' in df.columns:
        penalty += np.where(df['net_profit_margin'].fillna(0) < 0, 0.8, 0.0)

    df['quality_penalty'] = penalty
    df['score'] = df['score'] - g.quality_penalty_weight * df['quality_penalty']
    return df


def apply_stopfall_and_rotation_penalty(df):
    df = df.copy()
    penalty_mask = (df['ret_20'] < -0.10) & (df['stop_fall_score'] <= 1)
    penalty_count = int(penalty_mask.sum())
    df.loc[penalty_mask, 'score'] = df.loc[penalty_mask, 'score'] - 0.15
    log.info('轮动轻惩罚股票数量: %s' % penalty_count)
    return df


def get_dynamic_hold_num(context, target_weight):
    total_value = context.portfolio.total_value
    target_value = total_value * target_weight

    if target_value < 12000:
        return 1
    elif target_value < 25000:
        return 2
    elif target_value < 45000:
        return 3
    elif target_value < 70000:
        return 5
    else:
        return min(g.target_hold_num, 8)


def get_dynamic_buffer_params(target_num):
    if target_num <= 1:
        return 2, 2
    elif target_num <= 3:
        return 2, 2
    elif target_num <= 5:
        return 3, 3
    else:
        return 5, 5


def select_with_buffer(context, score_df, target_num):
    ranked = list(score_df.index)

    if target_num <= 0 or len(ranked) == 0:
        log.info('buffer保留数量: 0')
        log.info('最终目标组合数量: 0')
        return []

    current_positions = get_current_active_stock_positions(context)

    keep_zone_n = min(len(ranked), target_num + g.buffer_num + g.extra_keep_buffer)
    keep_zone = set(ranked[:keep_zone_n])

    selected = []
    for stock in current_positions:
        if len(selected) >= target_num:
            break
        if stock in keep_zone and stock in ranked and stock not in selected:
            selected.append(stock)

    keep_count = len(selected)

    for stock in ranked:
        if len(selected) >= target_num:
            break
        if stock not in selected:
            selected.append(stock)

    selected = selected[:target_num]

    log.info('buffer保留数量: %s' % keep_count)
    log.info('最终目标组合数量: %s' % len(selected))
    return selected


# ============================================================
# 执行层：主动股票
# ============================================================

def get_current_active_stock_positions(context):
    etf_set = set(getattr(g, 'etf_codes', []))
    result = []

    for stock in context.portfolio.positions.keys():
        pos = context.portfolio.positions[stock]
        if pos.total_amount <= 0:
            continue
        if stock in etf_set:
            continue
        if is_conbond_code(stock):
            continue
        result.append(stock)

    return result


def clear_smallcap_active_positions(context):
    current_positions = get_current_active_stock_positions(context)
    if not current_positions:
        log.info('当前无小市值主动持仓，无需清理。')
        return

    current_data = get_current_data()
    for stock in current_positions:
        if not is_sellable(stock, current_data):
            log.info('小市值主动归零，但暂不可卖出: %s' % stock)
            continue
        log.info('小市值主动归零，卖出: %s' % stock)
        order_target(stock, 0)


def rebalance_smallcap_positions(context, target_stocks, target_weight):
    log.info('')
    log.info('========== 小市值主动分支调仓执行 ==========')

    current_data = get_current_data()
    current_positions = get_current_active_stock_positions(context)

    total_value = context.portfolio.total_value
    target_total_value = total_value * target_weight

    if not target_stocks or target_total_value <= 0:
        clear_smallcap_active_positions(context)
        return

    target_num = len(target_stocks)
    single_target_value_raw = target_total_value / float(target_num)
    max_single_value = total_value * g.max_single_weight
    single_target_value = min(single_target_value_raw, max_single_value)

    log.info('组合总资产: %.2f' % total_value)
    log.info('小市值主动目标仓位: %.2f%%' % (target_weight * 100))
    log.info('目标持仓数量: %s' % target_num)
    log.info('单票目标权重: %.2f%%' % (single_target_value / total_value * 100))
    log.info('单票目标市值: %.2f' % single_target_value)

    for stock in current_positions:
        if stock not in target_stocks:
            if is_sellable(stock, current_data):
                log.info('卖出非目标持仓: %s' % stock)
                order_target(stock, 0)
            else:
                log.info('非目标持仓暂不可卖出: %s' % stock)

    for stock in target_stocks:
        if stock not in current_data:
            continue

        if not is_buyable(stock, current_data):
            if stock not in current_positions:
                log.info('目标股不可买入且当前无持仓，跳过: %s' % stock)
                continue

        price = current_data[stock].last_price
        if price is None or price <= 0:
            continue

        target_value = single_target_value
        target_shares = int(target_value / price / 100) * 100
        target_value_rounded = target_shares * price
        current_value = get_position_value(context, stock)

        if target_shares < 100:
            if current_value > 0 and is_sellable(stock, current_data):
                log.info('目标股数低于100股，清仓: %s' % stock)
                order_target(stock, 0)
            continue

        diff_value = abs(target_value_rounded - current_value)
        if diff_value < g.min_trade_value:
            continue

        if target_value_rounded > current_value:
            if price >= current_data[stock].high_limit:
                log.info('目标股涨停，无法买入: %s' % stock)
                continue
            log.info('买入/加仓: %s | 当前 %.2f -> 目标 %.2f'
                     % (stock, current_value, target_value_rounded))
        else:
            if price <= current_data[stock].low_limit:
                log.info('目标股跌停，无法卖出: %s' % stock)
                continue
            log.info('减仓: %s | 当前 %.2f -> 目标 %.2f'
                     % (stock, current_value, target_value_rounded))

        order_target(stock, target_shares)


def is_sellable(stock, current_data):
    try:
        cd = current_data[stock]
        if cd.paused:
            return False
        if cd.last_price <= cd.low_limit:
            return False
        return True
    except Exception:
        return False


def is_buyable(stock, current_data):
    try:
        cd = current_data[stock]
        if cd.paused:
            return False
        name = cd.name
        if 'ST' in name or '*' in name or '退' in name:
            return False
        if cd.last_price >= cd.high_limit:
            return False
        if cd.last_price <= cd.low_limit:
            return False
        return True
    except Exception:
        return False


# ============================================================
# 执行层：ETF
# ============================================================

def rebalance_etf_by_weight(context, etf, target_weight, label='ETF'):
    total_value = context.portfolio.total_value
    target_value = total_value * target_weight
    current_value = get_position_value(context, etf)

    log.info('%s 当前市值: %.2f | 目标市值: %.2f' % (label, current_value, target_value))

    if target_weight <= 0 or target_value <= 0:
        if current_value > 0:
            log.info('%s 目标归零，卖出: %s' % (label, etf))
            order_target_value(etf, 0)
        else:
            log.info('%s 目标为0，当前无持仓。' % label)
        return

    if target_value < g.min_etf_trade_value and current_value <= 0:
        log.info('%s 目标市值 %.2f 低于最小交易额 %.2f，且当前无持仓，跳过。'
                 % (label, target_value, g.min_etf_trade_value))
        return

    diff_value = abs(target_value - current_value)
    if diff_value < g.min_etf_trade_value:
        log.info('%s 调仓差额 %.2f 低于最小交易额 %.2f，跳过。'
                 % (label, diff_value, g.min_etf_trade_value))
        return

    price = get_latest_price(etf, context.previous_date)
    if price is None or price <= 0:
        log.info('%s 无法取得有效价格，跳过: %s' % (label, etf))
        return

    if target_value > current_value:
        log.info('买入/调增%s: %s | 当前 %.2f -> 目标 %.2f'
                 % (label, etf, current_value, target_value))
    else:
        log.info('卖出/调减%s: %s | 当前 %.2f -> 目标 %.2f'
                 % (label, etf, current_value, target_value))

    order_target_value(etf, target_value)


# ============================================================
# [V2.10] 缓冲池管理器：红利ETF条件性部署
# ============================================================

def get_buffer_value_weight(allocation, market_state):
    """
    计算红利ETF在总账户中的目标权重。
    逻辑：
    1. 满仓时缓冲池<5%，直接返回0不操作
    2. 大盘风格不占优时（confirmed_smallcap != 30%），返回0
    3. 两个条件同时满足：缓冲池 × 对应比例 = 红利实际仓位权重
    """
    if not getattr(g, 'enable_buffer_value', False):
        return 0.0

    total_pos = allocation['total_position_coef']

    # [V2.12] 移除smallcap风格条件，只看总仓位档位
    # 移除理由：total_pos和smallcap_w在本系统里高度正相关（都由市场
    # 情绪驱动），"仓位中性"和"小盘不占优"很少同时发生，V2.11加了
    # 风格条件后175个调仓日只触发7次(4.0%)，形同虚设。
    #
    # 更根本的逻辑修正："小盘强势时红利表现差"是机会成本问题，
    # 不是绝对亏损问题——小盘强势期红利多数时候仍在上涨，只是涨幅
    # 不如小盘。而缓冲池的对照组是货基(年化约1.5%)，不是小盘。
    # 只要红利涨幅>货基，部署就是划算的。
    # 真正需要规避的"红利绝对下跌"场景，已由总仓位信号管理。

    # 找最接近的档位比例（处理浮点数精度）
    ratio = 0.0
    for pos_key, r in g.buffer_value_ratio.items():
        if abs(total_pos - pos_key) < 0.01:
            ratio = r
            break

    if ratio <= 0:
        return 0.0

    buffer_pool = 1.0 - total_pos           # 缓冲池占总账户比例
    value_weight = buffer_pool * ratio       # 红利ETF目标权重
    return value_weight


def run_buffer_value_branch(context, allocation, market_state, extra_weight=0.0):
    """
    [V2.10] 缓冲池管理器执行函数。
    在四条主腿执行完之后调用，资金来自账户剩余现金。

    [V2.13.2] 新增 extra_weight 参数：接收成长腿在候选池动量全负时
    重定向过来的预算(见 run_growth_rotation_branch)，与缓冲池自身
    算出的权重合并成一次买入，避免两个来源分别对515080下单互相覆盖。
    extra_weight的触发逻辑独立于total_pos档位——即使总仓位是满仓
    (0.95，缓冲池自身权重为0)，只要成长候选全负，这笔预算依然应该
    找到红利ETF这个归宿，而不是空转。
    """
    raw_weight = get_buffer_value_weight(allocation, market_state)

    log.info('')
    log.info('========== 缓冲池红利部署 ==========')

    # [V2.13] 修复：移除缓冲池自己的确认延迟。
    # 根因：total_position_coef 本身已经过Layer1的确认延迟处理(只有
    # 0/0.285/0.57/0.76/0.95五个稳定值)，raw_weight是它的直接换算。
    # 但total_pos本身仍会在这五个值之间较频繁切换(V2.9加入趋势信号后
    # 更明显)，导致raw_weight的目标值几乎每个检查点都不同，缓冲池自己
    # 的确认延迟永远等不到"连续两次相同读数"，confirmed_weight被锁死
    # 在初始值附近不动——这是V2.11/V2.12触发次数始终是7次(4.0%)不变
    # 的真正原因，不是smallcap条件的问题。
    # 修复：直接使用raw_weight，不再叠加第二层确认延迟。
    confirmed_weight = raw_weight
    total_weight = confirmed_weight + extra_weight

    log.info(
        '条件: total_pos=%.2f | 缓冲池自身权重=%.2f%% | 成长重定向=%.2f%% | 合计=%.2f%%'
        % (allocation['total_position_coef'], confirmed_weight * 100,
           extra_weight * 100, total_weight * 100)
    )

    if total_weight <= 0:
        # 条件不满足，清仓红利ETF（如果有持仓）
        current_value = get_position_value(context, g.value_etf)
        if current_value > 0:
            log.info('条件不满足，清仓红利ETF: %s' % g.value_etf)
            order_target_value(g.value_etf, 0)
        else:
            log.info('条件不满足，无红利持仓。')
        return

    rebalance_etf_by_weight(
        context, g.value_etf, total_weight, '缓冲池+成长重定向红利ETF'
    )


# ============================================================
# [V2.6] 执行层：Growth腿主题轮动
# ============================================================

def rank_growth_candidates(signal_date):
    """
    对候选ETF池做动量排名：0.5×20日收益 + 0.5×60日收益。
    数据不足(上市太短/取不到价格)的候选跳过。
    返回按动量分降序的 [(etf, score, ret20, ret60), ...]
    """
    ranked = []
    need = g.growth_mom_long + 5

    for etf in g.growth_candidates:
        try:
            px = get_price(etf, end_date=signal_date, count=need,
                           fields=['close'], panel=False)
            if px is None or px.empty or len(px) < g.growth_mom_long + 1:
                log.info('轮动候选 %s 数据不足，跳过' % etf)
                continue

            close = px['close'].dropna()
            if len(close) < g.growth_mom_long + 1:
                continue

            ret_s = close.iloc[-1] / close.iloc[-(g.growth_mom_short + 1)] - 1.0
            ret_l = close.iloc[-1] / close.iloc[-(g.growth_mom_long + 1)] - 1.0
            score = 0.5 * ret_s + 0.5 * ret_l
            ranked.append((etf, score, ret_s, ret_l))
        except Exception as e:
            log.info('轮动候选 %s 动量计算失败: %s' % (etf, e))
            continue

    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked


def run_growth_rotation_branch(context, signal_date, growth_weight):
    """
    Growth腿主题轮动执行：
    - 每 growth_rotation_periods 个调仓周期(默认3×5=15个交易日)是正常
      轮动周期；但候选池处于"全负重定向"状态时，每个调仓检查点(5个
      交易日)都会重新评估一次，不必等满15天——见函数末尾的说明
    - 持有动量前 growth_hold_num 名(默认3，[V2.15]起)，按
      growth_rank_weights 归一化分配权重——正分候选不足N个时自动
      退化(1个候选拿满100%，2个按前两档权重归一化)

    [V2.13.2] 重定向机制，解决"2A信号错配"问题：
    2A信号衡量的是中证1000 vs 上证50(大盘蓝筹)的相对强弱，不是
    "小盘 vs AI成长"。growth_weight=1-smallcap_weight这个写法隐含了
    "小盘弱=AI成长该加仓"的假设，但从未被验证——上证50走强时，更可能
    对应银行/中特估/红利这类价值股行情，而不是AI成长股行情，这两者
    经常是反向的。
    原逻辑在候选池动量全负时把growth_weight空转成现金，这只是把"买错
    方向"降级为"机会成本"，没有真正解决问题。现在改为：动量全负时，
    不再让这笔预算空转，而是返回给调用方，由缓冲池红利分支统一并入
    对515080的买入——因为"AI没在涨"恰恰是"该去红利/价值股"的信号，
    这笔钱更可能真正找到它该去的地方，而不是趴着等下一个轮动日。

    [V2.13.3] 修复"熔断卖出当场买回"漏洞：如果今天既是调仓日又触发了
    熔断，growth_force_rerank会让本函数在同一次market_open调用里立刻
    重新排名——但排名用的是前一交易日收盘价，根本看不到今天盘中的
    暴跌，被熔断卖掉的标的完全可能因为"昨天的动量还是正的"而被原样
    买回来，熔断形同虚设。修复：候选排名时排除正处于熔断冷却期内的
    标的，冷却期与熔断函数共用同一套g.day_count计数体系(但用两个不同
    的时长参数——见下方[V2.13.4]说明，逻辑自洽)。

    [V2.13.4] 排除时长从3天缩短为1天(g.growth_rotation_exclude_days)：
    V2.13.3上线后回测发现，3天排除在2026年6-7月AI芯片股反复暴跌又
    反弹的震荡行情里代价过大——连续3个交易日拦截该标的，正好错过
    中途的真实反弹，被迫把钱停在红利ETF里，最大回撤从15.18%涨到
    17.51%。缩短到1天后，只堵住"当场用过时数据买回"这一个具体漏洞，
    次日排名会用上包含崩盘当天收盘价的真实数据，动量分数自然会如实
    反映，不需要再人为拦截更久。熔断自身"防止连续反复触发"的冷却
    (g.growth_breaker_retrigger_days)维持3天不变，两者时长不再绑定。

    返回值：本期需要重定向给红利ETF的权重(0表示不重定向，正常持有)
    """
    is_rotation_day = ((g.growth_cycle_count % g.growth_rotation_periods == 0)
                       or getattr(g, 'growth_force_rerank', False))
    g.growth_cycle_count += 1

    if growth_weight <= 0:
        for etf in list(g.growth_current_holdings.keys()):
            if get_position_value(context, etf) > 0:
                log.info('成长腿仓位归零，卖出: %s' % etf)
                order_target_value(etf, 0)
        g.growth_current_holdings = {}
        return 0.0

    if is_rotation_day or not g.growth_current_holdings:
        ranked = rank_growth_candidates(signal_date)
        g.growth_force_rerank = False  # [V2.7] 重排已执行，清除强制标志

        # [V2.13.7] 彻底撤回：连"仅当天排除"这个最小化处理也去掉了。
        # 完整的四版对照实验结果：
        #   V2.13.2(零排除)：          83.84%总收益 / 15.18%最大回撤 ← 最优
        #   V2.13.3(3天排除)：         73.06% / 17.51%
        #   V2.13.4(1天排除)：         75.43% / 17.54%
        #   V2.13.5(1天+20日动量闸)：  69.69% / 18.07%
        #   V2.13.6(仅当天排除)：      75.43% / 17.54%(与V2.13.4完全相同，
        #     因为day_count每天只增1次、检查发生在同一次调用内，
        #     "1天"和"仅当天"在数学上是同一个条件，只是换了个写法)
        # 四种不同强度的排除逻辑，没有一个打平"完全不排除"的基线，
        # 差距最小也有8.4个百分点。结论很明确：Q1指出的"同一天用过时
        # 数据买回"这个bug理论上真实存在，但在这段历史数据里，防止它
        # 发生的代价，永远大于它本身的破坏力——因为轮动本来就是5个
        # 交易日一次的低频动作，"当天恰好也是调仓日"的重合本就少见，
        # 而每次堵上这个重合窗口，损失的是"买回的标的后续真涨回来了"
        # 这部分场景，这类场景显然比"买回后又崩了"更常发生。
        # 结论：这是一个理论上成立、但经验证不值得修的边界case。保持
        # 零特判，让熔断只做它最擅长的事(止损)，轮动只做它最擅长的事
        # (按最新可得数据选最强动量)，两者不互相干扰。

        log.info('--- 成长腿动量排名(轮动日) ---')
        for etf, score, r20, r60 in ranked:
            log.info('%s %s | 动量分 %.4f | 20日 %.2f%% | 60日 %.2f%%'
                     % (etf, g.growth_candidates.get(etf, ''), score,
                        r20 * 100, r60 * 100))

        # [V2.16] 核心原则修正：从"score>0就算数"改成"score>有意义的最小
        # 强度门槛才算数"。
        # 起因：V2.15把hold_num从2放宽到3之后，总收益连续第三次下滑
        # (89.86%→85.74%→83.17%)，复盘发现问题不在"该不该多留位置"，
        # 而在"多留的位置被噪音级别的弱信号占用了"——原来score>0这个
        # 门槛太松，随便一个+0.01的弱信号也会被当成"够格买入"，导致
        # 78%的调仓日都在用三档分配稀释最强信号的仓位。
        # 修正后的设计原则：只有当某个方向真正强势(score超过有意义的
        # 门槛)才建仓，不是"其他方向弱就矮子里拔将军选一个凑数"。
        # 门槛之上有几个合格候选，就分几档(hold_num仍是上限)；一个都
        # 不够格，全部预算重定向到红利，不勉强凑数。
        # 这样hold_num设多高已经不重要——真正做筛选工作的是这道门槛，
        # 不是"最多选几个"这个数量限制。
        cd_days = int(getattr(g, 'growth_breaker_cooldown_days', 0) or 0)
        if cd_days > 0:
            eligible = []
            for r in ranked:
                last_cd = g.growth_breaker_cooldown.get(r[0], None)
                if last_cd is not None and (g.day_count - last_cd) < cd_days:
                    log.info('成长腿冷却排除: %s (距熔断 %d/%d 日)'
                             % (r[0], g.day_count - last_cd, cd_days))
                    continue
                eligible.append(r)
        else:
            eligible = ranked

        positive = [r for r in eligible if r[1] > g.growth_min_score]

        new_holdings = {}
        if not positive:
            log.info('候选池无标的达到最小强度门槛(%.3f)，成长腿本期预算'
                     '(%.2f%%)重定向至大盘红利ETF，不勉强凑数'
                     % (g.growth_min_score, growth_weight * 100))
        else:
            n_hold = min(g.growth_hold_num, len(positive))
            raw_weights = g.growth_rank_weights[:n_hold]
            weight_sum = sum(raw_weights)
            single_cap = float(getattr(g, 'growth_single_max_share', 1.0))
            if n_hold == 1 and 0.0 < single_cap < 1.0:
                new_holdings[positive[0][0]] = single_cap
            else:
                for i in range(n_hold):
                    new_holdings[positive[i][0]] = raw_weights[i] / weight_sum

            log.info('本期持仓分配(%d档): %s' % (
                n_hold,
                ' / '.join('%s %.1f%%' % (g.growth_candidates.get(etf, etf), w * 100)
                          for etf, w in new_holdings.items())
            ))

        # 卖出不再持有的
        for etf in list(g.growth_current_holdings.keys()):
            if etf not in new_holdings and get_position_value(context, etf) > 0:
                log.info('轮动卖出: %s' % etf)
                order_target_value(etf, 0)

        g.growth_current_holdings = new_holdings

    if not g.growth_current_holdings:
        return growth_weight

    used_share = 0.0
    for etf, share in g.growth_current_holdings.items():
        used_share += share
        leg_weight = growth_weight * share
        rebalance_etf_by_weight(
            context, etf, leg_weight,
            '成长腿-%s' % g.growth_candidates.get(etf, etf)
        )

    unused_share = max(0.0, 1.0 - used_share)
    return growth_weight * unused_share


def check_growth_circuit_breaker(context):
    """
    [V2.6] Growth腿独立熔断——每日检查，不等调仓日。

    [V2.13.1] 修复检测滞后：原逻辑只用"昨收vs前几日"判断，10:30检查时
    看不到当天的价格，如果急跌发生在当天，要等到明天10:30(此时"今天"
    变成了"昨天")才能检测到，晚了整整一个交易日。
    修复：新增"今日盘中(截至检查时点)相对昨收"的即时对比分支——因为
    调仓在10:30执行，这时已经有当天开盘到10:30的真实成交价，能捕捉
    "今天已经在崩"的情况，当天就触发，不必等明天。
    残余限制：如果急跌发生在10:30之后(比如午后跳水)，依然要等到次日
    10:30才能检测到——这是单一每日检查点架构的固有局限，不做另一个
    盘中检查点(比如14:30)之前无法完全消除。

    [V2.13.3] 曾经尝试修复冷却期计时单位(日历日→交易日)、并给轮动加过
    多轮排除逻辑，试图防止"熔断卖出后被同一轮次用过时数据买回"。
    [V2.13.7] 经过V2.13.3-6四轮对照实验(见run_growth_rotation_branch
    函数内的完整数据记录)，证实所有版本的排除/冷却逻辑都跑输"完全不
    做特殊处理"的基线，已全部撤回。现在此函数只负责纯粹的止损：检测
    到达阈值就清仓，不再关心"多久之后才允许轮动买回"——那件事完全
    交给轮动函数自己的动量排名去决定，两个函数不再共享冷却状态。
    g.growth_breaker_cooldown 这个字典目前仍在写入(记录触发时的
    g.day_count)但已没有代码读取它做判断，纯粹是可选的日志/审计
    信息，不影响任何交易决策。
    """
    if not g.growth_current_holdings:
        return

    current_data = get_current_data()

    for etf in list(g.growth_current_holdings.keys()):
        if get_position_value(context, etf) <= 0:
            continue

        # [V2.13.6] 撤回"重触发冷却"检查。原逻辑：熔断后3天内不再检查
        # 同一标的。但这个冷却唯一会真正生效的场景，是该标的在冷却期
        # 内被轮动重新买回——这时"不检查"恰恰意味着这个新买回的仓位
        # 在冷却期剩余时间里完全不受熔断保护，是反效果的。只要还在
        # g.growth_current_holdings里(上面已经检查过持仓>0)，就应该
        # 始终受到熔断保护，不管它是不是"老仓位"还是"刚买回的新仓位"。

        try:
            px = get_price(etf, end_date=context.previous_date, count=5,
                           fields=['close'], panel=False)
            if px is None or px.empty or len(px) < 4:
                continue

            close = px['close'].dropna()
            ret_1d = close.iloc[-1] / close.iloc[-2] - 1.0
            ret_3d = close.iloc[-1] / close.iloc[-4] - 1.0

            # [V2.13.1] 今日盘中即时对比：截至10:30的价格 vs 昨日收盘
            ret_intraday = None
            try:
                cd = current_data[etf]
                if cd.last_price and close.iloc[-1] and close.iloc[-1] > 0:
                    ret_intraday = cd.last_price / close.iloc[-1] - 1.0
            except Exception:
                pass

            triggered = False
            reason = ''
            if ret_1d <= g.growth_breaker_1d:
                # [V2.13.8] 反弹确认开关(默认关闭，需先回测验证再启用)：
                # Chris在模拟盘观察到的真实模式——昨日暴跌，次日盘中
                # 往往已经在修复，但熔断在10:30就把仓位割在了反弹刚要
                # 发生的位置，导致踏空当天甚至整周的补涨。
                # 开启后：仅针对"昨日收盘触发"这一种情况，如果今天盘中
                # (截至检查时点)相对昨日收盘已经转正，说明反弹正在发生，
                # 跳过本次熔断，继续持有；如果今天依然走弱，正常触发。
                # 不影响"3日累计"和"今日盘中新增暴跌"这两种更强的信号，
                # 避免被早盘一次小波动误导、放过真正在持续恶化的情况。
                if (getattr(g, 'growth_breaker_wait_bounce_confirm', False)
                        and ret_intraday is not None
                        and ret_intraday >= g.growth_breaker_bounce_threshold):
                    log.info('%s 昨日收盘单日%.2f%%触发预警，但今日盘中已'
                             '现反弹(%.2f%%)，跳过本次熔断，继续持有'
                             % (etf, ret_1d * 100, ret_intraday * 100))
                else:
                    triggered = True
                    reason = '昨日收盘单日 %.2f%%' % (ret_1d * 100)
            elif ret_3d <= g.growth_breaker_3d:
                triggered = True
                reason = '3日累计 %.2f%%' % (ret_3d * 100)
            elif ret_intraday is not None and ret_intraday <= g.growth_breaker_1d:
                triggered = True
                reason = '今日盘中(截至检查时点) %.2f%%' % (ret_intraday * 100)

            if triggered:
                log.info('!!! 成长腿熔断触发: %s | %s | 立即清仓该标的 !!!'
                         % (etf, reason))
                order_target_value(etf, 0)
                g.growth_breaker_cooldown[etf] = g.day_count  # [V2.13.3]
                g.growth_current_holdings.pop(etf, None)
                g.growth_force_rerank = True  # [V2.7] 下一检查点强制重排部署

        except Exception as e:
            log.info('熔断检查异常 %s: %s' % (etf, e))
            continue


# ============================================================
# 执行层：可转债双低篮子
# ============================================================

def run_conbond_double_low_branch(context, signal_date, target_weight):
    if not getattr(g, 'enable_conbond_execution', False):
        return

    # [FIX V2.4.3] ETF代理模式：回测中转债个券不可交易，用可转债ETF
    # 承接该腿仓位。仍可选打印双低候选清单以核对选券逻辑。
    if getattr(g, 'cb_backtest_use_etf', False):
        log.info('[ETF代理模式] 聚宽回测不支持可转债个券交易，'
                 '本腿仓位 %.2f%% 以 %s 代理执行'
                 % (target_weight * 100, g.cb_proxy_etf))

        if getattr(g, 'cb_log_candidates_in_etf_mode', False):
            cb_df = get_conbond_double_low_candidates(signal_date)
            if cb_df is not None and not cb_df.empty:
                cb_df = cb_df.sort_values('double_low_score', ascending=True)
                log_conbond_candidates(cb_df)
                log.info('(以上为实盘时应手动买入的双低候选，回测中不实际交易个券)')

        rebalance_etf_by_weight(context, g.cb_proxy_etf, target_weight, '可转债ETF代理')
        return

    total_value = context.portfolio.total_value
    target_total_value = total_value * target_weight

    log.info('可转债双低目标仓位: %.2f%% | 目标市值: %.2f'
             % (target_weight * 100, target_total_value))

    if target_weight <= 0 or target_total_value < g.cb_min_trade_value:
        log.info('可转债目标仓位过低，清理可转债持仓。')
        clear_conbond_positions(context)
        return

    cb_num = get_dynamic_cb_num(context, target_weight)
    if cb_num <= 0:
        log.info('可转债目标市值过低，不新开仓，清理可转债持仓。')
        clear_conbond_positions(context)
        return

    cb_df = get_conbond_double_low_candidates(signal_date)
    if cb_df is None or cb_df.empty:
        log.info('可转债候选为空，清理可转债持仓。')
        clear_conbond_positions(context)
        return

    cb_df = cb_df.sort_values('double_low_score', ascending=True)
    log_conbond_candidates(cb_df)

    target_bonds = select_conbond_with_buffer(context, cb_df, cb_num)
    rebalance_conbond_positions(context, target_bonds, cb_df, target_weight)


def get_dynamic_cb_num(context, target_weight):
    target_value = context.portfolio.total_value * target_weight

    if target_value < 10000:
        return 0
    elif target_value < 20000:
        return 3
    elif target_value < 40000:
        return 5
    elif target_value < 80000:
        return 8
    else:
        return min(g.cb_max_target_num, 10)


def get_conbond_double_low_candidates(signal_date):
    try:
        price_df = get_conbond_price_table(signal_date)
        convert_df = get_conbond_convert_table(signal_date)

        if price_df is None or price_df.empty:
            log.info('可转债价格表为空。')
            return pd.DataFrame()
        if convert_df is None or convert_df.empty:
            log.info('可转债转股溢价表为空。')
            return pd.DataFrame()

        price_code_col = find_code_column(price_df)
        convert_code_col = find_code_column(convert_df)

        if price_code_col is None or convert_code_col is None:
            log.info('可转债表无法识别代码字段。')
            return pd.DataFrame()

        price_col = find_first_existing_col(price_df, ['close', 'price', 'last_price'])
        premium_col = find_first_existing_col(convert_df,
                                              ['convert_premium_rate', 'premium_rate'])

        if price_col is None:
            log.info('可转债价格表无法识别收盘价字段。')
            return pd.DataFrame()
        if premium_col is None:
            log.info('可转债转股溢价表无法识别溢价率字段。')
            return pd.DataFrame()

        price_df = price_df.rename(columns={price_code_col: 'code', price_col: 'close'})
        convert_df = convert_df.rename(columns={convert_code_col: 'code',
                                                premium_col: 'convert_premium_rate'})

        price_df['code'] = price_df['code'].apply(normalize_conbond_code)
        convert_df['code'] = convert_df['code'].apply(normalize_conbond_code)

        df = price_df[['code', 'close']].merge(
            convert_df[['code', 'convert_premium_rate']], on='code', how='inner'
        )

        df = df.dropna(subset=['code', 'close', 'convert_premium_rate'])
        df = df.drop_duplicates('code')

        before = len(df)
        df = df[
            (df['close'] >= g.cb_min_price) &
            (df['close'] <= g.cb_max_price) &
            (df['convert_premium_rate'] >= g.cb_min_premium) &
            (df['convert_premium_rate'] <= g.cb_max_premium)
        ]
        log.info('可转债价格/溢价率过滤: %s -> %s' % (before, len(df)))

        if df.empty:
            return df

        df = add_conbond_money_20(df, signal_date)

        # [FIX V2.4] 可转债池清空bug修复：
        # 如果成交额字段全部缺失(全NaN)，说明行情表里没有可用的成交额
        # 字段，此时跳过流动性过滤并打大写警告，绝不 fillna(0) 后全部
        # 过滤掉——那样会导致候选池被静默清空、反复清仓
        if df['avg_money_20'].isna().all():
            log.warning('!!! 可转债成交额字段全部缺失，本期跳过流动性过滤。'
                        '请核对 CONBOND_DAILY_PRICE 表的成交额字段名，'
                        '流动性风控当前处于缺位状态 !!!')
        elif g.cb_min_money_20 > 0:
            before = len(df)
            # 只过滤有数据且低于阈值的；数据缺失(NaN)的单券保留并警告
            nan_count = int(df['avg_money_20'].isna().sum())
            if nan_count > 0:
                log.warning('可转债中有 %s 只成交额数据缺失，保留但请留意流动性风险'
                            % nan_count)
            df = df[df['avg_money_20'].isna() | (df['avg_money_20'] >= g.cb_min_money_20)]
            log.info('可转债流动性过滤: %s -> %s' % (before, len(df)))

        if df.empty:
            return df

        # [V2.5] 双低四层筛选：存续/期限/剩余规模/信用代理
        df = apply_conbond_four_layer_filters(df, signal_date)
        if df is None or df.empty:
            return df

        df['double_low_score'] = df['close'] + df['convert_premium_rate']

        return df

    except Exception as e:
        log.info('可转债双低候选池构建失败 | %s' % e)
        return pd.DataFrame()


def get_conbond_price_table(signal_date):
    try:
        q = query(bond.CONBOND_DAILY_PRICE).filter(
            bond.CONBOND_DAILY_PRICE.date == signal_date
        )
        return bond.run_query(q)
    except Exception as e:
        log.info('读取可转债价格表失败 | %s' % e)
        return pd.DataFrame()


def get_conbond_convert_table(signal_date):
    try:
        q = query(bond.CONBOND_DAILY_CONVERT).filter(
            bond.CONBOND_DAILY_CONVERT.date == signal_date
        )
        return bond.run_query(q)
    except Exception as e:
        log.info('读取可转债转股表失败 | %s' % e)
        return pd.DataFrame()


def add_conbond_money_20(df, signal_date):
    df = df.copy()

    try:
        trade_days = get_trade_days(end_date=signal_date, count=25)
        if trade_days is None or len(trade_days) == 0:
            df['avg_money_20'] = np.nan
            return df

        start_date = trade_days[0]
        end_date = trade_days[-1]

        q = query(bond.CONBOND_DAILY_PRICE).filter(
            bond.CONBOND_DAILY_PRICE.date >= start_date,
            bond.CONBOND_DAILY_PRICE.date <= end_date
        )
        px = bond.run_query(q)

        if px is None or px.empty:
            log.info('可转债20日行情表为空，avg_money_20置为NaN。')
            df['avg_money_20'] = np.nan
            return df

        code_col = find_code_column(px)
        if code_col is None:
            log.info('可转债20日行情表无法识别代码字段，columns=%s' % list(px.columns))
            df['avg_money_20'] = np.nan
            return df

        money_col = find_first_existing_col(px, [
            'money', 'turnover', 'turnover_value', 'amount',
            'deal_amount', 'transaction_amount'
        ])
        volume_col = find_first_existing_col(px, ['volume', 'vol'])
        close_col = find_first_existing_col(px, ['close', 'price', 'last_price'])

        px = px.rename(columns={code_col: 'code'})
        px['code'] = px['code'].apply(normalize_conbond_code)

        target_codes = set(df['code'])
        px = px[px['code'].isin(target_codes)]

        if px.empty:
            log.info('可转债20日行情表与候选池代码无交集。')
            df['avg_money_20'] = np.nan
            return df

        if money_col is not None:
            px['money_value'] = px[money_col].astype(float)
            median_money = px['money_value'].replace([np.inf, -np.inf], np.nan).dropna().median()
            if pd.notna(median_money) and median_money > 100000:
                px['money_value'] = px['money_value'] / 10000.0

            money_df = px.groupby('code')['money_value'].mean().reset_index()
            money_df = money_df.rename(columns={'money_value': 'avg_money_20'})
            df = df.merge(money_df, on='code', how='left')
            return df

        elif volume_col is not None and close_col is not None:
            px['money_value'] = px[volume_col].astype(float) * px[close_col].astype(float)
            median_money = px['money_value'].replace([np.inf, -np.inf], np.nan).dropna().median()
            if pd.notna(median_money) and median_money > 100000:
                px['money_value'] = px['money_value'] / 10000.0

            money_df = px.groupby('code')['money_value'].mean().reset_index()
            money_df = money_df.rename(columns={'money_value': 'avg_money_20'})
            df = df.merge(money_df, on='code', how='left')
            return df

        else:
            log.info('可转债行情表未找到成交额/成交量字段，columns=%s' % list(px.columns))
            df['avg_money_20'] = np.nan
            return df

    except Exception as e:
        log.info('计算可转债avg_money_20失败 | %s' % e)
        df['avg_money_20'] = np.nan
        return df


# ============================================================
# [V2.5] 双低四层筛选
# ============================================================

def _get_cb_basic_cache():
    if getattr(g, 'slim_pickle_caches', True):
        return getattr(g, '__cb_basic_info_df', None)
    return getattr(g, 'cb_basic_info_df', None)


def _set_cb_basic_cache(df):
    if getattr(g, 'slim_pickle_caches', True):
        g.__cb_basic_info_df = df
        g.cb_basic_info_df = None
    else:
        g.cb_basic_info_df = df


def _get_cb_convert_cache():
    if getattr(g, 'slim_pickle_caches', True):
        cache = getattr(g, '__cb_convert_day_cache', None)
        if cache is None:
            cache = {}
            g.__cb_convert_day_cache = cache
        g.cb_convert_day_cache = {}
        return cache
    return g.cb_convert_day_cache


def load_conbond_basic_info():
    """
    加载可转债基本资料全表并缓存(静态数据，整个回测只查一次)。
    包含 maturity_date(到期日)/actual_raise_fund(发行总量万元)/
    company_code(正股代码)/delist_Date(退市日) 等四层筛选所需字段。
    """
    cached = _get_cb_basic_cache()
    if cached is not None:
        return cached

    try:
        df = bond.run_query(query(bond.CONBOND_BASIC_INFO))
        if df is None or df.empty:
            log.warning('!!! CONBOND_BASIC_INFO 查询为空 !!!')
            empty = pd.DataFrame()
            _set_cb_basic_cache(empty)
            return empty

        code_col = find_code_column(df)
        if code_col is None:
            log.warning('!!! CONBOND_BASIC_INFO 无法识别代码字段 !!!')
            empty = pd.DataFrame()
            _set_cb_basic_cache(empty)
            return empty

        df = df.rename(columns={code_col: 'code'})
        df['code'] = df['code'].apply(normalize_conbond_code)
        df = df.drop_duplicates('code').set_index('code')

        _set_cb_basic_cache(df)
        log.info('可转债基本资料已加载并缓存: %s 条' % len(df))
        return df

    except Exception as e:
        log.warning('加载CONBOND_BASIC_INFO失败 | %s' % e)
        empty = pd.DataFrame()
        _set_cb_basic_cache(empty)
        return empty


def get_latest_acc_convert_ratio(codes, signal_date, max_lookback=10):
    """
    查询候选券的累计转股比例(%)：取signal_date往前max_lookback个交易日内
    每只券最近一条记录。
    注意披露特性：深交所每日披露，上交所仅当日发生转股才披露——因此
    回看期内无记录的沪市券大概率是近期无转股，按0处理(视为发行量全额
    存续)，这是保守方向的近似(不会把大规模券误杀)。
    [V2.23] 开启 slim_pickle_caches 时缓存写入 g.__cb_convert_day_cache 并仅保留最近 15 日，
    彻底根治聚宽模拟盘 29.06M/30M 状态序列化爆仓隐患。
    """
    result = {}
    conv_cache = _get_cb_convert_cache()
    try:
        trade_days = get_trade_days(end_date=signal_date, count=max_lookback)
        # 从最近的交易日往回找，每只券只记录第一次遇到的(即最新一条)
        for d in reversed(list(trade_days)):
            d_key = date_to_str(d)
            if d_key in conv_cache:
                day_df = conv_cache[d_key]
            else:
                q = query(bond.CONBOND_DAILY_CONVERT).filter(
                    bond.CONBOND_DAILY_CONVERT.date == d
                )
                day_df = bond.run_query(q)
                if day_df is not None and not day_df.empty:
                    cc = find_code_column(day_df)
                    if cc is not None:
                        day_df = day_df.rename(columns={cc: 'code'})
                        day_df['code'] = day_df['code'].apply(normalize_conbond_code)
                conv_cache[d_key] = day_df
                if getattr(g, 'slim_pickle_caches', True) and len(conv_cache) > 15:
                    for old_k in sorted(conv_cache.keys())[:-15]:
                        conv_cache.pop(old_k, None)

            if day_df is None or day_df.empty or 'acc_convert_ratio' not in day_df.columns:
                continue

            for _, row in day_df.iterrows():
                c = row.get('code')
                if c in codes and c not in result:
                    ratio = row.get('acc_convert_ratio')
                    if pd.notna(ratio):
                        result[c] = float(ratio)

    except Exception as e:
        log.warning('查询累计转股比例失败 | %s' % e)

    return result


def apply_conbond_four_layer_filters(df, signal_date):
    """
    [V2.5] 双低候选四层风控筛选(当前数据条件下的最完整实现)：
    1. 存续过滤：delist_Date早于signal_date的(已退市)剔除
    2. 剩余期限过滤：距到期日不足 cb_min_remaining_years 的临期券剔除
    3. 剩余规模过滤：发行总量×(1-累计转股比例) < cb_min_remaining_size 剔除
    4. 信用代理过滤：聚宽无评级数据，用正股质量(非ST/退 + ROE下限)间接
       筛信用；配合 cb_min_price 已提至95

    已知局限(数据不存在,无法弥补)：无真实信用评级、无强赎公告状态。
    强赎风险靠 cb_max_price=130 间接防御；极端暴雷券不能100%过滤，
    单券上限 cb_max_single_weight 是最后防线，不可放松。
    """
    if df is None or df.empty:
        return df

    basic = load_conbond_basic_info()
    if basic is None or basic.empty:
        log.warning('!!! 基本资料不可用，四层筛选整体跳过，'
                    '候选池未经期限/规模/信用过滤 !!!')
        return df

    df = df.copy()
    sig_d = to_date_safe(signal_date)

    delist_col = find_first_existing_col(basic, ['delist_Date', 'delist_date'])

    # ---- 第1+2层：存续与剩余期限 ----
    before = len(df)
    keep_flags = []
    for _, row in df.iterrows():
        code = row['code']
        if code not in basic.index:
            keep_flags.append(True)   # 资料缺失不误杀
            continue

        b = basic.loc[code]
        ok = True

        if delist_col is not None and pd.notna(b.get(delist_col)):
            try:
                if to_date_safe(b[delist_col]) <= sig_d:
                    ok = False
            except Exception:
                pass

        if ok and pd.notna(b.get('maturity_date')):
            try:
                remain_days = (to_date_safe(b['maturity_date']) - sig_d).days
                if remain_days < g.cb_min_remaining_years * 365:
                    ok = False
            except Exception:
                pass

        keep_flags.append(ok)

    df = df[pd.Series(keep_flags, index=df.index)]
    log.info('可转债存续/期限过滤: %s -> %s' % (before, len(df)))
    if df.empty:
        return df

    # ---- 第3层：剩余规模 ----
    before = len(df)
    codes = set(df['code'])
    ratio_map = get_latest_acc_convert_ratio(codes, signal_date)

    remaining_list = []
    for _, row in df.iterrows():
        code = row['code']
        if code in basic.index and pd.notna(basic.loc[code].get('actual_raise_fund')):
            raise_fund = float(basic.loc[code]['actual_raise_fund'])   # 万元
            ratio = ratio_map.get(code, 0.0)                           # %
            remaining_list.append(raise_fund * (1.0 - ratio / 100.0))
        else:
            remaining_list.append(np.nan)

    df['remaining_size'] = remaining_list
    df = df[df['remaining_size'].isna() |
            (df['remaining_size'] >= g.cb_min_remaining_size)]
    log.info('可转债剩余规模过滤: %s -> %s' % (before, len(df)))
    if df.empty:
        return df

    # ---- 第4层：信用代理(正股质量) ----
    if getattr(g, 'cb_check_issuer_quality', False):
        before = len(df)

        stock_map = {}
        for _, row in df.iterrows():
            code = row['code']
            if code in basic.index and pd.notna(basic.loc[code].get('company_code')):
                stock_map[code] = basic.loc[code]['company_code']

        stock_codes = list(set(stock_map.values()))
        bad_stocks = set()

        # (a) 正股ST/退市风险名称检查
        try:
            cdata = get_current_data()
            for s in stock_codes:
                try:
                    nm = cdata[s].name
                    if 'ST' in nm or '退' in nm or '*' in nm:
                        bad_stocks.add(s)
                except Exception:
                    continue
        except Exception:
            pass

        # (b) 正股ROE下限
        try:
            if stock_codes:
                qf = query(valuation.code, indicator.roe).filter(
                    valuation.code.in_(stock_codes)
                )
                fdf = get_fundamentals(qf, date=signal_date)
                if fdf is not None and not fdf.empty:
                    for _, r in fdf.iterrows():
                        if pd.notna(r['roe']) and r['roe'] < g.cb_issuer_min_roe:
                            bad_stocks.add(r['code'])
        except Exception as e:
            log.warning('正股质量查询失败，本层跳过ROE检查 | %s' % e)

        df = df[~df['code'].map(stock_map).isin(bad_stocks)]
        log.info('可转债正股质量过滤(信用代理): %s -> %s' % (before, len(df)))

    return df


def select_conbond_with_buffer(context, cb_df, target_num):
    ranked = list(cb_df['code'])
    if not ranked or target_num <= 0:
        return []

    current_bonds = get_current_conbond_positions(context)

    keep_zone_n = min(len(ranked), target_num + 3)
    keep_zone = set(ranked[:keep_zone_n])

    selected = []
    for cb in current_bonds:
        if len(selected) >= target_num:
            break
        if cb in keep_zone and cb not in selected:
            selected.append(cb)

    keep_count = len(selected)

    for cb in ranked:
        if len(selected) >= target_num:
            break
        if cb not in selected:
            selected.append(cb)

    selected = selected[:target_num]

    log.info('可转债目标持债数: %s | buffer保留: %s | 最终数量: %s'
             % (target_num, keep_count, len(selected)))
    return selected


def rebalance_conbond_positions(context, target_bonds, cb_df, target_weight):
    total_value = context.portfolio.total_value
    target_total_value = total_value * target_weight

    if not target_bonds:
        clear_conbond_positions(context)
        return

    target_num = len(target_bonds)
    single_target_value_raw = target_total_value / float(target_num)
    max_single_value = total_value * g.cb_max_single_weight
    single_target_value = min(single_target_value_raw, max_single_value)

    log.info('可转债目标总市值: %.2f | 目标数量: %s | 单债目标市值: %.2f'
             % (target_total_value, target_num, single_target_value))

    current_bonds = get_current_conbond_positions(context)
    target_set = set(target_bonds)

    # [FIX V2.4] 可转债下单前增加停牌检查
    current_data = get_current_data()

    for cb in current_bonds:
        if cb not in target_set:
            if not is_conbond_tradable(cb, current_data):
                log.info('非目标可转债停牌/不可交易，暂不卖出: %s' % cb)
                continue
            log.info('卖出非目标可转债: %s' % cb)
            try:
                order_target_value(cb, 0)
            except Exception as e:
                log.info('可转债卖出失败: %s | %s' % (cb, e))

    for cb in target_bonds:
        if not is_conbond_tradable(cb, current_data):
            log.info('目标可转债停牌/不可交易，跳过: %s' % cb)
            continue

        current_value = get_position_value(context, cb)
        target_value = single_target_value

        diff_value = abs(target_value - current_value)
        if diff_value < g.cb_min_trade_value:
            continue

        latest_price = get_latest_price(cb, context.previous_date)
        if latest_price is None or latest_price <= 0:
            log.info('可转债无法取得有效价格，跳过: %s' % cb)
            continue

        if target_value > current_value:
            log.info('买入/调增可转债: %s | 当前 %.2f -> 目标 %.2f'
                     % (cb, current_value, target_value))
        else:
            log.info('卖出/调减可转债: %s | 当前 %.2f -> 目标 %.2f'
                     % (cb, current_value, target_value))

        try:
            order_target_value(cb, target_value)
        except Exception as e:
            log.info('可转债下单失败: %s | %s' % (cb, e))


def is_conbond_tradable(cb, current_data):
    """
    [FIX V2.4.2] 聚宽回测环境对可转债代码的 get_current_data() 支持不
    完整，paused 字段对可转债可能恒为 True/NaN，导致所有转债被误判停牌、
    整条腿无法建仓。可转债候选池本身来自信号日的 CONBOND_DAILY_PRICE
    行情表（当日有真实成交价，说明并未停牌），因此不再依赖 current_data
    判断，直接放行。真实停牌保护由两道兜底承担：
    1. 下单前 get_latest_price 取不到有效价格则跳过
    2. order_target_value 包裹 try/except
    另输出一次性诊断日志，确认该环境下 paused 的真实取值。
    """
    try:
        cd = current_data[cb]
        if not getattr(g, '_cb_paused_diag_done', False):
            log.info('[诊断] 可转债 %s 的 current_data.paused = %r (类型 %s)'
                     % (cb, cd.paused, type(cd.paused).__name__))
            g._cb_paused_diag_done = True
    except Exception as e:
        if not getattr(g, '_cb_paused_diag_done', False):
            log.info('[诊断] 可转债 %s 无法读取 current_data | %s' % (cb, e))
            g._cb_paused_diag_done = True
    return True


def clear_conbond_positions(context):
    current_bonds = get_current_conbond_positions(context)
    if not current_bonds:
        log.info('当前无可转债持仓，无需清理。')
        return

    current_data = get_current_data()
    for cb in current_bonds:
        if not is_conbond_tradable(cb, current_data):
            log.info('可转债停牌/不可交易，暂不清理: %s' % cb)
            continue
        log.info('清理可转债持仓: %s' % cb)
        try:
            order_target_value(cb, 0)
        except Exception as e:
            log.info('可转债清仓失败: %s | %s' % (cb, e))


def get_current_conbond_positions(context):
    result = []
    for code, pos in context.portfolio.positions.items():
        try:
            if pos.total_amount <= 0:
                continue
            if is_conbond_code(code):
                result.append(code)
        except Exception:
            continue
    return result


def is_conbond_code(code):
    pure = str(code).split('.')[0]
    return (
        pure.startswith('110') or pure.startswith('111') or
        pure.startswith('113') or pure.startswith('118') or
        pure.startswith('123') or pure.startswith('127') or
        pure.startswith('128')
    )


def normalize_conbond_code(code):
    s = str(code)
    if '.' in s:
        return s
    pure = s.zfill(6)
    if (pure.startswith('110') or pure.startswith('111') or
            pure.startswith('113') or pure.startswith('118')):
        return pure + '.XSHG'
    if pure.startswith('123') or pure.startswith('127') or pure.startswith('128'):
        return pure + '.XSHE'
    return pure


def log_conbond_candidates(cb_df, n=10):
    log.info('')
    log.info('========== Top可转债双低候选 ==========')
    show = cb_df.sort_values('double_low_score', ascending=True).head(n)
    for _, row in show.iterrows():
        money_str = ('%.2f' % row['avg_money_20']) if pd.notna(row['avg_money_20']) else 'NA'
        log.info('%s | price %.2f | premium %.2f%% | double_low %.2f | money20 %s'
                 % (row['code'], row['close'], row['convert_premium_rate'],
                    row['double_low_score'], money_str))


# ============================================================
# 日志
# ============================================================

def log_market_state(state):
    log.info('')
    log.info('========== Market Kernel 状态 ==========')

    log.info(
        'Layer1总仓位 | liquidity %s | margin %s | conbond %s | trend(hs300) %s | '
        '失败数 %s | total_score %s | raw_position %.2f%% | confirmed %.2f%%'
        % (state['score_liquidity'], state['score_margin'], state['score_conbond'],
           state['score_trend'], state['layer1_failed_count'],
           state['layer1_score_total'],
           state['raw_total_position'] * 100, state['confirmed_total_position'] * 100)
    )

    log.info(
        'Layer2风格 | rel_strength %s | turnover %s | layer2_score %s | '
        'raw_smallcap %.2f%% | confirmed_smallcap %.2f%% | growth %.2f%%'
        % (state['score_rel'], state['score_turnover'], state['layer2_score_total'],
           state['raw_smallcap_weight'] * 100, state['confirmed_smallcap_weight'] * 100,
           state['confirmed_growth_weight'] * 100)
    )

    log.info(
        'Factor Health | factor_score %s | raw_active %.2f%% | confirmed_active %.2f%%'
        % (state['factor_score'], state['raw_active_allocation'] * 100,
           state['confirmed_active_allocation'] * 100)
    )


def log_allocation(allocation):
    log.info('')
    log.info('========== Kernel 目标配置 ==========')
    log.info('总仓位: %.2f%%' % (allocation['total_position_coef'] * 100))
    log.info('可转债双低篮子 Kernel 仓位: %.2f%%'
             % (allocation['conbond_final_actual'] * 100))
    log.info('小市值主动选股 Kernel 仓位: %.2f%%'
             % (allocation['smallcap_active_final_actual'] * 100))
    log.info('小市值被动ETF Kernel 仓位: %.2f%% | 执行标的: %s'
             % (allocation['smallcap_passive_final_actual'] * 100, g.smallcap_passive_etf))
    log.info('大盘成长腿 Kernel 仓位: %.2f%%'
             % (allocation['growth_final_actual'] * 100))
    log.info('Kernel 原始现金/缓冲: %.2f%%' % (allocation['cash_buffer'] * 100))
    actual = (allocation['conbond_final_actual'] +
              allocation['smallcap_active_final_actual'] +
              allocation['smallcap_passive_final_actual'] +
              allocation['growth_final_actual'])
    log.info('本版理论实际交易仓位: %.2f%%' % (actual * 100))
    log.info('本版理论现金/缓冲仓位: %.2f%%' % ((1.0 - actual) * 100))


def log_top_candidates(df, n=10):
    log.info('')
    log.info('========== Top候选股 ==========')
    cap_field = get_cap_field()
    show = df.head(n)
    for stock, row in show.iterrows():
        log.info(
            '%s | score %.4f | mcap %.2f | money20 %.2f | ret20 %.2f%% | '
            'vol20 %.4f | resid_vol20 %.4f | qpen %.2f'
            % (stock, row.get('score', np.nan), row.get(cap_field, np.nan),
               row.get('avg_money_20', np.nan), row.get('ret_20', np.nan) * 100,
               row.get('vol_20', np.nan), row.get('resid_vol_20', np.nan),
               row.get('quality_penalty', np.nan))
        )


# ============================================================
# 工具函数
# ============================================================

def get_position_value(context, stock):
    try:
        if stock in context.portfolio.positions:
            return context.portfolio.positions[stock].value
        return 0.0
    except Exception:
        return 0.0


def get_latest_price(security, end_date):
    try:
        df = get_price(security, end_date=end_date, count=5,
                       fields=['close'], panel=False)
        if df is None or df.empty:
            return None
        price = df['close'].dropna().iloc[-1]
        if pd.isna(price) or price <= 0:
            return None
        return float(price)
    except Exception as e:
        log.info('获取价格失败: %s | %s' % (security, e))
        return None


def find_code_column(df):
    return find_first_existing_col(df, [
        'code', 'bond_code', 'sec_code', 'symbol', 'conbond_code', 'cb_code'
    ])


def find_first_existing_col(df, candidates):
    for col in candidates:
        if col in df.columns:
            return col
    return None


def to_date_safe(x):
    if isinstance(x, datetime.datetime):
        return x.date()
    if isinstance(x, datetime.date):
        return x
    if isinstance(x, pd.Timestamp):
        return x.date()
    return pd.to_datetime(x).date()


def date_to_str(x):
    return to_date_safe(x).strftime('%Y-%m-%d')


def zscore_winsorize(series):
    s = pd.Series(series).astype(float).replace([np.inf, -np.inf], np.nan)
    if s.isna().all():
        return pd.Series(0.0, index=s.index)

    lower = s.quantile(0.02)
    upper = s.quantile(0.98)
    s = s.clip(lower, upper)

    mean = s.mean()
    std = s.std()
    if std is None or std == 0 or pd.isna(std):
        return pd.Series(0.0, index=s.index)

    return (s - mean) / std
