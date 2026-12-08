# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track D: Core 压舱石深化研究 v8（下行相关性防线紧高原2x / 商品象限防线失效修复 / 非对称下行半协方差HRP）
========================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 7 在 Track D 给出双突破与关键诊断：
    1. `w07_d3_downside_corr_guard_core`（仅在权益负收益日计算跨资产均值相关性）获得 **`+6.48% / -4.18% DD / Calmar 1.550 /
       Sharpe 1.961 / 11/11 正年`**，在 2024 年准确避开 `w06_d2` 股金齐涨误砍（2024 `+19.3%` vs `+13.2%`）；
    2. 诊断发现 `w07_d2` 与 `w06_d3` 逐比特重合（`496` 笔、`Calmar 1.609`）：因为加入抗通胀单商品象限（`159985/159980`）后
       拉低了全矩阵非对角均值相关性，导致 `corr_spike_thresh=0.32` 从未触发！
    3. `w07_d1` 提示 `abs_band=0.04, rel_band=0.12` 过紧会把换手拉升 38% 至 `589` 笔（Calmar 降至 `1.355`）。
  v8 在严格保持 `is_cov=True`、`gold_only` 与 `B4` 底座的前提下，检验三项进化假设：
    1. **`w07_d3`（`downside_days`）紧高原 + `2x` 成本复核（`w08_d1`）**：保持稳健偏离带下限（`0.045/0.13`）对窗口与权重做 `-20%` 紧扰动+`2x`成本；
    2. **修复 `w07_d2` 商品象限的相关性防线失灵（`corr_exclude_commodities=True` + `downside_days`, `w08_d2`）**：在计算危机相关性时
       仅围绕核心五象限（或设低阈值）衡量股-债-金危急同向度，使 `equity_only_corr_guard` 在保留抗通胀商品象限的同时真正于危机日生效；
    3. **非对称下行半协方差混合 HRP（`cov_mode='lw_downside_ewma30'`, `w08_d3`）**：用 `50% Ledoit-Wolf + 50% Downside-Semi-EWMA30`
       取代对称 EWMA 协方差，不再惩罚黄金/权益在牛市的向上爆发波动，仅对左尾同跌协方差聚类降权。

严格防未来函数设计：
  - 所有协方差/半协方差/相关性严格基于 `attribute_history(..., df=True)` T-1 截断数据；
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
    'name': 'Track D: Core 压舱石深化 v8',
    'category': 'factory_track_d',
    'description': 'Track D v8：下行相关性防线紧高原2x、修复商品象限相关性触发、非对称下行半协方差HRP',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

LONG_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG', '511520.XSHG'}
GOLD_CODES = {'518880.XSHG', '159934.XSHE'}
COMMODITY_EXTRA_CODES = {'159985.XSHE', '159980.XSHE', '159981.XSHE'}
SHORT_BOND_SHIELD = ['511360.XSHG', '511880.XSHG']
DEFENSIVE_KEEP_CODES = LONG_BOND_CODES | GOLD_CODES | set(SHORT_BOND_SHIELD)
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
    g.max_long_bond_weight = 0.30
    g.ewma_weight = 0.50
    g.ewma_halflife = 30.0
    g.cov_mode = 'lw_ewma30'           # 'lw_ewma30' | 'lw_downside_ewma30'
    g.equity_only_corr_guard = True
    g.corr_guard_mode = 'downside_days'
    g.corr_exclude_commodities = True
    g.corr_spike_thresh = 0.30
    g.corr_trim_frac = 0.30
    g.include_commodity_quad = False
    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0
    g.cost_stress_mult = 1.0

    g.asset_groups = {
        'A股宽基': ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE'],
        '红利价值': ['510880.XSHG', '515080.XSHG', '512890.XSHG'],
        '利率国债': ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG'],
        '黄金商品': ['518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE'],
        '海外QDII': ['513500.XSHG', '513100.XSHG'],
        '短债盾牌': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_monthly(rebalance_core_v8, monthday=1, time='open')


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


def _downside_ewma_cov(mat, halflife=30.0, annualize=244.0):
    """Asymmetric EWMA downside semi-covariance matrix floored for strict positive-definiteness."""
    x = np.asarray(mat, dtype=np.float64)
    valid = np.all(np.isfinite(x), axis=1)
    x = x[valid]
    t, n = x.shape
    if t <= 2:
        return np.eye(n, dtype=np.float64) * 0.04
    alpha = 1.0 - np.exp(-np.log(2.0) / max(1.0, float(halflife)))
    w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=np.float64)
    w /= np.sum(w)
    neg = np.minimum(x, 0.0)
    down_cov = 2.0 * ((neg * w[:, None]).T @ neg)
    sym_cov = ewma_cov(x, halflife=halflife, annualize=1.0)
    cov = 0.65 * down_cov + 0.35 * sym_cov
    ridge = max(1e-10, 1e-6 * (np.trace(cov) / max(1, n)))
    cov = cov + ridge * np.eye(n, dtype=np.float64)
    return cov * float(annualize)


