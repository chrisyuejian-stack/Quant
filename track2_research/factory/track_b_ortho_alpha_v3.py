# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track B: 正交 A 股截面 Alpha v3（高股息/自由现金流/毛利率盈利能力 + 连续控波）
========================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 1–2 清晰证伪了三类路径：① 低PE周期质量陷阱（`w01_b1` `-45.6%`、`w02_b3` `-13.6%`）；
  ② 财报同比增长+20日正动量追高（`w01_b2` `-50.7%`）；③ 宽基 `MA120` 二元择时盾牌 + 20日反转
  （`w02_b1..b3` 在 2019/2020/2024 底部砍仓错失 V 反，反而把 `cashcow_lowvol` 从 `+102.9%` 打残至 `+40.2%`）。
  与此同时，Wave 1–2 留下两条真实线索：`w01_b4`（纯现金牛低波 `+102.9%`、探索 `+40.3%`/验证 `+44.6%`）与
  `w02_b4`（事前 10% 目标波动率将回撤从 `-29.4%` 腰斩至 `-17.1%`，夏普抬升至 `0.622`）。
  v3 彻底剥离 `MA120` 二元择时与大中盘短期反转，转向四条尚未充分挖掘的学术正交因子 + 连续事前控波：
    1. `cashcow_pure`: 严格单变量检验 `w01_b4` 纯净版叠加 `equity_vol_target=0.10`（无MA120、无ret_20）；
    2. `div_fcf_lowvol`: 首次启用仓内 PIT `dividend_ratio`（股息率）+ `1/pcf_ratio`（市现率倒数）+ 低波低换手，
       用真金白银分红与现金流代替易陷入周期顶部的静态低 PE；
    3. `novymarx_gpm_ivol`: Novy-Marx (2013) 毛利率 `gross_profit_margin` + 资产回报 `roa` + 低特质波动率
       `ivol_60` + 低换手 + 温和60日顺势（申万一级限持 2 只），剔除低 PE 周期陷阱；
    4. `lowvol_div_mom120`: 低波动率 + 高股息 + 120日中期动量 + 低换手（申万一级限持 2 只 + 10% 控波），
       捕获 A 股机构防御动量溢价，与 Track 1 微盘反转完全正交。

