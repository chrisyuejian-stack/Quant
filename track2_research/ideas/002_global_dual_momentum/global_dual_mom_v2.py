# -*- coding: utf-8 -*-
"""
Track 2 课题 002：全球大类资产双动量轮动 v1（Global Cross-Asset Dual Momentum）

核心投资逻辑（Gary Antonacci Dual Momentum + 个人实盘增强）：
1. **跨市场/跨资产进攻池（2018 全周期覆盖）**：
   - A 股核心宽基（沪深300 `510300` / 中证500 `510500` / 创业板 `159915`）
   - A 股高股息防御（上证红利 `510880`，2006 上市）
   - 抗通胀与避险商品（黄金 `518880`，2013 上市）
   - 海外与港股权益（纳指100 `513100` / 标普500 `513500` / 恒生 `159920` / 德国DAX `513030`）
2. **相对动量 + 绝对动量双门控**：
   - 每月首个交易日计算所有候选资产的复合动量 `0.5 * ret(short_win) + 0.5 * ret(long_win)`，取 Top `g.top_k`；
   - **绝对动量安全阀**：入选资产若复合动量 `<= g.abs_hurdle`（默认 0%），该槽位自动切入安全港（10年国债 `511260` → 5年国债 `511010` → 银华日利 `511880`），规避 2018 / 2022 全球股债普跌！
3. **逆波动率槽位配权 + QDII 场内溢价熔断 + 偏离带低换手**：
   - 入选风险资产默认按 60 日年化波动率倒数配权（`weight_mode='inv_vol'`），避免高波动品种（创业板/纳指）压倒低波动品种（黄金/红利）；
   - 通过 `get_extras('premium_rate', ...)` + `apply_qdii_premium_guard` 自动规避 QDII 高溢价陷阱。
"""
import numpy as np
import pandas as pd

from models.allocation import (
    apply_no_trade_band,
    apply_qdii_premium_guard,
)


