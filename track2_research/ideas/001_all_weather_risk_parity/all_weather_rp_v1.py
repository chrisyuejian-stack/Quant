# -*- coding: utf-8 -*-
"""
Track 2 课题 001：个人资金全天候风险平价多资产配置（All-Weather Inverse-Vol Risk Parity v1）

设计理念（中低频金融工程 & 大类资产配置）：
1. 按四大资产风险象限（权益核心 / 红利防御 / 利率转债 / 黄金海外）分配风险预算，月度再平衡；
2. 采用等波动率风险平价（Inverse-Vol）抑制高波动权益对组合回撤的垄断；
3. 叠加简洁中长期均线趋势过滤（Trend Filter）：当某权益/商品资产跌破 N 日均线时减半敞口并转入债券/货币防线；
4. 自适应标的池：在当前已有数据（510300 / 512100 / 515080 / 511380）即可直接运行；当 Mac mini 补导全景配置底座
   `px_alloc_etf.csv.gz`（30Y/10Y 国债 511090/511260、黄金 518880、纳指 513100、标普 513500 等）后自动无缝扩充！
5. 完全兼容聚宽原生 API（`run_monthly`、`record`），并声明 `g.asset_groups` 对接平台 Phase 1/2 风险工程面板。
"""
import numpy as np


