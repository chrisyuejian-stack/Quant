# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track A: 跨资产时序动量（CTA-Lite / TSMOM）v11（短债超额门槛双翼高原2x / 双债限席+20%高原2x / 多债限席+短债超额+下行半波）
========================================================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 10 在 Track A 取得双线突破（全部 4 项均实现 `11/11` 全自然年正收益）：
    1. **`w10_a4_cta_bond_excess_short_hurdle`**（债券专属 `511880` 60d carry 超额门槛 + `best_bond_single` + `dual_speed_agree`）
       创出 **`+8.68% CAGR / -6.34% DD / Calmar 1.369 / Sharpe 1.619 / 11/11 正年 / Disc +70.23% / Val +46.19% / ΔSharpe +0.1908`**！
       证明在债熊/加息窗口仅令滞后债券回流短融 `511880` 而不误伤商品与黄金趋势，可大幅释放收益并维持低回撤；
    2. `w10_a1`（`w08_a3` `+20%+2x`）以 `+7.36% / Sharpe 1.694 / ΔSharpe +0.1896` 与 `w09_a1` 闭环 `w08_a3` 双翼高原；
    3. `w10_a3`（`w09_a4` `-20%+2x`）以 `+6.32% / -3.40% DD / Calmar 1.860 / Sharpe 1.741 / corr_v2 0.364` 验证双债限席+下行半波下翼极稳。
  v11 在严格无未来函数下检验四项进化假设：
    1. **`w10_a4`（短债超额门槛单槽 CTA）`-20%` 严紧高原 + `2x` 成本复核（`w11_a1`）**；
    2. **`w10_a4` `+20%` 宽松高原 + `2x` 成本复核（`w11_a2`）**：一举闭环 `w10_a4` 双翼参数高原与双倍摩擦抗压能力；
    3. **`w09_a4`（`max_bond_slots=2 + downside_ewma30`）`+20%` 宽松高原 + `2x` 成本复核（`w11_a3`）**：配对 `w10_a3` 闭环 `w09_a4` 双翼；
    4. **多债限席（`max_bond_slots=2`）+ 短债超额门槛（`excess_short_bond`）+ 下行半波（`downside_ewma30`）耦合（`w11_a4`）**：
       `w10_a4` 单槽债券使 `corr_v2` 略升至 `0.467`；改用最多 2 只无相关性冗余债券（利率/城投/超长债），
       且每只债券均须独立跑赢 `511880` 60d carry 方可入场（配合 `downside_ewma30` 不惩罚正偏度上涨），
       目标同时取得 **`CAGR >= 8.0%` + `corr_v2 <= 0.42` + `ΔSharpe >= +0.195`**！

严格防未来函数设计：
  - 所有收盘价、债券比选与 `511880` carry 比较均严格通过 `attribute_history(..., df=True)` 取 T-1 截断数据；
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

from models.allocation import ledoit_wolf_cov, risk_parity_erc


