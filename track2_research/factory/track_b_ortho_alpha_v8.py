# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track B: 正交 A 股截面 Alpha v8（纯净 QARP 无混杂双翼高原 / 释放控波残差动量 / 低贝塔现金流防线）
========================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 7 对 Track B 做出重要诊断与证伪：
    1. 正式淘汰 `ind_neutral_qarp`（`w07_b3`, `+4.28% / -13.86% / Calmar 0.309 ❌`）：申万行业内部强行等权标准化把资金
       压入基本面持续恶化的地产/建材/传媒尾部行业；行业分散应仅通过 `max_per_industry=2` 硬上限控制，绝不能行业中性化得分；
    2. `w07_b1/b2` 在检验 `w06_b3`（`QARP`, Sharpe `0.918`）高原时混入了 `smooth_300`，导致验证期（`23-25`）从 `+31.4%` 被砍至
       `+18.8%~+20.8%`；而 `w07_b4`（`res_mom_qarp`）凭 `-8.74%` 赛道最低回撤与 `8/9` 正年被 `smooth_300` + `5%` 过度限流至 `+4.35%`；
  v8 在严格无未来函数下检验四项进化假设：
    1. **纯净 `w06_b3`（`qarp_cashcow`, `regime_scale_mode='none'`）`-20%` 严紧高原 + `2x` 成本复核（`w08_b1`）**；
    2. **纯净 `w06_b3` `+20%` 宽松高原（`hold=10`, `w08_b2`）**：补齐 `w06_b3` 无混杂双翼高原检验；
    3. **释放 `w07_b4` 特质残差动量预算（`res_mom_qarp` + `regime_scale_mode='none'`, `eq_vt=0.070`, `hold=8`, `w08_b3`）**：
       解除 `smooth_300` 对 2023/2025 震荡市的过度压缩，保持剥离沪深 300 贝塔后的特质动量信息比率与 `inv_vol` 低波核，冲刺 `Sharpe >= 0.98`；
    4. **低贝塔高自由现金流防御股（`defensive_bab_cf`, `w08_b4`）**：直接针对 Track B 与 `V2` 相关性偏高（`0.58`）及 2022 负收益问题，
       在 `000300+000905` 中结合 `1/pcf_ratio`（真实自由现金流收益率）+ `dividend_ratio` + `ep` + `ocf_to_revenue`
       并显式惩罚 `-0.14 * z(beta_300) - 0.12 * z(ivol_v)`（剔除高贝塔动量追高），构建类债券现金牛股票腿压降 `corr_v2 < 0.50`。

严格防未来函数设计：
  - 成分股、PIT 基本面（`pcf_ratio`, `dividend_ratio`, `debt_to_assets` 等）与行业映射严格绑定 `date=context.previous_date`；
  - 沪深 300 与个股日线序列严格以 `end_date=context.previous_date` 截断。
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
    'name': 'Track B: 正交 A 股截面 Alpha v8',
    'category': 'factory_track_b',
    'description': 'QARP纯净双翼高原2x、解除过度限流残差动量IR、低贝塔自由现金流防御核',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.alpha_family = 'qarp_cashcow'       # 'qarp_cashcow' | 'res_mom_qarp' | 'defensive_bab_cf'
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


def _fetch_industry_map(codes, prev):
    ind_map = {}
    try:
        for i in range(0, len(codes), 300):
            raw_ind = get_industry(codes[i:i + 300], date=prev)
            for c, info in (raw_ind or {}).items():
                sw = info.get('sw_l1') if isinstance(info, dict) else None
                if isinstance(sw, dict) and sw.get('industry_code'):
                    ind_map[c] = str(sw['industry_code'])
    except Exception:
        pass
    return ind_map