__QUANT_META__ = {
    'name': '全天候风险平价多资产配置 v1',
    'category': 'asset_allocation',
    'description': '月度等波风险平价 + 均线趋势过滤，自适应兼容当前 ETF 池与 Phase 2 全景国债/黄金/QDII 底座',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


# 每个风险象限按优先级列出候选 ETF，运行时自动选取本地数据中已上市且可用的标的
QUADRANT_CANDIDATES = {
    '权益宽基': ['510300.XSHG', '512100.XSHG', '159915.XSHE'],
    '红利价值': ['515080.XSHG', '512890.XSHG'],
    '债券防御': ['511260.XSHG', '511090.XSHG', '511010.XSHG', '511380.XSHG'],
    '黄金海外': ['518880.XSHG', '513100.XSHG', '513500.XSHG'],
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

    # 可通过 params_override 或 1D/2D 参数高原扫描调节的核心参数
    g.vol_window = 60          # 波动率估算窗口（交易日）
    g.trend_window = 120       # 趋势均线窗口（0 表示关闭趋势过滤）
    g.equity_cap = 0.55        # 权益宽基 + 红利总权重上限
    g.defensive_floor = 0.30   # 债券防御最低底仓占比
    g.downtrend_scale = 0.50   # 跌破趋势均线时的敞口缩放系数

    # 声明自定义资产大类，供 Phase 1/2 仓位结构图与欧拉风险贡献 RC% 归因使用
    g.asset_groups = QUADRANT_CANDIDATES

    run_monthly(rebalance_portfolio, monthday=1, time='open')


def _available_quadrant_assets(context):
    cur = get_current_data()
    active = {}
    for q_name, codes in QUADRANT_CANDIDATES.items():
        picked = []
        for c in codes:
            try:
                u = cur[c]
                if not u.paused and u.last_price and np.isfinite(u.last_price) and u.last_price > 0:
                    picked.append(c)
            except Exception:
                continue
        if picked:
            # 每个象限最多取前 2 只流动性最优标的，避免过度分散
            active[q_name] = picked[:2]
    return active


def rebalance_portfolio(context):
    active_map = _available_quadrant_assets(context)
    all_codes = [c for codes in active_map.values() for c in codes]
    if not all_codes:
        return

    vol_win = max(10, int(getattr(g, 'vol_window', 60)))
    trend_win = max(0, int(getattr(g, 'trend_window', 120)))
    hist_len = max(vol_win + 2, trend_win + 2)

    inv_vols = {}
    trend_flags = {}
    vols_raw = {}

    for c in all_codes:
        df = attribute_history(c, hist_len, '1d', ['close'], skip_paused=True, fq='pre')
        if df is None or len(df) < max(15, vol_win // 2):
            continue
        closes = df['close'].dropna().to_numpy(dtype=float)
        if len(closes) < 15:
            continue
        rets = np.diff(closes[-min(len(closes), vol_win + 1):]) / closes[-min(len(closes), vol_win + 1):-1]
        vol = float(np.std(rets, ddof=1) * np.sqrt(244.0))
        if not np.isfinite(vol) or vol < 0.01:
            vol = 0.04
        vols_raw[c] = vol
        inv_vols[c] = 1.0 / vol

        if trend_win > 0 and len(closes) >= trend_win:
            ma = float(np.mean(closes[-trend_win:]))
            trend_flags[c] = 1.0 if closes[-1] >= ma else float(getattr(g, 'downtrend_scale', 0.5))
        else:
            trend_flags[c] = 1.0

    if not inv_vols:
        return

    # 1) 象限内等波加权，象限间按等波风险平价分配
    raw_weights = {}
    for q_name, codes in active_map.items():
        q_codes = [c for c in codes if c in inv_vols]
        if not q_codes:
            continue
        q_inv_sum = sum(inv_vols[c] for c in q_codes)
        for c in q_codes:
            scale = 1.0 if q_name == '债券防御' else trend_flags.get(c, 1.0)
            raw_weights[c] = (inv_vols[c] / max(q_inv_sum, 1e-9)) * (q_inv_sum / len(q_codes)) * scale

    tot_raw = sum(raw_weights.values())
    if tot_raw <= 1e-12:
        return
    weights = {c: w / tot_raw for c, w in raw_weights.items()}

    # 2) 应用权益上限与债券防御底仓硬约束
    eq_codes = set(active_map.get('权益宽基', []) + active_map.get('红利价值', []))
    bond_codes = [c for c in active_map.get('债券防御', []) if c in weights]
    eq_cap = float(getattr(g, 'equity_cap', 0.55))
    def_floor = float(getattr(g, 'defensive_floor', 0.30))

    eq_sum = sum(weights.get(c, 0.0) for c in eq_codes)
    if eq_sum > eq_cap and eq_sum > 1e-9:
        excess = eq_sum - eq_cap
        ratio = eq_cap / eq_sum
        for c in eq_codes:
            if c in weights:
                weights[c] *= ratio
        if bond_codes:
            for bc in bond_codes:
                weights[bc] = weights.get(bc, 0.0) + excess / len(bond_codes)

    if bond_codes:
        bond_sum = sum(weights.get(c, 0.0) for c in bond_codes)
        if bond_sum < def_floor:
            need = def_floor - bond_sum
            other_codes = [c for c in weights if c not in bond_codes]
            other_sum = sum(weights[c] for c in other_codes)
            if other_sum > need and other_sum > 1e-9:
                scale = (other_sum - need) / other_sum
                for oc in other_codes:
                    weights[oc] *= scale
                for bc in bond_codes:
                    weights[bc] = weights.get(bc, 0.0) + need / len(bond_codes)

    # 归一化（保留 2% 现金防滑点拒单）
    w_sum = sum(weights.values())
    if w_sum > 0:
        weights = {c: (w / w_sum) * 0.98 for c, w in weights.items()}

    # 3) 先卖后买执行目标市值调仓
    total_val = context.portfolio.total_value
    for held in list(context.portfolio.positions.keys()):
        if held not in weights or weights[held] < 0.01:
            order_target_value(held, 0)

    for c, w in sorted(weights.items(), key=lambda kv: kv[1]):
        cur_mv = context.portfolio.positions[c].value if c in context.portfolio.positions else 0.0
        target_mv = total_val * w
        if target_mv < cur_mv * 0.95:
            order_target_value(c, target_mv)

    for c, w in sorted(weights.items(), key=lambda kv: kv[1], reverse=True):
        cur_mv = context.portfolio.positions[c].value if c in context.portfolio.positions else 0.0
        target_mv = total_val * w
        if target_mv > cur_mv * 1.05:
            order_target_value(c, target_mv)

    # 4) 通过聚宽原生 record() 输出配置遥测序列
    eq_w_pct = round(sum(weights.get(c, 0.0) for c in eq_codes) * 100.0, 2)
    def_w_pct = round(sum(weights.get(c, 0.0) for c in bond_codes) * 100.0, 2)
    trend_on_pct = round(
        (sum(1 for c in all_codes if trend_flags.get(c, 1.0) >= 0.99) / max(len(all_codes), 1)) * 100.0,
        1,
    )
    avg_vol_pct = round(
        sum(weights.get(c, 0.0) * vols_raw.get(c, 0.0) for c in weights) * 100.0,
        2,
    )
    record(
        equity_weight=eq_w_pct,
        defensive_weight=def_w_pct,
        trend_breadth=trend_on_pct,
        weighted_vol=avg_vol_pct,
    )
