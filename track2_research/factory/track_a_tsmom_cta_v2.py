# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track A: 跨资产时序动量（CTA-Lite / TSMOM）高原与主动集中 v2
=========================================================================================
经济学假设（Economic Hypothesis）：
  Wave 1 已证实跨资产时序动量（TSMOM `comm9` 与 `core5`）在探索期（2015–2022）与验证期（2023–2025）
  双政体 11/11 全自然年正收益，并与 `BENCHMARK_V2` 仅呈 0.658 中低相关、20% 拼装提升 Sharpe +0.098。
  v2 围绕两条严肃金融工程假设展开：
    1. 参数高原与双倍交易成本稳健性：在 ±20% 动量窗口扰动与 2x 滑点佣金压力下，验证趋势收益源自缓慢
       基本面/货币周期滞后而非特定参数过拟合；
    2. 主动风险再集中（`concentrate_budget=True`）：v1 在半数资产走熊时让对应风险预算闲置在现金中，
       组合年化波动仅 ~4.7%（导致 10% 目标波动率控波从未触发）。v2 允许正趋势资产按逆波动率权重
       有限吸收空余风险预算（受单资产硬顶 `max_single_weight` 与组合 `target_vol_ann` 约束，未用完
       仍停泊短融 `511360`），检验能否在不破坏危机 Alpha 的前提下抬升长期复利。

严格防未来函数设计：
  - 所有收盘价通过 `attribute_history(..., df=True)` 严格取 T-1 截断数据；
  - 跨时区 QDII 溢价率显式取 `T-2`（`count=3` 取 `iloc[-2]` 或按 T-2 净值复算），杜绝跨时区偷看。
