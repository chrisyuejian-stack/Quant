# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track C: 行业与风格 ETF 系统轮动重构 v2（高原/双倍摩擦/宏观控波版）
==================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 1 已证实 18 行业 ETF 上的 60 日夏普动量（`c1_sector_sharpe2`, 年化 +17.64%, Sharpe 0.930）
  与低拥挤动量（`c3_sector_lowcrowd2`, 年化 +16.89%, Sharpe 0.905）在探索期（2017–2022）与
  验证期（2023–2025）双政体均显著有效，而高频 R² 轮动与纯粹宽基轮动被证伪。
  v2 检验三大稳健性与升级假设：
    1. ±20% 动量与均线窗口高原扰动（48d / 60d / 72d）及 2x 滑点佣金压力测试（cost_stress_mult=2.0）；
    2. 严控单腿波动率（`vol_scale_target=0.14`）+ 沪深300 MA120 系统性熊市半仓盾牌（当大盘低于
       MA120 时风险暴露封顶 50%，余量切入短融 `511360`），检验能否将 -27.5% 最大回撤砍半至 -14% 以内、
       将独立 Sharpe 推升至 1.15+ 并实现与 `BENCHMARK_V2` 正向拼装增厚（+ΔSharpe）。

严格防未来函数设计：
  - 所有行情与成交量均通过 `attribute_history(..., df=True)` 严格取 T-1 截断数据；
  - 大盘趋势过滤均线严格基于沪深300 T-1 收盘序列。
