# -*- coding: utf-8 -*-
"""
同波动率 / 可投资极简静态基准对照策略（Benchmark Static Allocation v1）

经济学假设（响应 GPT PR #99 独立审计建议 #3 & #7.2）：
  - 用满仓股票的沪深 300 衡量低波动多资产配置（如 TriLeg V1.1）的“熊市超额”，
    容易把债券/黄金/短融的静态低波 Beta 误判为策略预测 Alpha。
  - 本策略构造 4 组零参数优化、零趋势择时、零 HRP/拥挤度、仅按固定周期（默认半年）
    机械再平衡的可投资 ETF 静态对照基准，与 TriLeg V1.1 在完全相同的资金、费率、
    100 股整手规则与 2017–2025 窗口下同台对打，用于证真或证伪三腿动态结构的真实 Alpha：
      1) `same_vol_45_25_20_10`：45% 短融/货基 + 25% 国债 + 20% 全球股(10%沪深300+5%红利+5%纳指) + 10% 黄金（近似 V1.1 的 ~4.5% 波动与大类结构）
      2) `permanent_25x4`：经典哈利·布朗永久组合（25% 权益 + 25% 国债 + 25% 黄金 + 25% 短融/货基）
      3) `allweather_static`：经典桥水近似静态全天候（30% 权益 + 40% 利率/信用债 + 15% 黄金 + 7.5% 商品 + 7.5% 短融）
      4) `classic_60_40`：经典股债 60/40（40% A股+20%纳指 / 30% 国债+10% 短融）

严格无未来函数设计：
  - 仅依赖固定静态权重表与当日开盘可交易状态 `get_current_data()`，不读取任何未来行情或动态选股信号；
  - 新上市 ETF 自动按优先级回退至同类已上市替代标的（如 `511360` 上市前回退 `511880`，`511260` 上市前回退 `511010`）。
"""
import builtins as _builtins
import numpy as np

try:
    from jqdata import *  # noqa: F401,F403
except ImportError:
    pass

sum = _builtins.sum
min = _builtins.min
max = _builtins.max
abs = _builtins.abs
round = _builtins.round


