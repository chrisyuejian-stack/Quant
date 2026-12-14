# -*- coding: utf-8 -*-
"""
Track 2 课题 010：可转债个券「双低轮动」v1.2（因果信用排雷盾 + 下坠飞刀拦截）
==================================================================================
经济学假设（Economic Hypothesis）：
  v1.1 实测证实双低可转债与 V1.2.1 日频相关性仅 0.33~0.43（真低相关），但 2022–2025 近 4 年
  受 A 股转债信用违约/退市潮冲击（Z普转退、搜特转债、中装转2、岭南转债、思创转债），裸双低
  因缺乏信用排雷把暴雷下坠券当成“便宜货”接飞刀，导致近 4 年年化骤降至 +6.3%~+7.5%。
  v1.2 引入 4 道 100% 因果、零未来函数的信用与流动性排雷盾：
    1. 正股时点 ST 过滤（`get_extras('is_st', end_date=previous_date)`）；
    2. 正股面值退市防线（T-1 不复权正股收盘价 >= min_stock_price，默认 2.50 元，提前拦截 1 元面值退市雷）
       与正股 20 日暴跌拦截（`stock_ret_20d >= -25%`）；
    3. 转债面值底线抬高（`min_price=98~102`）+ 20 日下坠飞刀拦截（`cb_ret_20d >= -8%`）
       + 当日行情表时点简称排雷（`'退'`/`'ST'`）+ 日成交额流动性过滤（`>=300万`）；
    4. 可选组合 20 日实现波动率控仓（闲置泊短融 `511360`/货币 `511880`）。

严格防未来函数设计：
  - 严禁读取静态 `CONBOND_BASIC_INFO` 里的债券名称（事后会改名为“Z普转退”）；
  - 正股代码映射（`company_code`）、上市日、到期日为发行期静态不变属性，并严格按 `list_date <= previous_date`；
  - 正股 ST、正股价格/收益、转债价格/成交额/溢价率/简称全部严格取 `<= context.previous_date`（T-1）。
"""
import builtins as _builtins
import numpy as np
import pandas as pd

try:
    from jqdata import *  # noqa: F401,F403
    from jqdata import bond
except ImportError:
    pass

sum = _builtins.sum
min = _builtins.min
max = _builtins.max
abs = _builtins.abs
round = _builtins.round