"""
import builtins as _builtins
import numpy as np
import pandas as pd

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
    'name': 'Track C: 行业 ETF 夏普动量轮动 v2',
    'category': 'factory_track_c',
    'description': '行业ETF风险调整动量 v2：支持lookback±20%扰动、2x成本压力、严格控波与沪深300 MA120熊市半仓短融盾牌',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

SECTOR_POOL = [
    '512800.XSHG',  # 银行
    '159928.XSHE',  # 消费
    '512480.XSHG',  # 半导体
    '159995.XSHE',  # 芯片
    '515880.XSHG',  # 通信
    '159992.XSHE',  # 创新药
    '512010.XSHG',  # 医药
    '512170.XSHG',  # 医疗
    '512660.XSHG',  # 军工
    '515790.XSHG',  # 光伏
    '515030.XSHG',  # 新能车
    '512400.XSHG',  # 有色金属
    '515220.XSHG',  # 煤炭
    '159611.XSHE',  # 电力
    '512880.XSHG',  # 证券
    '512980.XSHG',  # 传媒
    '512690.XSHG',  # 酒
    '512200.XSHG',  # 房地产
    '510880.XSHG',  # 红利
]

SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.rot_mode = 'sharpe_mom'    # 'sharpe_mom' | 'lowcrowd_mom'
    g.lookback_win = 60          # 动量与波动率窗口（支持 48 / 60 / 72 ±20% 扰动）
    g.top_k = 2
    g.rebalance_weeks = 2
    g.abs_ma_window = 60
    g.vol_scale_target = 0.22    # 单腿目标波动率上限
    g.mkt_ma_window = 0          # >0 (如 120) 启用沪深300 MA120 熊市防御盾牌
    g.mkt_bear_cap = 0.50        # 熊市总权益上限，余量切短融 511360
    g.cost_stress_mult = 1.0     # 摩擦乘数（2.0=双倍滑点与佣金压力）
    g._week_tick = 0

    g.asset_groups = {
        '行业轮动': list(SECTOR_POOL),
        '短债现金': SHIELD_CANDIDATES,
    }

    _apply_cost_settings()
    run_weekly(on_weekly, weekday=1, time='open')


def process_initialize(context):
    _apply_cost_settings()


def _apply_cost_settings():
    mult = max(0.1, float(getattr(g, 'cost_stress_mult', 1.0)))
    set_slippage(PriceRelatedSlippage(0.001 * mult), type='fund')
    set_order_cost(
        OrderCost(
            open_tax=0,
            close_tax=0,
            open_commission=0.0001 * mult,
            close_commission=0.0001 * mult,
            min_commission=0.1 * mult,
        ),
        type='fund',
    )


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def on_weekly(context):
    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
    if (g._week_tick - 1) % every_n != 0:
        return

    mode = str(getattr(g, 'rot_mode', 'sharpe_mom')).lower()
    lb = max(20, int(getattr(g, 'lookback_win', 60)))
    ma_win = max(20, int(getattr(g, 'abs_ma_window', 60)))
    top_k = max(1, int(getattr(g, 'top_k', 2)))
    need_bars = max(lb + 10, ma_win + 10, 75)
    cur = get_current_data()

    rows = []
    for c in SECTOR_POOL:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, need_bars, '1d', ['close', 'volume'], skip_paused=True, df=True)
        if df is None or len(df) < max(lb + 2, ma_win + 2):
            continue
        closes = df['close'].dropna().astype(float)
        vols = df['volume'].dropna().astype(float)
        if len(closes) < max(lb + 2, ma_win + 2) or closes.iloc[-1] <= 0:
            continue
        rets = closes.pct_change().dropna()
        vol_lb = max(float(rets.iloc[-lb:].std() * np.sqrt(252.0)), 0.05)
        vol_20 = max(float(rets.iloc[-20:].std() * np.sqrt(252.0)), 0.05)
        ret_lb = float(closes.iloc[-1] / closes.iloc[-1 - lb] - 1.0)
        ma_val = float(closes.iloc[-ma_win:].mean())
        above_ma = bool(closes.iloc[-1] > ma_val)

        v20 = float(vols.iloc[-20:].mean()) if len(vols) >= 20 else 1.0
        v60 = float(vols.iloc[-lb:].mean()) if len(vols) >= lb else 1.0
        vol_surge = (v20 / v60) if v60 > 0 else 1.0

        rows.append({
            'code': c,
            'sharpe_lb': ret_lb / vol_lb,
            'vol_20': vol_20,
            'vol_surge': vol_surge,
            'above_ma': above_ma,
        })

    if not rows:
        return
    fdf = pd.DataFrame(rows).set_index('code')

    if mode == 'lowcrowd_mom':
        s1 = (fdf['sharpe_lb'] - fdf['sharpe_lb'].mean()) / max(fdf['sharpe_lb'].std(), 1e-9)
        s2 = (fdf['vol_surge'] - fdf['vol_surge'].mean()) / max(fdf['vol_surge'].std(), 1e-9)
        fdf['score'] = s1 - 0.5 * s2
    else:
        fdf['score'] = fdf['sharpe_lb']

    cands = fdf[(fdf['above_ma']) & (fdf['score'] > 0.0)].sort_values('score', ascending=False).head(top_k)

    # Optional broad-market regime cap (CSI300 < MA -> scale equity budget down to mkt_bear_cap)
    regime_cap = 1.0
    mkt_ma = int(getattr(g, 'mkt_ma_window', 0))
    if mkt_ma > 0:
        mdf = attribute_history('000300.XSHG', mkt_ma + 5, '1d', ['close'], skip_paused=True, df=True)
        if mdf is not None and len(mdf) >= mkt_ma:
            mc = mdf['close'].dropna().astype(float)
            if len(mc) >= mkt_ma and float(mc.iloc[-1]) < float(mc.iloc[-mkt_ma:].mean()):
                regime_cap = float(getattr(g, 'mkt_bear_cap', 0.50))

    target_w = {}
    vol_cap = float(getattr(g, 'vol_scale_target', 0.22))
    if not cands.empty:
        iv = 1.0 / cands['vol_20'].clip(lower=0.08)
        base_w = iv / iv.sum()
        for c, bw in base_w.items():
            v20 = float(cands.loc[c, 'vol_20'])
            scale = min(1.0, vol_cap / v20) if vol_cap > 0 else 1.0
            target_w[c] = float(bw) * scale * regime_cap

    invested = sum(target_w.values())
    rem = max(0.0, 1.0 - invested)
    shield = None
    for sc in SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            shield = sc
            break
    if shield and rem > 0.01:
        target_w[shield] = target_w.get(shield, 0.0) + rem

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return

    for c, pos in list(context.portfolio.positions.items()):
        if pos.total_amount <= 0:
            continue
        tw = float(target_w.get(c, 0.0))
        cw = float(pos.value) / total_val
        if tw == 0.0 or (cw - tw) > 0.03:
            if _is_tradable(cur, c):
                order_target_value(c, tw * total_val)

    for c, tw in sorted(target_w.items(), key=lambda kv: kv[1]):
        if not _is_tradable(cur, c):
            continue
        cw = float(context.portfolio.positions[c].value) / total_val if c in context.portfolio.positions else 0.0
        if (tw - cw) > 0.03:
            avail = float(context.portfolio.available_cash)
            cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
            need = tw * total_val * 0.995 - cur_v
            if need > 1000.0 and avail > 1000.0:
                order_target_value(c, cur_v + min(need, avail * 0.99))

    record(equity_wt=round(invested * 100.0, 2), regime_cap=round(regime_cap * 100.0, 1), picks=len(cands))
