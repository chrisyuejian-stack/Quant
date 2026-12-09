# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track D: Core 压舱石深化研究 v13（w12_d2 1x clean基准 / 非对称下行半协方差Core HRP / 债熊久期软减半护盾 / 周频波动突刺急刹）
========================================================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 12 在 Track D 中发现 `w12_d2`（`cov=72, ewma=0.60, hl=36, max_bond=0.29/0.16/0.38, reinvest=0.58, band=0.06/0.18`）
  即使承受 `2x` 交易成本仍录得 **`+7.86% CAGR / -4.69% MaxDD / Calmar 1.675 / Sharpe 1.924 / 11/11 正年 (2022 +3.41%) / ΔSharpe +0.1272`**，全面胜出基准 `w11_d1`（`1x` 成本 `+7.66% / Sharpe 1.845`）。
  同时 `w12_d2` 历史最大回撤集中发生在 `2020-03-17`（`-4.69%`）与 `2015`（`-4.21%`）。
  v13 以 `w12_d2` 的 `1x` 净费基准 `w13_d1` 为对照锚，单变量检验三项危机防御与非对称配置假设：
    1. **`w12_d2` 1x 成本干净基准锚（`w13_d1`）**；
    2. **非对称下行半协方差 Core HRP（`core_cov_mode='lw_downside36'`, `w13_d2`）**：
       将 `0.60` 指数协方差升级为 `0.70 * Downside-EWMA36 + 0.30 * Sym-EWMA36` 半协方差，仅惩罚下行动荡左尾而不误砍具备正偏度的黄金/海外趋势；
    3. **利率债熊久期软减半护盾（`bond_bear_duration_taper=True`, `w13_d3`）**：
       当国债代表（`511260` 或 2017 年前 `511010`）T-1 收盘 `<= MA90` 进入债券熊市期（如 2016–17 债熊、2022 全球加息）时，
       将长期利率债上限由 `0.29` 软压缩至 `0.16`（总长债上限压至 `0.28`），且把削减出来的久期权重 **100% 锁入短融 `511360` 盾牌**（绝不再投权益），精准对冲债熊久期回撤；
    4. **周频极端波动突刺盘中月内急刹（`crisis_vol_brake=True`, `w13_d4`）**：
       月度调仓在 2020-03-02 ~ 2020-03-17 等极端暴跌月难以及时响应；增设周频检查，仅在 `000300.XSHG` 出现 `vol10 / vol120 >= 1.85` 且跌破 `MA60` 时
       触发一次危机刹车（将非防御权益/商品仓位立刻减持 `40%` 并停泊 `511360`，直到 `vol10 / vol120 < 1.35` 自动恢复），95% 以上平静期零干扰低换手，专门斩断极端左尾。

严格防未来函数设计：
  - 所有协方差、相关性、MA90 与 `vol10/vol120` 波动比均严格基于 `attribute_history(..., df=True)` T-1 截断数据；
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
    'name': 'Track D: Core 压舱石深化 v13',
    'category': 'factory_track_d',
    'description': 'Track D v13：w12_d2 1x净费基准、非对称下行半协方差HRP、债熊久期软减半护盾、周频波动突刺急刹',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

