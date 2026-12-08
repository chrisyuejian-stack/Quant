# -*- coding: utf-8 -*-
"""
Track 2 课题 003：宏观 ERP 逆周期全天候配置 v1（Macro ERP Counter-Cyclical All-Weather）

立项背景：
- 课题 001 五象限 `HRP v4` 已通过 2015~2026 十二年全政体压力测试（+134.82% / 最大回撤 -4.33% / 12/12 全年正收益），
  但在中国 10Y 国债进入 1.7%~2.0% 低利率时代后，纯静态风险平价（约 55%~70% 资金配于国债）的未来年化中枢可能回落。
- 本策略以严格 T-2 无未来函数的五象限 HRP / ERC / 50-50 融合底座为核心，叠加三项零过拟合、具清晰宏观经济学逻辑的模块：
  1. **宏观 ERP 股债逆周期倾斜（`erp_tilt_strength`）**：
     - 严格以 T-1 沪深 300 成分股市值加权盈利收益率（`E/P = sum(cap/pe) / sum(cap)`）减去 60 日平滑 SHIBOR-1W + 0.60% 期限利差代理，
       计算因果股权风险溢价 ERP（%），并以**单向扩展历史分位**输入 `models.allocation.erp_regime_tilt`（严禁未来数据）。
     - 当 A 股相对债券显著低估（高 ERP 分位，如 2018Q4、2022–2024）时，温和将部分国债预算倾斜至 A 股宽基与红利象限；
     - 当 A 股相对债券过热（低 ERP 分位，如 2021Q1 核心资产泡沫）时，温和将权益预算回收到利率国债。
  2. **海外 QDII 多地区分散扩容（`global_broad_qdii`）**：
     - 除美股（标普 500 `513500`、纳指 100 `513100`）外，纳入港股恒生（`159920`）、德国 DAX（`513030`）、日经 225（`513520`），
       全部叠加严格 **T-2 跨时区场内溢价熔断**（软上限 3% / 硬停 6%），防止单一美股外汇额度冻结时海外象限踏空或高溢价接盘。
  3. **可选利率债久期风控（`bond_trend_window`）**：
     - 启用后（如 `120` 日），若长久期国债 ETF 跌破均线（加息/债熊信号），将 `bond_cut_ratio`（默认 50%）国债仓位暂泊入银华日利（`511880`），对冲久期回撤。
"""
import datetime as dt
import numpy as np
import pandas as pd

from models.allocation import (
    apply_no_trade_band,
    apply_qdii_premium_guard,
    apply_volatility_target,
    erp_regime_tilt,
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
    risk_parity_erc,
)


