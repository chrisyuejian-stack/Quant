# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track D: Core 压舱石深化研究 v1（B4+B6 / CVaR-HRP / 相关性突变防御）
============================================================================================
经济学假设（Economic Hypothesis）：
  在课题 005 确认 `B4 长债硬顶 30% → 短融 511360` 为低利率债熊最优防线后，本策略进一步探索
  三条面向未来十年低利率与通胀反复宏观环境的 Core 压舱石深化路径（全部以 B4 为底座）：
    1. `b4_plus_b6`: 将 B4（30% 长债硬顶转短融）与 B6（抗通胀商品象限扩容：黄金+豆粕+有色+能化）结合，
       验证长债封顶后能否把 B6 的最大回撤压回 -5% 以内，同时保留其 12/12 全正与通胀增厚能力；
    2. `cvar_hrp`: 将 HRP 树内方差风险平价升级为 95% 预期尾部损失（CVaR / Expected Shortfall）逆权，
       在左尾肥尾资产（如权益暴跌或商品急杀）上分配更保守的仓位；
    3. `corr_spike_guard`: 跨资产相关性飙升防御——当五象限平均两两相关性相对自身滚动均值飙升
       超过阈值（如 2022 股债双杀相关性转正）时，将非短债风险预算统一缩减 25% 至短融 511360。

严格防未来函数设计：
  - 所有协方差/CVaR/相关性严格使用 T-1 截断窗口；
  - 跨时区 QDII 溢价严格使用 T-2（`count=3`, `iloc[-2]`）滞后保护。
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

from models.allocation import (
    apply_no_trade_band,
    apply_qdii_premium_guard,
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
)