__QUANT_META__ = {
    'name': 'Track A: 跨资产时序动量 CTA-Lite v11',
    'category': 'factory_track_a',
    'description': 'TSMOM v11：w10_a4短债超额门槛双翼高原2x、w09_a4双债限席+20%高原2x、多债限席+短债超额+下行半波耦合',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')
SHORT_SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
CN_EQUITY_CODES = {'510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG', '515080.XSHG'}
BOND_CANDIDATES = ['511090.XSHG', '511260.XSHG', '511220.XSHG', '511010.XSHG']
BOND_CODE_SET = set(BOND_CANDIDATES)
CASH_HURDLE_REF = '511880.XSHG'

UNIVERSE_NON_BOND = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('黄金避险', ['518880.XSHG']),
    ('商品豆粕', ['159985.XSHE']),
    ('商品有色', ['159980.XSHE']),
    ('商品能化', ['159981.XSHE']),
    ('美股标普', ['513500.XSHG']),
    ('美股纳指', ['513100.XSHG']),
    ('亚欧QDII', ['513520.XSHG', '513030.XSHG']),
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

UNIVERSE_COMM11_CREDIT = UNIVERSE_COMM9 + [
    ('信用城投', ['511220.XSHG']),
    ('超长国债', ['511090.XSHG']),
]


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.universe_mode = 'comm11_credit'
    g.bond_bucket_mode = 'best_bond_single'   # 'multi_bucket' | 'best_bond_single'
    g.bond_hurdle_mode = 'excess_short_bond'  # 'none' | 'excess_short_bond'
    g.bond_hurdle_win = 60
    g.max_bond_slots = 0
    g.trend_windows = '24,60,120,240'
    g.rebalance_freq = 'monthly'
    g.vol_window = 60
    g.vol_mode = 'ewma30'                     # 'sma' | 'ewma30' | 'downside_ewma30'
    g.trend_mode = 'dual_speed_agree'         # 'continuous_z' | 'dual_speed_agree'
    g.risk_mode = 'erc_ortho'
    g.target_vol_ann = 0.075
    g.concentrate_alpha = 0.50
    g.select_top_k = 5
    g.ortho_cn_tilt = 0.35
    g.max_single_weight = 0.26
    g.qdii_hard_halt = 6.0
    g.rebal_band = 0.025
    g.cost_stress_mult = 1.0

    g._week_counter = 0
    g.asset_groups = {
        'A股趋势': ['510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG', '515080.XSHG'],
        '国债信用': ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG'],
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
    mode = str(vol_mode).lower()
    if mode in ('ewma30', 'downside_ewma30'):
        t = len(tail)
        alpha = 1.0 - np.exp(-np.log(2.0) / 30.0)
        w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
        w /= w.sum()
        if mode == 'downside_ewma30':
            neg = np.minimum(tail, 0.0)
            var = 2.0 * float(np.sum(w * (neg ** 2)))
            mu = float(np.sum(w * tail))
            sym_var = float(np.sum(w * (tail - mu) ** 2))
            var = max(var, 0.30 * sym_var)
        else:
            mu = float(np.sum(w * tail))
            var = float(np.sum(w * (tail - mu) ** 2))
        return max(float(np.sqrt(max(var, 0.0) * 252.0)), 0.025)
    return max(float(np.std(tail, ddof=1) * np.sqrt(252.0)), 0.025)


def _calc_trend_score(closes, windows, vol_ann, trend_mode):
    sig_vals = []
    pos_flags = []
    sh_vals = []
    for w in windows:
        if len(closes) > w and closes.iloc[-1 - w] > 0:
            r_w = float(closes.iloc[-1] / closes.iloc[-1 - w] - 1.0)
            z_w = r_w / max(vol_ann * np.sqrt(w / 252.0), 0.02)
            s_w = float(np.clip(z_w / 1.5, 0.0, 1.0)) if r_w > 0.0 else 0.0
            sig_vals.append(s_w)
            pos_flags.append(1.0 if r_w > 0.0 else 0.0)
            sh_vals.append(z_w)
    if not sig_vals:
        return 0.0, 0.0
    base = float(np.mean(sig_vals))
    if str(trend_mode).lower() == 'dual_speed_agree':
        agree = float(np.mean(pos_flags))
        if agree >= 0.99:
            score = min(1.0, base * 1.15)
        elif agree < 0.75:
            score = base * max(0.35, agree)
        else:
            score = base
    else:
        score = base
    return score, float(np.mean(sh_vals))


def _passes_bond_cash_hurdle(bond_closes, cash_closes, hurdle_win=60):
    hw = max(20, int(hurdle_win))
    if cash_closes is None or len(cash_closes) <= hw or cash_closes.iloc[-1 - hw] <= 0:
        return True
    if bond_closes is None or len(bond_closes) <= hw or bond_closes.iloc[-1 - hw] <= 0:
        return False
    cash_r = float(cash_closes.iloc[-1] / cash_closes.iloc[-1 - hw] - 1.0)
    bond_r = float(bond_closes.iloc[-1] / bond_closes.iloc[-1 - hw] - 1.0)
    return bond_r > cash_r + 0.001


def _select_best_bond_from_series(
    series_map,
    windows,
    vol_win,
    vol_mode,
    trend_mode,
    cash_closes=None,
    hurdle_mode='none',
    hurdle_win=60,
):
    """Select strongest bond ETF from T-1 close series, optionally requiring carry > cash hurdle."""
    use_hurdle = str(hurdle_mode).lower() == 'excess_short_bond'
    best_code = None
    best_sh = -1e9
    for code, closes in series_map.items():
        rets = closes.pct_change().dropna()
        if len(rets) < vol_win:
            continue
        if use_hurdle and not _passes_bond_cash_hurdle(closes, cash_closes, hurdle_win=hurdle_win):
            continue
        vol_ann = _calc_vol_ann(rets, vol_win, vol_mode)
        sc, raw_sh = _calc_trend_score(closes, windows, vol_ann, trend_mode)
        if use_hurdle and sc <= 0.0:
            continue
        if raw_sh > best_sh:
            best_sh = raw_sh
            best_code = code
    return best_code


def _pick_top_k_with_bond_cap(pos_cands, sharpe_ranks, top_k, max_bond_slots=0):
    ordered = sorted(pos_cands, key=lambda c: sharpe_ranks.get(c, 0.0), reverse=True)
    if top_k <= 0:
        return set(ordered)
    cap_b = int(max_bond_slots or 0)
    if cap_b <= 0:
        return set(ordered[:top_k])
    picked = []
    b_cnt = 0
    for c in ordered:
        if len(picked) >= top_k:
            break
        if c in BOND_CODE_SET:
            if b_cnt >= cap_b:
                continue
            b_cnt += 1
        picked.append(c)
    return set(picked)


def _solve_erc_cluster_weights(rets_map, scores, cn_tilt, max_single):
    act_codes = [c for c, sc in scores.items() if sc > 0.0 and c in rets_map]
    if not act_codes:
        return {}
    if len(act_codes) == 1:
        c0 = act_codes[0]
        return {c0: min(max_single, float(scores[c0]))}

    mat = np.column_stack([rets_map[c] for c in act_codes])
    cov_ann = ledoit_wolf_cov(mat, annualize=244.0)
    budgets = []
    for c in act_codes:
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        budgets.append(max(1e-4, float(scores[c]) * mult))
    w_erc = risk_parity_erc(cov_ann, risk_budget=budgets)
    return {c: min(max_single, float(w)) for c, w in zip(act_codes, w_erc)}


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
    rebalance_tsmom_v11(context)


def rebalance_tsmom_v11(context):
    cur = get_current_data()
    u_mode = str(getattr(g, 'universe_mode', 'comm11_credit')).lower()
    b_mode = str(getattr(g, 'bond_bucket_mode', 'best_bond_single')).lower()
    hurdle_mode = str(getattr(g, 'bond_hurdle_mode', 'excess_short_bond')).lower()
    hurdle_win = max(20, int(getattr(g, 'bond_hurdle_win', 60)))
    max_b_slots = int(getattr(g, 'max_bond_slots', 0) or 0)
    windows = [int(x.strip()) for x in str(getattr(g, 'trend_windows', '24,60,120,240')).split(',') if x.strip()]
    max_win = max(windows) if windows else 240
    vol_win = int(getattr(g, 'vol_window', 60))
    vol_mode = str(getattr(g, 'vol_mode', 'ewma30')).lower()
    trend_mode = str(getattr(g, 'trend_mode', 'dual_speed_agree')).lower()
    risk_mode = str(getattr(g, 'risk_mode', 'erc_ortho')).lower()
    cn_tilt = float(getattr(g, 'ortho_cn_tilt', 0.35))
    need_bars = max(max_win + 5, vol_win + 5, hurdle_win + 10, 75)

    cash_closes = None
    if hurdle_mode == 'excess_short_bond' and _is_tradable(cur, CASH_HURDLE_REF):
        cdf = attribute_history(CASH_HURDLE_REF, hurdle_win + 10, '1d', ['close'], skip_paused=True, df=True)
        if cdf is not None and len(cdf) >= hurdle_win + 2:
            cash_closes = cdf['close'].dropna().astype(float)

    active_assets = []
    hist_map = {}

    if b_mode == 'best_bond_single':
        uni = UNIVERSE_NON_BOND
        bond_series = {}
        for bc in BOND_CANDIDATES:
            if not _is_tradable(cur, bc):
                continue
            df = attribute_history(bc, need_bars, '1d', ['close'], skip_paused=True, df=True)
            if df is None or len(df) < max(vol_win + 2, 65):
                continue
            closes = df['close'].dropna().astype(float)
            if len(closes) >= max(vol_win + 2, 65) and closes.iloc[-1] > 0:
                bond_series[bc] = closes
        best_bond = _select_best_bond_from_series(
            bond_series,
            windows,
            vol_win,
            vol_mode,
            trend_mode,
            cash_closes=cash_closes,
            hurdle_mode=hurdle_mode,
            hurdle_win=hurdle_win,
        )
        if best_bond:
            active_assets.append(best_bond)
            hist_map[best_bond] = bond_series[best_bond]
    else:
        uni = UNIVERSE_COMM11_CREDIT if u_mode == 'comm11_credit' else UNIVERSE_COMM9

    for _, cands in uni:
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

        score, raw_sh = _calc_trend_score(s, windows, vol_ann, trend_mode)
        if hurdle_mode == 'excess_short_bond' and c in BOND_CODE_SET:
            if not _passes_bond_cash_hurdle(s, cash_closes, hurdle_win=hurdle_win):
                score = 0.0
        sharpe_ranks[c] = raw_sh * mult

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
        keep_set = _pick_top_k_with_bond_cap(pos_cands, sharpe_ranks, top_k, max_bond_slots=max_b_slots)
        for c in list(trend_scores.keys()):
            if c not in keep_set:
                trend_scores[c] = 0.0

    max_single = float(getattr(g, 'max_single_weight', 0.26))
    alpha = float(np.clip(float(getattr(g, 'concentrate_alpha', 0.50)), 0.0, 1.0))

    total_iv = sum(inv_vols.values())
    w_base = {c: min((inv_vols[c] / total_iv) * trend_scores.get(c, 0.0), max_single) for c in inv_vols}

    if risk_mode == 'erc_ortho':
        w_conc = _solve_erc_cluster_weights(rets_df_dict, trend_scores, cn_tilt, max_single)
        act_frac = float(np.mean([1.0 if trend_scores.get(c, 0.0) > 0.0 else 0.0 for c in inv_vols]))
        if len(w_conc) > 0 and act_frac < 0.35:
            scale_c = max(0.50, act_frac / 0.35)
            w_conc = {k: v * scale_c for k, v in w_conc.items()}
    else:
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

    target_vol = float(getattr(g, 'target_vol_ann', 0.075))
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
    band = float(getattr(g, 'rebal_band', 0.025))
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
