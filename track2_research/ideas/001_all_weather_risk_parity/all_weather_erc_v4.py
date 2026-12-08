# -*- coding: utf-8 -*-
"""
Track 2 课题 001（全景跨周期 v3）：2018+ 五象限正交全天候风险平价（Spinu ERC / HRP + QDII 溢价保护 + 可选目标波动率/趋势过滤）

相比 v2 的核心升级（充分利用 Mac mini 2018+ 全景离线数据仓）：
1. **严格五象限正交架构 + 2018 前老牌标的优先**：
   - `A股宽基`（510300 / 510500，2012/2013 上市）
   - `红利价值`（510880 上证红利 2006 上市，全 9 年连贯不断档；最小库回退 515080）
   - `利率国债`（511260 十年国债 2017-08 / 511010 五年国债 2013，替代高股性转债，构建真正危机负相关防御锚）
   - `黄金商品`（518880 黄金ETF 2013 上市）
   - `海外QDII`（513500 标普500 2014 / 513100 纳指100 2013）
2. **象限级风险预算对齐（Quadrant-Level Risk Budget）**：
   - ERC 模式下 5 个正交象限严格平分风险预算（各 20%），再等分给象限内活跃 ETF，杜绝同质资产扎堆挤占风险预算；
   - HRP 模式下通过层次聚类自动归并高相关子腿（如纳指+标普、沪深300+中证500）并做树状逆方差分配。
3. **个人实盘 QDII / 黄金高溢价熔断保护（`apply_qdii_premium_guard`）**：
   - 通过 `get_extras('premium_rate', ...)` 读取最新已知 T-1 场内溢价率（无未来数据），超过 `qdii_soft_cap`（默认 3%）线性降仓，超过 `qdii_hard_halt`（默认 6%）清零并转入国债/货币，实盘规避场内高溢价接盘陷阱。
4. **10 万小资金整手友好**：
   - 高面值债券/货币 ETF（~100元/份，1手≈1万元）单象限集中持仓，且仅当现金余量 >= 1 手时才切入银华日利（511880）赚取现金收益，避免反复凑不够整手。
"""
import numpy as np
import pandas as pd

from models.allocation import (
    apply_no_trade_band,
    apply_qdii_premium_guard,
    apply_volatility_target,
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
    risk_parity_erc,
)


