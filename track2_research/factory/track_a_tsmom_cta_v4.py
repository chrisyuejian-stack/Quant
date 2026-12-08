# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track A: 跨资产时序动量（CTA-Lite / TSMOM）v4（Dual-Top5高原/连续Z强度/正交资产倾斜）
=================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 3 取得重要突破：`w03_a4_tsmom_dual_top5`（正趋势夏普前5名双动量精选 + 半集中预算）实现
  11 年 `+8.01%` 年化、**11/11 全自然年正收益**，将与 `BENCHMARK_V2` 相关性压低至 `0.600`（验证期 `0.489`），
  20% 拼装抬升 `V2` 夏普 **`+0.1022`**。
  v4 在严格无未来函数下检验四项进化假设：
    1. `w03_a4` -20% 严紧高原（`48/96/192d`, `top_k=4`, `concentrate_alpha=0.40`, `tv=0.055`, `max_single=0.25`）；
    2. `w03_a4` +20% 窗口 + 2x 摩擦压力（`72/144/288d`, `top_k=6`, `concentrate_alpha=0.60`, `tv=0.08`, `2x cost`）；
    3. 连续波动率标准化趋势强度（`trend_mode='continuous_z'`）+ `ewma30` 快速危机波动率：
       将 v1–v3 阶跃二元信号升级为 `clip(r_w / (vol * sqrt(w/252)) / 1.5, 0, 1)` 连续仓位映射，
       防止微弱正趋势与主升危机趋势拿到相同满额风险预算；
    4. 正交 CTA 资产倾斜（`ortho_cn_tilt=0.45`）：主动压低与 `BENCHMARK_V2` 高度重叠的国内宽基权益权重乘数，
       让黄金、商品（豆粕/有色/能化）、海外与利率趋势承载更高风险预算，力争相关性压至 `<=0.55` 并进一步放大 ΔSharpe。

严格防未来函数设计：
  - 所有收盘价通过 `attribute_history(..., df=True)` 严格取 T-1 截断数据；
  - 跨时区 QDII 溢价率显式取 `T-2`（`count=3` 取 `iloc[-2]` 或 `timedelta(days=2)` 净值复算）。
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
    'name': 'Track A: 跨资产时序动量 CTA-Lite v4',
    'category': 'factory_track_a',
    'description': 'TSMOM v4：Dual-Top5 ±20%高原与2x成本复核、连续Z趋势强度+EWMA30、正交CTA非A股倾斜',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')
