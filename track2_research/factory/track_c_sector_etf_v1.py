# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track C: 行业与风格 ETF 系统轮动重构 v1
================================================================
经济学假设（Economic Hypothesis）：
  A 股行业与风格轮动具有显著的中期动量持续性（机构调仓惯性与产业景气周期），但同时伴随
  极端的散户高换手见顶反转特征。现有卫星中的成长 ETF 腿仍沿用 2023 年静态小池规则。
  本策略在 Mac mini 全景 18 行业 + 风格 ETF 池上系统检验三类无主题偏见的轮动机制：
    1. `sharpe_mom`: 风险调整动量（60日收益/波动率）+ 绝对趋势过滤（<MA60 切短融 511360/现金）；
    2. `r2_trend`: 对数价格线性回归斜率 × R²（25日+60日复合），偏好平滑主升浪、惩罚暴涨暴跌脉冲；
    3. `lowcrowd_mom`: 动量-拥挤度比（剔除 20日/60日放量过热板块，避免高位接盘）；
    4. `style_broad`: 纯宽基/风格轮动（沪深300/中证500/中证1000/创业板/科创50/红利/银行/黄金 + 现金）。

严格防未来函数设计：
  - 所有收盘价与成交量均通过 `attribute_history(..., df=True)` 严格取 T-1 截断数据；
  - 仅在上市满 65 个交易日且当日未停牌的 ETF 中进行截面评分与调仓。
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
    'name': 'Track C: 行业与风格 ETF 系统轮动重构 v1',
    'category': 'factory_track_c',
    'description': '全行业ETF风险调整动量 / R²平滑趋势 / 动量-放量拥挤度 / 纯宽基风格轮动 + 绝对趋势切短融保护',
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

STYLE_BROAD_POOL = [
    '510300.XSHG',  # 沪深300
    '510500.XSHG',  # 中证500
    '512100.XSHG',  # 中证1000
    '159915.XSHE',  # 创业板
    '588000.XSHG',  # 科创50
    '510880.XSHG',  # 红利
    '512800.XSHG',  # 银行
    '518880.XSHG',  # 黄金
]

SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    set_slippage(PriceRelatedSlippage(0.001), type='fund')
    set_order_cost(
        OrderCost(open_tax=0, close_tax=0, open_commission=0.0001, close_commission=0.0001, min_commission=0.1),
        type='fund',
    )

    g.rot_mode = 'sharpe_mom'   # 'sharpe_mom' | 'r2_trend' | 'lowcrowd_mom' | 'style_broad'
    g.top_k = 2
    g.rebalance_weeks = 2       # 1=weekly, 2=biweekly
    g.abs_ma_window = 60        # 绝对趋势过滤均线
    g.vol_scale_target = 0.22   # 单腿目标波动率上限(防单押高波暴跌)
    g._week_tick = 0

    g.asset_groups = {
        '行业风格轮动': list(set(SECTOR_POOL) | set(STYLE_BROAD_POOL)),
        '短债现金': SHIELD_CANDIDATES,
    }

    run_weekly(on_weekly, weekday=1, time='open')


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def _r2_slope_score(closes, win):
    if len(closes) < win:
        return 0.0
    y = np.log(np.asarray(closes[-win:], dtype=float))
    x = np.arange(win, dtype=float)
    xm = x - x.mean()
    ym = y - y.mean()
    denom = float(np.dot(xm, xm))
    if denom <= 1e-12:
        return 0.0
    slope = float(np.dot(xm, ym) / denom)
    y_hat = slope * xm
    ss_tot = float(np.dot(ym, ym))
    ss_res = float(np.dot(ym - y_hat, ym - y_hat))
    r2 = max(0.0, 1.0 - ss_res / ss_tot) if ss_tot > 1e-12 else 0.0
    ann_slope = (np.exp(slope * 252.0) - 1.0)
    return float(ann_slope * r2)