RATE_LONG_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG', '511520.XSHG'}
CREDIT_BOND_CODES = {'511220.XSHG'}
ALL_BOND_CODES = RATE_LONG_BOND_CODES | CREDIT_BOND_CODES
GOLD_CODES = {'518880.XSHG', '159934.XSHE'}
COMMODITY_EXTRA_CODES = {'159985.XSHE', '159980.XSHE', '159981.XSHE'}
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

    g.cov_window = 72
    g.abs_band = 0.06
    g.rel_band = 0.18
    g.max_long_bond_weight = 0.29
    g.max_credit_bond_weight = 0.16
    g.max_total_bond_weight = 0.38
    g.ewma_weight = 0.60
    g.ewma_halflife = 36.0
    g.core_cov_mode = 'lw_ewma'               # 'lw_ewma' | 'lw_downside36'
    g.equity_only_corr_guard = True
    g.corr_guard_mode = 'downside_days'
    g.corr_exclude_commodities = True
    g.corr_spike_thresh = 0.27
    g.corr_trim_frac = 0.35
    g.include_commodity_quad = True
    g.include_credit_quad = True
    g.bond_sleeve_mode = 'dual_quad'
    g.bond_switch_ma = 90
    g.bond_bear_duration_taper = False
    g.bond_bear_rate_cap = 0.16
    g.bond_bear_total_cap = 0.28
    g.excess_reinvest_frac = 0.58
    g.crisis_vol_brake = False
    g.crisis_vol_trigger = 1.85
    g.crisis_vol_release = 1.35
    g.crisis_vol_trim = 0.40
    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0
    g.cost_stress_mult = 1.0

    g._crisis_brake_active = False
    g._last_rebal_date = None

    g.asset_groups = {
        'A股宽基': ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE'],
        '红利价值': ['510880.XSHG', '515080.XSHG', '512890.XSHG'],
        '利率信用债': ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG', '511380.XSHG'],
        '黄金商品': ['518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE'],
        '海外QDII': ['513500.XSHG', '513100.XSHG'],
        '短债盾牌': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_monthly(rebalance_core_v13, monthday=1, time='open')
    run_weekly(on_weekly_crisis_check, weekday=1, time='open')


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


def _downside_ewma_cov_ann(mat, halflife=36.0):
    t, _ = mat.shape
    alpha = 1.0 - np.exp(-np.log(2.0) / max(1.0, float(halflife)))
    w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
    w /= w.sum()
    neg = np.minimum(mat, 0.0)
    cov_dn = 2.0 * ((neg * w[:, None]).T @ neg) * 244.0
    cov_sym = ewma_cov(mat, halflife=float(halflife), annualize=244.0)
    cov = 0.70 * cov_dn + 0.30 * cov_sym
    cov = 0.5 * (cov + cov.T)
    vals, vecs = np.linalg.eigh(cov)
    vals = np.maximum(vals, 1e-8)
    return (vecs * vals) @ vecs.T


def _compute_core_weights_from_rets(rets_df, ewma_weight=0.60, ewma_halflife=36.0, cov_mode='lw_ewma'):
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_ew = float(np.clip(float(ewma_weight), 0.0, 1.0))
    cmode = str(cov_mode).lower()
    if w_ew > 0.0:
        if cmode == 'lw_downside36':
            cov_ew = _downside_ewma_cov_ann(rets_df.values, halflife=float(ewma_halflife))
        else:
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


def _cap_bond_sleeves(target_w, max_rate=0.29, max_credit=0.16, max_total=0.38):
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


def _is_bond_bear(rate_closes, switch_ma=90):
    if rate_closes is None or len(rate_closes) < int(switch_ma):
        return False
    return bool(float(rate_closes.iloc[-1]) <= float(rate_closes.iloc[-int(switch_ma):].mean()))


def _detect_crisis_vol_state(mkt_closes, trigger_ratio=1.85, release_ratio=1.35, was_active=False):
    if mkt_closes is None or len(mkt_closes) < 122:
        return False
    rets = mkt_closes.pct_change().dropna()
    if len(rets) < 120:
        return False
    v10 = float(rets.iloc[-10:].std() * np.sqrt(252.0))
    v120 = max(float(rets.iloc[-120:].std() * np.sqrt(252.0)), 0.08)
    ratio = v10 / v120
    if not was_active:
        below_ma60 = bool(float(mkt_closes.iloc[-1]) < float(mkt_closes.iloc[-60:].mean()))
        return bool(ratio >= float(trigger_ratio) and below_ma60)
    return bool(ratio >= float(release_ratio))


def on_weekly_crisis_check(context):
    if not bool(getattr(g, 'crisis_vol_brake', False)):
        return
    cur_dt = context.current_dt.date()
    if getattr(g, '_last_rebal_date', None) == cur_dt:
        return

    mdf = attribute_history('000300.XSHG', 130, '1d', ['close'], skip_paused=True, df=True)
    if mdf is None or mdf.empty:
        return
    mc = mdf['close'].dropna().astype(float)
    was_active = bool(getattr(g, '_crisis_brake_active', False))
    now_active = _detect_crisis_vol_state(
        mc,
        trigger_ratio=float(getattr(g, 'crisis_vol_trigger', 1.85)),
        release_ratio=float(getattr(g, 'crisis_vol_release', 1.35)),
        was_active=was_active,
    )
    if now_active == was_active:
        return

    g._crisis_brake_active = now_active
    if not now_active:
        rebalance_core_v13(context)
        return

    cur = get_current_data()
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    trim_frac = float(getattr(g, 'crisis_vol_trim', 0.40))
    for c, pos in list(context.portfolio.positions.items()):
        if pos.total_amount <= 0 or c in DEFENSIVE_KEEP_CODES:
            continue
        if _is_tradable(cur, c):
            order_target_value(c, float(pos.value) * (1.0 - trim_frac))

    shield_code, shield_px = _pick_first_tradable(cur, SHORT_BOND_SHIELD)
    if shield_code:
        avail = float(context.portfolio.available_cash)
        cur_v = float(context.portfolio.positions[shield_code].value) if shield_code in context.portfolio.positions else 0.0
        min_lot = shield_px * 105.0 if shield_px > 0 else 10500.0
        if avail > max(1000.0, min_lot):
            order_target_value(shield_code, cur_v + avail * 0.96)


def rebalance_core_v13(context):
    g._last_rebal_date = context.current_dt.date()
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

    cov_win = int(getattr(g, 'cov_window', 72))
    fetch_bars = max(cov_win + 10, switch_ma + 10, 105)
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

    w_arr, _ = _compute_core_weights_from_rets(
        rets_df,
        ewma_weight=getattr(g, 'ewma_weight', 0.60),
        ewma_halflife=getattr(g, 'ewma_halflife', 36.0),
        cov_mode=getattr(g, 'core_cov_mode', 'lw_ewma'),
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
    if bool(getattr(g, 'equity_only_corr_guard', True)) and avg_corr >= float(getattr(g, 'corr_spike_thresh', 0.27)):
        corr_triggered = True
        trim_frac = float(getattr(g, 'corr_trim_frac', 0.35))
        freed = 0.0
        for c in list(target_w.keys()):
            if c not in DEFENSIVE_KEEP_CODES:
                cut = target_w[c] * trim_frac
                target_w[c] -= cut
                freed += cut
        if shield_code and freed > 0.0:
            target_w[shield_code] = target_w.get(shield_code, 0.0) + freed

    if bool(getattr(g, 'crisis_vol_brake', False)) and bool(getattr(g, '_crisis_brake_active', False)):
        corr_triggered = True
        trim_c = float(getattr(g, 'crisis_vol_trim', 0.40))
        freed_c = 0.0
        for c in list(target_w.keys()):
            if c not in DEFENSIVE_KEEP_CODES:
                cut = target_w[c] * trim_c
                target_w[c] -= cut
                freed_c += cut
        if shield_code and freed_c > 0.0:
            target_w[shield_code] = target_w.get(shield_code, 0.0) + freed_c

    max_rate = float(getattr(g, 'max_long_bond_weight', 0.29))
    max_cred = float(getattr(g, 'max_credit_bond_weight', 0.16))
    max_tot = float(getattr(g, 'max_total_bond_weight', 0.38))
    excess_b = _cap_bond_sleeves(target_w, max_rate=max_rate, max_credit=max_cred, max_total=max_tot)

    reinvest_frac = float(getattr(g, 'excess_reinvest_frac', 0.58))
    to_shield_b = _reinvest_bond_excess(
        target_w,
        excess_b,
        reinvest_frac=reinvest_frac,
        prem_map=prem_map,
        soft_cap=soft_cap,
        corr_triggered=corr_triggered,
    )

    taper_excess = 0.0
    if bool(getattr(g, 'bond_bear_duration_taper', False)):
        rate_s = series_map.get('511260.XSHG')
        if rate_s is None and bond_fallback:
            rate_s = series_map.get(bond_fallback)
        if _is_bond_bear(rate_s, switch_ma=switch_ma):
            taper_excess = _cap_bond_sleeves(
                target_w,
                max_rate=float(getattr(g, 'bond_bear_rate_cap', 0.16)),
                max_credit=max_cred,
                max_total=float(getattr(g, 'bond_bear_total_cap', 0.28)),
            )

    to_shield_tot = to_shield_b + taper_excess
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
        abs_band=float(getattr(g, 'abs_band', 0.06)),
        rel_band=float(getattr(g, 'rel_band', 0.18)),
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