__QUANT_META__ = {
    'name': 'Track D: Core 压舱石深化 v1 (B4+B6 / CVaR-HRP / CorrSpike)',
    'category': 'factory_track_d',
    'description': '以 B4(30%长债硬顶转短融511360) 为底座，探索 B6 抗通胀商品扩容、CVaR 尾部风险平价与相关性突变防御',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

LONG_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG'}
SHORT_BOND_SHIELD = ['511360.XSHG', '511880.XSHG']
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

    set_slippage(PriceRelatedSlippage(0.001), type='fund')
    set_order_cost(
        OrderCost(open_tax=0, close_tax=0, open_commission=0.0001, close_commission=0.0001, min_commission=0.1),
        type='fund',
    )

    g.cov_window = 60
    g.abs_band = 0.05
    g.rel_band = 0.15
    g.max_long_bond_weight = 0.30
    g.commodity_mode = 'gold_only'      # 'gold_only' | 'gold_soy_metal'
    g.risk_measure = 'variance'         # 'variance' | 'cvar95'
    g.corr_spike_guard = False          # True: avg pairwise corr > threshold trims risky by 25%
    g.corr_spike_thresh = 0.28
    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0

    g.asset_groups = {
        'A股宽基': ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE'],
        '红利价值': ['510880.XSHG', '515080.XSHG', '512890.XSHG'],
        '利率国债': ['511260.XSHG', '511010.XSHG', '511090.XSHG'],
        '黄金商品': ['518880.XSHG', '159934.XSHE', '159985.XSHE', '159980.XSHE', '159981.XSHE'],
        '海外QDII': ['513500.XSHG', '513100.XSHG'],
        '短债盾牌': ['511360.XSHG', '511880.XSHG'],
    }

    run_monthly(rebalance_core_next, monthday=1, time='open')


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def _get_t2_premium_map(context, codes):
    out = {}
    for c in codes:
        if c not in PREMIUM_GUARD_CODES:
            continue
        try:
            # Cross-timezone QDII strictly uses T-2 (count=3, iloc[-2]); domestic uses T-1
            is_tz = c.startswith(CROSS_TZ_QDII_PREFIXES)
            df = get_extras('premium_rate', [c], end_date=context.previous_date, count=3 if is_tz else 1, df=True)
            if df is not None and not df.empty and c in df.columns:
                ser = df[c].dropna()
                if is_tz and len(ser) >= 2:
                    out[c] = float(ser.iloc[-2])
                elif (not is_tz) and len(ser) >= 1:
                    out[c] = float(ser.iloc[-1])
        except Exception:
            pass
    return out


def _cvar_scaled_cov(rets_df, base_cov):
    """Inflate asset diagonal vol by tail-loss ratio (CVaR95 / Gaussian CVaR95) while preserving correlation."""
    cov = np.asarray(base_cov, dtype=np.float64).copy()
    scales = np.ones(len(rets_df.columns), dtype=np.float64)
    # For standard normal, ES_95 = phi(1.645)/0.05 = 2.0627 * sigma
    for idx, col in enumerate(rets_df.columns):
        r = rets_df[col].dropna().values
        if len(r) < 30:
            continue
        std = float(np.std(r))
        if std < 1e-8:
            continue
        k = max(2, int(round(len(r) * 0.05)))
        worst = np.sort(r)[:k]
        emp_es = float(-np.mean(worst))
        gauss_es = 2.0627 * std
        ratio = emp_es / gauss_es if gauss_es > 1e-9 else 1.0
        scales[idx] = float(np.clip(ratio, 0.85, 2.2))
    return cov * np.outer(scales, scales)


def rebalance_core_next(context):
    cur = get_current_data()
    comm_mode = str(getattr(g, 'commodity_mode', 'gold_only')).lower()
    if comm_mode == 'gold_soy_metal':
        comm_quad = ('黄金商品', 3, ['518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE', '159934.XSHE'])
    else:
        comm_quad = ('黄金商品', 1, ['518880.XSHG', '159934.XSHE'])

    quad_cfg = [
        ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
        ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
        ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG']),
        comm_quad,
        ('海外QDII', 2, ['513500.XSHG', '513100.XSHG']),
    ]

    cov_win = int(getattr(g, 'cov_window', 60))
    fetch_bars = max(cov_win + 10, 75)
    series_map = {}
    valid_codes = []
    for _, max_picks, cands in quad_cfg:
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
            picked += 1

    if len(valid_codes) < 3:
        return

    px_df = pd.DataFrame(series_map).dropna()
    rets_df = px_df.pct_change().dropna().iloc[-cov_win:]
    if len(rets_df) < max(30, cov_win // 2):
        return

    cov_mat = ledoit_wolf_cov(rets_df.values)
    if str(getattr(g, 'risk_measure', 'variance')).lower() == 'cvar95':
        cov_mat = _cvar_scaled_cov(rets_df, cov_mat)

    w_arr = hierarchical_risk_parity_hrp(cov_mat)
    target_w = {c: float(w) for c, w in zip(rets_df.columns, w_arr)}

    # T-2 QDII premium guard (overflow routed to bond/shield)
    prem_map = _get_t2_premium_map(context, list(target_w.keys()))
    safe_dest = None
    for sc in SHORT_BOND_SHIELD:
        if _is_tradable(cur, sc):
            safe_dest = sc
            break
    if prem_map:
        target_w, _ = apply_qdii_premium_guard(
            target_w,
            prem_map,
            soft_cap=float(getattr(g, 'qdii_soft_cap', 3.0)),
            hard_halt=float(getattr(g, 'qdii_hard_halt', 6.0)),
            safe_asset=safe_dest or '511260.XSHG',
        )

    # Optional Cross-Asset Correlation Spike Guard (e.g. 2022 stock-bond dual crash)
    avg_corr = 0.0
    corr_m = rets_df.corr().values
    n_c = corr_m.shape[0]
    if n_c >= 3:
        off_diag = [corr_m[i, j] for i in range(n_c) for j in range(i + 1, n_c) if np.isfinite(corr_m[i, j])]
        avg_corr = float(np.mean(off_diag)) if off_diag else 0.0

    if bool(getattr(g, 'corr_spike_guard', False)) and avg_corr >= float(getattr(g, 'corr_spike_thresh', 0.28)):
        trim_frac = 0.25
        freed = 0.0
        for c in list(target_w.keys()):
            if c not in SHORT_BOND_SHIELD:
                cut = target_w[c] * trim_frac
                target_w[c] -= cut
                freed += cut
        if safe_dest and freed > 0:
            target_w[safe_dest] = target_w.get(safe_dest, 0.0) + freed

    # B4 Hard Cap on Long Bonds -> Short-Bond Shield (511360 / 511880)
    max_lb = float(getattr(g, 'max_long_bond_weight', 0.30))
    lb_sum = sum(target_w.get(c, 0.0) for c in LONG_BOND_CODES)
    if lb_sum > max_lb and lb_sum > 1e-9:
        scale = max_lb / lb_sum
        excess = lb_sum - max_lb
        for c in list(target_w.keys()):
            if c in LONG_BOND_CODES:
                target_w[c] *= scale
        if safe_dest:
            target_w[safe_dest] = target_w.get(safe_dest, 0.0) + excess

    # Apply no-trade band & execute sell-first then buy
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    cur_w = {c: float(pos.value) / total_val for c, pos in context.portfolio.positions.items() if pos.total_amount > 0}
    exec_w = apply_no_trade_band(
        cur_w,
        target_w,
        abs_band=float(getattr(g, 'abs_band', 0.05)),
        rel_band=float(getattr(g, 'rel_band', 0.15)),
    )

    # Sells first
    for c, cw in cur_w.items():
        tw = float(exec_w.get(c, 0.0))
        if tw < cw - 1e-4 and _is_tradable(cur, c):
            order_target_value(c, tw * total_val)

    # Buys with 99.5% cash buffer
    for c, tw in sorted(exec_w.items(), key=lambda kv: kv[1]):
        cw = float(cur_w.get(c, 0.0))
        if tw > cw + 1e-4 and _is_tradable(cur, c):
            avail = float(context.portfolio.available_cash)
            cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
            need = tw * total_val * 0.995 - cur_v
            if need > 1000.0 and avail > 1000.0:
                order_target_value(c, cur_v + min(need, avail * 0.99))

    lb_final = sum(target_w.get(c, 0.0) for c in LONG_BOND_CODES)
    sh_final = sum(target_w.get(c, 0.0) for c in SHORT_BOND_SHIELD)
    record(
        long_bond_wt=round(lb_final * 100.0, 2),
        shield_wt=round(sh_final * 100.0, 2),
        avg_corr=round(avg_corr, 3),
    )