"""
import builtins as _builtins
import datetime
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
    'name': 'Track A: 跨资产时序动量 CTA-Lite v2',
    'category': 'factory_track_a',
    'description': 'TSMOM v2：支持±20%窗口扰动、2x滑点佣金压力与主动风险再集中(concentrate_budget)',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')
SHORT_SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']

UNIVERSE_CORE5 = [
    ('A股权益', ['510300.XSHG', '510500.XSHG']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('利率国债', ['511260.XSHG', '511010.XSHG']),
    ('黄金避险', ['518880.XSHG', '159934.XSHE']),
    ('美股QDII', ['513500.XSHG', '513100.XSHG']),
]

UNIVERSE_COMM9 = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('利率国债', ['511260.XSHG', '511010.XSHG']),
    ('黄金避险', ['518880.XSHG']),
    ('商品豆粕', ['159985.XSHE']),
    ('商品有色', ['159980.XSHE']),
    ('商品能化', ['159981.XSHE']),
    ('美股标普', ['513500.XSHG']),
    ('美股纳指', ['513100.XSHG']),
    ('亚欧QDII', ['513520.XSHG', '513030.XSHG']),
]


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.universe_mode = 'comm9'          # 'core5' | 'comm9'
    g.trend_windows = '60,120,240'
    g.rebalance_freq = 'monthly'       # 'monthly' | 'biweekly'
    g.vol_window = 60
    g.target_vol_ann = 0.0             # 0.0=关闭 | >0 组合目标年化波动率上限
    g.concentrate_budget = False       # True=正趋势资产按逆波动率再集中分配预算(受max_single_weight约束)
    g.max_single_weight = 0.30
    g.qdii_hard_halt = 6.0
    g.rebal_band = 0.03
    g.cost_stress_mult = 1.0           # 交易摩擦乘数(1.0=标准, 2.0=双倍滑点与佣金压力)

    g._week_counter = 0
    g.asset_groups = {
        'A股趋势': ['510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG', '515080.XSHG'],
        '国债趋势': ['511260.XSHG', '511010.XSHG'],
        '商品黄金': ['518880.XSHG', '159934.XSHE', '159985.XSHE', '159980.XSHE', '159981.XSHE'],
        '海外趋势': ['513500.XSHG', '513100.XSHG', '513520.XSHG', '513030.XSHG'],
        '短债现金': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_weekly(on_weekly_tick, weekday=1, time='open')


def process_initialize(context):
    # params_override 在 initialize 之后注入 g，因此在此重设摩擦参数以确保压力测试生效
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


def _get_t2_premium_pct(context, code):
    """Strict T-2 lag for cross-timezone QDII premium_rate (avoids lookahead)."""
    if not code.startswith(CROSS_TZ_QDII_PREFIXES):
        return 0.0
    try:
        df = get_extras('premium_rate', [code], end_date=context.previous_date, count=3, df=True)
        if df is not None and not df.empty and code in df.columns:
            ser = df[code].dropna()
            if len(ser) >= 2:
                return float(ser.iloc[-2])
    except Exception:
        pass
    try:
        t2_end = context.previous_date - datetime.timedelta(days=2)
        nav = get_extras('unit_net_value', [code], end_date=t2_end, count=5, df=True)
        if nav is not None and not nav.empty and code in nav.columns:
            s_nav = nav[code].dropna()
            if len(s_nav) > 0:
                dt_idx = s_nav.index[-1]
                px = get_price(code, end_date=dt_idx, count=1, fields=['close'], fq=None)
                if px is not None and not px.empty:
                    c_val = float(px['close'].iloc[-1])
                    n_val = float(s_nav.iloc[-1])
                    if n_val > 0 and np.isfinite(c_val):
                        return (c_val / n_val - 1.0) * 100.0
    except Exception:
        pass
    return 0.0


def on_weekly_tick(context):
    freq = str(getattr(g, 'rebalance_freq', 'monthly')).lower()
    if freq == 'monthly':
        cur_ym = (context.current_dt.year, context.current_dt.month)
        if getattr(g, '_last_rebal_ym', None) == cur_ym:
            return
        g._last_rebal_ym = cur_ym
    elif freq == 'biweekly':
        g._week_counter = int(getattr(g, '_week_counter', 0)) + 1
        if g._week_counter % 2 == 0:
            return
    rebalance_tsmom(context)


def rebalance_tsmom(context):
    cur = get_current_data()
    mode = str(getattr(g, 'universe_mode', 'comm9')).lower()
    buckets = UNIVERSE_CORE5 if mode == 'core5' else UNIVERSE_COMM9
    windows = [int(x.strip()) for x in str(getattr(g, 'trend_windows', '60,120,240')).split(',') if x.strip()]
    max_win = max(windows) if windows else 120
    vol_win = int(getattr(g, 'vol_window', 60))
    need_bars = max(max_win + 5, vol_win + 5)

    active_assets = []
    hist_map = {}
    for _, cands in buckets:
        for c in cands:
            if not _is_tradable(cur, c):
                continue
            df = attribute_history(c, need_bars, '1d', ['close'], skip_paused=True, df=True)
            if df is None or len(df) < max(vol_win + 2, 65):
                continue
            closes = df['close'].dropna().astype(float)
            if len(closes) < max(vol_win + 2, 65) or closes.iloc[-1] <= 0:
                continue
            active_assets.append(c)
            hist_map[c] = closes
            break

    if not active_assets:
        return

    inv_vols = {}
    trend_scores = {}
    rets_df_dict = {}
    for c in active_assets:
        s = hist_map[c]
        rets = s.pct_change().dropna()
        if len(rets) < vol_win:
            continue
        vol_ann = float(rets.iloc[-vol_win:].std() * np.sqrt(252.0))
        vol_ann = max(vol_ann, 0.025)
        inv_vols[c] = 1.0 / vol_ann
        rets_df_dict[c] = rets.iloc[-vol_win:].values

        sig_sum = 0.0
        sig_cnt = 0
        for w in windows:
            if len(s) > w and s.iloc[-1 - w] > 0:
                r_w = float(s.iloc[-1] / s.iloc[-1 - w] - 1.0)
                sig_sum += 1.0 if r_w > 0.0 else 0.0
                sig_cnt += 1
        score = (sig_sum / sig_cnt) if sig_cnt > 0 else 0.0

        prem = _get_t2_premium_pct(context, c)
        if prem >= float(getattr(g, 'qdii_hard_halt', 6.0)):
            score = 0.0
        elif prem >= 3.0:
            score *= 0.5
        trend_scores[c] = score

    if not inv_vols:
        return

    max_single = float(getattr(g, 'max_single_weight', 0.30))
    raw_w = {}
    if bool(getattr(g, 'concentrate_budget', False)):
        # Active Risk Re-concentration: normalize inv_vol * trend_score across positive-trend assets,
        # capped per asset at max_single_weight (never exceeds 1.0x unlevered).
        act_scores = {c: inv_vols[c] * trend_scores.get(c, 0.0) for c in inv_vols if trend_scores.get(c, 0.0) > 0.0}
        act_sum = sum(act_scores.values())
        if act_sum > 0.0:
            for c, val in act_scores.items():
                w = min(val / act_sum, max_single)
                if w > 0.01:
                    raw_w[c] = w
    else:
        total_iv = sum(inv_vols.values())
        for c, iv in inv_vols.items():
            base_w = iv / total_iv
            w = min(base_w * trend_scores.get(c, 0.0), max_single)
            if w > 0.01:
                raw_w[c] = w

    target_vol = float(getattr(g, 'target_vol_ann', 0.0))
    if target_vol > 0.0 and raw_w:
        codes = list(raw_w.keys())
        mat = np.column_stack([rets_df_dict[c] for c in codes])
        cov_ann = np.cov(mat, rowvar=False) * 252.0
        w_vec = np.array([raw_w[c] for c in codes], dtype=float)
        port_var = float(w_vec @ cov_ann @ w_vec) if cov_ann.ndim == 2 else float(cov_ann) * float(w_vec[0] ** 2)
        port_vol = float(np.sqrt(max(port_var, 1e-10)))
        if port_vol > target_vol:
            scale = target_vol / port_vol
            raw_w = {c: v * scale for c, v in raw_w.items()}

    invested = sum(raw_w.values())
    rem = max(0.0, 1.0 - invested)
    shield = None
    for sc in SHORT_SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            shield = sc
            break
    if shield and rem > 0.01:
        raw_w[shield] = raw_w.get(shield, 0.0) + rem

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    band = float(getattr(g, 'rebal_band', 0.03))
    cur_w = {
        code: float(pos.value) / total_val
        for code, pos in context.portfolio.positions.items()
        if pos.total_amount > 0
    }

    all_codes = set(cur_w.keys()) | set(raw_w.keys())
    sells = []
    buys = []
    for c in all_codes:
        tw = float(raw_w.get(c, 0.0))
        cw = float(cur_w.get(c, 0.0))
        if tw == 0.0 and cw > 0.0:
            sells.append((c, 0.0))
        elif abs(tw - cw) >= band:
            if tw < cw:
                sells.append((c, tw))
            else:
                buys.append((c, tw))

    for c, tw in sells:
        if _is_tradable(cur, c):
            order_target_value(c, tw * total_val)

    for c, tw in sorted(buys, key=lambda kv: kv[1]):
        if not _is_tradable(cur, c):
            continue
        avail = float(context.portfolio.available_cash)
        cur_pos_val = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        want_val = tw * total_val * 0.995
        delta = want_val - cur_pos_val
        if delta > 1000.0 and avail > 1000.0:
            order_target_value(c, cur_pos_val + min(delta, avail * 0.99))

    record(
        risky_wt=round(invested * 100.0, 2),
        shield_wt=round(rem * 100.0, 2),
        active_n=len([c for c, v in raw_w.items() if c != shield and v > 0.01]),
    )
