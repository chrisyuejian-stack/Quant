# -*- coding: utf-8 -*-
"""
Track 2 课题 005：低利率债熊尾部压力测试与久期/抗通胀结构研究 v1
====================================================================
在 `all_weather_erc_v4.py`（五象限正交 HRP v4，12年 +150.52% / -4.41%）的严格基线上，
针对「2026+ 低利率起点下若发生利率急弹/再通胀债熊」的结构风险，提供 5 组纯结构、
零择时、单变量可控的金融工程改造开关（默认全关闭时与 HRP v4 w60/b05 逐比特等价）：

1. `bond_mode`:
   - `'single_10y'`（默认）：原版单只利率债（优先 511260 10Y / 2017前 511010 5Y）
   - `'ladder_5y10y'`：5Y(511010) + 10Y(511260) 双久期自然阶梯，HRP 按实时协方差动态调久期
2. `bond_vol_floor_ann`:
   - `0.0`（默认）：关闭
   - `>0`（如 `0.045` / `0.055`）：在保留相关系数矩阵不变的前提下，对利率债年化波动率设下限，
     防止低利率债牛末期波动率假性沉睡导致 HRP 把 50%+ 资金压在单一长久期国债上
3. `max_long_bond_weight`:
   - `1.0`（默认）：不设上限
   - `<1.0`（如 `0.30` / `0.35`）：限制中长久期国债总权重上限，超额部分自动转入超短久期盾牌
     （`511360` 短融 ETF，2020 前回退 `511880` 银华日利），不改变权益风险预算、纯粹砍掉久期左尾
4. `commodity_mode`:
   - `'gold_only'`（默认）：原版仅黄金（518880）
   - `'gold_soy_metal'`：抗通胀商品象限扩容（518880 黄金 + 159985 豆粕 + 159980 有色 + 159981 能化）
5. `qdii_mode`:
   - `'us_only'`（默认）：原版美股双核（513500 标普 + 513100 纳指）
   - `'us_eu_jp'`：发达市场非港分散（513500 + 513100 + 513030 德国DAX + 513520 日经225，严禁恒生 159920）
"""
import numpy as np
import pandas as pd

from models.allocation import (
    apply_no_trade_band,
    apply_qdii_premium_guard,
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
    risk_parity_erc,
)


