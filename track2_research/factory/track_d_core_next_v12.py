# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track D: Core 压舱石深化研究 v12（w11_d1常态50%溢出再投入双翼高原2x / 黄金商品封顶28%+4.6%事前控波防极端回撤）
=========================================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 11 在 Track D 成功验证常态债限溢出再投入非债风险平价象限结构：
    - **`w11_d1`**（常态 `50%` 债限溢出按比例再投入非债非限购象限、危机相关性飙升仍 `100%` 退入 `511360`）
      将 `短债盾牌` 拖累从 `w09_d3` 的 `37.5%` 压降至 `21.0%`，实现 **`+7.66% CAGR（+2.65pp/yr）/ -4.70% DD / Calmar 1.631 / Sharpe 1.845 / 11/11 正年 (2022 +1.6%) / ΔSharpe +0.1042`**；
    - 同时 `w11_d2`（`80% + 5.5%` 封顶）因 `黄金商品` 最高涨至 `43.2%` 且 `5.5%` 封顶过松，导致 2020-03 回撤扩至 `-5.86%`。
  v12 在严守 `is_cov=True`、`B4` 防低息债熊左尾及危机相关性守卫的前提下，推进三项闭环与优化：
    1. **`w11_d1`（`50%` 常态溢出再投入）`-20%` 严紧高原 + `2x` 成本复核（`w12_d1`）**；
    2. **`w11_d1` `+20%` 宽松高原 + `2x` 成本复核（`w12_d2`）**：一举闭环 `w11_d1` 双翼参数高原与双倍摩擦抗压；
    3. **黄金+商品集中度上限 `28%` + `4.6%` 事前组合波动率安全阀（`max_gold_comm_weight=0.28, target_vol_ann=0.046`, `w12_d3`）**：
       在不损失常态 `50%` 溢出收益释能的基础上，防止低波期间再投入让 `黄金商品` 单类冲破 `35%~43%` 并精准压紧 2020-03 左尾，
       冲击 **`CAGR >= 7.2%` + `MaxDD >= -3.8%` + `Calmar >= 1.85` + `Sharpe >= 2.00` + `11/11` 正年**。

严格防未来函数设计：
  - 所有协方差/相关性/波动封顶均严格基于 `attribute_history(..., df=True)` T-1 截断数据；
  - 跨时区 QDII 溢价严格采用 T-2（`count=3`, `iloc[-2]` 或 `timedelta(days=2)`）滞后保护。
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

from models.allocation import (
    apply_no_trade_band,
    apply_qdii_premium_guard,
    ewma_cov,
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
)


