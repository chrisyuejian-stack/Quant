# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track B: 正交 A 股截面 Alpha v6（去换手死区 / BAB真低贝塔红利 / QARP / 平滑大盘预算）
========================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 5 诊断出 Track B 的核心瓶颈：
    1. `w05_b1`（`hold=8, 48/96d, 6%控波`）在 2018 熊市实现正收益（`+0.5%`）、7/9 正年，Sharpe 达 `0.904`，
       但因缺乏权重漂移不交易缓冲带（`rebal_band_pct`），在 `w05_b2` 2x 成本下交易费飙升至 `¥19,645` 拖垮夏普；
    2. Track B 在 2022 年单年回撤 `-5.2% ~ -7.5%`，且与 `V2` 相关性 `~0.58`，未能提供正 `ΔSharpe`；
       而 Wave 1 `b3_low_ivol_bab` 曾在 `2023-2025` 狂飙 **`+59.3%`**（超过 V2），仅因早期缺少现金牛估值护城河与控波而折戟探索期。
  v6 在严格无未来函数下检验四项针对性进化假设：
    1. `w05_b1` 叠加 **25% 权重偏离不交易缓冲带** + `2x` 成本压力：消除微调换手与 5 元最低佣金摩擦；
    2. **真 BAB 低贝塔 + 低特质波动率 + 现金牛护城河（`bab_cashcow_ivol`）**：按过去 60~120d 对沪深 300 的滚动
       `beta_300` 与残差特质波动率 `ivol` 排序，锚定 `PE<42, ROE>5%` 现金牛并叠加 `1/vol` 仓内配权与 6% 控波（无 MA120 二元砍仓）；
    3. **性价比质量 QARP 现金牛（`qarp_cashcow`）**：将 `EP + ROE + OCF/Rev + 股息率 + 120d动量 - IVOL - 换手` 融合，
       修复 Wave 3 `novymarx` 缺少估值护城河的价值陷阱；
    4. **平滑大盘趋势波动率预算（`regime_scale_mode='smooth_300'`）**：不用 MA120 底部二元砍仓至 30%，
       而是在 `ratio ∈ [0.90, 1.05]` 内连续微调目标波动率（`[4.55%, 7.35%]`），温和压缩 2022 慢熊亏损同时保留 V 型反弹弹性。

严格防未来函数设计：
  - 成分股、PIT 基本面与申万一级行业均严格绑定 `date=context.previous_date`；
  - 行情序列（含 `000300.XSHG` Beta/IVOL/MA120）严格以 `end_date=context.previous_date` 截断。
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
    'name': 'Track B: 正交 A 股截面 Alpha v6',
    'category': 'factory_track_b',
    'description': '25%权重死区降费、真BAB+低IVOL现金牛、QARP质量现金牛、平滑大盘波动率预算',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.alpha_family = 'cashcow_div_mom'    # 'cashcow_div_mom' | 'bab_cashcow_ivol' | 'qarp_cashcow'
    g.weight_mode = 'inv_vol'             # 'equal' | 'inv_vol'
    g.regime_scale_mode = 'none'          # 'none' | 'smooth_300'
    g.hold_num = 8
    g.rebalance_weeks = 4
    g.buffer_rank_mult = 2.0
    g.vol_window = 60
    g.mom_window = 120
    g.equity_vol_target = 0.06
    g.max_per_industry = 2
    g.rebal_band_pct = 0.25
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