def on_weekly(context):
    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
    if (g._week_tick - 1) % every_n != 0:
        return

    mode = str(getattr(g, 'rot_mode', 'sharpe_mom')).lower()
    pool = STYLE_BROAD_POOL if mode == 'style_broad' else SECTOR_POOL
    top_k = int(getattr(g, 'top_k', 2))
    ma_win = int(getattr(g, 'abs_ma_window', 60))
    cur = get_current_data()

    rows = []
    for c in pool:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, max(ma_win + 10, 70), '1d', ['close', 'volume'], skip_paused=True, df=True)
        if df is None or len(df) < 62:
            continue
        closes = df['close'].dropna().astype(float)
        vols = df['volume'].dropna().astype(float)
        if len(closes) < 62 or closes.iloc[-1] <= 0:
            continue
        rets = closes.pct_change().dropna()
        vol_60 = float(rets.iloc[-60:].std() * np.sqrt(252.0))
        vol_20 = float(rets.iloc[-20:].std() * np.sqrt(252.0))
        vol_60 = max(vol_60, 0.05)
        vol_20 = max(vol_20, 0.05)
        ret_60 = float(closes.iloc[-1] / closes.iloc[-61] - 1.0)
        ret_20 = float(closes.iloc[-1] / closes.iloc[-21] - 1.0)
        ma_val = float(closes.iloc[-ma_win:].mean())
        above_ma = bool(closes.iloc[-1] > ma_val)

        # Volume surge crowding ratio (20d avg / 60d avg)
        v20 = float(vols.iloc[-20:].mean()) if len(vols) >= 20 else 1.0
        v60 = float(vols.iloc[-60:].mean()) if len(vols) >= 60 else 1.0
        vol_surge = (v20 / v60) if v60 > 0 else 1.0

        r2_25 = _r2_slope_score(closes.values, 25)
        r2_60 = _r2_slope_score(closes.values, 60)
        sharpe_60 = ret_60 / vol_60

        rows.append({
            'code': c,
            'ret_60': ret_60,
            'ret_20': ret_20,
            'vol_20': vol_20,
            'vol_60': vol_60,
            'sharpe_60': sharpe_60,
            'r2_blend': 0.5 * r2_25 + 0.5 * r2_60,
            'vol_surge': vol_surge,
            'above_ma': above_ma,
        })

    if not rows:
        return
    fdf = pd.DataFrame(rows).set_index('code')

    if mode == 'sharpe_mom':
        fdf['score'] = fdf['sharpe_60']
    elif mode == 'r2_trend':
        fdf['score'] = fdf['r2_blend']
    elif mode == 'lowcrowd_mom':
        s1 = (fdf['sharpe_60'] - fdf['sharpe_60'].mean()) / max(fdf['sharpe_60'].std(), 1e-9)
        s2 = (fdf['vol_surge'] - fdf['vol_surge'].mean()) / max(fdf['vol_surge'].std(), 1e-9)
        fdf['score'] = s1 - 0.5 * s2
    else:
        # style_broad: blend 20d + 60d risk-adjusted trend
        fdf['score'] = 0.4 * (fdf['ret_20'] / fdf['vol_20']) + 0.6 * fdf['sharpe_60']

    # Only keep positive-trend candidates passing absolute MA filter & positive score
    cands = fdf[(fdf['above_ma']) & (fdf['score'] > 0.0)].sort_values('score', ascending=False).head(top_k)

    # Compute target weights (inverse-vol within picks + optional vol cap)
    target_w = {}
    vol_cap = float(getattr(g, 'vol_scale_target', 0.22))
    if not cands.empty:
        iv = 1.0 / cands['vol_20'].clip(lower=0.08)
        base_w = iv / iv.sum()
        for c, bw in base_w.items():
            # Scale down individual leg if its 20d annualized vol exceeds vol_cap
            v20 = float(cands.loc[c, 'vol_20'])
            scale = min(1.0, vol_cap / v20) if vol_cap > 0 else 1.0
            target_w[c] = float(bw) * scale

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

    # Sell phase first
    for c, pos in list(context.portfolio.positions.items()):
        if pos.total_amount <= 0:
            continue
        tw = float(target_w.get(c, 0.0))
        cw = float(pos.value) / total_val
        if tw == 0.0 or (cw - tw) > 0.03:
            if _is_tradable(cur, c):
                order_target_value(c, tw * total_val)

    # Buy phase with 99.5% cash safety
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

    record(equity_wt=round(invested * 100.0, 2), picks=len(cands))
