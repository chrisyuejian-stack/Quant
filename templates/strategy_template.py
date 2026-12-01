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


# ========== 初始化 ==========
def initialize(context):
    # ---- 参数区（所有可调参数都放在这里）----
    g.stock_num = 10          # 持仓数量
    g.index = '000852.XSHG'   # 股票池指数
    g.min_list_days = 250     # 剔除上市不满N天的次新股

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
