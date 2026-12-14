# -*- coding: utf-8 -*-
"""
Track 2 课题 010：可转债个券「双低轮动」正交策略研究 v1
=========================================================
经济学假设（Economic Hypothesis）：
  A 股可转债天然具备「下有纯债面值（~100元+票息）托底、上有正股看涨期权（含下修条款）」的
  非对称凸性结构。传统「双低因子（价格 + 转股溢价率×100）」系统性买入既接近债底、又未被高溢价
  透支期权价值的低估转债：
    - 在 2019/2020/2024/2025 等全面上行或中小盘修复牛市中，正股上涨驱动转债迅速转化为高弹性权益；
    - 在 2018/2022/2023 等熊市中，低价债底显著压缩下行尾部，远比纯小微盘个股抗跌。
  本策略严格采用原生个券 10 张（1 手 ≈ ¥1,100）T+0、零印花税撮合，内置强赎/到期/信用违约防雷：
    1. 剔除深度违约风险券（`close < min_price`，默认 88 元）；
    2. 剔除高价强赎暴露券（`close > max_price`，默认 130 元）；
    3. 剔除临近到期/摘牌券（剩余期限 `< min_remain_days`，默认 180 天，且持仓若临近到期自动清仓）；
    4. 排名缓冲区（`buffer_mult = 1.6`）+ 交错半仓/周频滞回控换手，实盘滑点默认设为保守 20bp。

严格防未来函数设计：
  - 每日个券收盘价与转股溢价率严格查询 `date == context.previous_date`（T-1）；
  - 基础信息表按 `list_date <= previous_date` 过滤，严禁偷看未来上市或未来强赎公告。
"""
import builtins as _builtins
import datetime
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
    'name': '可转债个券双低轮动 v1 (课题010)',
    'category': 'conbond_double_low',
    'description': 'A股可转债个券双低轮动（10张/手 T+0 零印花税、到期/强赎/违约防雷、排名缓冲控换手）',
    'benchmark': '000832.XSHG',
    'price_mode': 'open',
}

SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']


