# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track B: 正交 A 股截面 Alpha v4（双优胜高原降频/2x成本/现金流股息融合/中证1000外推）
====================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 3 在剥离 `MA120` 锯齿与 20 日反转后，Track B 首次跑出两项双政体晋级候选（`PLATEAU_PENDING`）：
    - `w03_b1_cashcow_vol10_pure`: +9.22% / -15.82% / Sharpe 0.813（探索 +48.0% / 验证 +49.0%，完全对称）；
    - `w03_b4_lowvol_div_mom120`: +9.13% / -14.41% / Sharpe 0.791（探索 +68.5% / 验证 +29.9%，corr 仅 0.574）。
  同时，Wave 3 明确证伪淘汰无估值约束的 `novymarx_gpm_ivol`（+0.66% / -38.6%）。
  复盘发现 Wave 3 两项优胜候选的共同瓶颈在于：① 双周调仓导致 9 年成交近 1,900 笔、手续费高达 ¥14,451~¥17,456；
  ② 10% 波动目标放大了与 5.5% 波动锚 `V2` 拼装时的方差占比。
  v4 围绕四项严谨假设验证：
    1. `w03_b1` 月频降噪 + `2x` 成本压力 + 8% 控波（`rebalance_weeks=4`, `buffer_rank_mult=2.0`, `cost_stress_mult=2.0`）；
    2. `w03_b4` ±20% 参数高原检验（`hold_num=12`, `mom_window=96`, `vol_window=48`, `rebalance_weeks=3`, `vol_target=0.08`）；
    3. 现金流红利低波融合假设（`cashcow_div_mom`）：融合 Wave 3 两条正交主线（`EP + OCF/Rev + 股息率 + 120d动量 - 波动 - 换手`）
       并收紧 `equity_vol_target=0.07` + 月频调仓 + 申万行业限 2 只，力争 Sharpe >= 0.95、回撤 < -10%；
    4. 中小盘正交外推（`csi1000_quality_lowvol`）：在 `CSI500+CSI1000`（剔除 <30亿微盘）验证
       `EP + OCF/Rev + 股息率 - IVOL - 换手 + 8% 控波 + 行业分散`，检验正交质量低波因子是否能脱离大盘权重独立成立。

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
    'name': 'Track B: 正交 A 股截面 Alpha v4',
    'category': 'factory_track_b',
    'description': 'b1月频+2x成本复核 / b4±20%高原 / 现金流股息低波融合 / 中证500+1000正交外推',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.alpha_family = 'cashcow_div_mom'    # 'cashcow_pure' | 'lowvol_div_mom' | 'cashcow_div_mom' | 'csi1000_quality_lowvol'
    g.hold_num = 10
    g.rebalance_weeks = 4                 # 月频降换手
    g.buffer_rank_mult = 2.0
    g.vol_window = 60
    g.mom_window = 120
    g.equity_vol_target = 0.08
    g.max_per_industry = 2
    g.cost_stress_mult = 1.0
    g._week_tick = 0

    g.asset_groups = {
        '正交股票Alpha': [],
        '短融现金盾牌': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_weekly(on_weekly, weekday=1, time='open')


def process_initialize(context):
    _apply_cost_settings()


def _apply_cost_settings():
    mult = max(0.1, float(getattr(g, 'cost_stress_mult', 1.0)))
    set_slippage(PriceRelatedSlippage(0.002 * mult), type='stock')
    set_order_cost(
        OrderCost(
            open_tax=0,
            close_tax=0.0005 * mult,
            open_commission=0.00015 * mult,
            close_commission=0.00015 * mult,
            min_commission=5.0 * mult,
        ),
        type='stock',
    )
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
    if family == 'csi1000_quality_lowvol':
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


def _score_from_frames(df, piv, family, vol_win=60, mom_win=120):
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
    vw = max(20, int(vol_win))
    mw = max(30, int(mom_win))
    ret_mom = (sub_px.iloc[-1] / sub_px.iloc[-1 - mw] - 1.0) if len(sub_px) > mw else (sub_px.iloc[-1] / sub_px.iloc[0] - 1.0)
    vol_v = rets.iloc[-vw:].std() * np.sqrt(252.0)

    df = df.loc[valid_codes].copy()
    for col in ('pcf_ratio', 'dividend_ratio', 'ocf_to_revenue', 'debt_to_assets'):
        if col not in df.columns:
            df[col] = np.nan

    df['ret_mom'] = ret_mom
    df['vol_v'] = vol_v
    df['ep'] = np.where(df['pe_ratio'] > 0, 1.0 / df['pe_ratio'], -0.05)
    df['bp'] = np.where(df['pb_ratio'] > 0, 1.0 / df['pb_ratio'], 0.0)
    df['div_y'] = pd.to_numeric(df['dividend_ratio'], errors='coerce').fillna(0.0).clip(lower=0.0, upper=12.0)

    if family == 'cashcow_pure':
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 40) & (df['roe'] > 5.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.30 * _zscore(df['ep'])
            + 0.20 * _zscore(df['bp'])
            + 0.25 * _zscore(df['ocf_to_revenue'])
            - 0.25 * _zscore(df['vol_v'])
        )
    elif family == 'lowvol_div_mom':
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 50) & (df['roe'] > 4.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            -0.30 * _zscore(df['vol_v'])
            - 0.20 * _zscore(df['turnover_ratio'])
            + 0.25 * _zscore(df['div_y'])
            + 0.25 * _zscore(df['ret_mom'])
        )
    elif family == 'csi1000_quality_lowvol':
        # Mid/small-cap orthogonal quality + dividend + low idiosyncratic volatility (exclude tiny <3B)
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 45) & (df['roe'] > 5.0) & (df['market_cap'] >= 30.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        ivol_vals = {}
        if mkt_ret is not None and len(mkt_ret) >= 35:
            m = mkt_ret.iloc[-vw:]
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
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.25 * _zscore(df['ep'])
            + 0.20 * _zscore(df['ocf_to_revenue'])
            + 0.20 * _zscore(df['div_y'])
            - 0.25 * _zscore(df['ivol'])
            - 0.10 * _zscore(df['turnover_ratio'])
        )
    else:
        # cashcow_div_mom: Fusion of Wave 3 Track B survivors
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 42) & (df['roe'] > 5.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.22 * _zscore(df['ep'])
            + 0.20 * _zscore(df['ocf_to_revenue'])
            + 0.18 * _zscore(df['div_y'])
            + 0.15 * _zscore(df['ret_mom'])
            - 0.15 * _zscore(df['vol_v'])
            - 0.10 * _zscore(df['turnover_ratio'])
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

    vol_win = int(getattr(g, 'vol_window', 60))
    mom_win = int(getattr(g, 'mom_window', 120))
    need_bars = max(vol_win + 10, mom_win + 10, 70)
    px_codes = valid_codes + ['000300.XSHG']
    px = get_price(px_codes, end_date=prev, count=need_bars, fields=['close'], panel=False)
    if px is None or px.empty:
        return pd.Series(dtype=float), None

    time_col = 'time' if 'time' in px.columns else 'date'
    piv = px.pivot(index=time_col, columns='code', values='close')
    return _score_from_frames(df, piv, family, vol_win=vol_win, mom_win=mom_win), piv


def _calc_equity_budget(selected, piv):
    eq_budget = 0.985
    vol_tgt = float(getattr(g, 'equity_vol_target', 0.08) or 0.0)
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
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 4)))
    if (g._week_tick - 1) % every_n != 0:
        return

    family = str(getattr(g, 'alpha_family', 'cashcow_div_mom')).lower()
    hold_num = int(getattr(g, 'hold_num', 10))
    buf_rank = int(round(hold_num * float(getattr(g, 'buffer_rank_mult', 2.0))))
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
