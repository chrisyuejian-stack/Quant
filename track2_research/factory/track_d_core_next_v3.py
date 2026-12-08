# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track D: Core 压舱石深化研究 v3（修复 is_cov=True 真 HRP + DeMiguel 收缩混合）
============================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 2 审计发现重要代码缺陷：`track_d_core_next_v2.py` 调用 `hierarchical_risk_parity_hrp(cov_mat)`
  时遗漏 `is_cov=True`，导致二次收缩成单位阵并退化为 1/N 等权。意外的是，该 1/N+B6 结构（`w02_d1`）却在
  2015–2025 录得 **11/11 全自然年正收益**、年化 `+9.86%`、MaxDD `-6.74%`、Calmar `1.462` 与 ΔSharpe `+0.0718`！
  v3 在严格修复 `is_cov=True`（并增设 CI 权重单测防复发）的基础上，首次真正公平验证三条 Core 深化路径：
    1. `hrp_b4_b6_true`: 真正 `HRP(is_cov=True)` + `B4(30%长债硬顶转短融)` + `B6(黄金/豆粕/有色/能化)`，
       检验真 HRP 树内长债封顶后能否在保留 B6 抗通胀全正的同时压低回撤至 `-5.0%` 以内；
    2. `hrp_b4_cvar95_true`: 真正 `HRP(is_cov=True)` + `B4` + 95% 经验尾部损失（CVaR95）协方差放大；
    3. `hrp_ew_shrink_b4_b6`: DeMiguel (2009) 1/N 收缩混合核（`50% 真 HRP + 50% 等象限` + `B4` + `B6` +
       `target_vol_ann=0.055` 事前 5.5% 控波转短融），融合真 HRP 的极低回撤与 B6 抗通胀全正弹性。

严格防未来函数设计：
  - 所有协方差/CVaR 严格基于 `attribute_history(..., df=True)` T-1 截断数据；
  - 跨时区 QDII 溢价严格采用 T-2（`count=3`, `iloc[-2]`）滞后保护。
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
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
)


__QUANT_META__ = {
    'name': 'Track D: Core 压舱石深化 v3 (True HRP is_cov=True + DeMiguel Shrinkage)',
    'category': 'factory_track_d',
    'description': '修复is_cov=True真HRP：重测 B4+B6 / B4+CVaR95，并检验 50%HRP+50%EW 收缩混合 + 5.5%控波',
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
    g.ew_blend_alpha = 0.0              # 0.0=100% True HRP | 0.5=50%HRP+50%等权收缩
    g.target_vol_ann = 0.0              # >0 时对组合再按事前协方差控波转短融
    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0

    g.asset_groups = {
        'A股宽基': ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE'],
        '红利价值': ['510880.XSHG', '515080.XSHG', '512890.XSHG'],
        '利率国债': ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG'],
        '黄金商品': ['518880.XSHG', '159934.XSHE', '159985.XSHE', '159980.XSHE', '159981.XSHE'],
        '海外QDII': ['513500.XSHG', '513100.XSHG'],
        '短债盾牌': ['511360.XSHG', '511880.XSHG'],
    }

    run_monthly(rebalance_core_v3, monthday=1, time='open')


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and float(u.last_price) > 0
    except Exception:
        return False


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


def _compute_core_weights_from_rets(rets_df, risk_measure='variance', ew_alpha=0.0):
    """Pure testable weight solver ensuring is_cov=True is strictly respected."""
    cov_mat = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    if str(risk_measure).lower() == 'cvar95':
        cov_mat = _cvar_scaled_cov(rets_df, cov_mat)
    w_hrp = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    alpha = float(np.clip(float(ew_alpha), 0.0, 1.0))
    if alpha > 0.0 and len(w_hrp) > 0:
        w_ew = np.full(len(w_hrp), 1.0 / len(w_hrp), dtype=np.float64)
        w_arr = (1.0 - alpha) * w_hrp + alpha * w_ew
    else:
        w_arr = w_hrp
    return w_arr, cov_mat


def rebalance_core_v3(context):
    cur = get_current_data()
    comm_mode = str(getattr(g, 'commodity_mode', 'gold_only')).lower()
    if comm_mode == 'gold_soy_metal':
        comm_quad = ('黄金商品', 3, ['518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE', '159934.XSHE'])
    else:
        comm_quad = ('黄金商品', 1, ['518880.XSHG', '159934.XSHE'])

    quad_cfg = [
        ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
        ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
        ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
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

    w_arr, cov_mat = _compute_core_weights_from_rets(
        rets_df,
        risk_measure=getattr(g, 'risk_measure', 'variance'),
        ew_alpha=getattr(g, 'ew_blend_alpha', 0.0),
    )
    target_w = {c: float(w) * 0.98 for c, w in zip(rets_df.columns, w_arr)}

    safe_dest = None
    for sc in SHORT_BOND_SHIELD:
        if _is_tradable(cur, sc):
            safe_dest = sc
            break

    prem_map = _get_t2_premium_map(context, list(target_w.keys()))
    if prem_map:
        target_w = apply_qdii_premium_guard(
            target_w,
            prem_map,
            soft_cap_pct=float(getattr(g, 'qdii_soft_cap', 3.0)),
            hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
            fallback_key=safe_dest or 'CASH',
        )
        target_w.pop('CASH', None)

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

    # Optional ex-ante volatility target after B4 cap -> excess routed to short-bond shield
    target_vol = float(getattr(g, 'target_vol_ann', 0.0) or 0.0)
    if target_vol > 0.0:
        cols = list(rets_df.columns)
        w_vec = np.array([float(target_w.get(c, 0.0)) for c in cols], dtype=float)
        port_var = float(w_vec @ cov_mat @ w_vec)
        port_vol = float(np.sqrt(max(port_var, 1e-10)))
        if port_vol > target_vol:
            sc_v = target_vol / port_vol
            freed = 0.0
            for c in cols:
                if c not in SHORT_BOND_SHIELD and c in target_w:
                    old_v = target_w[c]
                    target_w[c] = old_v * sc_v
                    freed += old_v - target_w[c]
            if safe_dest and freed > 0.0:
                target_w[safe_dest] = target_w.get(safe_dest, 0.0) + freed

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

    for c, cw in cur_w.items():
        tw = float(exec_w.get(c, 0.0))
        if tw < cw - 1e-4 and _is_tradable(cur, c):
            order_target_value(c, tw * total_val)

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
    )