SHORT_SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
CN_EQUITY_CODES = {'510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG', '515080.XSHG'}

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

    g.trend_windows = '60,120,240'
    g.rebalance_freq = 'monthly'       # 'monthly' | 'biweekly'
    g.vol_window = 60
    g.vol_mode = 'sma'                 # 'sma' | 'ewma30'
    g.trend_mode = 'binary'            # 'binary' | 'continuous_z'
    g.target_vol_ann = 0.065
    g.concentrate_alpha = 0.50
    g.select_top_k = 5
    g.ortho_cn_tilt = 1.0              # 1.0=无偏置 | <1.0 (如0.45) 降低与V2重叠的A股宽基预算倾斜
    g.max_single_weight = 0.30
    g.qdii_hard_halt = 6.0
    g.rebal_band = 0.03
    g.cost_stress_mult = 1.0

    g._week_counter = 0
    g.asset_groups = {
        'A股趋势': ['510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG', '515080.XSHG'],
        '国债趋势': ['511260.XSHG', '511010.XSHG'],
        '商品黄金': ['518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE'],
        '海外趋势': ['513500.XSHG', '513100.XSHG', '513520.XSHG', '513030.XSHG'],
        '短债现金': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_weekly(on_weekly_tick, weekday=1, time='open')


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
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and float(u.last_price) > 0
    except Exception:
        return False


def _get_t2_premium_pct(context, code):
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


def _calc_vol_ann(rets, vol_win, vol_mode):
    tail = rets.iloc[-vol_win:].values
    if vol_mode == 'ewma30':
        t = len(tail)
        alpha = 1.0 - np.exp(-np.log(2.0) / 30.0)
        w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
        w /= w.sum()
        mu = float(np.sum(w * tail))
        var = float(np.sum(w * (tail - mu) ** 2))
        return max(float(np.sqrt(max(var, 0.0) * 252.0)), 0.025)
    return max(float(np.std(tail, ddof=1) * np.sqrt(252.0)), 0.025)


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
    rebalance_tsmom_v4(context)


def rebalance_tsmom_v4(context):
    cur = get_current_data()
    windows = [int(x.strip()) for x in str(getattr(g, 'trend_windows', '60,120,240')).split(',') if x.strip()]
    max_win = max(windows) if windows else 120
    vol_win = int(getattr(g, 'vol_window', 60))
    vol_mode = str(getattr(g, 'vol_mode', 'sma')).lower()
    trend_mode = str(getattr(g, 'trend_mode', 'binary')).lower()
    cn_tilt = float(getattr(g, 'ortho_cn_tilt', 1.0))
    need_bars = max(max_win + 5, vol_win + 5)

    active_assets = []
    hist_map = {}
    for _, cands in UNIVERSE_COMM9:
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
    sharpe_ranks = {}
    rets_df_dict = {}
    for c in active_assets:
        s = hist_map[c]
        rets = s.pct_change().dropna()
        if len(rets) < vol_win:
            continue
        vol_ann = _calc_vol_ann(rets, vol_win, vol_mode)
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        inv_vols[c] = (1.0 / vol_ann) * mult
        rets_df_dict[c] = rets.iloc[-vol_win:].values

        sig_sum = 0.0
        sig_cnt = 0
        sh_vals = []
        for w in windows:
            if len(s) > w and s.iloc[-1 - w] > 0:
                r_w = float(s.iloc[-1] / s.iloc[-1 - w] - 1.0)
                z_w = r_w / max(vol_ann * np.sqrt(w / 252.0), 0.02)
                if trend_mode == 'continuous_z':
                    sig_sum += float(np.clip(z_w / 1.5, 0.0, 1.0)) if r_w > 0.0 else 0.0
                else:
                    sig_sum += 1.0 if r_w > 0.0 else 0.0
                sig_cnt += 1
                sh_vals.append(z_w)
        score = (sig_sum / sig_cnt) if sig_cnt > 0 else 0.0
        sharpe_ranks[c] = (float(np.mean(sh_vals)) * mult) if sh_vals else 0.0

        prem = _get_t2_premium_pct(context, c)
        if prem >= float(getattr(g, 'qdii_hard_halt', 6.0)):
            score = 0.0
        elif prem >= 3.0:
            score *= 0.5
        trend_scores[c] = score

    if not inv_vols:
        return

    top_k = int(getattr(g, 'select_top_k', 0) or 0)
    if top_k > 0:
        pos_cands = [c for c in inv_vols if trend_scores.get(c, 0.0) > 0.0]
        pos_cands.sort(key=lambda c: sharpe_ranks.get(c, 0.0), reverse=True)
        keep_set = set(pos_cands[:top_k])
        for c in list(trend_scores.keys()):
            if c not in keep_set:
                trend_scores[c] = 0.0

    max_single = float(getattr(g, 'max_single_weight', 0.30))
    alpha = float(np.clip(float(getattr(g, 'concentrate_alpha', 0.0)), 0.0, 1.0))

    total_iv = sum(inv_vols.values())
    w_base = {c: min((inv_vols[c] / total_iv) * trend_scores.get(c, 0.0), max_single) for c in inv_vols}

    act_scores = {c: inv_vols[c] * trend_scores.get(c, 0.0) for c in inv_vols if trend_scores.get(c, 0.0) > 0.0}
    act_sum = sum(act_scores.values())
    if act_sum > 0.0:
        w_conc = {c: min(act_scores.get(c, 0.0) / act_sum, max_single) for c in inv_vols}
    else:
        w_conc = {c: 0.0 for c in inv_vols}

    raw_w = {}
    for c in inv_vols:
        w = (1.0 - alpha) * w_base.get(c, 0.0) + alpha * w_conc.get(c, 0.0)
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

    tot_r = sum(raw_w.values())
    if tot_r > 0.985:
        sc = 0.985 / tot_r
        raw_w = {c: v * sc for c, v in raw_w.items()}

    invested = sum(raw_w.values())
    rem = max(0.0, 0.985 - invested)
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