__QUANT_META__ = {
    'name': '可转债个券双低轮动 v1.2 (课题010 因果排雷盾)',
    'category': 'conbond_double_low',
    'description': 'A股可转债个券双低轮动 + 正股ST/面值退市防线 + 飞刀/流动性因果排雷（10张/手 T+0）',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    set_slippage(PriceRelatedSlippage(0.002), type='bond')
    set_order_cost(
        OrderCost(open_tax=0, close_tax=0, open_commission=0.0001, close_commission=0.0001, min_commission=0.1),
        type='bond',
    )
    set_slippage(PriceRelatedSlippage(0.001), type='fund')
    set_order_cost(
        OrderCost(open_tax=0, close_tax=0, open_commission=0.0001, close_commission=0.0001, min_commission=0.1),
        type='fund',
    )

    # 核心双低参数
    g.hold_num = 15
    g.buffer_mult = 1.8
    g.rebalance_weeks = 1
    g.min_price = 98.0
    g.max_price = 130.0
    g.min_premium = -5.0
    g.max_premium = 60.0
    g.min_remain_days = 180
    g.max_issue_size_yi = 0.0
    g.score_mode = 'classic'        # 'classic' | 'dl_low_px' | 'dl_mom'

    # 因果信用与流动性排雷盾参数
    g.equity_credit_shield = True
    g.exclude_st = True
    g.min_stock_price = 2.50        # 正股不复权收盘价下限（防面值退市）
    g.min_stock_ret20 = -0.25       # 正股 20 日跌幅下限（防造假立案/闪崩雷）
    g.anti_knife = True
    g.min_cb_ret20 = -0.08          # 转债 20 日跌幅下限（低价下坠飞刀拦截）
    g.knife_price_ceil = 118.0      # 仅对 <118 元中低价转债启用飞刀拦截（避免误杀高价正股回调）
    g.min_daily_money_wan = 300.0   # T-1 最低日成交额（万元）
    g.target_vol_ann = 0.0          # >0 时启用等权 20 日实现波动率控仓（如 0.10）
    g.cost_stress_mult = 1.0

    g._week_tick = 0
    g._basic_loaded = False
    g._basic_meta = {}
    g._basic_cols = []
    g._diag_logged = False
    g._diag_2024_logged = False

    g.asset_groups = {
        '双低可转债': [],
        '短债现金': SHIELD_CANDIDATES,
    }

    run_weekly(on_weekly_rebalance, weekday=1, time='open')


def _norm_cb_code(raw):
    s = str(raw).strip()
    if not s or s.lower() == 'nan':
        return ''
    if s.endswith('.0'):
        s = s[:-2]
    if s.endswith('.SH'):
        return s[:-3] + '.XSHG'
    if s.endswith('.SZ'):
        return s[:-3] + '.XSHE'
    if '.' in s:
        return s
    if len(s) == 6 and s.isdigit():
        if s.startswith(('11', '13')):
            return s + '.XSHG'
        if s.startswith('12'):
            return s + '.XSHE'
    return s


def _norm_stock_code(raw):
    s = str(raw).strip()
    if not s or s.lower() == 'nan':
        return ''
    if s.endswith('.0'):
        s = s[:-2]
    if s.endswith('.SH'):
        return s[:-3].zfill(6) + '.XSHG'
    if s.endswith('.SZ'):
        return s[:-3].zfill(6) + '.XSHE'
    if '.' in s:
        head, tail = s.split('.', 1)
        if head.isdigit():
            return head.zfill(6) + '.' + tail
        return s
    if s.isdigit() and len(s) <= 6:
        s6 = s.zfill(6)
        if s6.startswith(('60', '68', '90')):
            return s6 + '.XSHG'
        if s6.startswith(('00', '30', '20')):
            return s6 + '.XSHE'
    return ''


def _apply_cost_stress():
    if getattr(g, '_cost_applied', False):
        return
    mult = float(getattr(g, 'cost_stress_mult', 1.0))
    if mult != 1.0:
        set_slippage(PriceRelatedSlippage(0.002 * mult), type='bond')
        set_order_cost(
            OrderCost(open_tax=0, close_tax=0, open_commission=0.0001 * mult, close_commission=0.0001 * mult, min_commission=0.1),
            type='bond',
        )
    g._cost_applied = True


def _load_basic_info_once():
    if g._basic_loaded:
        return
    g._basic_loaded = True
    try:
        bdf = bond.run_query(query(bond.CONBOND_BASIC_INFO))
        if bdf is None or bdf.empty:
            return
        g._basic_cols = list(bdf.columns)
        code_col = next((c for c in ('code', 'bond_code', 'security', 'symbol') if c in bdf.columns), None)
        if not code_col:
            return
        stk_col = next(
            (c for c in ('company_code', 'stock_code', 'underlying_code', 'equity_code', 'convert_code') if c in bdf.columns),
            None,
        )
        size_col = next((c for c in ('issue_size', 'total_issue_size', 'actual_raise_fund', 'remain_size', 'issue_amount') if c in bdf.columns), None)
        mat_col = next((c for c in ('maturity_date', 'expire_date', 'end_date') if c in bdf.columns), None)
        list_col = next((c for c in ('list_date', 'start_date') if c in bdf.columns), None)
        for _, r in bdf.iterrows():
            c = _norm_cb_code(r.get(code_col, ''))
            if not c:
                continue
            stk_c = _norm_stock_code(r.get(stk_col, '')) if stk_col else ''
            mat_d = None
            if mat_col and pd.notna(r.get(mat_col)):
                try:
                    mat_d = pd.Timestamp(r[mat_col]).date()
                except Exception:
                    mat_d = None
            lst_d = None
            if list_col and pd.notna(r.get(list_col)):
                try:
                    lst_d = pd.Timestamp(r[list_col]).date()
                except Exception:
                    lst_d = None
            sz_yi = np.nan
            if size_col and pd.notna(r.get(size_col)):
                try:
                    v = float(r[size_col])
                    if v > 1e7:
                        sz_yi = v / 1e8
                    elif v > 500.0:
                        sz_yi = v / 1e4
                    else:
                        sz_yi = v
                except Exception:
                    sz_yi = np.nan
            g._basic_meta[c] = {
                'stock_code': stk_c,
                'list_date': lst_d,
                'maturity_date': mat_d,
                'size_yi': sz_yi,
            }
    except Exception:
        pass


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def _resolve_tradable_code(cur, norm_code, raw_code):
    if _is_tradable(cur, norm_code):
        return norm_code
    if raw_code and raw_code != norm_code and _is_tradable(cur, raw_code):
        return raw_code
    return None


def _pivot_close_panel(df):
    if df is None or df.empty:
        return pd.DataFrame()
    if 'code' in df.columns and 'time' in df.columns and 'close' in df.columns:
        piv = df.pivot_table(index='time', columns='code', values='close', aggfunc='last')
        return piv.sort_index()
    return pd.DataFrame()


def _fetch_causal_credit_maps(cand_bonds, basic_meta, prev_date, params):
    """Fetch strictly causal (<= prev_date) ST flags, stock unadj price, stock 20d/60d ret, and CB 20d ret."""
    st_map = {}
    stk_px_map = {}
    stk_ret20_map = {}
    stk_ret60_map = {}
    cb_ret20_map = {}
    cb_vol20_ann = np.nan

    use_eq = bool(params.get('equity_credit_shield', True))
    use_knife = bool(params.get('anti_knife', True))
    need_mom = str(params.get('score_mode', 'classic')).lower() == 'dl_mom'
    need_vol = float(params.get('target_vol_ann', 0.0)) > 0.0

    # 1) Underlying stock causal maps
    if use_eq or need_mom:
        stocks = sorted({
            basic_meta[c]['stock_code']
            for c in cand_bonds
            if c in basic_meta and basic_meta[c].get('stock_code')
        })
        if stocks:
            if bool(params.get('exclude_st', True)):
                try:
                    st_df = get_extras('is_st', stocks, end_date=prev_date, count=1, df=True)
                    if st_df is not None and not st_df.empty:
                        last_row = st_df.iloc[-1]
                        for sc in stocks:
                            if sc in last_row.index:
                                st_map[sc] = bool(last_row[sc])
                except Exception:
                    pass
            try:
                raw_unadj = get_price(stocks, end_date=prev_date, count=1, fields=['close'], fq=None, panel=False)
                piv_u = _pivot_close_panel(raw_unadj)
                if not piv_u.empty:
                    last_u = piv_u.iloc[-1]
                    for sc in piv_u.columns:
                        v = last_u[sc]
                        if pd.notna(v) and np.isfinite(v) and float(v) > 0:
                            stk_px_map[str(sc)] = float(v)
            except Exception:
                pass
            try:
                lookback = 61 if need_mom else 21
                raw_pre = get_price(stocks, end_date=prev_date, count=lookback, fields=['close'], fq='pre', panel=False)
                piv_p = _pivot_close_panel(raw_pre)
                if not piv_p.empty:
                    for sc in piv_p.columns:
                        ser = piv_p[sc].dropna()
                        if len(ser) >= 15:
                            last_v = float(ser.iloc[-1])
                            base20 = float(ser.iloc[-min(len(ser), 21)])
                            if base20 > 0 and last_v > 0:
                                stk_ret20_map[str(sc)] = last_v / base20 - 1.0
                        if need_mom and len(ser) >= 40:
                            last_v = float(ser.iloc[-1])
                            base60 = float(ser.iloc[0])
                            if base60 > 0 and last_v > 0:
                                stk_ret60_map[str(sc)] = last_v / base60 - 1.0
            except Exception:
                pass

    # 2) Bond causal 20d return & optional equal-weight 20d realized vol
    if (use_knife or need_mom or need_vol) and cand_bonds:
        try:
            raw_cb = get_price(list(cand_bonds), end_date=prev_date, count=21, fields=['close'], fq=None, panel=False)
            piv_cb = _pivot_close_panel(raw_cb)
            if not piv_cb.empty:
                for cc in piv_cb.columns:
                    ser = piv_cb[cc].dropna()
                    if len(ser) >= 12:
                        last_v = float(ser.iloc[-1])
                        base_v = float(ser.iloc[0])
                        if base_v > 0 and last_v > 0:
                            cb_ret20_map[str(cc)] = last_v / base_v - 1.0
                if need_vol and len(piv_cb) >= 15:
                    eq_ret = piv_cb.pct_change().mean(axis=1).dropna()
                    if len(eq_ret) >= 12:
                        sd = float(eq_ret.std(ddof=1))
                        if np.isfinite(sd) and sd > 0:
                            cb_vol20_ann = sd * np.sqrt(244.0)
        except Exception:
            pass

    return st_map, stk_px_map, stk_ret20_map, stk_ret60_map, cb_ret20_map, cb_vol20_ann


def _score_double_low_v12(
    px_df,
    cv_df,
    prev_date,
    basic_meta,
    params,
    st_map=None,
    stk_px_map=None,
    stk_ret20_map=None,
    stk_ret60_map=None,
    cb_ret20_map=None,
):
    """Pure, deterministic, strictly causal double-low scoring + credit/knife/liquidity shielding."""
    st_map = st_map or {}
    stk_px_map = stk_px_map or {}
    stk_ret20_map = stk_ret20_map or {}
    stk_ret60_map = stk_ret60_map or {}
    cb_ret20_map = cb_ret20_map or {}

    diag = {
        'merged': 0,
        'after_meta': 0,
        'pit_name_blk': 0,
        'liq_blk': 0,
        'px_prem_blk': 0,
        'st_blk': 0,
        'stk_px_blk': 0,
        'stk_ret_blk': 0,
        'knife_blk': 0,
        'after_shield': 0,
    }
    if px_df is None or px_df.empty or cv_df is None or cv_df.empty:
        return pd.DataFrame(), np.nan, diag

    p_code_col = next((c for c in ('code', 'bond_code', 'security', 'symbol') if c in px_df.columns), None)
    c_code_col = next((c for c in ('code', 'bond_code', 'security', 'symbol') if c in cv_df.columns), None)
    p_col = next((c for c in ('close', 'close_price', 'price', 'last_price', 'full_price', 'clean_price') if c in px_df.columns), None)
    r_col = next((c for c in ('convert_premium_rate', 'conversion_premium_rate', 'premium_rate', 'convert_premium', 'premium') if c in cv_df.columns), None)
    if not p_code_col or not c_code_col or not p_col or not r_col:
        return pd.DataFrame(), np.nan, diag

    p_name_col = next((c for c in ('name', 'short_name', 'display_name') if c in px_df.columns), None)
    p_mny_col = next((c for c in ('money', 'amount', 'turnover') if c in px_df.columns), None)

    p_sub = pd.DataFrame({
        'raw_code': px_df[p_code_col].astype(str),
        'norm_code': px_df[p_code_col].map(_norm_cb_code),
        'close': pd.to_numeric(px_df[p_col], errors='coerce'),
        'pit_name': px_df[p_name_col].astype(str) if p_name_col else '',
        'money': pd.to_numeric(px_df[p_mny_col], errors='coerce') if p_mny_col else np.nan,
    }).dropna(subset=['close']).drop_duplicates('norm_code')

    c_sub = pd.DataFrame({
        'norm_code': cv_df[c_code_col].map(_norm_cb_code),
        'prem': pd.to_numeric(cv_df[r_col], errors='coerce'),
    }).dropna(subset=['prem']).drop_duplicates('norm_code')

    df = pd.merge(p_sub, c_sub, on='norm_code', how='inner')
    df = df[(df['norm_code'] != '') & (df['norm_code'] != 'MEDIAN.CB')]
    diag['merged'] = len(df)
    if df.empty:
        return pd.DataFrame(), np.nan, diag

    med_abs_prem = float(df['prem'].abs().median())
    if med_abs_prem < 1.8 and float(df['prem'].quantile(0.9)) < 2.5:
        df['prem'] = df['prem'] * 100.0

    mkt_dl_median = float((df['close'] + df['prem']).median())

    min_rem = int(params.get('min_remain_days', 180))
    max_sz = float(params.get('max_issue_size_yi', 0.0))
    min_px = float(params.get('min_price', 98.0))
    max_px = float(params.get('max_price', 130.0))
    min_pm = float(params.get('min_premium', -5.0))
    max_pm = float(params.get('max_premium', 60.0))
    min_mny = float(params.get('min_daily_money_wan', 300.0)) * 1e4
    use_eq = bool(params.get('equity_credit_shield', True))
    excl_st = bool(params.get('exclude_st', True))
    min_stk_px = float(params.get('min_stock_price', 2.50))
    min_stk_r20 = float(params.get('min_stock_ret20', -0.25))
    use_knife = bool(params.get('anti_knife', True))
    min_cb_r20 = float(params.get('min_cb_ret20', -0.08))
    knife_ceil = float(params.get('knife_price_ceil', 118.0))
    mode = str(params.get('score_mode', 'classic')).lower()

    kept = []
    for _, r in df.iterrows():
        c = r['norm_code']
        meta = basic_meta.get(c)
        if meta:
            if meta.get('list_date') is not None and meta['list_date'] > prev_date:
                continue
            if meta.get('maturity_date') is not None:
                if (meta['maturity_date'] - prev_date).days < min_rem:
                    continue
            if max_sz > 0.0 and np.isfinite(meta.get('size_yi', np.nan)):
                if float(meta['size_yi']) > max_sz:
                    continue
        diag['after_meta'] += 1

        # Shield A: Point-in-time name on daily price row
        pname = str(r.get('pit_name', ''))
        if '退' in pname or 'ST' in pname.upper() or '*' in pname:
            diag['pit_name_blk'] += 1
            continue

        # Shield B: Point-in-time liquidity
        mny = r.get('money', np.nan)
        if min_mny > 0.0 and pd.notna(mny) and np.isfinite(mny) and float(mny) < min_mny:
            diag['liq_blk'] += 1
            continue

        # Shield C: Par-value floor & forced-redemption cap & premium bounds
        px_v = float(r['close'])
        pm_v = float(r['prem'])
        if not (min_px <= px_v <= max_px and min_pm <= pm_v <= max_pm):
            diag['px_prem_blk'] += 1
            continue

        # Shield D: Underlying stock causal credit shield (ST + penny-stock delisting + crash)
        stk_c = meta.get('stock_code', '') if meta else ''
        stk_r60 = stk_ret60_map.get(stk_c, 0.0) if stk_c else 0.0
        if use_eq and stk_c:
            if excl_st and st_map.get(stk_c, False):
                diag['st_blk'] += 1
                continue
            s_px = stk_px_map.get(stk_c)
            if min_stk_px > 0.0 and s_px is not None and s_px < min_stk_px:
                diag['stk_px_blk'] += 1
                continue
            s_r20 = stk_ret20_map.get(stk_c)
            if s_r20 is not None and s_r20 < min_stk_r20:
                diag['stk_ret_blk'] += 1
                continue

        # Shield E: Bond falling-knife filter (T-1 20d return)
        cb_r20 = cb_ret20_map.get(c)
        if use_knife and cb_r20 is not None:
            if (px_v <= knife_ceil or mode == 'dl_mom') and cb_r20 < min_cb_r20:
                diag['knife_blk'] += 1
                continue

        row_dict = r.to_dict()
        row_dict['stk_ret60'] = float(stk_r60) if np.isfinite(stk_r60) else 0.0
        row_dict['cb_ret20'] = float(cb_r20) if (cb_r20 is not None and np.isfinite(cb_r20)) else 0.0
        kept.append(row_dict)

    diag['after_shield'] = len(kept)
    if not kept:
        return pd.DataFrame(), mkt_dl_median, diag

    out = pd.DataFrame(kept)
    if mode == 'dl_low_px':
        out['dl_score'] = 1.3 * out['close'] + out['prem']
    elif mode == 'dl_mom':
        # 经典双低 + 温和正股 60d 动量奖励（上限 +-10 分防追高，过滤阴跌价值陷阱）
        mom_adj = np.clip(out['stk_ret60'].values * 25.0, -10.0, 10.0)
        out['dl_score'] = out['close'] + out['prem'] - mom_adj
    else:
        out['dl_score'] = out['close'] + out['prem']

    return out.sort_values('dl_score', ascending=True).reset_index(drop=True), mkt_dl_median, diag


def _park_in_shield(context, cur, target_cash_ratio=1.0):
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    shield = None
    for sc in SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            shield = sc
            break
    if not shield:
        return
    avail = float(context.portfolio.available_cash)
    cur_v = float(context.portfolio.positions[shield].value) if shield in context.portfolio.positions else 0.0
    want = min(total_val * target_cash_ratio * 0.99, cur_v + avail * 0.985)
    if want - cur_v > 10000.0:
        order_target_value(shield, want)


def on_weekly_rebalance(context):
    _apply_cost_stress()
    _load_basic_info_once()

    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 1)))
    if (g._week_tick - 1) % every_n != 0:
        return

    prev = context.previous_date
    cur = get_current_data()

    try:
        px_df = bond.run_query(
            query(bond.CONBOND_DAILY_PRICE).filter(bond.CONBOND_DAILY_PRICE.date == prev)
        )
        cv_df = bond.run_query(
            query(bond.CONBOND_DAILY_CONVERT).filter(bond.CONBOND_DAILY_CONVERT.date == prev)
        )
    except Exception as exc:
        if not g._diag_logged:
            log.info(f'[CB_DIAG_V12] run_query exception: {exc}')
            g._diag_logged = True
        _park_in_shield(context, cur, 1.0)
        return

    params = {
        'min_remain_days': getattr(g, 'min_remain_days', 180),
        'max_issue_size_yi': getattr(g, 'max_issue_size_yi', 0.0),
        'min_price': getattr(g, 'min_price', 98.0),
        'max_price': getattr(g, 'max_price', 130.0),
        'min_premium': getattr(g, 'min_premium', -5.0),
        'max_premium': getattr(g, 'max_premium', 60.0),
        'min_daily_money_wan': getattr(g, 'min_daily_money_wan', 300.0),
        'equity_credit_shield': getattr(g, 'equity_credit_shield', True),
        'exclude_st': getattr(g, 'exclude_st', True),
        'min_stock_price': getattr(g, 'min_stock_price', 2.50),
        'min_stock_ret20': getattr(g, 'min_stock_ret20', -0.25),
        'anti_knife': getattr(g, 'anti_knife', True),
        'min_cb_ret20': getattr(g, 'min_cb_ret20', -0.08),
        'knife_price_ceil': getattr(g, 'knife_price_ceil', 118.0),
        'score_mode': getattr(g, 'score_mode', 'classic'),
        'target_vol_ann': getattr(g, 'target_vol_ann', 0.0),
    }

    # Pre-extract normalized bond codes in today's universe for single-batch causal lookup
    p_code_col = next((c for c in ('code', 'bond_code', 'security', 'symbol') if px_df is not None and c in px_df.columns), None)
    cand_bonds = (
        sorted({c for c in px_df[p_code_col].map(_norm_cb_code).tolist() if c and c != 'MEDIAN.CB'})
        if (px_df is not None and not px_df.empty and p_code_col)
        else []
    )
    st_map, stk_px_map, stk_ret20_map, stk_ret60_map, cb_ret20_map, cb_vol20_ann = _fetch_causal_credit_maps(
        cand_bonds, g._basic_meta, prev, params
    )

    ranked_df, mkt_dl_median, diag = _score_double_low_v12(
        px_df,
        cv_df,
        prev,
        g._basic_meta,
        params,
        st_map=st_map,
        stk_px_map=stk_px_map,
        stk_ret20_map=stk_ret20_map,
        stk_ret60_map=stk_ret60_map,
        cb_ret20_map=cb_ret20_map,
    )

    ranked_codes = []
    if not ranked_df.empty:
        for _, r in ranked_df.iterrows():
            tc = _resolve_tradable_code(cur, r['norm_code'], r['raw_code'])
            if tc and tc not in ranked_codes:
                ranked_codes.append(tc)

    linked_n = sum(1 for c in cand_bonds if c in g._basic_meta and g._basic_meta[c].get('stock_code'))
    if not g._diag_logged:
        log.info(
            f'[CB_DIAG_V12] prev={prev} basic_cols={g._basic_cols[:12]} linked_stk={linked_n}/{len(cand_bonds)} '
            f'st_n={sum(1 for v in st_map.values() if v)} stk_px_n={len(stk_px_map)} cb_r20_n={len(cb_ret20_map)} '
            f'diag={diag} tradable_n={len(ranked_codes)}'
        )
        g._diag_logged = True
    elif (not g._diag_2024_logged) and str(prev) >= '2024-07-01':
        log.info(
            f'[CB_DIAG_V12_2024] prev={prev} linked_stk={linked_n}/{len(cand_bonds)} '
            f'st_n={sum(1 for v in st_map.values() if v)} stk_px_n={len(stk_px_map)} cb_r20_n={len(cb_ret20_map)} '
            f'diag={diag} tradable_n={len(ranked_codes)}'
        )
        g._diag_2024_logged = True

    if not ranked_codes:
        _park_in_shield(context, cur, 1.0)
        return

    hold_num = int(getattr(g, 'hold_num', 15))
    buf_rank = int(round(hold_num * float(getattr(g, 'buffer_mult', 1.8))))

    cur_bonds = [
        c for c, pos in context.portfolio.positions.items()
        if pos.total_amount > 0 and c not in SHIELD_CANDIDATES
    ]

    # Note: ranked_codes ONLY contains bonds that passed ALL credit/ST/knife/liquidity shields!
    # Therefore any held bond that trips a credit shield is immediately excluded from `keep` and exited.
    keep = [c for c in cur_bonds if c in ranked_codes[:buf_rank]]
    target = list(keep)
    for c in ranked_codes:
        if len(target) >= hold_num:
            break
        if c not in target:
            target.append(c)
    target = target[:hold_num]

    alloc_frac = 0.985
    tv_ann = float(getattr(g, 'target_vol_ann', 0.0))
    if tv_ann > 0.0 and np.isfinite(cb_vol20_ann) and cb_vol20_ann > tv_ann:
        alloc_frac = max(0.30, min(0.985, 0.985 * (tv_ann / cb_vol20_ann)))

    # 1) Exit non-target / shield-failed bonds first
    for c in cur_bonds:
        if c not in target and _is_tradable(cur, c):
            order_target_value(c, 0.0)

    # 2) Release short-bond shield if full bond allocation needed
    for sc in SHIELD_CANDIDATES:
        if sc in context.portfolio.positions and context.portfolio.positions[sc].total_amount > 0:
            if alloc_frac >= 0.95:
                order_target_value(sc, 0.0)
            else:
                want_s = float(context.portfolio.total_value) * max(0.0, 0.985 - alloc_frac)
                if float(context.portfolio.positions[sc].value) > want_s + 10000.0:
                    order_target_value(sc, want_s)

    total_val = float(context.portfolio.total_value)
    if total_val <= 0 or not target:
        return
    per_val = (total_val * alloc_frac) / len(target)

    # 3) Trim overweight bonds
    for c in target:
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        if cur_v > per_val * 1.18 and _is_tradable(cur, c):
            order_target_value(c, per_val)

    # 4) Buy underweight / new target bonds
    for c in target:
        if not _is_tradable(cur, c):
            continue
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        avail = float(context.portfolio.available_cash)
        need = per_val - cur_v
        if need > 1200.0 and avail > 1200.0:
            order_target_value(c, cur_v + min(need, avail * 0.99))

    # 5) Park remaining idle cash in short-bond shield
    if float(context.portfolio.available_cash) > 12000.0:
        _park_in_shield(context, cur, max(0.0, 1.0 - alloc_frac) + 0.05)

    record(
        cb_hold_n=len(target),
        cb_univ_n=len(ranked_codes),
        cb_alloc=round(alloc_frac, 3),
        mkt_dl_med=round(float(mkt_dl_median), 2) if np.isfinite(mkt_dl_median) else 0.0,
    )