def _compute_core_weights_from_rets(rets_df, ewma_weight=0.50, ewma_halflife=30.0, cov_mode='lw_ewma30'):
    """Pure testable weight solver ensuring is_cov=True is strictly respected."""
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_ew = float(np.clip(float(ewma_weight), 0.0, 1.0))
    if w_ew > 0.0:
        if str(cov_mode).lower() == 'lw_downside_ewma30':
            cov_ew = _downside_ewma_cov(rets_df.values, halflife=float(ewma_halflife), annualize=244.0)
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
        keep_cols = [c for c in rets_df.columns if c not in COMMODITY_EXTRA_CODES]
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


def rebalance_core_v8(context):
    cur = get_current_data()
    quad_cfg = [
        ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
        ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
        ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
        ('黄金商品', 1, ['518880.XSHG']),
        ('海外QDII', 2, ['513500.XSHG', '513100.XSHG']),
    ]
    if bool(getattr(g, 'include_commodity_quad', False)):
        quad_cfg.append(('抗通胀商品', 1, ['159985.XSHE', '159980.XSHE', '159981.XSHE']))

    cov_win = int(getattr(g, 'cov_window', 60))
    fetch_bars = max(cov_win + 10, 75)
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
        ewma_weight=getattr(g, 'ewma_weight', 0.50),
        ewma_halflife=getattr(g, 'ewma_halflife', 30.0),
        cov_mode=getattr(g, 'cov_mode', 'lw_ewma30'),
    )
    target_w = {c: float(w) * 0.98 for c, w in zip(rets_df.columns, w_arr) if float(w) > 0}

    prem_map = _get_t2_premium_map(context, list(target_w.keys()))
    if prem_map:
        target_w = apply_qdii_premium_guard(
            target_w,
            prem_map,
            soft_cap_pct=float(getattr(g, 'qdii_soft_cap', 3.0)),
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

    if bool(getattr(g, 'equity_only_corr_guard', True)) and avg_corr >= float(getattr(g, 'corr_spike_thresh', 0.30)):
        trim_frac = float(getattr(g, 'corr_trim_frac', 0.30))
        freed = 0.0
        for c in list(target_w.keys()):
            if c not in DEFENSIVE_KEEP_CODES:
                cut = target_w[c] * trim_frac
                target_w[c] -= cut
                freed += cut
        if shield_code and freed > 0.0:
            target_w[shield_code] = target_w.get(shield_code, 0.0) + freed

    max_lb = float(getattr(g, 'max_long_bond_weight', 0.30))
    lb_sum = sum(target_w.get(c, 0.0) for c in LONG_BOND_CODES)
    if lb_sum > max_lb and lb_sum > 1e-9:
        scale = max_lb / lb_sum
        excess = lb_sum - max_lb
        for c in list(target_w.keys()):
            if c in LONG_BOND_CODES:
                target_w[c] *= scale
        min_sh_val = shield_px * 105.0 if shield_px > 0 else 10500.0
        if shield_code and total_val * excess >= min_sh_val:
            target_w[shield_code] = target_w.get(shield_code, 0.0) + excess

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

    lb_final = sum(final_w.get(c, 0.0) for c in LONG_BOND_CODES)
    sh_final = sum(final_w.get(c, 0.0) for c in SHORT_BOND_SHIELD)
    record(
        long_bond_wt=round(lb_final * 100.0, 2),
        shield_wt=round(sh_final * 100.0, 2),
        avg_corr=round(avg_corr, 3),
    )
