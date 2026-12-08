# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track B: 正交 A 股截面 Alpha v2（20日反转 + 行业上限 + 熊市短融盾牌）
==================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 1 明确证伪了无行业隔离的纯中盘质量（`-45.6%`）与顺周期盈利动量（`-50.7%`），同时揭示
  `low_ivol_bab`（跑赢中证1000 `+69.4%`）与 `cashcow_lowvol`（跑赢沪深300 `+45.1%`）具有持续
  超额，但因缺乏「A股短期反转（-20日涨幅）」与「系统性熊市仓位盾牌（指数<MA120 切短融 `511360`）」
  而在 2018 与 2022 熊市中承受 -29%~-37% 回撤。
  v2 严格围绕三大机制升级展开单变量验证：
    1. `cashcow_rev_shield`: 沪深300+中证500 现金牛低波（EP+BP+OCF-Vol60）+ **20日超跌反转** + 沪深300 MA120 熊市盾牌；
    2. `lowivol_rev_shield`: 中证500+1000 低特质波动率（IVOL）+ 低换手 + EP + **20日反转** + 中证1000 MA120 熊市盾牌；
    3. `ind_neutral_qval`: 中证500+1000 申万一级行业单行业限持2只（`get_industry` PIT）的质量价值+反转，验证能否根除周期价值陷阱。
  同时支持 `equity_vol_target > 0`（事前20日组合波动率封顶转短融），将股票腿波动拉齐至可与 `BENCHMARK_V2` 拼装的带宽。

严格防未来函数设计：
  - 成分股、PIT 基本面与申万一级行业均严格绑定 `date=context.previous_date`；
  - 行情序列与指数均线均以 `end_date=context.previous_date` 截断。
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


__QUANT_META__ = {
    'name': 'Track B: 正交 A 股截面 Alpha v2',
    'category': 'factory_track_b',
    'description': '现金牛低波反转 / 低特质波动率反转 / 行业限集中质量价值 + 指数MA120短融盾牌与事前控波',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


def initialize(context):
    set_benchmark('000300.XSHG')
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

    g.alpha_family = 'cashcow_rev_shield'  # 'cashcow_rev_shield' | 'lowivol_rev_shield' | 'ind_neutral_qval'
    g.hold_num = 10
    g.rebalance_weeks = 2
    g.buffer_rank_mult = 1.6
    g.use_regime_shield = True
    g.regime_ma_window = 120
    g.bear_equity_cap = 0.30              # 熊市（基准 < MA120）保留权益上限，余量切短融 511360
    g.equity_vol_target = 0.0             # >0 时（如 0.10）按组合事前 20d 波动动态缩仓至短融
    g.max_per_industry = 2                # ind_neutral_qval 单申万一级行业最大持仓数
    g._week_tick = 0

    g.asset_groups = {
        '正交股票Alpha': [],
        '短融现金盾牌': ['511360.XSHG', '511880.XSHG'],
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


def _is_fund_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and float(u.last_price) > 0
    except Exception:
        return False


def _get_universe(context, family):
    prev = context.previous_date
    if family == 'cashcow_rev_shield':
        codes = list(set(get_index_stocks('000300.XSHG', date=prev)) | set(get_index_stocks('000905.XSHG', date=prev)))
    else:
        codes = list(set(get_index_stocks('000905.XSHG', date=prev)) | set(get_index_stocks('000852.XSHG', date=prev)))

    if not codes:
        codes = list(get_index_stocks('000852.XSHG', date=prev))
    if not codes:
        return []

    cur = get_current_data()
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

    if family == 'cashcow_rev_shield':
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 40) & (df['roe'] > 5.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.25 * _zscore(df['ep'])
            + 0.15 * _zscore(df['bp'])
            + 0.25 * _zscore(df['ocf_to_revenue'])
            - 0.20 * _zscore(df['vol_60'])
            - 0.15 * _zscore(df['ret_20'])
        )
    elif family == 'lowivol_rev_shield':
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
            -0.40 * _zscore(df['ivol'])
            - 0.25 * _zscore(df['turnover_ratio'])
            + 0.20 * _zscore(df['ep'])
            - 0.15 * _zscore(df['ret_20'])
        )
    else:
        # ind_neutral_qval: Midcap Quality-Value + 20d Reversal + Low Turnover
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 60) & (df['roe'] > 5.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.25 * _zscore(df['roe'])
            + 0.20 * _zscore(df['ocf_to_revenue'])
            + 0.25 * _zscore(df['ep'])
            - 0.15 * _zscore(df['debt_ratio'])
            - 0.15 * _zscore(df['ret_20'])
        )

    return score.dropna().sort_values(ascending=False)


def _score_stocks(context, codes, family):
    prev = context.previous_date
    df = _fetch_pit_fundamentals(codes, prev)
    if df is None or df.empty:
        return pd.Series(dtype=float), None

    valid_codes = df['code'].drop_duplicates().tolist()
    if len(valid_codes) < 15:
        return pd.Series(dtype=float), None

    px_codes = valid_codes + ['000300.XSHG']
    px = get_price(px_codes, end_date=prev, count=65, fields=['close'], panel=False)
    if px is None or px.empty:
        return pd.Series(dtype=float), None

    time_col = 'time' if 'time' in px.columns else 'date'
    piv = px.pivot(index=time_col, columns='code', values='close')
    return _score_from_frames(df, piv, family), piv


