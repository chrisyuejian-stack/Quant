# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track D: Core 压舱石深化研究 v26（连续线性因果拥挤度软衰减 Linear Taper Crowding）
=======================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 26–28 验证了 `w28_d5`（`cov_window=72, cvar_tilt_alpha=0.55, ar_subset='risk_on', ar_corr_gate=0.25`）在 11 年期录得
  **`+6.42% / -2.74% / Calmar 2.342 / Sharpe 2.059 / 验证 +26.75% / 11/11 正年（🟢 GREEN）`**，稳居 Core 全天候防守前沿。
  然而现役 Core 拥挤度守卫（`engine/crowding_monitor.py: compute_turnover_crowding_pct`）仍为硬阶跃（`pct >= 85% -> 0.75x`），
  在 84.9% 与 85.1% 分位之间产生 25% 目标权重跳跃与非必要调仓摩擦（而 Track A `w26_a3` 已验证 `linear_taper` 优于硬阶跃）。
  `v26` 严格遵守奥卡姆剃刀零参数膨胀原则（默认 `crowding_mode='step'` 向后兼容 `v25`），仅新增 `crowding_mode = 'linear_taper'`：
    - 复用现有 `crowding_pct_thresh`（如 85.0，起始下界固定为 `max(60.0, pct_thresh - 10.0)`）与 `crowding_mult`（0.75），
      在拥挤分位抬升期平滑连续缩仓并停泊短债盾牌，降低临界换手磨损并平滑净值回撤曲线。

严格防未来函数设计：
  - 所有协方差、CVaR95、Ulcer Index、下行相关性、成交额拥挤分位与吸收率均基于 `attribute_history(..., df=True)` T-1 截断数据；
  - 全部跨境 QDII 与商品 LOF 溢价严格采用 `get_trade_days(end_date=context.previous_date, count=2)[0]` 精确 T-2 滞后保护。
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

from engine.crowding_monitor import compute_cross_asset_absorption, compute_turnover_crowding_pct
from models.allocation import (
    apply_no_trade_band,
    apply_qdii_premium_guard,
    ewma_cov,
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
)