__QUANT_META__ = {
    'name': '宏观 ERP 逆周期全天候配置 v1 (课题 003 / 严格 T-2)',
    'category': 'asset_allocation',
    'description': '五象限 HRP/ERC 底座 + 因果沪深300 ERP 股债逆周期倾斜 + 美/港/欧/日多地区 QDII(T-2溢价熔断) + 可选国债久期保护',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


QUADRANT_CONFIG_BROAD = [
    ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
    ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
    ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
    ('黄金商品', 1, ['518880.XSHG', '159934.XSHE', '159985.XSHE']),
    ('海外QDII', 4, ['513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG', '513520.XSHG']),
]

QUADRANT_CONFIG_US_ONLY = [
    ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
    ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
    ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
    ('黄金商品', 1, ['518880.XSHG', '159934.XSHE', '159985.XSHE']),
    ('海外QDII', 2, ['513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG']),
]

ASSET_GROUPS = {name: list(codes) for name, _, codes in QUADRANT_CONFIG_BROAD}
ASSET_GROUPS['现金管理'] = ['511880.XSHG', '511360.XSHG']

CASH_PROXY_CANDIDATES = ['511880.XSHG', '511360.XSHG']
PREMIUM_GUARD_CODES = {
    '513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG', '513520.XSHG',
    '518880.XSHG', '159934.XSHE', '159985.XSHE',
}
CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')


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

    g.allocator = 'hrp_erc_blend'  # 'hrp' | 'erc' | 'hrp_erc_blend' (50/50 混合底座)
    g.cov_window = 90              # 协方差估计回看交易日
    g.erp_tilt_strength = 0.25     # 宏观 ERP 股债逆周期倾斜强度（占基线国债仓位最大转移比例，0=关闭）
    g.erp_rf_term_spread = 0.60    # SHIBOR-1W 至 10Y 国债的静态期限利差代理（%）
    g.global_broad_qdii = True     # True: 美/港/欧/日最多4只 QDII 扩容；False: 仅美股标普+纳指
    g.bond_trend_window = 0        # 国债久期趋势保护均线（0=关闭；如 120 跌破半年线减半切银华日利）
    g.bond_cut_ratio = 0.50        # 触发国债趋势保护时减持的国债比例
    g.target_vol = 0.0             # 可选无杠杆目标年化波动率（0=关闭）
    g.qdii_soft_cap = 3.0          # QDII/黄金溢价率软上限（%）
    g.qdii_hard_halt = 6.0         # QDII/黄金溢价率硬熔断（%）
    g.abs_band = 0.03              # 绝对偏离缓冲带（3%）
    g.rel_band = 0.15              # 相对偏离缓冲带（15%）
    g.asset_groups = ASSET_GROUPS
    g.erp_history = []             # 严格因果扩展 ERP 历史（只追加当前调仓日前的已观测值）

    run_monthly(rebalance_macro_erp, monthday=1, time='open')


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def _is_cross_tz_qdii(code):
    return str(code or '').startswith(CROSS_TZ_QDII_PREFIXES)


def _pick_quadrant_universe(context, min_bars, fetch_bars):
    cur = get_current_data()
    cfg = QUADRANT_CONFIG_BROAD if getattr(g, 'global_broad_qdii', True) else QUADRANT_CONFIG_US_ONLY
    picked_by_quad = {}
    series_map = {}

    for qname, max_picks, candidates in cfg:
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


def _fetch_latest_premium_map(context, codes):
    """严格区分境内 ETF(T-1) 与跨时区 QDII(T-2) 场内溢价率，杜绝任何未来函数。"""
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


def _compute_causal_hs300_pe(signal_date):
    """严格基于 T-1 沪深300成分股市值加权总盈利计算指数 PE（无未来数据，不依赖私有表）。"""
    try:
        stocks = get_index_stocks('000300.XSHG', date=signal_date)
        if not stocks:
            return None
        q = query(
            valuation.code,
            valuation.market_cap,
            valuation.pe_ratio,
        ).filter(valuation.code.in_(stocks))
        df = get_fundamentals(q, date=signal_date)
        if df is None or df.empty:
            return None
        df = df.dropna(subset=['market_cap', 'pe_ratio'])
        valid = df[(df['market_cap'] > 0) & (df['pe_ratio'] > 0) & (df['pe_ratio'] < 500)]
        if len(valid) < 50:
            return None
        tot_cap = float(valid['market_cap'].sum())
        tot_earn = float((valid['market_cap'] / valid['pe_ratio']).sum())
        if tot_cap <= 0 or tot_earn <= 0:
            return None
        return tot_cap / tot_earn
    except Exception:
        return None


def _compute_causal_rf_yield_pct(signal_date):
    """读取 T-1 及之前 90 日历日 SHIBOR-1W 中位数 + 期限利差代理 10Y 无风险利率（%）。"""
    term_spread = float(getattr(g, 'erp_rf_term_spread', 0.60))
    try:
        end_s = signal_date.strftime('%Y-%m-%d') if hasattr(signal_date, 'strftime') else str(signal_date)[:10]
        sig_dt = signal_date if isinstance(signal_date, dt.date) else dt.date.fromisoformat(end_s)
        start_s = (sig_dt - dt.timedelta(days=90)).strftime('%Y-%m-%d')
        q = query(macro.MAC_LEND_RATE).filter(
            macro.MAC_LEND_RATE.day >= start_s,
            macro.MAC_LEND_RATE.day <= end_s,
            macro.MAC_LEND_RATE.market_id == 5,
            macro.MAC_LEND_RATE.term_id == 7,
        )
        df = macro.run_query(q)
        if df is None or df.empty or 'interest_rate' not in df.columns:
            return None
        vals = pd.to_numeric(df['interest_rate'], errors='coerce').dropna()
        if vals.empty:
            return None
        return float(vals.tail(60).median()) + term_spread
    except Exception:
        return None


def _apply_macro_erp_tilt(raw_weights, picked_by_quad, erp_pctl, tilt_strength):
    """
    在基线风险平价权重上施加温和、有界的宏观 ERP 股债逆周期倾斜：
    - erp_pctl > 0.5（股市相对债市低估）：将最多 tilt_strength * bond_weight 从国债转移至 A股宽基 + 红利；
    - erp_pctl < 0.5（股市相对债市高估）：将最多 tilt_strength * eq_weight 从 A股宽基 + 红利回收到国债；
    - 保持总权重不变，且不破坏黄金与海外 QDII 的独立防线。
    """
    strength = float(np.clip(tilt_strength, 0.0, 0.65))
    if strength <= 1e-6 or not np.isfinite(erp_pctl):
        return dict(raw_weights), 0.0

    eq_codes = list(picked_by_quad.get('A股宽基', [])) + list(picked_by_quad.get('红利价值', []))
    bond_codes = list(picked_by_quad.get('利率国债', []))
    if not eq_codes or not bond_codes:
        return dict(raw_weights), 0.0

    out = dict(raw_weights)
    eq_w = sum(out.get(c, 0.0) for c in eq_codes)
    bond_w = sum(out.get(c, 0.0) for c in bond_codes)
    if eq_w <= 1e-6 or bond_w <= 1e-6:
        return out, 0.0

    # Centered signal in [-1.0, +1.0]: >0 means equities cheap vs bonds
    signal = float(np.clip((erp_pctl - 0.5) / 0.5, -1.0, 1.0))
    if signal > 0:
        shift = min(bond_w * strength * signal, bond_w * 0.50)
        for c in bond_codes:
            out[c] = out.get(c, 0.0) * (1.0 - shift / bond_w)
        for c in eq_codes:
            out[c] = out.get(c, 0.0) + shift * (out.get(c, 0.0) / eq_w)
        return out, shift
    elif signal < 0:
        shift = min(eq_w * strength * (-signal), eq_w * 0.50)
        for c in eq_codes:
            out[c] = out.get(c, 0.0) * (1.0 - shift / eq_w)
        for c in bond_codes:
            out[c] = out.get(c, 0.0) + shift * (out.get(c, 0.0) / bond_w)
        return out, -shift
    return out, 0.0


def rebalance_macro_erp(context):
    cov_win = max(30, int(getattr(g, 'cov_window', 90)))
    bond_win = max(0, int(getattr(g, 'bond_trend_window', 0)))
    fetch_bars = max(cov_win, bond_win) + 10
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

    n_quads = len(picked_by_quad)
    quad_budget_map = {}
    for _, q_codes in picked_by_quad.items():
        per_etf = (1.0 / float(n_quads)) / float(len(q_codes))
        for c in q_codes:
            quad_budget_map[c] = per_etf
    risk_budget = [quad_budget_map[c] for c in valid_codes]

    alloc_mode = str(getattr(g, 'allocator', 'hrp_erc_blend')).lower()
    if alloc_mode == 'hrp':
        w_vec = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    elif alloc_mode == 'erc':
        w_vec = risk_parity_erc(cov_mat, risk_budget=risk_budget)
    else:
        w_hrp = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
        w_erc = risk_parity_erc(cov_mat, risk_budget=risk_budget)
        w_vec = 0.5 * np.asarray(w_hrp, dtype=float) + 0.5 * np.asarray(w_erc, dtype=float)

    raw_weights = {c: float(w) for c, w in zip(valid_codes, w_vec)}

    # 1. 因果宏观 ERP 股债逆周期倾斜
    signal_date = context.previous_date
    hs300_pe = _compute_causal_hs300_pe(signal_date)
    rf_yield = _compute_causal_rf_yield_pct(signal_date)
    erp_val = np.nan
    erp_pctl = 0.5
    if hs300_pe is not None and rf_yield is not None:
        tilt_info = erp_regime_tilt(
            equity_pe=hs300_pe,
            bond_10y_yield_pct=rf_yield,
            history_erp_pct=g.erp_history,
        )
        erp_val = tilt_info['erp_pct']
        erp_pctl = tilt_info['erp_percentile']
        if np.isfinite(erp_val):
            g.erp_history.append(float(erp_val))
            if len(g.erp_history) > 120:
                g.erp_history = g.erp_history[-120:]

    raw_weights, erp_shift = _apply_macro_erp_tilt(
        raw_weights,
        picked_by_quad,
        erp_pctl=erp_pctl,
        tilt_strength=float(getattr(g, 'erp_tilt_strength', 0.25)),
    )

    # 2. 可选利率债久期风控（跌破均线时将部分长债仓位转泊银华日利现金代理）
    bond_codes = set(picked_by_quad.get('利率国债', []))
    safe_fallback = picked_by_quad['利率国债'][0] if '利率国债' in picked_by_quad else 'CASH'
    if bond_win > 0 and bond_codes:
        cut_ratio = float(np.clip(getattr(g, 'bond_cut_ratio', 0.50), 0.0, 1.0))
        for b_code in list(bond_codes):
            s = series_map.get(b_code)
            if s is not None and len(s) >= bond_win:
                ma = float(s.iloc[-bond_win:].mean())
                last_px = float(s.iloc[-1])
                if last_px < ma:
                    raw_weights[b_code] = raw_weights.get(b_code, 0.0) * (1.0 - cut_ratio)

    # 3. 可选无杠杆目标波动率缩放
    t_vol = float(getattr(g, 'target_vol', 0.0))
    if t_vol > 0:
        scaled, _ = apply_volatility_target(raw_weights, cov_df, target_vol=t_vol, max_leverage=0.98)
        target_weights = {c: float(scaled.get(c, 0.0)) for c in valid_codes if float(scaled.get(c, 0.0)) > 0}
    else:
        target_weights = {c: w * 0.98 for c, w in raw_weights.items() if w > 0}

    # 4. QDII / 黄金严格 T-2 场内溢价保护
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

    # 5. 10 万实盘整手友好的现金代理（银华日利 511880）
    total_val = context.portfolio.total_value
    cash_proxy, proxy_px = _pick_cash_proxy(context)
    invested_risk = sum(target_weights.values())
    residual_w = max(0.0, 0.98 - invested_risk)
    min_lot_val = proxy_px * 105.0 if proxy_px > 0 else 10500.0
    if cash_proxy and total_val * residual_w >= min_lot_val:
        target_weights[cash_proxy] = target_weights.get(cash_proxy, 0.0) + residual_w

    # 6. 偏离带低换手缓冲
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

    # 输出遥测曲线（ERP 分位、倾斜幅度与五象限实际仓位）
    a_eq_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['A股宽基'] + ASSET_GROUPS['红利价值']) * 100.0, 2)
    bond_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['利率国债']) * 100.0, 2)
    gold_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['黄金商品']) * 100.0, 2)
    qdii_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['海外QDII']) * 100.0, 2)
    record(
        erp_pct=round(float(erp_val), 2) if np.isfinite(erp_val) else 0.0,
        erp_pctl=round(float(erp_pctl) * 100.0, 1),
        erp_shift=round(float(erp_shift) * 100.0, 2),
        a_share_wt=a_eq_pct,
        bond_wt=bond_pct,
        gold_wt=gold_pct,
        qdii_wt=qdii_pct,
    )