严格防未来函数设计：
  - 成分股、PIT 基本面与申万一级行业均严格绑定 `date=context.previous_date`；
  - 行情序列严格以 `end_date=context.previous_date` 截断。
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
    'name': 'Track B: 正交 A 股截面 Alpha v3',
    'category': 'factory_track_b',
    'description': '高股息现金流低波 / Novy-Marx毛利率ROA+低IVOL / 防御动量 + 连续10%事前控波切短融(剔除MA120锯齿)',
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

    g.alpha_family = 'div_fcf_lowvol'     # 'cashcow_pure' | 'div_fcf_lowvol' | 'novymarx_gpm_ivol' | 'lowvol_div_mom120'
    g.hold_num = 10
    g.rebalance_weeks = 2
    g.buffer_rank_mult = 1.6
    g.equity_vol_target = 0.10            # 连续事前 20d 波动率上限（余量切短融 511360）
    g.max_per_industry = 2                # 申万一级单行业最大持仓数（0=不限制）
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
    if family == 'novymarx_gpm_ivol':
        codes = list(set(get_index_stocks('000905.XSHG', date=prev)) | set(get_index_stocks('000852.XSHG', date=prev)))
    else:
        codes = list(set(get_index_stocks('000300.XSHG', date=prev)) | set(get_index_stocks('000905.XSHG', date=prev)))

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
            valuation.pcf_ratio,
            valuation.dividend_ratio,
            valuation.turnover_ratio,
            indicator.roe,
            indicator.roa,
            indicator.gross_profit_margin,
            indicator.ocf_to_revenue,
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
    ret_60 = (sub_px.iloc[-1] / sub_px.iloc[-61] - 1.0) if len(sub_px) >= 61 else (sub_px.iloc[-1] / sub_px.iloc[0] - 1.0)
    ret_120 = (sub_px.iloc[-1] / sub_px.iloc[-121] - 1.0) if len(sub_px) >= 121 else ret_60
    vol_60 = rets.iloc[-60:].std() * np.sqrt(252.0)

    df = df.loc[valid_codes].copy()
    for col in ('pcf_ratio', 'dividend_ratio', 'roa', 'gross_profit_margin', 'ocf_to_revenue', 'debt_to_assets'):
        if col not in df.columns:
            df[col] = np.nan

    df['ret_60'] = ret_60
    df['ret_120'] = ret_120
    df['vol_60'] = vol_60
    df['ep'] = np.where(df['pe_ratio'] > 0, 1.0 / df['pe_ratio'], -0.05)
    df['bp'] = np.where(df['pb_ratio'] > 0, 1.0 / df['pb_ratio'], 0.0)
    pcf = pd.to_numeric(df['pcf_ratio'], errors='coerce')
    df['cfp'] = np.where((pcf > 0) & np.isfinite(pcf), 1.0 / pcf, 0.0)
    df['div_y'] = pd.to_numeric(df['dividend_ratio'], errors='coerce').fillna(0.0).clip(lower=0.0, upper=12.0)
    df['roa_v'] = pd.to_numeric(df['roa'], errors='coerce')
    df['gpm_v'] = pd.to_numeric(df['gross_profit_margin'], errors='coerce')

    if family == 'cashcow_pure':
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 40) & (df['roe'] > 5.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.30 * _zscore(df['ep'])
            + 0.20 * _zscore(df['bp'])
            + 0.25 * _zscore(df['ocf_to_revenue'])
            - 0.25 * _zscore(df['vol_60'])
        )
    elif family == 'div_fcf_lowvol':
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 45) & (df['roe'] > 4.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.30 * _zscore(df['div_y'])
            + 0.20 * _zscore(df['cfp'])
            + 0.20 * _zscore(df['ocf_to_revenue'])
            - 0.20 * _zscore(df['vol_60'])
            - 0.10 * _zscore(df['turnover_ratio'])
        )
    elif family == 'novymarx_gpm_ivol':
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
        df = df[(df['pe_ratio'] > 0) & (df['roe'] > 3.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.25 * _zscore(df['gpm_v'])
            + 0.20 * _zscore(df['roa_v'])
            - 0.30 * _zscore(df['ivol'])
            - 0.15 * _zscore(df['turnover_ratio'])
            + 0.10 * _zscore(df['ret_60'])
        )
    else:
        # lowvol_div_mom120: Low-Vol + Dividend + Intermediate 120d Trend + Low Turnover
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 50) & (df['roe'] > 4.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            -0.30 * _zscore(df['vol_60'])
            - 0.20 * _zscore(df['turnover_ratio'])
            + 0.25 * _zscore(df['div_y'])
            + 0.25 * _zscore(df['ret_120'])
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
    need_bars = 130 if family == 'lowvol_div_mom120' else 70
    px = get_price(px_codes, end_date=prev, count=need_bars, fields=['close'], panel=False)
    if px is None or px.empty:
        return pd.Series(dtype=float), None

    time_col = 'time' if 'time' in px.columns else 'date'
    piv = px.pivot(index=time_col, columns='code', values='close')
    return _score_from_frames(df, piv, family), piv


def _calc_equity_budget(selected, piv):
    eq_budget = 0.985
    vol_tgt = float(getattr(g, 'equity_vol_target', 0.10) or 0.0)
    if vol_tgt > 0.0 and piv is not None and selected:
        avail_cols = [c for c in selected if c in piv.columns]
        if avail_cols:
            sub_rets = piv[avail_cols].pct_change().dropna().iloc[-20:]
            if len(sub_rets) >= 10:
                port_ret = sub_rets.mean(axis=1)
                port_vol = float(port_ret.std(ddof=1) * np.sqrt(244.0))
                if np.isfinite(port_vol) and port_vol > 1e-6:
                    eq_budget = min(eq_budget, vol_tgt / port_vol)
    return float(np.clip(eq_budget, 0.20, 0.985))


def _pick_with_industry_cap(ranked, cur_holds, hold_num, buf_rank, max_ind, prev):
    if max_ind <= 0:
        keep = [c for c in cur_holds if c in ranked[:buf_rank]]
        target = list(keep)
        for c in ranked:
            if len(target) >= hold_num:
                break
            if c not in target:
                target.append(c)
        return target[:hold_num]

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

    family = str(getattr(g, 'alpha_family', 'div_fcf_lowvol')).lower()
    hold_num = int(getattr(g, 'hold_num', 10))
    buf_rank = int(round(hold_num * float(getattr(g, 'buffer_rank_mult', 1.6))))
    max_ind = int(getattr(g, 'max_per_industry', 2) or 0)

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
    target = _pick_with_industry_cap(ranked, cur_holds, hold_num, buf_rank, max_ind, context.previous_date)
    if not target:
        return

    eq_budget = _calc_equity_budget(target, piv)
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