def _calc_equity_budget(context, family, selected, piv):
    eq_budget = 0.985
    prev = context.previous_date

    if bool(getattr(g, 'use_regime_shield', True)):
        ma_win = max(20, int(getattr(g, 'regime_ma_window', 120)))
        idx_code = '000300.XSHG' if family == 'cashcow_rev_shield' else '000852.XSHG'
        try:
            idx_df = attribute_history(idx_code, ma_win + 5, '1d', ['close'], skip_paused=True, df=True)
            if idx_df is not None and len(idx_df) >= ma_win:
                closes = idx_df['close'].dropna().astype(float)
                if len(closes) >= ma_win and float(closes.iloc[-1]) < float(closes.iloc[-ma_win:].mean()):
                    eq_budget = min(eq_budget, float(getattr(g, 'bear_equity_cap', 0.30)))
        except Exception:
            pass

    vol_tgt = float(getattr(g, 'equity_vol_target', 0.0) or 0.0)
    if vol_tgt > 0.0 and piv is not None and selected:
        avail_cols = [c for c in selected if c in piv.columns]
        if avail_cols:
            sub_rets = piv[avail_cols].pct_change().dropna().iloc[-20:]
            if len(sub_rets) >= 10:
                port_ret = sub_rets.mean(axis=1)
                port_vol = float(port_ret.std(ddof=1) * np.sqrt(244.0))
                if np.isfinite(port_vol) and port_vol > 1e-6:
                    eq_budget = min(eq_budget, vol_tgt / port_vol)

    return float(np.clip(eq_budget, 0.0, 0.985))


def _pick_with_industry_cap(ranked, cur_holds, hold_num, buf_rank, family, prev):
    if family != 'ind_neutral_qval':
        keep = [c for c in cur_holds if c in ranked[:buf_rank]]
        target = list(keep)
        for c in ranked:
            if len(target) >= hold_num:
                break
            if c not in target:
                target.append(c)
        return target[:hold_num]

    max_ind = max(1, int(getattr(g, 'max_per_industry', 2)))
    ind_map = {}
    try:
        raw_ind = get_industry(ranked[:max(80, hold_num * 6)], date=prev)
        for c, info in (raw_ind or {}).items():
            sw = info.get('sw_l1') if isinstance(info, dict) else None
            if isinstance(sw, dict) and sw.get('industry_code'):
                ind_map[c] = str(sw['industry_code'])
    except Exception:
        pass

    ind_counts = {}
    target = []
    # Keep buffered winners first while respecting industry cap
    for c in cur_holds:
        if len(target) >= hold_num:
            break
        if c in ranked[:buf_rank]:
            ic = ind_map.get(c, c)
            if ind_counts.get(ic, 0) < max_ind:
                target.append(c)
                ind_counts[ic] = ind_counts.get(ic, 0) + 1

    for c in ranked:
        if len(target) >= hold_num:
            break
        if c in target:
            continue
        ic = ind_map.get(c, c)
        if ind_counts.get(ic, 0) < max_ind:
            target.append(c)
            ind_counts[ic] = ind_counts.get(ic, 0) + 1
    return target[:hold_num]


def on_weekly(context):
    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
    if (g._week_tick - 1) % every_n != 0:
        return

    family = str(getattr(g, 'alpha_family', 'cashcow_rev_shield')).lower()
    hold_num = int(getattr(g, 'hold_num', 10))
    buf_rank = int(round(hold_num * float(getattr(g, 'buffer_rank_mult', 1.6))))

    codes = _get_universe(context, family)
    scores, piv = _score_stocks(context, codes, family)
    cur = get_current_data()
    shield_codes = ('511360.XSHG', '511880.XSHG')

    if scores.empty:
        for cp in shield_codes:
            if _is_fund_tradable(cur, cp):
                avail = float(context.portfolio.available_cash)
                if avail > 12000.0:
                    cur_v = float(context.portfolio.positions[cp].value) if cp in context.portfolio.positions else 0.0
                    order_target_value(cp, cur_v + avail * 0.98)
                break
        return

    ranked = list(scores.index)
    cur_holds = [c for c, pos in context.portfolio.positions.items() if pos.total_amount > 0 and c not in shield_codes]
    target = _pick_with_industry_cap(ranked, cur_holds, hold_num, buf_rank, family, context.previous_date)
    if not target:
        return

    eq_budget = _calc_equity_budget(context, family, target, piv)
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return

    per_val = (total_val * eq_budget) / len(target)
    rem_w = max(0.0, 0.985 - eq_budget)
    active_shield = None
    for cp in shield_codes:
        if _is_fund_tradable(cur, cp):
            active_shield = cp
            break

    # Sell phase first: dropped stocks + trimmed shield + overweight stocks
    for c in cur_holds:
        if c not in target:
            try:
                u = cur[c]
                if (not u.paused) and float(u.last_price) > float(u.low_limit) * 1.002:
                    order_target_value(c, 0)
            except Exception:
                pass

    for cp in shield_codes:
        if cp in context.portfolio.positions and context.portfolio.positions[cp].total_amount > 0:
            tgt_sv = (total_val * rem_w) if (cp == active_shield and rem_w > 0.05) else 0.0
            cur_sv = float(context.portfolio.positions[cp].value)
            if tgt_sv == 0.0 or cur_sv - tgt_sv > 5000.0:
                order_target_value(cp, tgt_sv)

    for c in target:
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        if cur_v > per_val * 1.15:
            order_target_value(c, per_val)

    # Buy phase: underweight stocks first, then shield proxy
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

    if active_shield and rem_w > 0.05:
        cur_sv = float(context.portfolio.positions[active_shield].value) if active_shield in context.portfolio.positions else 0.0
        avail = float(context.portfolio.available_cash)
        need_sv = total_val * rem_w - cur_sv
        if need_sv > 10500.0 and avail > 10500.0:
            order_target_value(active_shield, cur_sv + min(need_sv, avail * 0.98))

    record(hold_n=len(target), eq_budget_pct=round(eq_budget * 100.0, 1))