def _get_universe(context):
    prev = context.previous_date
    codes = list(set(get_index_stocks('000300.XSHG', date=prev)) | set(get_index_stocks('000905.XSHG', date=prev)))
    if not codes:
        codes = list(get_index_stocks('000300.XSHG', date=prev))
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
    """Pure scoring core (unit-testable & strictly T-1) with vectorized BAB beta/IVOL."""
    if df is None or df.empty or piv is None or len(piv) < 25:
        return pd.Series(dtype=float)

    df = df.drop_duplicates(subset=['code']).set_index('code')
    valid_codes = [c for c in df.index.tolist() if c in piv.columns]
    if len(valid_codes) < 15:
        return pd.Series(dtype=float)

    sub_px = piv[valid_codes]
    rets = sub_px.pct_change()
    vw = max(20, int(vol_win))
    mw = max(30, int(mom_win))
    ret_mom = (sub_px.iloc[-1] / sub_px.iloc[-1 - mw] - 1.0) if len(sub_px) > mw else (sub_px.iloc[-1] / sub_px.iloc[0] - 1.0)
    vol_v = rets.iloc[-vw:].std() * np.sqrt(252.0)

    # Vectorized rolling beta_300 and idiosyncratic volatility
    beta_s = pd.Series(1.0, index=valid_codes, dtype=float)
    ivol_s = vol_v.copy()
    if '000300.XSHG' in piv.columns:
        m_rets = piv['000300.XSHG'].pct_change().iloc[-vw:].fillna(0.0).values
        x_mat = rets.iloc[-vw:].fillna(0.0).values
        if len(m_rets) >= 20:
            mc = m_rets - np.mean(m_rets)
            var_m = float(np.sum(mc ** 2))
            if var_m > 1e-10:
                xc = x_mat - np.mean(x_mat, axis=0, keepdims=True)
                betas = np.clip((xc * mc[:, None]).sum(axis=0) / var_m, 0.2, 2.0)
                resid = xc - mc[:, None] * betas[None, :]
                ivols = np.sqrt(np.mean(resid ** 2, axis=0) * 252.0)
                beta_s = pd.Series(betas, index=valid_codes, dtype=float)
                ivol_s = pd.Series(ivols, index=valid_codes, dtype=float)

    df = df.loc[valid_codes].copy()
    for col in ('pcf_ratio', 'dividend_ratio', 'ocf_to_revenue', 'debt_to_assets'):
        if col not in df.columns:
            df[col] = np.nan

    df['ret_mom'] = ret_mom
    df['vol_v'] = vol_v
    df['beta_300'] = beta_s
    df['ivol_v'] = ivol_s
    df['ep'] = np.where(df['pe_ratio'] > 0, 1.0 / df['pe_ratio'], -0.05)
    df['div_y'] = pd.to_numeric(df['dividend_ratio'], errors='coerce').fillna(0.0).clip(lower=0.0, upper=12.0)

    df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 42) & (df['roe'] > 5.0)]
    if len(df) < 15:
        return pd.Series(dtype=float)

    fam = str(family).lower()
    if fam == 'bab_cashcow_ivol':
        score = (
            0.20 * _zscore(df['ep'])
            + 0.18 * _zscore(df['ocf_to_revenue'])
            + 0.17 * _zscore(df['div_y'])
            - 0.20 * _zscore(df['beta_300'])
            - 0.15 * _zscore(df['ivol_v'])
            - 0.10 * _zscore(df['turnover_ratio'])
        )
    elif fam == 'qarp_cashcow':
        score = (
            0.20 * _zscore(df['ep'])
            + 0.15 * _zscore(df['roe'])
            + 0.15 * _zscore(df['ocf_to_revenue'])
            + 0.15 * _zscore(df['div_y'])
            + 0.15 * _zscore(df['ret_mom'])
            - 0.12 * _zscore(df['ivol_v'])
            - 0.08 * _zscore(df['turnover_ratio'])
        )
    else:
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
    need_bars = max(vol_win + 10, mom_win + 10, 125)
    px_codes = valid_codes + ['000300.XSHG']
    px = get_price(px_codes, end_date=prev, count=need_bars, fields=['close'], panel=False)
    if px is None or px.empty:
        return pd.Series(dtype=float), None

    time_col = 'time' if 'time' in px.columns else 'date'
    piv = px.pivot(index=time_col, columns='code', values='close')
    return _score_from_frames(df, piv, family, vol_win=vol_win, mom_win=mom_win), piv