__QUANT_META__ = {
    'name': '全景五象限全天候风险平价 v4 (2018+ / QDII T-2 无未来函数)',
    'category': 'asset_allocation',
    'description': 'A股宽基/红利/10Y国债/黄金/美股QDII 五象限正交 ERC/HRP + 严格 T-2 QDII 溢价保护 + 偏离带低换手',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


QUADRANT_CONFIG = [
    ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
    ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
    ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
    ('黄金商品', 1, ['518880.XSHG', '159934.XSHE', '159985.XSHE']),
    ('海外QDII', 2, ['513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG']),
]

ASSET_GROUPS = {name: list(codes) for name, _, codes in QUADRANT_CONFIG}
ASSET_GROUPS['现金管理'] = ['511880.XSHG', '511360.XSHG']

CASH_PROXY_CANDIDATES = ['511880.XSHG', '511360.XSHG']
PREMIUM_GUARD_CODES = {
    '513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG', '513520.XSHG',
    '518880.XSHG', '159934.XSHE', '159985.XSHE',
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

    g.allocator = 'erc'          # 'erc' (五象限等风险贡献) | 'hrp' (分层风险平价)
    g.cov_window = 90            # 协方差估计回看交易日
    g.target_vol = 0.0           # 目标年化波动率（0=关闭缩放；>0 如 0.06 启用无杠杆目标波动率）
    g.trend_window = 0           # 趋势过滤均线周期（0=关闭；>0 如 120 对跌破均线的风险资产减仓）
    g.trend_cut_ratio = 0.5      # 跌破趋势均线时保留的仓位比例（0.5=减半）
    g.qdii_soft_cap = 3.0        # QDII/黄金溢价率软上限（%），超出线性降仓
    g.qdii_hard_halt = 6.0       # QDII/黄金溢价率硬熔断（%），超出清零转入防御
    g.abs_band = 0.03            # 绝对偏离缓冲带（3%）
    g.rel_band = 0.15            # 相对偏离缓冲带（15%）
    g.asset_groups = ASSET_GROUPS

    run_monthly(rebalance_panoramic, monthday=1, time='open')


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def _pick_quadrant_universe(context, min_bars, fetch_bars):
    """Pick veteran-first tradable ETFs per quadrant that already have >= min_bars of history."""
    cur = get_current_data()
    picked_by_quad = {}
    series_map = {}

    for qname, max_picks, candidates in QUADRANT_CONFIG:
        q_codes = []
        for c in candidates:
            if len(q_codes) >= max_picks:
                break
            if not _is_tradable(cur, c):
                continue
            df = attribute_history(c, fetch_bars, '1d', ['close'], skip_paused=True, fq='pre')
            if df is None or len(df) < min_bars:
                continue
            s = df['close'].dropna()
            if len(s) < min_bars:
                continue
            q_codes.append(c)
            series_map[c] = s
        if q_codes:
            picked_by_quad[qname] = q_codes
    return picked_by_quad, series_map


def _pick_cash_proxy(context):
    cur = get_current_data()
    for c in CASH_PROXY_CANDIDATES:
        if _is_tradable(cur, c):
            return c, float(cur[c].last_price)
    return None, 0.0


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
            # Cross-timezone QDII official unit_nav(T-1) is published after T open; strictly anchor at T-2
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


def rebalance_panoramic(context):
    cov_win = max(30, int(getattr(g, 'cov_window', 90)))
    trend_win = max(0, int(getattr(g, 'trend_window', 0)))
    fetch_bars = max(cov_win, trend_win) + 10
    min_bars = min(40, cov_win)

    picked_by_quad, series_map = _pick_quadrant_universe(context, min_bars=min_bars, fetch_bars=fetch_bars)
    valid_codes = [c for q_codes in picked_by_quad.values() for c in q_codes]
    if len(valid_codes) < 2:
        return

    px_df = pd.DataFrame({c: series_map[c] for c in valid_codes}).dropna()
    if len(px_df) < 25:
        return
    ret_df = px_df.pct_change().dropna().iloc[-cov_win:]
    if len(ret_df) < 20:
        return

    cov_mat = ledoit_wolf_cov(ret_df, annualize=244.0)
    cov_df = pd.DataFrame(cov_mat, index=valid_codes, columns=valid_codes)

    # 象限级等风险预算（每个活跃象限 1/Q，再均分给象限内 ETF）
    n_quads = len(picked_by_quad)
    quad_budget_map = {}
    for qname, q_codes in picked_by_quad.items():
        per_etf = (1.0 / float(n_quads)) / float(len(q_codes))
        for c in q_codes:
            quad_budget_map[c] = per_etf
    risk_budget = [quad_budget_map[c] for c in valid_codes]

    alloc_mode = str(getattr(g, 'allocator', 'erc')).lower()
    if alloc_mode == 'hrp':
        w_vec = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    else:
        w_vec = risk_parity_erc(cov_mat, risk_budget=risk_budget)

    raw_weights = {c: float(w) for c, w in zip(valid_codes, w_vec)}

    # 可选趋势过滤（只对非利率国债资产施加，防止债券慢涨被误伤；减掉的仓位转入防御/现金）
    bond_codes = set(picked_by_quad.get('利率国债', []))
    safe_fallback = picked_by_quad['利率国债'][0] if '利率国债' in picked_by_quad else 'CASH'
    if trend_win > 0:
        cut_ratio = float(np.clip(getattr(g, 'trend_cut_ratio', 0.5), 0.0, 1.0))
        freed = 0.0
        for c in list(raw_weights.keys()):
            if c in bond_codes:
                continue
            s = series_map.get(c)
            if s is not None and len(s) >= trend_win:
                ma = float(s.iloc[-trend_win:].mean())
                last_px = float(s.iloc[-1])
                if last_px < ma:
                    kept = raw_weights[c] * cut_ratio
                    freed += (raw_weights[c] - kept)
                    raw_weights[c] = kept
        if freed > 1e-8:
            if safe_fallback != 'CASH':
                raw_weights[safe_fallback] = raw_weights.get(safe_fallback, 0.0) + freed

    # 无杠杆目标波动率缩放
    t_vol = float(getattr(g, 'target_vol', 0.0))
    if t_vol > 0:
        scaled, _ex_ante_vol = apply_volatility_target(raw_weights, cov_df, target_vol=t_vol, max_leverage=0.98)
        target_weights = {c: float(scaled.get(c, 0.0)) for c in valid_codes if float(scaled.get(c, 0.0)) > 0}
    else:
        target_weights = {c: w * 0.98 for c, w in raw_weights.items() if w > 0}

    # QDII / 黄金高溢价保护（高溢价部分自动转入利率国债/现金）
    soft_cap = float(getattr(g, 'qdii_soft_cap', 3.0))
    hard_halt = float(getattr(g, 'qdii_hard_halt', 6.0))
    if hard_halt > soft_cap > 0:
        prem_map = _fetch_latest_premium_map(context, list(target_weights.keys()))
        if prem_map:
            target_weights = apply_qdii_premium_guard(
                target_weights,
                prem_map,
                soft_cap_pct=soft_cap,
                hard_halt_pct=hard_halt,
                fallback_key=safe_fallback,
            )
            target_weights.pop('CASH', None)

    # 现金余量管理（仅在剩余资金 >= 1 手时转入货币/短融 ETF，适配 10 万实盘整手约束）
    total_val = context.portfolio.total_value
    cash_proxy, proxy_px = _pick_cash_proxy(context)
    invested_risk = sum(target_weights.values())
    residual_w = max(0.0, 0.98 - invested_risk)
    min_lot_val = proxy_px * 105.0 if proxy_px > 0 else 10500.0
    if cash_proxy and total_val * residual_w >= min_lot_val:
        target_weights[cash_proxy] = target_weights.get(cash_proxy, 0.0) + residual_w

    # 偏离带低换手缓冲（显式带入 CASH，防止归一化吞掉降仓信号）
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

    # 输出五象限遥测曲线
    w_arr = np.array([final_weights.get(c, 0.0) for c in valid_codes], dtype=float)
    pred_vol_pct = round(float(np.sqrt(max(0.0, float(w_arr @ cov_mat @ w_arr)))) * 100.0, 2)
    a_eq_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['A股宽基'] + ASSET_GROUPS['红利价值']) * 100.0, 2)
    bond_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['利率国债']) * 100.0, 2)
    gold_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['黄金商品']) * 100.0, 2)
    qdii_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['海外QDII']) * 100.0, 2)
    cash_pct = round(max(0.0, (1.0 - sum(final_weights.get(c, 0.0) for c in valid_codes)) * 100.0), 2)
    record(
        pred_vol=pred_vol_pct,
        a_share_wt=a_eq_pct,
        bond_wt=bond_pct,
        gold_wt=gold_pct,
        qdii_wt=qdii_pct,
        cash_wt=cash_pct,
    )
