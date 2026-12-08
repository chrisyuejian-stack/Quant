# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track D: Core 压舱石深化研究 v5（LW+EWMA30高原 / 仅缩权益相关性防御+CVaR95）
=================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 4 跑出全场夏普第一名 `w04_d2_hrp_b4_ewma_blend`（`50% Ledoit-Wolf + 50% EWMA30` 混合协方差输入真 HRP）：
  11 年（`2015~2025`）取得 **`11/11` 全自然年正收益**、MaxDD 创历史新低 **`-4.18%`**、Calmar **`1.570`**、
  Sharpe **`1.974`**（2022 股债双杀 `+1.0% / -1.6%`），仅 429 笔成交（¥653 费用），20% 拼装 V2 达 `+0.0996`。
  同时，Wave 4 清晰证伪淘汰了两项误区：
    - `w04_d3`（纯净 25% 等权收缩）因强塞权益/海外导致 MaxDD 扩至 `-8.34%`（Sharpe 跌至 `1.485`）；
    - `w04_d1`（全资产无差别相关性防御）在 2020-03 错砍了国债和黄金对冲腿（MaxDD `-6.37%`）。
  v5 在严格保持 `is_cov=True` 与 `gold_only + B4` 底座的前提下，检验三项进化假设：
    1. `w04_d2` -20% 严紧高原（`cov_window=48`, `ewma_weight=0.35`, `halflife=24d`, `max_long_bond=0.25`, `band=0.04/0.12`）；
    2. `w04_d2` +20% 宽松高原 + `2x` 成本压力（`cov_window=72`, `ewma_weight=0.65`, `halflife=36d`, `max_long_bond=0.35`, `band=0.06/0.18`, `2x cost`）；
    3. `lw_ewma30` + `CVaR95` 尾部校准 + **仅削减权益/QDII 相关性防御**（`equity_only_corr_guard=True`）：
       修正 `w04_d1` 错杀国债黄金的缺陷——仅当五象限平均相关 `>= 0.30` 时将 A 股与海外 QDII 削减 30% 转入短融 `511360`，
       严守国债与黄金零削减，同时放宽 `max_long_bond_weight=0.35` 并叠加 `cvar95`，冲击 CAGR `>= 7.2%` 且 MaxDD `<= -4.5%`。

严格防未来函数设计：
  - 所有协方差/相关性/CVaR 严格基于 `attribute_history(..., df=True)` T-1 截断数据；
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
    'name': 'Track D: Core 压舱石深化 v5 (EWMA Blend Plateau + Equity-Only CorrGuard + CVaR95)',
    'category': 'factory_track_d',
    'description': 'w04_d2 ±20%高原与2x成本复核、仅缩权益/QDII的相关性突变防御 + CVaR95 尾部校准',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

LONG_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG', '511520.XSHG'}
GOLD_CODES = {'518880.XSHG', '159934.XSHE'}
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
    g.ewma_weight = 0.50                # 0.50*EWMA + 0.50*LW
    g.ewma_halflife = 30.0
    g.risk_measure = 'variance'         # 'variance' | 'cvar95'
    g.equity_only_corr_guard = False
    g.corr_spike_thresh = 0.30
    g.corr_trim_frac = 0.30
    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0
    g.cost_stress_mult = 1.0

    g.asset_groups = {
        'A股宽基': ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE'],
        '红利价值': ['510880.XSHG', '515080.XSHG', '512890.XSHG'],
        '利率国债': ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG'],
        '黄金商品': ['518880.XSHG', '159934.XSHE'],
        '海外QDII': ['513500.XSHG', '513100.XSHG'],
        '短债盾牌': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_monthly(rebalance_core_v5, monthday=1, time='open')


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


def _cvar_scaled_cov(rets_df, base_cov):
    cov = np.asarray(base_cov, dtype=np.float64).copy()
    scales = np.ones(len(rets_df.columns), dtype=np.float64)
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


def _compute_core_weights_from_rets(rets_df, ewma_weight=0.50, ewma_halflife=30.0, risk_measure='variance'):
    """Pure testable weight solver ensuring is_cov=True is strictly respected."""
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_ew = float(np.clip(float(ewma_weight), 0.0, 1.0))
    if w_ew > 0.0:
        cov_ew = ewma_cov(rets_df.values, halflife=float(ewma_halflife), annualize=244.0)
        cov_mat = (1.0 - w_ew) * cov_lw + w_ew * cov_ew
    else:
        cov_mat = cov_lw
    if str(risk_measure).lower() == 'cvar95':
        cov_mat = _cvar_scaled_cov(rets_df, cov_mat)
    w_hrp = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    return w_hrp, cov_mat


def rebalance_core_v5(context):
    cur = get_current_data()
    quad_cfg = [
        ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
        ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
        ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
        ('黄金商品', 1, ['518880.XSHG', '159934.XSHE']),
        ('海外QDII', 2, ['513500.XSHG', '513100.XSHG']),
    ]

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
        risk_measure=getattr(g, 'risk_measure', 'variance'),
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

    avg_corr = 0.0
    corr_m = rets_df.corr().values
    n_c = corr_m.shape[0]
    if n_c >= 3:
        off_diag = [corr_m[i, j] for i in range(n_c) for j in range(i + 1, n_c) if np.isfinite(corr_m[i, j])]
        avg_corr = float(np.mean(off_diag)) if off_diag else 0.0

    shield_code, shield_px = _pick_first_tradable(cur, SHORT_BOND_SHIELD)
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return

    if bool(getattr(g, 'equity_only_corr_guard', False)) and avg_corr >= float(getattr(g, 'corr_spike_thresh', 0.30)):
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