def initialize(context):
    set_benchmark('000832.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    # 可转债：零印花税、万1佣金、默认保守 20bp 双边滑点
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

    # 核心参数（支持 params_override 做系统单变量消融）
    g.hold_num = 15                     # 持仓券数（25万下每券约1.6万，10张一手极易对齐）
    g.buffer_mult = 1.6                 # 持仓保留缓冲区（前 1.6*N 继续持有，显著压降换手）
    g.rebalance_weeks = 2               # 1=周频滞回, 2=双周
    g.min_price = 88.0                  # 剔除信用违约深度折价券
    g.max_price = 130.0                 # 剔除高价强赎风险券
    g.min_premium = -5.0                # 溢价率下限(%)
    g.max_premium = 60.0                # 溢价率上限(%)
    g.min_remain_days = 180             # 剔除距到期 < 180 天标的
    g.max_issue_size_yi = 0.0           # 0=不限规模; >0 如 10.0 亿元偏好中小规模弹性券
    g.score_mode = 'classic'            # 'classic' (px+prem) | 'prem_heavy' (px+1.5*prem) | 'dl_low_px' (1.3*px+prem)
    g.high_val_trim = False             # 可选：市场双低中位数 > 175 时降仓至 50%
    g.cost_stress_mult = 1.0            # 1.0=默认20bp, 2.0=40bp极端压测

    g._week_tick = 0
    g._basic_loaded = False
    g._basic_meta = {}                  # code -> {list_date, maturity_date, issue_size_yi}
    g._missing_warned = False

    g.asset_groups = {
        '双低可转债': [],
        '短债现金': SHIELD_CANDIDATES,
    }

    run_weekly(on_weekly_rebalance, weekday=1, time='open')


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
        if bdf is None or bdf.empty or 'code' not in bdf.columns:
            return
        size_col = next((c for c in ('issue_size', 'total_issue_size', 'remain_size', 'issue_amount') if c in bdf.columns), None)
        mat_col = next((c for c in ('maturity_date', 'expire_date', 'end_date') if c in bdf.columns), None)
        list_col = next((c for c in ('list_date', 'start_date') if c in bdf.columns), None)
        for _, r in bdf.iterrows():
            c = str(r.get('code', '')).strip()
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
                    # Normalize units (万元 -> 亿元 if > 1000, 元 -> 亿元 if > 1e7)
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


def _score_double_low_frame(px_df, cv_df, prev_date, basic_meta, params):
    """Pure T-1 double-low scoring & risk filtering (unit-testable, zero lookahead)."""
    if px_df is None or px_df.empty or cv_df is None or cv_df.empty:
        return pd.DataFrame(), np.nan
    if 'code' not in px_df.columns or 'code' not in cv_df.columns:
        return pd.DataFrame(), np.nan

    p_col = next((c for c in ('close', 'price', 'last_price') if c in px_df.columns), None)
    r_col = next((c for c in ('convert_premium_rate', 'premium_rate') if c in cv_df.columns), None)
    if not p_col or not r_col:
        return pd.DataFrame(), np.nan

    p_sub = px_df[['code', p_col]].rename(columns={p_col: 'close'}).drop_duplicates('code')
    c_sub = cv_df[['code', r_col]].rename(columns={r_col: 'prem'}).drop_duplicates('code')
    df = pd.merge(p_sub, c_sub, on='code', how='inner')
    df['code'] = df['code'].astype(str)
    df['close'] = pd.to_numeric(df['close'], errors='coerce')
    df['prem'] = pd.to_numeric(df['prem'], errors='coerce')
    df = df.dropna(subset=['close', 'prem'])
    df = df[df['code'] != 'MEDIAN.CB']
    if df.empty:
        return pd.DataFrame(), np.nan

    # Defensive unit normalization: JoinQuant returns percentage points (e.g., 15.3 = 15.3%);
    # if a custom source returns decimals (e.g., 0.153), convert to percentage points.
    med_abs_prem = float(df['prem'].abs().median())
    if med_abs_prem < 1.8 and float(df['prem'].quantile(0.9)) < 2.5:
        df['prem'] = df['prem'] * 100.0

    mkt_dl_median = float((df['close'] + df['prem']).median())

    # Apply static PIT basic-info filters (list_date <= prev_date, maturity > prev_date + min_remain_days)
    min_rem = int(params.get('min_remain_days', 180))
    max_sz = float(params.get('max_issue_size_yi', 0.0))
    keep_rows = []
    for _, r in df.iterrows():
        c = r['code']
        meta = basic_meta.get(c)
        if meta:
            if meta.get('list_date') is not None and meta['list_date'] > prev_date:
                continue
            if meta.get('maturity_date') is not None:
                rem_d = (meta['maturity_date'] - prev_date).days
                if rem_d < min_rem:
                    continue
            if max_sz > 0.0 and np.isfinite(meta.get('size_yi', np.nan)):
                if float(meta['size_yi']) > max_sz:
                    continue
        keep_rows.append(r)

    if not keep_rows:
        return pd.DataFrame(), mkt_dl_median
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
    if df.empty:
        return pd.DataFrame(), mkt_dl_median

    mode = str(params.get('score_mode', 'classic')).lower()
    if mode == 'prem_heavy':
        df['dl_score'] = df['close'] + 1.5 * df['prem']
    elif mode == 'dl_low_px':
        df['dl_score'] = 1.3 * df['close'] + df['prem']
    else:
        df['dl_score'] = df['close'] + df['prem']

    return df.sort_values('dl_score', ascending=True).reset_index(drop=True), mkt_dl_median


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
    except Exception:
        px_df, cv_df = pd.DataFrame(), pd.DataFrame()

    # Check if individual CB tables are actually present (synthetic fallback drops 'code')
    if px_df is None or px_df.empty or 'code' not in px_df.columns or cv_df is None or cv_df.empty or 'code' not in cv_df.columns:
        if not g._missing_warned:
            log.warn('[CB_DATA_MISSING] 未检测到可转债个券表(conbond_daily_price/convert)，请将 jq_export_cb/ 三个 csv.gz 上传至 ~/jqsim/data/ 后重跑；当前暂泊短融现金')
            g._missing_warned = True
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
    ranked_df, mkt_dl_median = _score_double_low_frame(px_df, cv_df, prev, g._basic_meta, params)
    if ranked_df.empty:
        _park_in_shield(context, cur, 1.0)
        return

    # Filter to currently tradable bonds on today's open
    ranked_codes = [c for c in ranked_df['code'].tolist() if _is_tradable(cur, c)]
    if not ranked_codes:
        _park_in_shield(context, cur, 1.0)
        return

    hold_num = int(getattr(g, 'hold_num', 15))
    buf_rank = int(round(hold_num * float(getattr(g, 'buffer_mult', 1.6))))

    # Active bond holdings (exclude cash shields)
    cur_bonds = [
        c for c, pos in context.portfolio.positions.items()
        if pos.total_amount > 0 and c not in SHIELD_CANDIDATES
    ]

    # Retain current holdings still within buffer rank & not near maturity
    keep = [c for c in cur_bonds if c in ranked_codes[:buf_rank]]
    target = list(keep)
    for c in ranked_codes:
        if len(target) >= hold_num:
            break
        if c not in target:
            target.append(c)
    target = target[:hold_num]

    # Optional market-wide high-valuation double-low trim
    alloc_frac = 0.985
    if bool(getattr(g, 'high_val_trim', False)) and np.isfinite(mkt_dl_median):
        if mkt_dl_median > 175.0:
            alloc_frac = 0.50
        elif mkt_dl_median > 165.0:
            alloc_frac = 0.75

    # Sell phase 1: exit dropped bonds
    for c in cur_bonds:
        if c not in target:
            if _is_tradable(cur, c):
                order_target_value(c, 0.0)

    # Sell phase 2: free cash shield if needed
    for sc in SHIELD_CANDIDATES:
        if sc in context.portfolio.positions and context.portfolio.positions[sc].total_amount > 0:
            if alloc_frac >= 0.95:
                order_target_value(sc, 0.0)

    total_val = float(context.portfolio.total_value)
    if total_val <= 0 or not target:
        return
    per_val = (total_val * alloc_frac) / len(target)

    # Trim overweight bonds (>1.18x target) first to recycle cash
    for c in target:
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        if cur_v > per_val * 1.18 and _is_tradable(cur, c):
            order_target_value(c, per_val)

    # Buy underweight bonds (10-bond lots, T+0)
    for c in target:
        if not _is_tradable(cur, c):
            continue
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        avail = float(context.portfolio.available_cash)
        need = per_val - cur_v
        if need > 1200.0 and avail > 1200.0:
            order_target_value(c, cur_v + min(need, avail * 0.99))

    # Park residual cash in 511360 / 511880 if > 12k
    if float(context.portfolio.available_cash) > 12000.0:
        _park_in_shield(context, cur, max(0.0, 1.0 - alloc_frac) + 0.05)

    record(
        cb_hold_n=len(target),
        cb_univ_n=len(ranked_codes),
        mkt_dl_med=round(float(mkt_dl_median), 2) if np.isfinite(mkt_dl_median) else 0.0,
    )