__QUANT_META__ = {
    'name': 'Static Investable Benchmarks v1 (GPT Audit #1)',
    'category': 'factory_benchmark',
    'description': '同风险可投资静态 ETF 基准（0 趋势 / 0 HRP / 固定再平衡），用于剥离静态 Beta 与真实动态 Alpha',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

# 每个槽位按优先级给出场内 ETF 列表：早期未上市时自动平滑回退到同类已上市 ETF
STATIC_PRESETS = {
    'same_vol_45_25_20_10': [
        (0.45, ['511360.XSHG', '511880.XSHG']),  # 短融 / 银华日利
        (0.25, ['511260.XSHG', '511010.XSHG']),  # 10Y / 5Y 国债
        (0.10, ['510300.XSHG']),                 # 沪深300
        (0.05, ['510880.XSHG', '515080.XSHG']),  # 红利
        (0.05, ['513100.XSHG', '513500.XSHG']),  # 纳指 / 标普
        (0.10, ['518880.XSHG']),                 # 黄金
    ],
    'permanent_25x4': [
        (0.25, ['511360.XSHG', '511880.XSHG']),
        (0.25, ['511260.XSHG', '511010.XSHG']),
        (0.25, ['518880.XSHG']),
        (0.15, ['510300.XSHG', '515080.XSHG']),
        (0.10, ['513100.XSHG', '513500.XSHG']),
    ],
    'allweather_static': [
        (0.15, ['510300.XSHG']),
        (0.075, ['510880.XSHG', '515080.XSHG']),
        (0.075, ['513100.XSHG', '513500.XSHG']),
        (0.28, ['511260.XSHG', '511010.XSHG']),
        (0.12, ['511220.XSHG', '511010.XSHG']),
        (0.15, ['518880.XSHG']),
        (0.075, ['159985.XSHE', '518880.XSHG']),
        (0.075, ['511360.XSHG', '511880.XSHG']),
    ],
    'classic_60_40': [
        (0.30, ['510300.XSHG']),
        (0.10, ['510880.XSHG', '515080.XSHG']),
        (0.20, ['513100.XSHG', '513500.XSHG']),
        (0.30, ['511260.XSHG', '511010.XSHG']),
        (0.10, ['511360.XSHG', '511880.XSHG']),
    ],
}

SHIELD_SET = {'511360.XSHG', '511880.XSHG'}


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    try:
        log.set_level('order', 'error')
    except Exception:
        pass

    g.preset = 'same_vol_45_25_20_10'
    g.rebal_every_months = 6   # 默认每 6 个月固定再平衡（纯买入持有+定期复位）
    g.cost_stress_mult = 1.0
    g._month_tick = 0

    _apply_cost_settings()
    run_monthly(on_monthly, monthday=1, time='open')


def process_initialize(context):
    _apply_cost_settings()


def _apply_cost_settings():
    mult = float(getattr(g, 'cost_stress_mult', 1.0))
    set_slippage(PriceRelatedSlippage(0.001 * mult))
    set_order_cost(
        OrderCost(
            open_tax=0,
            close_tax=0,
            open_commission=0.0001 * mult,
            close_commission=0.0001 * mult,
            close_today_commission=0,
            min_commission=0.0,
        ),
        type='fund',
    )


def _is_tradable(cur, code):
    try:
        d = cur[code]
        if d.paused:
            return False
        px = float(d.last_price)
        return np.isfinite(px) and px > 0
    except Exception:
        return False


def _resolve_targets(cur, preset_name):
    slots = STATIC_PRESETS.get(preset_name, STATIC_PRESETS['same_vol_45_25_20_10'])
    tgt = {}
    for w, cands in slots:
        picked = None
        for c in cands:
            if _is_tradable(cur, c):
                picked = c
                break
        if picked is not None:
            tgt[picked] = tgt.get(picked, 0.0) + float(w)
    tot = sum(tgt.values())
    if tot > 0.985:
        sc = 0.985 / tot
        tgt = {k: v * sc for k, v in tgt.items()}
    return tgt


def on_monthly(context):
    freq = max(1, int(getattr(g, 'rebal_every_months', 6)))
    tick = int(getattr(g, '_month_tick', 0))
    g._month_tick = tick + 1
    if tick % freq != 0:
        return

    cur = get_current_data()
    preset_name = str(getattr(g, 'preset', 'same_vol_45_25_20_10'))
    targets = _resolve_targets(cur, preset_name)
    total_val = float(context.portfolio.total_value)
    if total_val <= 0 or not targets:
        return

    min_diff = max(1000.0, total_val * 0.01)
    cur_vals = {
        c: float(pos.value)
        for c, pos in context.portfolio.positions.items()
        if pos.total_amount > 0
    }
    all_codes = set(cur_vals.keys()) | set(targets.keys())
    sells = []
    buys = []
    for c in all_codes:
        tv = total_val * float(targets.get(c, 0.0))
        cv = cur_vals.get(c, 0.0)
        if tv < 500.0 and cv > 0.0:
            sells.append((c, 0.0, cv))
        elif cv - tv >= min_diff:
            sells.append((c, tv, cv - tv))
        elif tv - cv >= min_diff:
            buys.append((c, tv, tv - cv))

    # 先卖 T+0 护盾释放现金，再卖其他减仓项，最后买入
    sells.sort(key=lambda x: (0 if x[0] in SHIELD_SET else 1, -x[2]))
    for c, tv, _ in sells:
        if not _is_tradable(cur, c):
            continue
        if tv <= 0.0:
            order_target_value(c, 0.0)
        else:
            px = float(cur[c].last_price)
            pos = context.portfolio.positions.get(c)
            cv = float(pos.value) if pos is not None else 0.0
            cur_amt = int(pos.total_amount) if pos is not None else 0
            if cur_amt >= 100 and (cv - tv) >= px * 100.0:
                order_target_value(c, tv)

    buys.sort(key=lambda x: (1 if x[0] in SHIELD_SET else 0, -x[2]))
    for c, tv, _ in buys:
        if not _is_tradable(cur, c):
            continue
        px = float(cur[c].last_price)
        avail = float(context.portfolio.available_cash)
        pos = context.portfolio.positions.get(c)
        cv = float(pos.value) if pos is not None else 0.0
        delta = tv * 0.995 - cv
        buy_val = min(delta, avail * 0.988)
        if delta >= min_diff and avail > 1000.0 and buy_val >= px * 100.15:
            order_target_value(c, cv + buy_val)