__QUANT_META__ = {
    'name': 'Track D: Core 压舱石深化 v12',
    'category': 'factory_track_d',
    'description': 'Track D v12：w11_d1 50%溢出再投入双翼高原2x、黄金商品28%集中封顶+4.6%事前控波压降2020左尾',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

RATE_LONG_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG', '511520.XSHG'}
CREDIT_BOND_CODES = {'511220.XSHG'}
ALL_BOND_CODES = RATE_LONG_BOND_CODES | CREDIT_BOND_CODES
GOLD_CODES = {'518880.XSHG', '159934.XSHE'}
COMMODITY_EXTRA_CODES = {'159985.XSHE', '159980.XSHE', '159981.XSHE'}
GOLD_COMM_ALL = GOLD_CODES | COMMODITY_EXTRA_CODES
SHORT_BOND_SHIELD = ['511360.XSHG', '511880.XSHG']
DEFENSIVE_KEEP_CODES = ALL_BOND_CODES | GOLD_CODES | set(SHORT_BOND_SHIELD)
CASH_PROXY_CANDIDATES = ['511880.XSHG', '511360.XSHG']
PREMIUM_GUARD_CODES = {
    '513500.XSHG', '513100.XSHG', '518880.XSHG', '159934.XSHE',
    '159985.XSHE', '159980.XSHE', '159981.XSHE',
}
CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.cov_window = 60
    g.abs_band = 0.05
    g.rel_band = 0.15
    g.max_long_bond_weight = 0.26
    g.max_credit_bond_weight = 0.14
    g.max_total_bond_weight = 0.34
    g.max_gold_comm_weight = 0.0
    g.ewma_weight = 0.50
    g.ewma_halflife = 30.0
    g.equity_only_corr_guard = True
    g.corr_guard_mode = 'downside_days'
    g.corr_exclude_commodities = True
    g.corr_spike_thresh = 0.30
    g.corr_trim_frac = 0.30
    g.include_commodity_quad = True
    g.include_credit_quad = True
    g.bond_sleeve_mode = 'dual_quad'
    g.bond_switch_ma = 90
    g.excess_reinvest_frac = 0.50
    g.target_vol_ann = 0.0
    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0
    g.cost_stress_mult = 1.0

    g.asset_groups = {
        'A股宽基': ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE'],
        '红利价值': ['510880.XSHG', '515080.XSHG', '512890.XSHG'],
        '利率信用债': ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG', '511380.XSHG'],
        '黄金商品': ['518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE'],
        '海外QDII': ['513500.XSHG', '513100.XSHG'],
        '短债盾牌': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_monthly(rebalance_core_v12, monthday=1, time='open')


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


def _pick_first_tradable(cur, candidates):
    for c in candidates:
        if _is_tradable(cur, c):
            return c, float(cur[c].last_price)
    return None, 0.0


def _get_t2_premium_map(context, codes):
    out = {}
    for c in codes:
        if c not in PREMIUM_GUARD_CODES:
            continue
        is_tz = c.startswith(CROSS_TZ_QDII_PREFIXES)
        try:
            df = get_extras('premium_rate', [c], end_date=context.previous_date, count=3 if is_tz else 1, df=True)
            if df is not None and not df.empty and c in df.columns:
                ser = df[c].dropna()
                if is_tz and len(ser) >= 2:
                    out[c] = float(ser.iloc[-2])
                    continue
                if (not is_tz) and len(ser) >= 1:
                    out[c] = float(ser.iloc[-1])
                    continue
        except Exception:
            pass
        if is_tz:
            try:
                t2_end = context.previous_date - datetime.timedelta(days=2)
                nav = get_extras('unit_net_value', [c], end_date=t2_end, count=5, df=True)
                if nav is not None and not nav.empty and c in nav.columns:
                    sn = nav[c].dropna()
                    if len(sn) > 0:
                        px = get_price(c, end_date=sn.index[-1], count=1, fields=['close'], fq=None)
                        if px is not None and not px.empty:
                            cv = float(px['close'].iloc[-1])
                            nv = float(sn.iloc[-1])
                            if nv > 0 and np.isfinite(cv):
                                out[c] = (cv / nv - 1.0) * 100.0
            except Exception:
                pass
    return out


def _compute_core_weights_from_rets(rets_df, ewma_weight=0.50, ewma_halflife=30.0):
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_ew = float(np.clip(float(ewma_weight), 0.0, 1.0))
    if w_ew > 0.0:
        cov_ew = ewma_cov(rets_df.values, halflife=float(ewma_halflife), annualize=244.0)
        cov_mat = (1.0 - w_ew) * cov_lw + w_ew * cov_ew
    else:
        cov_mat = cov_lw
    w_hrp = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    return w_hrp, cov_mat


def _compute_avg_corr(rets_df, mode='downside_days', exclude_commodities=True):
    sub_df = rets_df
    if exclude_commodities:
        keep_cols = [c for c in rets_df.columns if c not in COMMODITY_EXTRA_CODES and c not in CREDIT_BOND_CODES]
        if len(keep_cols) >= 3:
            sub_df = rets_df[keep_cols]
    if str(mode).lower() == 'downside_days':
        eq_cols = [c for c in sub_df.columns if c not in DEFENSIVE_KEEP_CODES]
        if eq_cols:
            eq_mean = sub_df[eq_cols].mean(axis=1)
            dn = sub_df.loc[eq_mean < 0.0]
            if len(dn) >= 15:
                sub_df = dn
    corr_m = sub_df.corr().values
    n_c = corr_m.shape[0]
    if n_c < 3:
        return 0.0
    off_diag = [corr_m[i, j] for i in range(n_c) for j in range(i + 1, n_c) if np.isfinite(corr_m[i, j])]
    return float(np.mean(off_diag)) if off_diag else 0.0


def _cap_bond_sleeves(target_w, max_rate=0.26, max_credit=0.14, max_total=0.34):
    excess = 0.0
    rate_sum = sum(target_w.get(c, 0.0) for c in RATE_LONG_BOND_CODES)
    if rate_sum > max_rate and rate_sum > 1e-9:
        sc = max_rate / rate_sum
        excess += (rate_sum - max_rate)
        for c in list(target_w.keys()):
            if c in RATE_LONG_BOND_CODES:
                target_w[c] *= sc

    cred_sum = sum(target_w.get(c, 0.0) for c in CREDIT_BOND_CODES)
    if cred_sum > max_credit and cred_sum > 1e-9:
        sc = max_credit / cred_sum
        excess += (cred_sum - max_credit)
        for c in list(target_w.keys()):
            if c in CREDIT_BOND_CODES:
                target_w[c] *= sc

    tot_bond = sum(target_w.get(c, 0.0) for c in ALL_BOND_CODES)
    if tot_bond > max_total and tot_bond > 1e-9:
        sc = max_total / tot_bond
        excess += (tot_bond - max_total)
        for c in list(target_w.keys()):
            if c in ALL_BOND_CODES:
                target_w[c] *= sc
    return excess


def _reinvest_bond_excess(target_w, excess_b, reinvest_frac, prem_map=None, soft_cap=3.0, corr_triggered=False):
    if excess_b <= 1e-9:
        return 0.0
    if corr_triggered or reinvest_frac <= 1e-9:
        return excess_b
    pm = prem_map or {}
    elig = [
        c for c, w in target_w.items()
        if w > 1e-6
        and c not in ALL_BOND_CODES
        and c not in SHORT_BOND_SHIELD
        and float(pm.get(c, 0.0)) < float(soft_cap)
    ]
    elig_sum = sum(target_w[c] for c in elig)
    if elig_sum <= 1e-9:
        return excess_b
    reinv = float(excess_b) * float(np.clip(reinvest_frac, 0.0, 1.0))
    for c in elig:
        target_w[c] += reinv * (target_w[c] / elig_sum)
    return max(0.0, float(excess_b) - reinv)


def _cap_gold_comm_sleeve(target_w, max_gold_comm=0.0):
    cap = float(max_gold_comm or 0.0)
    if cap <= 0.0:
        return 0.0
    gc_sum = sum(target_w.get(c, 0.0) for c in GOLD_COMM_ALL)
    if gc_sum <= cap or gc_sum <= 1e-9:
        return 0.0
    sc = cap / gc_sum
    freed = gc_sum - cap
    for c in list(target_w.keys()):
        if c in GOLD_COMM_ALL:
            target_w[c] *= sc
    return freed


def _apply_core_vol_cap(target_w, rets_df, cov_mat, target_vol_ann=0.0):
    vt = float(target_vol_ann or 0.0)
    if vt <= 0.0:
        return 0.0
    cols = list(rets_df.columns)
    col_idx = {c: i for i, c in enumerate(cols)}
    risk_cols = [c for c in cols if target_w.get(c, 0.0) > 1e-6 and c not in SHORT_BOND_SHIELD]
    if not risk_cols:
        return 0.0
    idxs = [col_idx[c] for c in risk_cols]
    sub_cov = cov_mat[np.ix_(idxs, idxs)]
    wv = np.array([target_w[c] for c in risk_cols], dtype=float)
    pvar = float(wv @ sub_cov @ wv)
    pvol = float(np.sqrt(max(pvar, 1e-10)))
    if pvol <= vt:
        return 0.0
    sc = vt / pvol
    freed = 0.0
    for c in risk_cols:
        old_w = target_w[c]
        new_w = old_w * sc
        target_w[c] = new_w
        freed += (old_w - new_w)
    return freed


def _apply_rate_credit_blend(target_w, rate_closes, switch_ma=90, credit_tradable=True):
    if not credit_tradable:
        return
    rate_w = float(target_w.get('511260.XSHG', 0.0))
    if rate_w <= 1e-6:
        return
    is_bear = False
    if rate_closes is not None and len(rate_closes) >= switch_ma:
        if float(rate_closes.iloc[-1]) <= float(rate_closes.iloc[-switch_ma:].mean()):
            is_bear = True
    credit_share = 0.65 if is_bear else 0.30
    target_w['511260.XSHG'] = rate_w * (1.0 - credit_share)
    target_w['511220.XSHG'] = target_w.get('511220.XSHG', 0.0) + rate_w * credit_share


def rebalance_core_v12(context):
    cur = get_current_data()
    bs_mode = str(getattr(g, 'bond_sleeve_mode', 'dual_quad')).lower()
    switch_ma = max(30, int(getattr(g, 'bond_switch_ma', 90)))

    quad_cfg = [
        ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
        ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
        ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
        ('黄金商品', 1, ['518880.XSHG']),
        ('海外QDII', 2, ['513500.XSHG', '513100.XSHG']),
    ]
    if bool(getattr(g, 'include_commodity_quad', True)):
        quad_cfg.append(('抗通胀商品', 1, ['159985.XSHE', '159980.XSHE', '159981.XSHE']))
    if bs_mode != 'rate_credit_blend' and bool(getattr(g, 'include_credit_quad', True)):
        quad_cfg.append(('信用城投', 1, ['511220.XSHG']))

    cov_win = int(getattr(g, 'cov_window', 60))
    fetch_bars = max(cov_win + 10, switch_ma + 5, 95)
    series_map = {}
    valid_codes = []
    bond_fallback = None
    for qname, max_picks, cands in quad_cfg:
        picked = 0
        for c in cands:
            if picked >= max_picks:
                break
            if not _is_tradable(cur, c):
                continue
            df = attribute_history(c, fetch_bars, '1d', ['close'], skip_paused=True, df=True)
            if df is None or len(df) < cov_win + 2:
                continue
            s = df['close'].dropna().astype(float)
            if len(s) < cov_win + 2 or s.iloc[-1] <= 0:
                continue
            series_map[c] = s
            valid_codes.append(c)
            if qname == '利率国债' and bond_fallback is None:
                bond_fallback = c
            picked += 1

    if len(valid_codes) < 3:
        return

    px_df = pd.DataFrame(series_map).dropna()
    rets_df = px_df.pct_change().dropna().iloc[-cov_win:]
    if len(rets_df) < max(30, cov_win // 2):
        return

    w_arr, cov_mat = _compute_core_weights_from_rets(
        rets_df,
        ewma_weight=getattr(g, 'ewma_weight', 0.50),
        ewma_halflife=getattr(g, 'ewma_halflife', 30.0),
    )
    target_w = {c: float(w) * 0.98 for c, w in zip(rets_df.columns, w_arr) if float(w) > 0}

    soft_cap = float(getattr(g, 'qdii_soft_cap', 3.0))
    prem_map = _get_t2_premium_map(context, list(target_w.keys()))
    if prem_map:
        target_w = apply_qdii_premium_guard(
            target_w,
            prem_map,
            soft_cap_pct=soft_cap,
            hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
            fallback_key=bond_fallback or 'CASH',
        )
        target_w.pop('CASH', None)

    avg_corr = _compute_avg_corr(
        rets_df,
        mode=getattr(g, 'corr_guard_mode', 'downside_days'),
        exclude_commodities=bool(getattr(g, 'corr_exclude_commodities', True)),
    )

    shield_code, shield_px = _pick_first_tradable(cur, SHORT_BOND_SHIELD)
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return

    corr_triggered = False
    if bool(getattr(g, 'equity_only_corr_guard', True)) and avg_corr >= float(getattr(g, 'corr_spike_thresh', 0.30)):
        corr_triggered = True
        trim_frac = float(getattr(g, 'corr_trim_frac', 0.30))
        freed = 0.0
        for c in list(target_w.keys()):
            if c not in DEFENSIVE_KEEP_CODES:
                cut = target_w[c] * trim_frac
                target_w[c] -= cut
                freed += cut
        if shield_code and freed > 0.0:
            target_w[shield_code] = target_w.get(shield_code, 0.0) + freed

    max_rate = float(getattr(g, 'max_long_bond_weight', 0.26))
    max_cred = max_rate if bs_mode == 'rate_credit_blend' else float(getattr(g, 'max_credit_bond_weight', 0.14))
    max_tot = max_rate if bs_mode == 'rate_credit_blend' else float(getattr(g, 'max_total_bond_weight', 0.34))
    excess_b = _cap_bond_sleeves(target_w, max_rate=max_rate, max_credit=max_cred, max_total=max_tot)

    reinvest_frac = float(getattr(g, 'excess_reinvest_frac', 0.50))
    to_shield_b = _reinvest_bond_excess(
        target_w,
        excess_b,
        reinvest_frac=reinvest_frac,
        prem_map=prem_map,
        soft_cap=soft_cap,
        corr_triggered=corr_triggered,
    )
    gc_freed = _cap_gold_comm_sleeve(target_w, max_gold_comm=getattr(g, 'max_gold_comm_weight', 0.0))
    vol_freed = _apply_core_vol_cap(target_w, rets_df, cov_mat, target_vol_ann=getattr(g, 'target_vol_ann', 0.0))
    to_shield_tot = to_shield_b + gc_freed + vol_freed

    if bs_mode == 'rate_credit_blend':
        rate_s = series_map.get('511260.XSHG')
        _apply_rate_credit_blend(
            target_w,
            rate_s,
            switch_ma=switch_ma,
            credit_tradable=_is_tradable(cur, '511220.XSHG'),
        )

    min_sh_val = shield_px * 105.0 if shield_px > 0 else 10500.0
    if shield_code and total_val * to_shield_tot >= min_sh_val:
        target_w[shield_code] = target_w.get(shield_code, 0.0) + to_shield_tot

    cash_proxy, proxy_px = _pick_first_tradable(cur, CASH_PROXY_CANDIDATES)
    invested_tot = sum(target_w.values())
    residual_w = max(0.0, 0.98 - invested_tot)
    min_lot_val = proxy_px * 105.0 if proxy_px > 0 else 10500.0
    if cash_proxy and total_val * residual_w >= min_lot_val:
        target_w[cash_proxy] = target_w.get(cash_proxy, 0.0) + residual_w

    cur_w = {}
    held_sum = 0.0
    for c in set(list(target_w.keys()) + list(context.portfolio.positions.keys())):
        pos = context.portfolio.positions.get(c)
        cw = (float(pos.value) / total_val) if (pos and pos.total_amount > 0) else 0.0
        cur_w[c] = cw
        held_sum += cw
    cur_w['CASH'] = max(0.0, 1.0 - held_sum)
    target_w['CASH'] = max(0.0, 1.0 - sum(target_w.values()))

    banded = apply_no_trade_band(
        cur_w,
        target_w,
        abs_band=float(getattr(g, 'abs_band', 0.05)),
        rel_band=float(getattr(g, 'rel_band', 0.15)),
    )
    final_w = {k: v for k, v in banded.items() if k != 'CASH'}

    for held in list(context.portfolio.positions.keys()):
        if final_w.get(held, 0.0) < 0.01 and _is_tradable(cur, held):
            order_target_value(held, 0)

    for c, w in sorted(final_w.items(), key=lambda kv: kv[1]):
        cw = cur_w.get(c, 0.0)
        if w < cw - 0.005 and _is_tradable(cur, c):
            order_target_value(c, total_val * w)

    for c, w in sorted(final_w.items(), key=lambda kv: kv[1], reverse=True):
        cw = cur_w.get(c, 0.0)
        if w > cw + 0.005 and _is_tradable(cur, c):
            avail = float(context.portfolio.available_cash)
            cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
            want_v = total_val * w * 0.995
            delta = want_v - cur_v
            if delta > 1000.0 and avail > 1000.0:
                order_target_value(c, cur_v + min(delta, avail * 0.99))

    lb_final = sum(final_w.get(c, 0.0) for c in ALL_BOND_CODES)
    sh_final = sum(final_w.get(c, 0.0) for c in SHORT_BOND_SHIELD)
    record(
        long_bond_wt=round(lb_final * 100.0, 2),
        shield_wt=round(sh_final * 100.0, 2),
        avg_corr=round(avg_corr, 3),
    )
