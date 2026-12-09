# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track D: Core 压舱石深化研究 v11（债券上限溢出按比例再投入非债风险平价象限 / 利率-信用平滑权重切换）
========================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 10 在 Track D 完整通过 `w09_d3`（`511220` 城投债象限）双翼参数高原与 `2x` 成本测试：
    - `w10_d1`（`-20%+2x`）：`+5.42% / -2.76% DD / Calmar 1.961 / Sharpe 2.190 / 11/11 正年`；
    - `w10_d2`（`+20%+2x`）：`+4.54% / -2.20% DD / Calmar 2.068 / Sharpe 2.444 / 11/11 正年`。
  同时暴露出一项核心资金效率浪费：**HRP 按极低波动率给予债券 `~60%~70%` 原始权重，经 `B4`（`<=30%~38%`）硬顶裁剪后，
  所有超额权重 `excess_b`（高达 `30%~40%`）此前全部机械堆入 `~2%` 收益的短融 `511360` 现金池**，
  造成 `w09_d3` 常态下仅配置 `~20%` 权益/黄金/商品，年化收益被稀释至 `4.5%~5.4%`！
  v11 在严守 `is_cov=True`、`B4` 防低息债熊左尾及危机相关性守卫的前提下，检验三项精准结构优化：
    1. **常态债限溢出 `50%` 按风险平价比例再投入非债象限（`excess_reinvest_frac=0.50`, `w11_d1`）**：
       仅在未触发权益危机相关性飙升（`not corr_triggered`）时，将 `50%` 的 `excess_b` 按现有非债 HRP 权重比例分配至
       A 股/红利/黄金/抗通胀商品/QDII（若触发危机 `corr_guard` 则仍 100% 转入 `511360` 盾牌！），释放现金拖累并将 CAGR 抬升至 `~7%+`；
    2. **`80%` 再投入 + `5.5%` 组合事前波动率安全阀（`excess_reinvest_frac=0.80, target_vol_ann=0.055`, `w11_d2`）**：
       在高比例释放现金拖累的同时以事前 `5.5%` 协方差波动率上限防止组合风险漂移，守住 `MaxDD <= -4.0%` 与 `Sharpe >= 2.05`；
    3. **利率-信用单槽平滑倾斜（`bond_sleeve_mode='rate_credit_blend'`, `w11_d3`）+ `50%` 再投入**：
       吸取 `w10_d3` 二元切换 `511220` 在震荡底错失久期反弹的教训（`Calmar 1.510 HOLD`），保留 `30%` 债券总上限不稀释权益，
       但在 `511260 > MA90` 时维持 `70% 511260 + 30% 511220`，在 `511260 <= MA90` 债熊期平滑倾斜为 `35% 511260 + 65% 511220`。

严格防未来函数设计：
  - 所有协方差/相关性/MA90 信号严格基于 `attribute_history(..., df=True)` T-1 截断数据；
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
    'name': 'Track D: Core 压舱石深化 v11',
    'category': 'factory_track_d',
    'description': 'Track D v11：债限溢出50%/80%再投入非债风险平价象限(+事前5.5%波动封顶)、利率-信用平滑倾斜切换',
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

    g.cov_window = 60
    g.abs_band = 0.05
    g.rel_band = 0.15
    g.max_long_bond_weight = 0.26
    g.max_credit_bond_weight = 0.14
    g.max_total_bond_weight = 0.34
    g.ewma_weight = 0.50
    g.ewma_halflife = 30.0
    g.equity_only_corr_guard = True
    g.corr_guard_mode = 'downside_days'
    g.corr_exclude_commodities = True
    g.corr_spike_thresh = 0.30
    g.corr_trim_frac = 0.30
    g.include_commodity_quad = True
    g.include_credit_quad = True
    g.bond_sleeve_mode = 'dual_quad'         # 'dual_quad' | 'rate_credit_blend'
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
    run_monthly(rebalance_core_v11, monthday=1, time='open')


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
    """Redistribute a fraction of bond-cap excess pro-rata to non-bond, non-QDII-halted HRP assets during normal regimes."""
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
    """Blend single-sleeve bond allocation between 511260 and 511220 smoothly (70/30 bull, 35/65 bond-bear)."""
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


def rebalance_core_v11(context):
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

    vol_freed = _apply_core_vol_cap(target_w, rets_df, cov_mat, target_vol_ann=getattr(g, 'target_vol_ann', 0.0))
    to_shield_tot = to_shield_b + vol_freed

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
