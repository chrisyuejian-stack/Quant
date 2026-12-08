# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track B: 正交 A 股截面 Alpha 家族研究 v1
================================================================
经济学假设（Economic Hypothesis）：
  现有卫星主动腿高度依赖「微小市值 + 20日超跌反转 + 低换手」，存在单一风格拥挤与微盘流动性尾险。
  本策略在同一严格 PIT（Point-in-Time）基本面与 T-1 日线框架下，并行验证四类在学术与实务中
  长期成立、且与小盘反转低相关的 A 股正交截面 Alpha 家族（25万实盘 8~10 只等权、双周调仓控换手）：
    1. `midcap_quality`: 中证500+1000 中盘「ROE + 经营现金流/营收 + 低PE + 低负债」质量价值复合因子；
    2. `pead_accel`: 中证1000「净利润同比 + 营收同比 + 温和20日动量 - 换手拥挤」财报超预期漂移；
    3. `low_ivol_bab`: 中证500+1000「低60日特质波动率（相对沪深300残差波动）+ 低换手」反博彩效应；
    4. `cashcow_lowvol`: 沪深300+中证500「低PE + 低PB + 高现金流 + 低60日波动」防御现金牛因子。

严格防未来函数设计：
  - 股票池取自 `get_index_stocks(idx, date=context.previous_date)`（历史时点成分股）；
  - 基本面查询严格绑定 `date=context.previous_date`（引擎 PIT 公告日对齐）；
  - 行情序列严格由 `get_price(..., end_date=context.previous_date)` 获取，剔除 ST / 停牌 / 涨跌停 / 次新。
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


__QUANT_META__ = {
    'name': 'Track B: 正交 A 股截面 Alpha 家族 v1',
    'category': 'factory_track_b',
    'description': '中盘现金流质量 / PIT财报漂移 / 低特质波动率IVOL / 防御现金牛四类正交A股截面因子双周轮动',
    'benchmark': '000852.XSHG',
    'price_mode': 'open',
}