__QUANT_META__ = {
    'name': 'Track D: Core 压舱石深化 v26 (连续线性因果拥挤度软衰减)',
    'category': 'factory_track_d',
    'description': 'Track D v26：新增crowding_mode=linear_taper平滑化拥挤临界调仓摩擦',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

LOT_BUFFER = 1.02
RATE_LONG_BOND_CODES = {
    '511260.XSHG', '511010.XSHG', '511090.XSHG', '511130.XSHG',
    '511520.XSHG', '511270.XSHG', '511060.XSHG', '511020.XSHG',
    '159649.XSHE', '159650.XSHE', '511580.XSHG', '511100.XSHG',
}
CREDIT_BOND_CODES = {'511220.XSHG', '511030.XSHG'}
CB_BOND_CODES = {'511380.XSHG', '511180.XSHG'}
ALL_BOND_CODES = RATE_LONG_BOND_CODES | CREDIT_BOND_CODES
GOLD_CODES = {'518880.XSHG', '159934.XSHE'}
COMMODITY_EXTRA_CODES = {'159985.XSHE', '159980.XSHE', '159981.XSHE', '501018.XSHG', '161226.XSHE', '159518.XSHE'}
SHORT_BOND_SHIELD = ['511360.XSHG', '511880.XSHG']
DEFENSIVE_KEEP_CODES = ALL_BOND_CODES | GOLD_CODES | set(SHORT_BOND_SHIELD)
CASH_PROXY_CANDIDATES = ['511880.XSHG', '511360.XSHG']
PREMIUM_GUARD_CODES = {
    '513500.XSHG', '513100.XSHG', '513030.XSHG', '513520.XSHG', '513080.XSHG',
    '513530.XSHG', '159920.XSHE', '518880.XSHG', '159934.XSHE',
    '159985.XSHE', '159980.XSHE', '159981.XSHE', '164824.XSHE', '501018.XSHG', '161226.XSHE',
    '513880.XSHG', '159518.XSHE', '513730.XSHG', '520830.XSHG',
}
CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501', '164824', '501018', '161226', '159518', '520830')


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.cov_window = 86
    g.abs_band = 0.06
    g.rel_band = 0.18
    g.max_long_bond_weight = 0.29
    g.max_credit_bond_weight = 0.16
    g.max_total_bond_weight = 0.38
    g.max_single_weight = 0.28                # Hard cap on any non-shield/non-cash ETF (<=0 disables)
    g.ewma_weight = 0.60
    g.ewma_halflife = 36.0
    g.core_alloc_mode = 'hrp_cvar_ulcer_tilt' # 'hrp' | 'hrp_cvar_tilt' | 'hrp_cvar_ulcer_tilt'
    g.cvar_tilt_alpha = 0.45
    g.equity_only_corr_guard = True
    g.corr_guard_mode = 'downside_or_ar_soft' # 'downside_days' | 'downside_or_ar_soft'
    g.corr_exclude_commodities = True
    g.corr_spike_thresh = 0.27
    g.corr_trim_frac = 0.35
    g.ar_corr_win = 60
    g.ar_z_win = 252
    g.ar_z_thresh = 1.35
    g.ar_soft_floor = 0.74
    g.ar_full_history = True
    g.ar_corr_gate = 0.0
    g.ar_subset = 'all'                       # 'all' | 'risk_on'
    g.ar_hard_floor = 0.85
    g.include_commodity_quad = True
    g.include_credit_quad = True
    g.include_global_polar_quad = False
    g.include_cb_quad = False
    g.include_reit_quad = True
    g.include_em_energy_quad = False
    g.include_bond_ladder_quad = False
    g.include_rate_ladder_only = True
    g.include_cdb_ladder_quad = False
    g.bond_pool_mode = 'legacy'               # 'legacy' | 'rate_cdb_unified'
    g.include_em_clean_quad = True
    g.include_phase3_ortho_quad = False
    g.bond_bear_mode = 'confirmed_ma120'      # 'none' | 'confirmed_ma120'
    g.bond_switch_ma = 120
    g.bond_bear_r60_thresh = -0.005
    g.bond_bear_rate_cap = 0.16
    g.bond_bear_total_cap = 0.28
    g.excess_reinvest_frac = 0.58
    g.crowding_guard = True
    g.crowding_mode = 'step'                  # 'step' | 'linear_taper'
    g.crowding_hist_win = 252
    g.crowding_min_periods = 60
    g.crowding_pct_thresh = 85.0
    g.crowding_mult = 0.75
    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0
    g.cost_stress_mult = 1.0

    g.asset_groups = {
        'A股宽基': ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE'],
        '红利价值': ['510880.XSHG', '515080.XSHG', '512890.XSHG', '515100.XSHG', '159201.XSHE'],
        '利率信用转债': ['511260.XSHG', '511010.XSHG', '511520.XSHG', '511090.XSHG', '511130.XSHG', '511270.XSHG', '511060.XSHG', '511020.XSHG', '511580.XSHG', '159649.XSHE', '511220.XSHG', '511030.XSHG', '511380.XSHG'],
        '黄金商品': ['518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE', '501018.XSHG', '161226.XSHE', '159518.XSHE'],
        '海外全球': ['513500.XSHG', '513100.XSHG', '513030.XSHG', '513520.XSHG', '513080.XSHG', '513530.XSHG', '159920.XSHE', '164824.XSHE', '513880.XSHG', '513730.XSHG', '520830.XSHG'],
        '公募REITs': ['508056.XSHG', '508000.XSHG', '180101.XSHE', '180201.XSHE', '180801.XSHE'],
        '短债盾牌': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_monthly(rebalance_core_v26, monthday=1, time='open')


def process_initialize(context):
    _apply_cost_settings()


def _apply_cost_settings():
    mult = float(getattr(g, 'cost_stress_mult', 1.0))
    if abs(mult - 1.0) < 1e-9 and hasattr(g, 'cost_mult'):
        mult = float(getattr(g, 'cost_mult', 1.0))
    mult = max(0.1, mult)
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


def _resolve_t2_trade_date(prev_date):
    try:
        tds = list(get_trade_days(end_date=prev_date, count=2))
        if len(tds) >= 2:
            return tds[0]
    except Exception:
        pass
    return prev_date - datetime.timedelta(days=3)


def _get_t2_premium_map(context, codes):
    """Exact T-2 trading-day premium lookup for cross-tz QDII (and T-1 for domestic), unified across local & JQ cloud."""
    out = {}
    t2_date = None
    for c in codes:
        if c not in PREMIUM_GUARD_CODES:
            continue
        is_tz = c.startswith(CROSS_TZ_QDII_PREFIXES)
        if is_tz and t2_date is None:
            t2_date = _resolve_t2_trade_date(context.previous_date)
        query_end = t2_date if is_tz else context.previous_date
        try:
            df = get_extras('premium_rate', [c], end_date=query_end, count=3, df=True)
            if df is not None and not df.empty and c in df.columns:
                ser = df[c].dropna()
                if len(ser) >= 1:
                    out[c] = float(ser.iloc[-1])
                    continue
        except Exception as e:
            try:
                log.warn(f'[PREMIUM_GUARD] get_extras(premium_rate) failed for {c}: {e}')
            except Exception:
                pass
        try:
            nav = get_extras('unit_net_value', [c], end_date=query_end, count=5, df=True)
            if nav is not None and not nav.empty and c in nav.columns:
                sn = nav[c].dropna()
                if len(sn) > 0:
                    px = get_price(c, end_date=sn.index[-1], count=1, fields=['close'], fq=None)
                    if px is not None and not px.empty:
                        cv = float(px['close'].iloc[-1])
                        nv = float(sn.iloc[-1])
                        if nv > 0 and np.isfinite(cv):
                            out[c] = (cv / nv - 1.0) * 100.0
        except Exception as e:
            try:
                log.warn(f'[PREMIUM_GUARD] unit_net_value fallback failed for {c}: {e}')
            except Exception:
                pass
    return out


def _calc_cvar95_vec(rets_df):
    cvar_vals = []
    for c in rets_df.columns:
        arr = np.sort(rets_df[c].values)
        k = max(2, int(np.ceil(0.05 * len(arr))))
        es = max(0.0015, float(-np.mean(arr[:k])))
        cvar_vals.append(es)
    return np.asarray(cvar_vals, dtype=float)


def _calc_ulcer_vec(rets_df):
    ulcer_vals = []
    for c in rets_df.columns:
        r = rets_df[c].values
        nav = np.cumprod(1.0 + r)
        peaks = np.maximum.accumulate(nav)
        dd = (nav / peaks) - 1.0
        ui = max(0.002, float(np.sqrt(np.mean(dd * dd))))
        ulcer_vals.append(ui)
    return np.asarray(ulcer_vals, dtype=float)


def _compute_core_weights_from_rets(
    rets_df,
    ewma_weight=0.60,
    ewma_halflife=36.0,
    alloc_mode='hrp_cvar_tilt',
    cvar_tilt_alpha=0.45,
):
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_ew = float(np.clip(float(ewma_weight), 0.0, 1.0))
    if w_ew > 0.0:
        cov_ew = ewma_cov(rets_df.values, halflife=float(ewma_halflife), annualize=244.0)
        cov_mat = (1.0 - w_ew) * cov_lw + w_ew * cov_ew
    else:
        cov_mat = cov_lw
    w_hrp = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    am = str(alloc_mode).lower()
    if am in ('hrp_cvar_tilt', 'hrp_cvar_ulcer_tilt') and len(rets_df) >= 20:
        alpha = float(np.clip(float(cvar_tilt_alpha), 0.0, 0.8))
        cvar_v = _calc_cvar95_vec(rets_df)
        inv_cvar = 1.0 / np.clip(cvar_v, 0.0015, None)
        rel_safety = inv_cvar / np.mean(inv_cvar)
        if am == 'hrp_cvar_ulcer_tilt':
            ulcer_v = _calc_ulcer_vec(rets_df)
            inv_ulc = 1.0 / np.clip(ulcer_v, 0.002, None)
            rel_ulc = inv_ulc / np.mean(inv_ulc)
            rel_safety = 0.60 * rel_safety + 0.40 * rel_ulc
        w_tail = w_hrp * np.clip(rel_safety, 0.55, 1.45)
        if np.sum(w_tail) > 0:
            w_tail /= np.sum(w_tail)
            w_hrp = (1.0 - alpha) * w_hrp + alpha * w_tail
            w_hrp /= np.sum(w_hrp)
    return w_hrp, cov_mat


def _compute_avg_corr(rets_df, mode='downside_days', exclude_commodities=True):
    sub_df = rets_df
    if exclude_commodities:
        keep_cols = [c for c in rets_df.columns if c not in COMMODITY_EXTRA_CODES and c not in CREDIT_BOND_CODES]
        if len(keep_cols) >= 3:
            sub_df = rets_df[keep_cols]
    if str(mode).lower() in ('downside_days', 'downside_or_ar_soft'):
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


def _compute_soft_absorption_trim(
    rets_full,
    corr_win=60,
    z_win=252,
    z_thresh=1.35,
    soft_floor=0.74,
    hard_floor=0.85,
    exclude_commodities=True,
    corr_gate=0.0,
    ar_subset='all',
):
    if rets_full is None or rets_full.empty:
        return 0.0, 0.0, 0.0
    sub = rets_full
    keep_cols = list(rets_full.columns)
    if str(ar_subset).lower() == 'risk_on':
        keep_cols = [c for c in keep_cols if c not in DEFENSIVE_KEEP_CODES]
    if exclude_commodities:
        keep_cols = [c for c in keep_cols if c not in COMMODITY_EXTRA_CODES and c not in CREDIT_BOND_CODES]
    if len(keep_cols) >= 3:
        sub = rets_full[keep_cols]
    if sub.shape[1] < 3 or len(sub) < int(corr_win) + 5:
        return 0.0, 0.0, 0.0
    ab = compute_cross_asset_absorption(
        sub.iloc[-(int(z_win) + int(corr_win) + 5):],
        corr_win=int(corr_win),
        z_win=int(z_win),
        min_assets=3,
    )
    if ab is None or ab.empty:
        return 0.0, 0.0, 0.0
    ar_v = ab['absorption_ratio'].iloc[-1]
    z_v = ab['absorption_zscore'].iloc[-1]
    c_v = ab['mean_pairwise_corr'].iloc[-1]
    ar_f = float(ar_v) if np.isfinite(ar_v) else 0.0
    z_f = float(z_v) if np.isfinite(z_v) else 0.0
    c_f = float(c_v) if np.isfinite(c_v) else 0.0
    trim = 0.0
    if np.isfinite(ar_v) and ar_f >= float(soft_floor):
        span = max(0.02, float(hard_floor) - float(soft_floor))
        sev = float(np.clip((ar_f - float(soft_floor)) / span, 0.0, 1.0))
        trim = max(trim, 0.15 + 0.20 * sev)
    corr_ok = (float(corr_gate) <= 0.0) or (np.isfinite(c_v) and c_f >= float(corr_gate))
    if corr_ok and np.isfinite(z_v) and z_f >= float(z_thresh):
        trim = max(trim, 0.25)
    return trim, ar_f, z_f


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


def _is_confirmed_bond_bear(rate_closes, switch_ma=120, r60_thresh=-0.005):
    ma_n = int(switch_ma)
    if rate_closes is None or len(rate_closes) < max(ma_n, 62):
        return False
    below_ma = float(rate_closes.iloc[-1]) <= float(rate_closes.iloc[-ma_n:].mean())
    r60 = float(rate_closes.iloc[-1] / rate_closes.iloc[-61] - 1.0)
    return bool(below_ma and r60 < float(r60_thresh))


def rebalance_core_v26(context):
    cur = get_current_data()
    switch_ma = max(60, int(getattr(g, 'bond_switch_ma', 120)))
    guard_mode = str(getattr(g, 'corr_guard_mode', 'downside_days')).lower()
    ar_corr_win = int(getattr(g, 'ar_corr_win', 60))
    ar_z_win = int(getattr(g, 'ar_z_win', 252))
    cov_win = int(getattr(g, 'cov_window', 86))
    fetch_bars = max(cov_win + 10, switch_ma + 10, 130)
    crowd_guard = bool(getattr(g, 'crowding_guard', True))
    crowd_hw = int(getattr(g, 'crowding_hist_win', 252))
    if guard_mode == 'downside_or_ar_soft':
        fetch_bars = max(fetch_bars, ar_corr_win + ar_z_win + 10)
    if crowd_guard:
        fetch_bars = max(fetch_bars, crowd_hw + 25)

    quad_cfg = [
        ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
        ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG', '515100.XSHG']),
        ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511520.XSHG', '511090.XSHG']),
        ('黄金商品', 1, ['518880.XSHG']),
        ('海外美股', 2, ['513500.XSHG', '513100.XSHG']),
    ]
    if bool(getattr(g, 'include_commodity_quad', True)):
        quad_cfg.append(('抗通胀商品', 1, ['159985.XSHE', '159980.XSHE', '159981.XSHE']))
    if bool(getattr(g, 'include_credit_quad', True)):
        quad_cfg.append(('信用城投', 1, ['511220.XSHG', '511030.XSHG']))

    opt_quads = []
    if bool(getattr(g, 'include_rate_ladder_only', False)):
        if str(getattr(g, 'bond_pool_mode', 'legacy')).lower() == 'rate_cdb_unified':
            opt_quads.append(('纯利率久期阶梯', 2, ['511010.XSHG', '511580.XSHG', '159649.XSHE', '511020.XSHG', '511270.XSHG', '511130.XSHG', '511060.XSHG']))
        else:
            opt_quads.append(('纯利率久期阶梯', 2, ['511010.XSHG', '511270.XSHG', '511130.XSHG', '511060.XSHG']))
    elif bool(getattr(g, 'include_bond_ladder_quad', False)):
        opt_quads.append(('久期信用阶梯', 2, ['511010.XSHG', '511270.XSHG', '511030.XSHG', '511130.XSHG']))
    if bool(getattr(g, 'include_cdb_ladder_quad', False)):
        opt_quads.append(('国开政金债梯', 2, ['159649.XSHE', '511580.XSHG', '511020.XSHG']))
    if bool(getattr(g, 'include_global_polar_quad', False)):
        opt_quads.append(('欧亚港QDII', 2, ['513030.XSHG', '513520.XSHG', '513080.XSHG', '513530.XSHG', '159920.XSHE']))
    if bool(getattr(g, 'include_cb_quad', False)):
        opt_quads.append(('可转债凸', 1, ['511380.XSHG', '511180.XSHG']))
    if bool(getattr(g, 'include_reit_quad', False)):
        opt_quads.append(('公募REITs', 1, ['508056.XSHG', '508000.XSHG', '180101.XSHE', '180201.XSHE', '180801.XSHE']))
    if bool(getattr(g, 'include_em_clean_quad', False)):
        opt_quads.append(('新兴印度日经', 1, ['164824.XSHE', '513880.XSHG']))
        opt_quads.append(('标普油气', 1, ['159518.XSHE']))
    elif bool(getattr(g, 'include_em_energy_quad', False)):
        opt_quads.append(('新兴印度', 1, ['164824.XSHE']))
        opt_quads.append(('全球能源白银', 1, ['501018.XSHG', '161226.XSHE']))
    if bool(getattr(g, 'include_phase3_ortho_quad', False)):
        opt_quads.append(('自由现金流', 1, ['159201.XSHE']))
        opt_quads.append(('东盟科技', 1, ['513730.XSHG']))
        opt_quads.append(('沙特QDII', 1, ['520830.XSHG']))

    series_map = {}
    money_map = {}
    valid_codes = []
    bond_fallback = None
    for qname, max_picks, cands in quad_cfg:
        picked = 0
        for c in cands:
            if picked >= max_picks:
                break
            if not _is_tradable(cur, c):
                continue
            flds = ['close', 'money'] if crowd_guard else ['close']
            df = attribute_history(c, fetch_bars, '1d', flds, skip_paused=True, df=True)
            if df is None or len(df) < cov_win + 2:
                continue
            s = df['close'].dropna().astype(float)
            if len(s) < cov_win + 2 or s.iloc[-1] <= 0:
                continue
            series_map[c] = s
            if crowd_guard and 'money' in df.columns:
                money_map[c] = df['money'].astype(float)
            valid_codes.append(c)
            if qname == '利率国债' and bond_fallback is None:
                bond_fallback = c
            picked += 1

    for _, max_picks, cands in opt_quads:
        picked = 0
        for c in cands:
            if picked >= max_picks:
                break
            if not _is_tradable(cur, c) or c in series_map:
                continue
            flds = ['close', 'money'] if crowd_guard else ['close']
            df = attribute_history(c, fetch_bars, '1d', flds, skip_paused=True, df=True)
            if df is None or len(df) < cov_win + 2:
                continue
            s = df['close'].dropna().astype(float)
            if len(s) < cov_win + 2 or s.iloc[-1] <= 0:
                continue
            test_map = dict(series_map)
            test_map[c] = s
            if len(pd.DataFrame(test_map).dropna()) >= cov_win + 2:
                series_map[c] = s
                if crowd_guard and 'money' in df.columns:
                    money_map[c] = df['money'].astype(float)
                valid_codes.append(c)
                picked += 1

    if len(valid_codes) < 3:
        return

    px_df = pd.DataFrame(series_map).dropna()
    rets_full = px_df.pct_change().dropna()
    rets_df = rets_full.iloc[-cov_win:]
    if len(rets_df) < max(30, cov_win // 2):
        return
    rets_ar = pd.DataFrame(series_map).sort_index().pct_change(fill_method=None) if bool(getattr(g, 'ar_full_history', True)) else rets_full

    w_arr, _ = _compute_core_weights_from_rets(
        rets_df,
        ewma_weight=getattr(g, 'ewma_weight', 0.60),
        ewma_halflife=getattr(g, 'ewma_halflife', 36.0),
        alloc_mode=getattr(g, 'core_alloc_mode', 'hrp_cvar_tilt'),
        cvar_tilt_alpha=getattr(g, 'cvar_tilt_alpha', 0.45),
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

    excl_comm = bool(getattr(g, 'corr_exclude_commodities', True))
    avg_corr = _compute_avg_corr(rets_df, mode=guard_mode, exclude_commodities=excl_comm)
    ar_trim = 0.0
    ar_val = 0.0
    if guard_mode == 'downside_or_ar_soft':
        ar_trim, ar_val, _ = _compute_soft_absorption_trim(
            rets_ar,
            corr_win=ar_corr_win,
            z_win=ar_z_win,
            z_thresh=float(getattr(g, 'ar_z_thresh', 1.35)),
            soft_floor=float(getattr(g, 'ar_soft_floor', 0.74)),
            hard_floor=float(getattr(g, 'ar_hard_floor', 0.85)),
            exclude_commodities=excl_comm,
            corr_gate=float(getattr(g, 'ar_corr_gate', 0.0)),
            ar_subset=getattr(g, 'ar_subset', 'all'),
        )

    shield_code, shield_px = _pick_first_tradable(cur, SHORT_BOND_SHIELD)
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return

    corr_triggered = False
    base_trim = float(getattr(g, 'corr_trim_frac', 0.35)) if avg_corr >= float(getattr(g, 'corr_spike_thresh', 0.27)) else 0.0
    eff_trim = max(base_trim, ar_trim)
    if bool(getattr(g, 'equity_only_corr_guard', True)) and eff_trim > 0.0:
        corr_triggered = True
        freed = 0.0
        for c in list(target_w.keys()):
            if c not in DEFENSIVE_KEEP_CODES:
                cut = target_w[c] * eff_trim
                target_w[c] -= cut
                freed += cut
        if shield_code and freed > 0.0:
            target_w[shield_code] = target_w.get(shield_code, 0.0) + freed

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
    if str(getattr(g, 'bond_bear_mode', 'none')).lower() == 'confirmed_ma120':
        rate_s = series_map.get('511260.XSHG')
        if rate_s is None and bond_fallback:
            rate_s = series_map.get(bond_fallback)
        if _is_confirmed_bond_bear(
            rate_s,
            switch_ma=switch_ma,
            r60_thresh=float(getattr(g, 'bond_bear_r60_thresh', -0.005)),
        ):
            taper_excess = _cap_bond_sleeves(
                target_w,
                max_rate=float(getattr(g, 'bond_bear_rate_cap', 0.16)),
                max_credit=max_cred,
                max_total=float(getattr(g, 'bond_bear_total_cap', 0.28)),
            )

    crowd_excess = 0.0
    if crowd_guard and len(money_map) >= 2:
        mdf_c = pd.DataFrame(money_map).sort_index().iloc[-(crowd_hw + 25):]
        pct_df = compute_turnover_crowding_pct(
            mdf_c,
            short_win=20,
            hist_win=crowd_hw,
            min_periods=int(getattr(g, 'crowding_min_periods', 60)),
        )
        if pct_df is not None and not pct_df.empty:
            cmode = str(getattr(g, 'crowding_mode', 'step')).lower()
            pth = float(getattr(g, 'crowding_pct_thresh', 90.0))
            cmult = float(np.clip(float(getattr(g, 'crowding_mult', 0.75)), 0.25, 1.0))
            lo_pct = max(60.0, pth - 10.0)
            span_pct = max(1.0, 100.0 - lo_pct)
            last_p = pct_df.iloc[-1]
            exempt_crowd = ALL_BOND_CODES | set(SHORT_BOND_SHIELD) | set(CASH_PROXY_CANDIDATES)
            for c in list(target_w.keys()):
                if c in exempt_crowd:
                    continue
                pv = last_p.get(c, np.nan)
                if not np.isfinite(pv):
                    continue
                fp = float(pv)
                if cmode == 'linear_taper':
                    if fp > lo_pct:
                        frac = float(np.clip((fp - lo_pct) / span_pct, 0.0, 1.0))
                        eff_mult = float(1.0 - frac * (1.0 - cmult))
                        cut = target_w[c] * (1.0 - eff_mult)
                        target_w[c] -= cut
                        crowd_excess += cut
                elif fp >= pth:
                    cut = target_w[c] * (1.0 - cmult)
                    target_w[c] -= cut
                    crowd_excess += cut

    single_cap_excess = 0.0
    max_single = float(getattr(g, 'max_single_weight', 0.35) or 0.0)
    if max_single > 0.0:
        exempt_single = set(SHORT_BOND_SHIELD) | set(CASH_PROXY_CANDIDATES)
        for c in list(target_w.keys()):
            if c in exempt_single:
                continue
            w = float(target_w[c])
            if w > max_single:
                single_cap_excess += (w - max_single)
                target_w[c] = max_single

    to_shield_tot = to_shield_b + taper_excess + crowd_excess + single_cap_excess
    min_sh_val = shield_px * 100.0 * LOT_BUFFER if shield_px > 0 else 10200.0
    if shield_code and total_val * to_shield_tot >= min_sh_val:
        target_w[shield_code] = target_w.get(shield_code, 0.0) + to_shield_tot

    cash_proxy, proxy_px = _pick_first_tradable(cur, CASH_PROXY_CANDIDATES)
    invested_tot = sum(target_w.values())
    residual_w = max(0.0, 0.98 - invested_tot)
    min_lot_val = proxy_px * 100.0 * LOT_BUFFER if proxy_px > 0 else 10200.0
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

    exempt_rec = set(SHORT_BOND_SHIELD) | set(CASH_PROXY_CANDIDATES)
    non_cash_wts = [float(v) for k, v in final_w.items() if k not in exempt_rec]
    max_single_wt = max(non_cash_wts) if non_cash_wts else 0.0
    lb_final = sum(final_w.get(c, 0.0) for c in ALL_BOND_CODES)
    sh_final = sum(final_w.get(c, 0.0) for c in SHORT_BOND_SHIELD)
    record(
        long_bond_wt=round(lb_final * 100.0, 2),
        shield_wt=round(sh_final * 100.0, 2),
        max_single_wt=round(max_single_wt * 100.0, 2),
        avg_corr=round(avg_corr, 3),
        ar_ratio=round(ar_val, 3),
    )
