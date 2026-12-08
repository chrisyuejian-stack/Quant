# -*- coding: utf-8 -*-
"""
策略名:   <名称>
版本:     v0.1
作者:     <人/AI> | 日期: <YYYY-MM-DD>
逻辑:     <一句话核心逻辑>
调仓:     <每日/每周第N个交易日/每月> <时间>
股票池:   <如 中证1000成分股，剔除ST/停牌/次新>
参数:     见 initialize 参数区
"""
from jqdata import *

# ========== 平台自描述元数据（可选，聚宽云端运行完全兼容，亦可放同名 <stem>.meta.json）==========
__QUANT_META__ = {
    'name': '<策略显示名称>',
    'category': 'asset_allocation',  # asset_allocation | factor_selection | timing_overlay
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
    'params': [
        {'key': 'stock_num', 'label': '持仓数量', 'type': 'int', 'default': 10},
        {'key': 'min_list_days', 'label': '次新剔除天数', 'type': 'int', 'default': 250},
    ],
    # 可选：自定义子腿归因（也可在 initialize 中设置 g.asset_groups = {...}；不声明则自动按单标的或大类资产归类）
    # 'asset_groups': {
    #     '权益腿': ['510300.XSHG', '512100.XSHG'],
    #     '固收·商品': ['511380.XSHG', '518880.XSHG'],
    # },
}


# ========== 初始化 ==========
def initialize(context):
    # ---- 参数区（所有可调参数都放在这里，GUI params_override 会自动在 initialize 后覆盖 g.<key>）----
    g.stock_num = 10          # 持仓数量
    g.index = '000852.XSHG'   # 股票池指数
    g.min_list_days = 250     # 剔除上市不满N天的次新股
    # g.asset_groups = {'核心权益': ['510300.XSHG'], '防守固收': ['511380.XSHG']}  # 可选子腿声明

    # ---- 环境设置 ----
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    set_order_cost(OrderCost(open_tax=0, close_tax=0.0005,
                             open_commission=0.00025, close_commission=0.00025,
                             close_today_commission=0, min_commission=5), type='stock')
    set_slippage(PriceRelatedSlippage(0.002))
    log.set_level('order', 'error')

    register_schedules()


def process_initialize(context):
    # 不能 pickle 的对象放这里，变量名用 g.__ 开头
    pass


def after_code_changed(context):
    # 修改模拟盘代码后：重新注册定时任务，补充新增参数
    unschedule_all()
    register_schedules()


def register_schedules():
    run_weekly(rebalance, 1, time='9:35', reference_security='000300.XSHG')


# ========== 主逻辑 ==========
def rebalance(context):
    targets = select_stocks(context)
    cd = get_current_data()

    # 先卖
    for s in list(context.portfolio.positions.keys()):
        if s not in targets and can_sell(s, cd, context):
            if order_target_value(s, 0) is None:
                log.warn('[rebalance] 卖出失败 | code=%s' % s)

    # 后买
    to_buy = [s for s in targets
              if s not in context.portfolio.positions and can_buy(s, cd)]
    slots = g.stock_num - len(context.portfolio.positions)
    if slots <= 0 or not to_buy:
        return
    cash_each = context.portfolio.available_cash / slots
    for s in to_buy[:slots]:
        if order_target_value(s, cash_each) is None:
            log.warn('[rebalance] 买入失败 | code=%s' % s)

    record(pos_num=len(context.portfolio.positions),
           cash_ratio=context.portfolio.available_cash / context.portfolio.total_value)


def select_stocks(context):
    stocks = get_index_stocks(g.index)  # 回测中默认取当天的成分股
    stocks = filter_basic(stocks, context)
    # TODO: 排序 / 打分逻辑（只使用 previous_date 及更早的数据）
    return stocks[:g.stock_num]


# ========== 工具函数 ==========
def filter_basic(stocks, context):
    cd = get_current_data()
    d0 = context.previous_date
    out = []
    for s in stocks:
        c = cd[s]
        if c.paused or c.is_st or 'ST' in c.name or '退' in c.name:
            continue
        if (d0 - get_security_info(s).start_date).days < g.min_list_days:
            continue
        out.append(s)
    return out


def can_buy(s, cd):
    c = cd[s]
    return (not c.paused) and c.last_price < c.high_limit


def can_sell(s, cd, context):
    c = cd[s]
    return (not c.paused) and c.last_price > c.low_limit \
        and context.portfolio.positions[s].closeable_amount > 0