__QUANT_META__ = {
    'name': '全球大类资产双动量轮动 v2 (2018+ / QDII T-2 无未来函数)',
    'category': 'asset_allocation',
    'description': '跨市场 9 路资产复合双动量 Top-K + 绝对动量切国债安全港 + 逆波动率配权 + 严格 T-2 QDII 溢价熔断',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


RISKY_SLEEVES = [
    ('沪深300', ['510300.XSHG', '159919.XSHE']),
    ('中证500', ['510500.XSHG', '512100.XSHG']),
    ('创业成长', ['159915.XSHE', '159949.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('黄金避险', ['518880.XSHG', '159934.XSHE']),
    ('纳指100', ['513100.XSHG', '159941.XSHE']),
    ('标普500', ['513500.XSHG']),
    ('港股恒生', ['159920.XSHE', '513050.XSHG']),
    ('海外欧日', ['513030.XSHG', '513520.XSHG']),
]

SAFE_HARBOR_CANDIDATES = ['511260.XSHG', '511010.XSHG', '511880.XSHG', '511380.XSHG']

ASSET_GROUPS = {
    'A股宽基': ['510300.XSHG', '159919.XSHE', '510500.XSHG', '512100.XSHG', '159915.XSHE', '159949.XSHE'],
    '红利价值': ['510880.XSHG', '515080.XSHG'],
    '黄金避险': ['518880.XSHG', '159934.XSHE'],
    '海外QDII': ['513100.XSHG', '159941.XSHE', '513500.XSHG', '159920.XSHE', '513050.XSHG', '513030.XSHG', '513520.XSHG'],
    '国债安全港': ['511260.XSHG', '511010.XSHG', '511880.XSHG', '511380.XSHG'],
}

PREMIUM_GUARD_CODES = {
    '513100.XSHG', '159941.XSHE', '513500.XSHG', '159920.XSHE', '513050.XSHG',
    '513030.XSHG', '513520.XSHG', '518880.XSHG', '159934.XSHE',
}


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

    g.top_k = 3                  # 每月持仓风险槽位数（2 或 3）
    g.short_win = 60             # 短期动量回看交易日（与 long_win 相等时退化为单周期动量）
    g.long_win = 120             # 长期动量回看交易日
    g.vol_win = 60               # 逆波动率配权窗口
    g.abs_hurdle = 0.0           # 绝对动量门槛（<=0 则切入国债安全港）
    g.weight_mode = 'inv_vol'    # 'inv_vol' (逆波动率配权) | 'equal' (等权)
    g.qdii_soft_cap = 3.0        # QDII/黄金溢价率软上限（%）
    g.qdii_hard_halt = 6.0       # QDII/黄金溢价率硬熔断（%）
    g.abs_band = 0.03            # 绝对偏离缓冲带
    g.rel_band = 0.15            # 相对偏离缓冲带
    g.asset_groups = ASSET_GROUPS

    run_monthly(rebalance_dual_momentum, monthday=1, time='open')


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def _pick_safe_harbor(cur):
    for c in SAFE_HARBOR_CANDIDATES:
        if _is_tradable(cur, c):
            return c
    return 'CASH'


CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')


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
                qdii_end = prev_days[0]
                prem_df = get_extras('premium_rate', qdii, end_date=qdii_end, count=5)
                if prem_df is not None and not prem_df.empty:
                    latest = prem_df.ffill().iloc[-1]
                    for c in qdii:
                        val = latest.get(c, np.nan)
                        if pd.notna(val) and np.isfinite(val):
                            out[c] = float(val)
        except Exception:
            pass
    return out


def rebalance_dual_momentum(context):
    cur = get_current_data()
    short_w = max(20, int(getattr(g, 'short_win', 60)))
    long_w = max(short_w, int(getattr(g, 'long_win', 120)))
    vol_w = max(20, int(getattr(g, 'vol_win', 60)))
    fetch_bars = max(long_w, vol_w) + 10
    top_k = max(1, int(getattr(g, 'top_k', 3)))
    abs_hurdle = float(getattr(g, 'abs_hurdle', 0.0))

    safe_code = _pick_safe_harbor(cur)
    scores = {}
    vols = {}

    for _sleeve_name, candidates in RISKY_SLEEVES:
        picked = None
        for c in candidates:
            if not _is_tradable(cur, c):
                continue
            df = attribute_history(c, fetch_bars, '1d', ['close'], skip_paused=True, fq='pre')
            if df is None or len(df) < 30:
                continue
            s = df['close'].dropna()
            if len(s) < 30:
                continue
            picked = (c, s)
            break
        if picked is None:
            continue
        code, s = picked
        w_s = min(short_w, len(s) - 1)
        w_l = min(long_w, len(s) - 1)
        p_now = float(s.iloc[-1])
        p_s = float(s.iloc[-1 - w_s])
        p_l = float(s.iloc[-1 - w_l])
        if p_now <= 0 or p_s <= 0 or p_l <= 0:
            continue
        r_s = p_now / p_s - 1.0
        r_l = p_now / p_l - 1.0
        comp_mom = 0.5 * r_s + 0.5 * r_l
        rets = s.pct_change().dropna().iloc[-vol_w:]
        ann_vol = float(rets.std() * np.sqrt(244.0)) if len(rets) >= 15 else 0.20
        scores[code] = comp_mom
        vols[code] = max(ann_vol, 0.04)

    if not scores:
        return

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    k = min(top_k, len(ranked))
    top_slots = ranked[:k]

    passing = [c for c, sc in top_slots if sc > abs_hurdle]
    safe_slots = k - len(passing)
    risk_budget_total = 0.98 * (len(passing) / float(k))
    safe_budget_total = 0.98 * (safe_slots / float(k))

    target_weights = {}
    if passing:
        mode = str(getattr(g, 'weight_mode', 'inv_vol')).lower()
        if mode == 'inv_vol':
            inv_v = {c: 1.0 / vols[c] for c in passing}
            s_iv = sum(inv_v.values())
            for c in passing:
                target_weights[c] = risk_budget_total * (inv_v[c] / s_iv)
        else:
            per = risk_budget_total / float(len(passing))
            for c in passing:
                target_weights[c] = per

    if safe_budget_total > 1e-6 and safe_code != 'CASH':
        target_weights[safe_code] = target_weights.get(safe_code, 0.0) + safe_budget_total

    # QDII / 黄金高溢价保护（高溢价槽位自动切入国债安全港）
    soft_cap = float(getattr(g, 'qdii_soft_cap', 3.0))
    hard_halt = float(getattr(g, 'qdii_hard_halt', 6.0))
    if hard_halt > soft_cap > 0 and target_weights:
        prem_map = _fetch_latest_premium_map(context, list(target_weights.keys()))
        if prem_map:
            target_weights = apply_qdii_premium_guard(
                target_weights,
                prem_map,
                soft_cap_pct=soft_cap,
                hard_halt_pct=hard_halt,
                fallback_key=safe_code,
            )
            target_weights.pop('CASH', None)

    # 偏离带低换手缓冲（显式带入 CASH）
    total_val = context.portfolio.total_value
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
        abs_band=float(getattr(g, 'abs_band', 0.03)),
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

    # 遥测记录
    a_share_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['A股宽基'] + ASSET_GROUPS['红利价值']) * 100.0, 2)
    gold_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['黄金避险']) * 100.0, 2)
    qdii_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['海外QDII']) * 100.0, 2)
    safe_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['国债安全港']) * 100.0, 2)
    risk_on_pct = round(a_share_pct + gold_pct + qdii_pct, 2)
    record(
        risk_on_wt=risk_on_pct,
        safe_harbor_wt=safe_pct,
        a_share_wt=a_share_pct,
        gold_wt=gold_pct,
        qdii_wt=qdii_pct,
    )