__QUANT_META__ = {
    'name': '全天候低利率债熊防御与久期/抗通胀结构研究 v1 (Topic 005)',
    'category': 'asset_allocation',
    'description': '基于 HRP v4 (w60/b05) 基线的单变量结构研究：久期阶梯 / 债波下限 / 长债硬顶转短融 / 抗通胀商品扩容 / 非港发达QDII',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


LONG_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG', '511520.XSHG'}
SHORT_BOND_SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
CASH_PROXY_CANDIDATES = ['511880.XSHG', '511360.XSHG']
PREMIUM_GUARD_CODES = {
    '513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG', '513520.XSHG',
    '518880.XSHG', '159934.XSHE', '159985.XSHE', '159980.XSHE', '159981.XSHE',
}
CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')


def _build_quadrant_config():
    bond_mode = str(getattr(g, 'bond_mode', 'single_10y')).lower()
    comm_mode = str(getattr(g, 'commodity_mode', 'gold_only')).lower()
    qdii_mode = str(getattr(g, 'qdii_mode', 'us_only')).lower()

    if bond_mode == 'ladder_5y10y':
        bond_quad = ('利率国债', 2, ['511260.XSHG', '511010.XSHG', '511220.XSHG', '511380.XSHG'])
    elif bond_mode == 'ladder_5y10y30y':
        bond_quad = ('利率国债', 3, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG'])
    else:
        bond_quad = ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG'])

    if comm_mode == 'gold_soy_metal':
        comm_quad = ('黄金商品', 3, ['518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE', '159934.XSHE'])
    else:
        comm_quad = ('黄金商品', 1, ['518880.XSHG', '159934.XSHE', '159985.XSHE'])

    if qdii_mode == 'us_eu_jp':
        qdii_quad = ('海外QDII', 4, ['513500.XSHG', '513100.XSHG', '513030.XSHG', '513520.XSHG'])
    else:
        qdii_quad = ('海外QDII', 2, ['513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG'])

    return [
        ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
        ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
        bond_quad,
        comm_quad,
        qdii_quad,
    ]


def _apply_bond_vol_floor_cov(cov_mat, valid_codes, bond_codes, floor_ann):
    """Raise diagonal vol of bond assets to at least `floor_ann` while preserving correlations."""
    cov = np.asarray(cov_mat, dtype=np.float64).copy()
    floor_v = float(floor_ann or 0.0)
    if floor_v <= 0.0 or cov.ndim != 2 or cov.shape[0] == 0:
        return cov
    scales = np.ones(len(valid_codes), dtype=np.float64)
    for idx, code in enumerate(valid_codes):
        if code in bond_codes:
            cur_vol = float(np.sqrt(max(cov[idx, idx], 1e-12)))
            if cur_vol < floor_v:
                scales[idx] = floor_v / cur_vol
    return cov * np.outer(scales, scales)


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

    # 基线参数（默认等价 HRP v4 w60/b05）
    g.allocator = 'hrp'
    g.cov_window = 60
    g.abs_band = 0.05
    g.rel_band = 0.15
    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0

    # Topic 005 单变量研究开关
    g.bond_mode = 'single_10y'         # 'single_10y' | 'ladder_5y10y' | 'ladder_5y10y30y'
    g.bond_vol_floor_ann = 0.0         # 0.0=关闭 | 0.045 / 0.055 防止低利率低波吸筹
    g.max_long_bond_weight = 1.0       # 1.0=不限 | 0.30 / 0.35 超额转入 511360/511880 超短盾牌
    g.commodity_mode = 'gold_only'     # 'gold_only' | 'gold_soy_metal'
    g.qdii_mode = 'us_only'            # 'us_only' | 'us_eu_jp'

    g.asset_groups = {
        'A股宽基': ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE'],
        '红利价值': ['510880.XSHG', '515080.XSHG', '512890.XSHG'],
        '利率国债': ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG', '511380.XSHG'],
        '黄金商品': ['518880.XSHG', '159934.XSHE', '159985.XSHE', '159980.XSHE', '159981.XSHE'],
        '海外QDII': ['513500.XSHG', '513100.XSHG', '513030.XSHG', '513520.XSHG', '159920.XSHE'],
        '短债现金': ['511360.XSHG', '511880.XSHG'],
    }

    run_monthly(rebalance_duration_study, monthday=1, time='open')


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def _pick_quadrant_universe(min_bars, fetch_bars):
    cur = get_current_data()
    quad_cfg = _build_quadrant_config()
    picked_by_quad = {}
    series_map = {}

    for qname, max_picks, candidates in quad_cfg:
        q_codes = []
        for c in candidates:
            if len(q_codes) >= max_picks:
                break
            if not _is_tradable(cur, c):
                continue
            df = attribute_history(c, fetch_bars, '1d', ['close'], skip_paused=True, fq='pre')
            if df is None or len(df) < min_bars:
                continue
            s = df['close'].dropna()
            if len(s) < min_bars:
                continue
            q_codes.append(c)
            series_map[c] = s
        if q_codes:
            picked_by_quad[qname] = q_codes
    return picked_by_quad, series_map


def _pick_first_tradable(candidates):
    cur = get_current_data()
    for c in candidates:
        if _is_tradable(cur, c):
            return c, float(cur[c].last_price)
    return None, 0.0


def _is_cross_tz_qdii(code):
    return str(code or '').startswith(CROSS_TZ_QDII_PREFIXES)


def _fetch_latest_premium_map(context, codes):
    watch = [c for c in codes if c in PREMIUM_GUARD_CODES]
    if not watch:
        return {}
    out = {}
    domestic = [c for c in watch if not _is_cross_tz_qdii(c)]
    qdii = [c for c in watch if _is_cross_tz_qdii(c)]

    if domestic:
        try:
            prem_df = get_extras('premium_rate', domestic, end_date=context.previous_date, count=5)
            if prem_df is not None and not prem_df.empty:
                latest = prem_df.ffill().iloc[-1]
                for c in domestic:
                    val = latest.get(c, np.nan)
                    if pd.notna(val) and np.isfinite(val):
                        out[c] = float(val)
        except Exception:
            pass

    if qdii:
        try:
            prev_days = list(get_trade_days(end_date=context.previous_date, count=2))
            if len(prev_days) >= 2:
                prem_df = get_extras('premium_rate', qdii, end_date=prev_days[0], count=5)
                if prem_df is not None and not prem_df.empty:
                    latest = prem_df.ffill().iloc[-1]
                    for c in qdii:
                        val = latest.get(c, np.nan)
                        if pd.notna(val) and np.isfinite(val):
                            out[c] = float(val)
        except Exception:
            pass
    return out


def rebalance_duration_study(context):
    cov_win = max(30, int(getattr(g, 'cov_window', 60)))
    fetch_bars = cov_win + 10
    min_bars = min(40, cov_win)

    picked_by_quad, series_map = _pick_quadrant_universe(min_bars=min_bars, fetch_bars=fetch_bars)
    valid_codes = [c for q_codes in picked_by_quad.values() for c in q_codes]
    if len(valid_codes) < 2:
        return

    px_df = pd.DataFrame({c: series_map[c] for c in valid_codes}).dropna()
    if len(px_df) < 25:
        return
    ret_df = px_df.pct_change().dropna().iloc[-cov_win:]
    if len(ret_df) < 20:
        return

    raw_cov_mat = ledoit_wolf_cov(ret_df, annualize=244.0)
    bond_codes = set(picked_by_quad.get('利率国债', []))

    # 可选机制 2：利率债波动率下限（保持相关系数矩阵不变）
    vol_floor = float(getattr(g, 'bond_vol_floor_ann', 0.0) or 0.0)
    alloc_cov_mat = _apply_bond_vol_floor_cov(raw_cov_mat, valid_codes, bond_codes, vol_floor)

    alloc_mode = str(getattr(g, 'allocator', 'hrp')).lower()
    if alloc_mode == 'erc':
        n_quads = len(picked_by_quad)
        risk_budget = []
        for q_codes in picked_by_quad.values():
            per_etf = (1.0 / float(n_quads)) / float(len(q_codes))
            risk_budget.extend([per_etf] * len(q_codes))
        w_vec = risk_parity_erc(alloc_cov_mat, risk_budget=risk_budget)
    else:
        w_vec = hierarchical_risk_parity_hrp(alloc_cov_mat, is_cov=True)

    target_weights = {c: float(w) * 0.98 for c, w in zip(valid_codes, w_vec) if float(w) > 0}

    # QDII / 黄金高溢价保护（严格 T-2）
    safe_fallback = picked_by_quad['利率国债'][0] if '利率国债' in picked_by_quad else 'CASH'
    soft_cap = float(getattr(g, 'qdii_soft_cap', 3.0))
    hard_halt = float(getattr(g, 'qdii_hard_halt', 6.0))
    if hard_halt > soft_cap > 0:
        prem_map = _fetch_latest_premium_map(context, list(target_weights.keys()))
        if prem_map:
            target_weights = apply_qdii_premium_guard(
                target_weights,
                prem_map,
                soft_cap_pct=soft_cap,
                hard_halt_pct=hard_halt,
                fallback_key=safe_fallback,
            )
            target_weights.pop('CASH', None)

    # 可选机制 3：中长久期国债权重硬顶，超额自动转入超短久期盾牌（511360 短融 / 511880 银华日利）
    total_val = float(context.portfolio.total_value)
    max_lb = float(getattr(g, 'max_long_bond_weight', 1.0) or 1.0)
    if 0.0 < max_lb < 0.98:
        cur_lb = sum(v for k, v in target_weights.items() if k in LONG_BOND_CODES)
        if cur_lb > max_lb:
            scale = max_lb / cur_lb
            excess = cur_lb - max_lb
            for k in list(target_weights.keys()):
                if k in LONG_BOND_CODES:
                    target_weights[k] = round(target_weights[k] * scale, 6)
            shield_code, shield_px = _pick_first_tradable(SHORT_BOND_SHIELD_CANDIDATES)
            min_shield_val = shield_px * 105.0 if shield_px > 0 else 10500.0
            if shield_code and total_val * excess >= min_shield_val:
                target_weights[shield_code] = round(target_weights.get(shield_code, 0.0) + excess, 6)

    # 现金余量管理（与 HRP v4 原版一致）
    cash_proxy, proxy_px = _pick_first_tradable(CASH_PROXY_CANDIDATES)
    invested_total = sum(target_weights.values())
    residual_w = max(0.0, 0.98 - invested_total)
    min_lot_val = proxy_px * 105.0 if proxy_px > 0 else 10500.0
    if cash_proxy and total_val * residual_w >= min_lot_val:
        target_weights[cash_proxy] = round(target_weights.get(cash_proxy, 0.0) + residual_w, 6)

    # 偏离带低换手缓冲
    current_weights = {}
    held_sum = 0.0
    for c in set(list(target_weights.keys()) + list(context.portfolio.positions.keys())):
        pos = context.portfolio.positions.get(c)
        cw = (pos.value / total_val) if (pos and total_val > 0) else 0.0
        current_weights[c] = cw
        held_sum += cw
    current_weights['CASH'] = max(0.0, 1.0 - held_sum)
    target_weights['CASH'] = max(0.0, 1.0 - sum(target_weights.values()))

    banded = apply_no_trade_band(
        current_weights,
        target_weights,
        abs_band=float(getattr(g, 'abs_band', 0.05)),
        rel_band=float(getattr(g, 'rel_band', 0.15)),
    )
    final_weights = {k: v for k, v in banded.items() if k != 'CASH'}

    # 严格先卖后买执行
    for held in list(context.portfolio.positions.keys()):
        if final_weights.get(held, 0.0) < 0.01:
            order_target_value(held, 0)

    for c, w in sorted(final_weights.items(), key=lambda kv: kv[1]):
        cur_w = current_weights.get(c, 0.0)
        if w < cur_w - 0.005:
            order_target_value(c, total_val * w)

    for c, w in sorted(final_weights.items(), key=lambda kv: kv[1], reverse=True):
        cur_w = current_weights.get(c, 0.0)
        if w > cur_w + 0.005:
            order_target_value(c, total_val * w)

    # 遥测输出
    w_arr = np.array([final_weights.get(c, 0.0) for c in valid_codes], dtype=float)
    pred_vol_pct = round(float(np.sqrt(max(0.0, float(w_arr @ raw_cov_mat @ w_arr)))) * 100.0, 2)
    a_eq_pct = round(sum(final_weights.get(c, 0.0) for c in g.asset_groups['A股宽基'] + g.asset_groups['红利价值']) * 100.0, 2)
    long_bond_pct = round(sum(final_weights.get(c, 0.0) for c in LONG_BOND_CODES) * 100.0, 2)
    short_bond_pct = round(sum(final_weights.get(c, 0.0) for c in SHORT_BOND_SHIELD_CANDIDATES) * 100.0, 2)
    comm_pct = round(sum(final_weights.get(c, 0.0) for c in g.asset_groups['黄金商品']) * 100.0, 2)
    qdii_pct = round(sum(final_weights.get(c, 0.0) for c in g.asset_groups['海外QDII']) * 100.0, 2)
    record(
        pred_vol=pred_vol_pct,
        a_share_wt=a_eq_pct,
        long_bond_wt=long_bond_pct,
        short_bond_wt=short_bond_pct,
        comm_wt=comm_pct,
        qdii_wt=qdii_pct,
    )