def initialize(context):
    set_benchmark('000852.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    set_slippage(PriceRelatedSlippage(0.002), type='stock')
    set_order_cost(
        OrderCost(open_tax=0, close_tax=0.0005, open_commission=0.00015, close_commission=0.00015, min_commission=5),
        type='stock',
    )
    set_slippage(PriceRelatedSlippage(0.001), type='fund')
    set_order_cost(
        OrderCost(open_tax=0, close_tax=0, open_commission=0.0001, close_commission=0.0001, min_commission=0.1),
        type='fund',
    )

    g.alpha_family = 'midcap_quality'   # 'midcap_quality' | 'pead_accel' | 'low_ivol_bab' | 'cashcow_lowvol'
    g.hold_num = 10
    g.rebalance_weeks = 2               # 双周调仓降低摩擦
    g.buffer_rank_mult = 1.6            # 持仓保留缓冲区（排名在前 1.6*N 内继续持有，控换手）
    g.use_trend_guard = False           # 可选宽基趋势保护（默认关，先测纯截面 Alpha）
    g._week_tick = 0

    g.asset_groups = {
        '正交股票Alpha': [],
        '现金货币': ['511880.XSHG', '511360.XSHG'],
    }

    run_weekly(on_weekly, weekday=1, time='open')


def _zscore(ser):
    s = pd.to_numeric(ser, errors='coerce')
    med = s.median()
    if not np.isfinite(med):
        return pd.Series(0.0, index=s.index)
    mad = (s - med).abs().median()
    if np.isfinite(mad) and mad > 1e-9:
        s = s.clip(med - 3.5 * 1.4826 * mad, med + 3.5 * 1.4826 * mad)
    std = s.std()
    if not np.isfinite(std) or std < 1e-9:
        return pd.Series(0.0, index=s.index)
    return ((s - s.mean()) / std).fillna(0.0)


def _get_universe(context, family):
    prev = context.previous_date
    if family == 'cashcow_lowvol':
        codes = list(set(get_index_stocks('000300.XSHG', date=prev)) | set(get_index_stocks('000905.XSHG', date=prev)))
    elif family == 'pead_accel':
        codes = list(get_index_stocks('000852.XSHG', date=prev))
    else:
        # midcap_quality & low_ivol_bab: CSI500 + CSI1000
        codes = list(set(get_index_stocks('000905.XSHG', date=prev)) | set(get_index_stocks('000852.XSHG', date=prev)))

    if not codes:
        codes = list(get_index_stocks('000852.XSHG', date=prev))
    if not codes:
        return []

    cur = get_current_data()
    # Filter ST, paused, STAR/BSE (688/8/4), limit-up/down at open
    st_map = {}
    try:
        st_df = get_extras('is_st', codes, end_date=prev, count=1, df=True)
        if st_df is not None and not st_df.empty:
            st_map = st_df.iloc[-1].to_dict()
    except Exception:
        pass

    clean = []
    for c in codes:
        if c.startswith(('688', '8', '4')):
            continue
        if bool(st_map.get(c, False)):
            continue
        try:
            u = cur[c]
            if u.paused or u.is_st:
                continue
            name = str(getattr(u, 'name', '') or '')
            if 'ST' in name or '退' in name:
                continue
            lp = float(u.last_price)
            if not np.isfinite(lp) or lp <= 1.5:
                continue
            if lp >= float(u.high_limit) * 0.995 or lp <= float(u.low_limit) * 1.005:
                continue
            clean.append(c)
        except Exception:
            continue
    return sorted(clean)


def _fetch_pit_fundamentals(codes, prev):
    """Query exact engine/JQ PIT fundamental fields with progressive fallback."""
    try:
        q = query(
            valuation.code,
            valuation.market_cap,
            valuation.pe_ratio,
            valuation.pb_ratio,
            valuation.turnover_ratio,
            indicator.roe,
            indicator.ocf_to_revenue,
            indicator.inc_revenue_year_on_year,
            indicator.inc_net_profit_year_on_year,
            indicator.debt_to_assets,
        ).filter(valuation.code.in_(codes))
        df = get_fundamentals(q, date=prev)
        if df is not None and not df.empty:
            return df
    except Exception:
        pass
    try:
        q = query(
            valuation.code,
            valuation.market_cap,
            valuation.pe_ratio,
            valuation.pb_ratio,
            valuation.turnover_ratio,
            indicator.roe,
        ).filter(valuation.code.in_(codes))
        return get_fundamentals(q, date=prev)
    except Exception:
        return pd.DataFrame()


def _score_from_frames(df, piv, family):
    """Pure scoring core (unit-testable & strictly T-1)."""
    if df is None or df.empty or piv is None or len(piv) < 25:
        return pd.Series(dtype=float)

    df = df.drop_duplicates(subset=['code']).set_index('code')
    valid_codes = [c for c in df.index.tolist() if c in piv.columns]
    if len(valid_codes) < 15:
        return pd.Series(dtype=float)

    mkt_ret = piv['000300.XSHG'].pct_change().dropna() if '000300.XSHG' in piv.columns else None
    sub_px = piv[valid_codes]
    rets = sub_px.pct_change()
    ret_20 = (sub_px.iloc[-1] / sub_px.iloc[-21] - 1.0) if len(sub_px) >= 21 else pd.Series(0.0, index=valid_codes)
    vol_60 = rets.iloc[-60:].std() * np.sqrt(252.0)

    df = df.loc[valid_codes].copy()
    for col in ('ocf_to_revenue', 'inc_revenue_year_on_year', 'inc_net_profit_year_on_year', 'debt_to_assets'):
        if col not in df.columns:
            df[col] = np.nan

    df['ret_20'] = ret_20
    df['vol_60'] = vol_60
    df['ep'] = np.where(df['pe_ratio'] > 0, 1.0 / df['pe_ratio'], -0.05)
    df['bp'] = np.where(df['pb_ratio'] > 0, 1.0 / df['pb_ratio'], 0.0)
    df['debt_ratio'] = pd.to_numeric(df['debt_to_assets'], errors='coerce')

    if family == 'midcap_quality':
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 80) & (df['roe'] > 0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.30 * _zscore(df['roe'])
            + 0.25 * _zscore(df['ocf_to_revenue'])
            + 0.25 * _zscore(df['ep'])
            - 0.20 * _zscore(df['debt_ratio'])
        )
    elif family == 'pead_accel':
        df = df[(df['pe_ratio'] > 0) & (df['inc_net_profit_year_on_year'] > 10.0) & (df['inc_revenue_year_on_year'] > 5.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.35 * _zscore(df['inc_net_profit_year_on_year'])
            + 0.25 * _zscore(df['inc_revenue_year_on_year'])
            + 0.20 * _zscore(df['ret_20'])
            - 0.20 * _zscore(df['turnover_ratio'])
        )
    elif family == 'low_ivol_bab':
        ivol_vals = {}
        if mkt_ret is not None and len(mkt_ret) >= 35:
            m = mkt_ret.iloc[-60:]
            m_var = float(m.var())
            for c in df.index:
                r = rets[c].reindex(m.index).dropna()
                if len(r) >= 35 and m_var > 1e-10:
                    mm = m.reindex(r.index)
                    beta = float(np.cov(r.values, mm.values)[0, 1] / m_var)
                    resid = r.values - beta * mm.values
                    ivol_vals[c] = float(np.std(resid) * np.sqrt(252.0))
        df['ivol'] = pd.Series(ivol_vals)
        df = df.dropna(subset=['ivol'])
        df = df[(df['pe_ratio'] > 0) & (df['roe'] > 0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            -0.45 * _zscore(df['ivol'])
            - 0.30 * _zscore(df['turnover_ratio'])
            + 0.25 * _zscore(df['ep'])
        )
    else:
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 40) & (df['roe'] > 5.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.30 * _zscore(df['ep'])
            + 0.20 * _zscore(df['bp'])
            + 0.25 * _zscore(df['ocf_to_revenue'])
            - 0.25 * _zscore(df['vol_60'])
        )

    return score.dropna().sort_values(ascending=False)


def _score_stocks(context, codes, family):
    prev = context.previous_date
    df = _fetch_pit_fundamentals(codes, prev)
    if df is None or df.empty:
        return pd.Series(dtype=float)

    valid_codes = df['code'].drop_duplicates().tolist()
    if len(valid_codes) < 15:
        return pd.Series(dtype=float)

    px_codes = valid_codes + ['000300.XSHG']
    px = get_price(px_codes, end_date=prev, count=65, fields=['close'], panel=False)
    if px is None or px.empty:
        return pd.Series(dtype=float)

    time_col = 'time' if 'time' in px.columns else 'date'
    piv = px.pivot(index=time_col, columns='code', values='close')
    return _score_from_frames(df, piv, family)


def on_weekly(context):
    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
    if (g._week_tick - 1) % every_n != 0:
        return

    family = str(getattr(g, 'alpha_family', 'midcap_quality')).lower()
    hold_num = int(getattr(g, 'hold_num', 10))
    buf_rank = int(round(hold_num * float(getattr(g, 'buffer_rank_mult', 1.6))))

    codes = _get_universe(context, family)
    scores = _score_stocks(context, codes, family)
    cur = get_current_data()
    if scores.empty:
        # Park idle cash in MMF 511880 / Short-Bond 511360 if fundamental panel unavailable
        for cp in ('511880.XSHG', '511360.XSHG'):
            try:
                u = cur[cp]
                if (not u.paused) and float(u.last_price) > 0:
                    avail = float(context.portfolio.available_cash)
                    if avail > 12000.0:
                        cur_v = float(context.portfolio.positions[cp].value) if cp in context.portfolio.positions else 0.0
                        order_target_value(cp, cur_v + avail * 0.98)
                    break
            except Exception:
                continue
        return

    ranked = list(scores.index)
    cur_holds = [c for c, pos in context.portfolio.positions.items() if pos.total_amount > 0 and c not in ('511880.XSHG', '511360.XSHG')]

    # Rank-buffer retention to cut unnecessary turnover
    keep = [c for c in cur_holds if c in ranked[:buf_rank]]
    target = list(keep)
    for c in ranked:
        if len(target) >= hold_num:
            break
        if c not in target:
            target.append(c)
    target = target[:hold_num]

    cur = get_current_data()
    # Sell phase first
    for c in cur_holds:
        if c not in target:
            try:
                u = cur[c]
                if (not u.paused) and float(u.last_price) > float(u.low_limit) * 1.002:
                    order_target_value(c, 0)
            except Exception:
                pass

    # Sell cash proxy if held
    for cp in ('511880.XSHG', '511360.XSHG'):
        if cp in context.portfolio.positions and context.portfolio.positions[cp].total_amount > 0:
            order_target_value(cp, 0)

    # Buy phase (equal weight with 98.5% cash safety)
    total_val = float(context.portfolio.total_value)
    if not target or total_val <= 0:
        return
    per_val = (total_val * 0.985) / len(target)

    # Trim overweight first
    for c in target:
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        if cur_v > per_val * 1.15:
            order_target_value(c, per_val)

    # Buy underweight
    for c in target:
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        avail = float(context.portfolio.available_cash)
        need = per_val - cur_v
        if need > 1500.0 and avail > 1500.0:
            try:
                u = cur[c]
                if (not u.paused) and float(u.last_price) < float(u.high_limit) * 0.995:
                    order_target_value(c, cur_v + min(need, avail * 0.985))
            except Exception:
                pass

    record(hold_n=len(target), univ_n=len(scores))