def _score_from_frames(df, piv, family, vol_win=60, mom_win=120):
    """Pure scoring core (unit-testable & strictly T-1) supporting QARP, residual-momentum QARP, and low-beta CF yield."""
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
    ret_60 = (sub_px.iloc[-1] / sub_px.iloc[-1 - vw] - 1.0) if len(sub_px) > vw else ret_mom
    vol_v = rets.iloc[-vw:].std() * np.sqrt(252.0)

    beta_s = pd.Series(1.0, index=valid_codes, dtype=float)
    ivol_s = vol_v.copy()
    res_mom_s = ret_mom.copy()
    if '000300.XSHG' in piv.columns:
        mc_ser = piv['000300.XSHG']
        m_rets = mc_ser.pct_change().iloc[-vw:].fillna(0.0).values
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

                m_ret_mw = float(mc_ser.iloc[-1] / mc_ser.iloc[-1 - mw] - 1.0) if len(mc_ser) > mw else float(mc_ser.iloc[-1] / mc_ser.iloc[0] - 1.0)
                m_ret_vw = float(mc_ser.iloc[-1] / mc_ser.iloc[-1 - vw] - 1.0) if len(mc_ser) > vw else m_ret_mw
                res_mw = (ret_mom.values - betas * m_ret_mw) / np.clip(ivols, 0.08, None)
                res_vw = (ret_60.values - betas * m_ret_vw) / np.clip(ivols, 0.08, None)
                res_mom_s = pd.Series(0.5 * res_mw + 0.5 * res_vw, index=valid_codes, dtype=float)

    df = df.loc[valid_codes].copy()
    for col in ('pcf_ratio', 'dividend_ratio', 'ocf_to_revenue', 'debt_to_assets'):
        if col not in df.columns:
            df[col] = np.nan

    df['ret_mom'] = ret_mom
    df['res_mom'] = res_mom_s
    df['vol_v'] = vol_v
    df['beta_300'] = beta_s
    df['ivol_v'] = ivol_s
    df['ep'] = np.where(df['pe_ratio'] > 0, 1.0 / df['pe_ratio'], -0.05)
    pcf_num = pd.to_numeric(df['pcf_ratio'], errors='coerce')
    df['cf_yield'] = np.where(pcf_num > 0, (1.0 / pcf_num).clip(upper=0.35), -0.02)
    df['div_y'] = pd.to_numeric(df['dividend_ratio'], errors='coerce').fillna(0.0).clip(lower=0.0, upper=12.0)

    fam = str(family).lower()
    if fam == 'defensive_bab_cf':
        sub = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 35) & (df['roe'] > 6.0)]
        if len(sub) < 15:
            sub = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 45) & (df['roe'] > 4.0)]
        df = sub
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.18 * _zscore(df['ep'])
            + 0.14 * _zscore(df['cf_yield'])
            + 0.16 * _zscore(df['div_y'])
            + 0.14 * _zscore(df['roe'])
            + 0.12 * _zscore(df['ocf_to_revenue'])
            - 0.14 * _zscore(df['beta_300'])
            - 0.12 * _zscore(df['ivol_v'])
        )
    elif fam == 'res_mom_qarp':
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 42) & (df['roe'] > 5.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.20 * _zscore(df['ep'])
            + 0.14 * _zscore(df['roe'])
            + 0.14 * _zscore(df['ocf_to_revenue'])
            + 0.16 * _zscore(df['div_y'])
            + 0.16 * _zscore(df['res_mom'])
            - 0.12 * _zscore(df['ivol_v'])
            - 0.08 * _zscore(df['turnover_ratio'])
        )
    else:
        df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 42) & (df['roe'] > 5.0)]
        if len(df) < 15:
            return pd.Series(dtype=float)
        score = (
            0.20 * _zscore(df['ep'])
            + 0.15 * _zscore(df['roe'])
            + 0.15 * _zscore(df['ocf_to_revenue'])
            + 0.15 * _zscore(df['div_y'])
            + 0.15 * _zscore(df['ret_mom'])
            - 0.12 * _zscore(df['ivol_v'])
            - 0.08 * _zscore(df['turnover_ratio'])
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

    ind_map = _fetch_industry_map(ranked[:max(80, hold_num * 6)], prev)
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

    family = str(getattr(g, 'alpha_family', 'qarp_cashcow')).lower()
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