def _compute_stock_weights(selected, piv, weight_mode='inv_vol', vol_win=60):
    if not selected:
        return {}
    n = len(selected)
    if str(weight_mode).lower() != 'inv_vol' or piv is None:
        return {c: 1.0 / n for c in selected}

    vw = max(20, int(vol_win))
    raw_iv = {}
    for c in selected:
        if c in piv.columns:
            r = piv[c].pct_change().dropna().iloc[-vw:]
            if len(r) >= 15:
                v = float(r.std(ddof=1) * np.sqrt(252.0))
                if np.isfinite(v) and v > 0.05:
                    raw_iv[c] = 1.0 / v
                    continue
        raw_iv[c] = 1.0 / 0.25

    tot = sum(raw_iv.values())
    if tot <= 0:
        return {c: 1.0 / n for c in selected}
    w = {c: raw_iv[c] / tot for c in selected}
    cap = 1.5 / n
    w = {c: min(v, cap) for c, v in w.items()}
    s2 = sum(w.values())
    return {c: v / s2 for c, v in w.items()} if s2 > 0 else {c: 1.0 / n for c in selected}


def _calc_equity_budget(selected, stock_weights, piv, vol_tgt, regime_scale_mode='none'):
    eq_budget = 0.985
    vt = float(vol_tgt or 0.0)
    if vt > 0.0 and str(regime_scale_mode).lower() == 'smooth_300' and piv is not None and '000300.XSHG' in piv.columns:
        c300 = piv['000300.XSHG'].dropna().astype(float)
        if len(c300) >= 120:
            ma120 = float(c300.iloc[-120:].mean())
            if ma120 > 0:
                ratio = float(c300.iloc[-1]) / ma120
                t = float(np.clip((ratio - 0.90) / 0.15, 0.0, 1.0))
                vt = vt * (0.65 + 0.40 * t)

    if vt > 0.0 and piv is not None and selected:
        avail_cols = [c for c in selected if c in piv.columns]
        if avail_cols:
            sub_rets = piv[avail_cols].pct_change().dropna().iloc[-20:]
            if len(sub_rets) >= 10:
                w_vec = np.array([stock_weights.get(c, 0.0) for c in avail_cols], dtype=float)
                ws = float(np.sum(w_vec))
                if ws > 1e-9:
                    w_vec /= ws
                port_ret = sub_rets.values @ w_vec
                port_vol = float(np.std(port_ret, ddof=1) * np.sqrt(244.0))
                if np.isfinite(port_vol) and port_vol > 1e-6:
                    eq_budget = min(eq_budget, vt / port_vol)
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
    weight_mode = str(getattr(g, 'weight_mode', 'inv_vol')).lower()
    regime_mode = str(getattr(g, 'regime_scale_mode', 'none')).lower()
    hold_num = int(getattr(g, 'hold_num', 8))
    buf_rank = int(round(hold_num * float(getattr(g, 'buffer_rank_mult', 2.0))))
    max_ind = int(getattr(g, 'max_per_industry', 2) or 0)
    vol_win = int(getattr(g, 'vol_window', 60))
    band_pct = float(getattr(g, 'rebal_band_pct', 0.25))

    codes = _get_universe(context)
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

    stk_w = _compute_stock_weights(target, piv, weight_mode=weight_mode, vol_win=vol_win)
    eq_budget = _calc_equity_budget(target, stk_w, piv, getattr(g, 'equity_vol_target', 0.06), regime_scale_mode=regime_mode)
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return

    tgt_vals = {c: total_val * eq_budget * stk_w[c] for c in target}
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
            if tgt_sv == 0.0 or cur_sv - tgt_sv > 8000.0:
                order_target_value(cp, tgt_sv)

    for c in target:
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        tv = tgt_vals[c]
        if cur_v > 0 and (cur_v - tv) > max(2500.0, tv * band_pct):
            order_target_value(c, tv)

    for c in target:
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        avail = float(context.portfolio.available_cash)
        tv = tgt_vals[c]
        need = tv - cur_v
        min_trig = 1500.0 if cur_v == 0.0 else max(2500.0, tv * band_pct)
        if need > min_trig and avail > 1500.0:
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
