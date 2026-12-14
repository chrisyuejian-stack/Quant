# -*- coding: utf-8 -*-
"""
Track 2 课题 010：可转债个券「双低轮动」正交策略研究 v1.1（列名/代码兼容加固 + 首日诊断日志）
============================================================================================
经济学假设（Economic Hypothesis）：
  在 v1 基础上新增对聚宽 `CONBOND_DAILY_PRICE` / `CONBOND_DAILY_CONVERT` / `CONBOND_BASIC_INFO`
  各种真实导出列名与代码格式（如无后缀 6 位码、`.SH`/`.SZ`、`close_price`/`conversion_premium_rate`）
  的自动兼容归一化，并在首日打印 `[CB_DIAG]` 逐阶段过滤计数，彻底消除静默空池。

严格防未来函数设计：
  - 每日个券收盘价与转股溢价率严格查询 `date == context.previous_date`（T-1）；
  - 基础信息表按 `list_date <= previous_date` 过滤，严禁偷看未来上市或未来强赎公告。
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
    'name': '可转债个券双低轮动 v1.1 (课题010 兼容加固)',
    'category': 'conbond_double_low',
    'description': 'A股可转债个券双低轮动（代码/列名自动归一化 + 首日逐阶段诊断 + 10张/手 T+0）',
    'benchmark': '000832.XSHG',
    'price_mode': 'open',
}

SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']


def initialize(context):
    set_benchmark('000832.XSHG')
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

    g.hold_num = 15
    g.buffer_mult = 1.6
    g.rebalance_weeks = 2
    g.min_price = 88.0
    g.max_price = 130.0
    g.min_premium = -5.0
    g.max_premium = 60.0
    g.min_remain_days = 180
    g.max_issue_size_yi = 0.0
    g.score_mode = 'classic'
    g.high_val_trim = False
    g.cost_stress_mult = 1.0

    g._week_tick = 0
    g._basic_loaded = False
    g._basic_meta = {}
    g._diag_logged = False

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
        code_col = next((c for c in ('code', 'bond_code', 'security', 'symbol') if c in bdf.columns), None)
        if not code_col:
            return
        size_col = next((c for c in ('issue_size', 'total_issue_size', 'actual_raise_fund', 'remain_size', 'issue_amount') if c in bdf.columns), None)
        mat_col = next((c for c in ('maturity_date', 'expire_date', 'end_date') if c in bdf.columns), None)
        list_col = next((c for c in ('list_date', 'start_date') if c in bdf.columns), None)
        for _, r in bdf.iterrows():
            c = _norm_cb_code(r.get(code_col, ''))
            if not c:
                continue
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


def _score_double_low_frame(px_df, cv_df, prev_date, basic_meta, params):
    diag = {'merged': 0, 'after_meta': 0, 'after_filter': 0, 'p_col': None, 'r_col': None}
    if px_df is None or px_df.empty or cv_df is None or cv_df.empty:
        return pd.DataFrame(), np.nan, diag

    p_code_col = next((c for c in ('code', 'bond_code', 'security', 'symbol') if c in px_df.columns), None)
    c_code_col = next((c for c in ('code', 'bond_code', 'security', 'symbol') if c in cv_df.columns), None)
    p_col = next((c for c in ('close', 'close_price', 'price', 'last_price', 'full_price', 'clean_price') if c in px_df.columns), None)
    r_col = next((c for c in ('convert_premium_rate', 'conversion_premium_rate', 'premium_rate', 'convert_premium', 'premium') if c in cv_df.columns), None)
    diag['p_col'] = p_col
    diag['r_col'] = r_col
    if not p_code_col or not c_code_col or not p_col or not r_col:
        return pd.DataFrame(), np.nan, diag

    p_sub = pd.DataFrame({
        'raw_code': px_df[p_code_col].astype(str),
        'norm_code': px_df[p_code_col].map(_norm_cb_code),
        'close': pd.to_numeric(px_df[p_col], errors='coerce'),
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
    keep_rows = []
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
        keep_rows.append(r)

    diag['after_meta'] = len(keep_rows)
    if not keep_rows:
        return pd.DataFrame(), mkt_dl_median, diag
    df = pd.DataFrame(keep_rows)

    min_px = float(params.get('min_price', 88.0))
    max_px = float(params.get('max_price', 130.0))
    min_pm = float(params.get('min_premium', -5.0))
    max_pm = float(params.get('max_premium', 60.0))
    df = df[
        (df['close'] >= min_px)
        & (df['close'] <= max_px)
        & (df['prem'] >= min_pm)
        & (df['prem'] <= max_pm)
    ].copy()
    diag['after_filter'] = len(df)
    if df.empty:
        return pd.DataFrame(), mkt_dl_median, diag

    mode = str(params.get('score_mode', 'classic')).lower()
    if mode == 'prem_heavy':
        df['dl_score'] = df['close'] + 1.5 * df['prem']
    elif mode == 'dl_low_px':
        df['dl_score'] = 1.3 * df['close'] + df['prem']
    else:
        df['dl_score'] = df['close'] + df['prem']

    return df.sort_values('dl_score', ascending=True).reset_index(drop=True), mkt_dl_median, diag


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
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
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
            log.info(f'[CB_DIAG] run_query exception: {exc}')
            g._diag_logged = True
        _park_in_shield(context, cur, 1.0)
        return

    params = {
        'min_remain_days': getattr(g, 'min_remain_days', 180),
        'max_issue_size_yi': getattr(g, 'max_issue_size_yi', 0.0),
        'min_price': getattr(g, 'min_price', 88.0),
        'max_price': getattr(g, 'max_price', 130.0),
        'min_premium': getattr(g, 'min_premium', -5.0),
        'max_premium': getattr(g, 'max_premium', 60.0),
        'score_mode': getattr(g, 'score_mode', 'classic'),
    }
    ranked_df, mkt_dl_median, diag = _score_double_low_frame(px_df, cv_df, prev, g._basic_meta, params)

    ranked_codes = []
    if not ranked_df.empty:
        for _, r in ranked_df.iterrows():
            tc = _resolve_tradable_code(cur, r['norm_code'], r['raw_code'])
            if tc and tc not in ranked_codes:
                ranked_codes.append(tc)

    if not g._diag_logged:
        p_cols = list(px_df.columns) if px_df is not None else []
        c_cols = list(cv_df.columns) if cv_df is not None else []
        p_sample = str(px_df.iloc[0].to_dict())[:140] if (px_df is not None and not px_df.empty) else 'EMPTY'
        c_sample = str(cv_df.iloc[0].to_dict())[:140] if (cv_df is not None and not cv_df.empty) else 'EMPTY'
        log.info(
            f'[CB_DIAG] prev={prev} px_rows={len(px_df) if px_df is not None else 0} px_cols={p_cols} '
            f'cv_rows={len(cv_df) if cv_df is not None else 0} cv_cols={c_cols} basic_n={len(g._basic_meta)} '
            f'diag={diag} tradable_n={len(ranked_codes)} | px0={p_sample} | cv0={c_sample}'
        )
        g._diag_logged = True

    if not ranked_codes:
        _park_in_shield(context, cur, 1.0)
        return

    hold_num = int(getattr(g, 'hold_num', 15))
    buf_rank = int(round(hold_num * float(getattr(g, 'buffer_mult', 1.6))))

    cur_bonds = [
        c for c, pos in context.portfolio.positions.items()
        if pos.total_amount > 0 and c not in SHIELD_CANDIDATES
    ]

    keep = [c for c in cur_bonds if c in ranked_codes[:buf_rank]]
    target = list(keep)
    for c in ranked_codes:
        if len(target) >= hold_num:
            break
        if c not in target:
            target.append(c)
    target = target[:hold_num]

    alloc_frac = 0.985
    if bool(getattr(g, 'high_val_trim', False)) and np.isfinite(mkt_dl_median):
        if mkt_dl_median > 175.0:
            alloc_frac = 0.50
        elif mkt_dl_median > 165.0:
            alloc_frac = 0.75

    for c in cur_bonds:
        if c not in target and _is_tradable(cur, c):
            order_target_value(c, 0.0)

    for sc in SHIELD_CANDIDATES:
        if sc in context.portfolio.positions and context.portfolio.positions[sc].total_amount > 0:
            if alloc_frac >= 0.95:
                order_target_value(sc, 0.0)

    total_val = float(context.portfolio.total_value)
    if total_val <= 0 or not target:
        return
    per_val = (total_val * alloc_frac) / len(target)

    for c in target:
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        if cur_v > per_val * 1.18 and _is_tradable(cur, c):
            order_target_value(c, per_val)

    for c in target:
        if not _is_tradable(cur, c):
            continue
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        avail = float(context.portfolio.available_cash)
        need = per_val - cur_v
        if need > 1200.0 and avail > 1200.0:
            order_target_value(c, cur_v + min(need, avail * 0.99))

    if float(context.portfolio.available_cash) > 12000.0:
        _park_in_shield(context, cur, max(0.0, 1.0 - alloc_frac) + 0.05)

    record(
        cb_hold_n=len(target),
        cb_univ_n=len(ranked_codes),
        mkt_dl_med=round(float(mkt_dl_median), 2) if np.isfinite(mkt_dl_median) else 0.0,
    )
