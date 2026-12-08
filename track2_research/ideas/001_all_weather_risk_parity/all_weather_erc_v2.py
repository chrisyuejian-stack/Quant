# -*- coding: utf-8 -*-
"""
Track 2 课题 001（升级版 v2）：基于 Ledoit-Wolf 收缩协方差的 ERC / HRP + 目标波动率 + 偏离带低换手多资产配置

金融工程算子来自仓库 `models/allocation/optimizers.py`：
1. Ledoit-Wolf (2004) 解析收缩协方差矩阵（抑制小样本相关性估计噪声）；
2. 支持两种现代风险预算优化器对照（通过 `g.allocator` 单变量切换）：
   - `'erc'`：Spinu (2013) 精确等风险贡献（Equal Risk Contribution）风险平价；
   - `'hrp'`：López de Prado (2016) 分层风险平价（Hierarchical Risk Parity）；
3. 无杠杆目标波动率缩放（`apply_volatility_target`）：组合预测波动率超过 `g.target_vol` 时自动降仓留现金（或短债/货币），危机期主动控回撤；
4. 偏离带低换手缓冲（`apply_no_trade_band`）：只有偏离超过绝对/相对阈值才调仓，大幅降低个人资金摩擦损耗；
5. 自适应标的池：在当前已有全复权 ETF（510300 / 512100 / 159915 / 515080 / 511380）即可直接运行；
   待 Mac mini 导完 2018+ 全景仓后自动无缝纳入 30Y/10Y 国债、黄金 ETF、纳指/标普/日经 QDII 与短融 ETF！
"""
import numpy as np
import pandas as pd

from models.allocation import (
    apply_no_trade_band,
    apply_volatility_target,
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
    risk_parity_erc,
)


__QUANT_META__ = {
    'name': '现代风险平价 ERC / HRP + 目标波动率 v2',
    'category': 'asset_allocation',
    'description': 'Ledoit-Wolf 收缩协方差 + Spinu ERC / HRP + 无杠杆目标波动率缩放 + 偏离带低换手缓冲',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


ASSET_GROUPS = {
    '权益宽基': ['510300.XSHG', '512100.XSHG', '159915.XSHE'],
    '红利价值': ['515080.XSHG', '512890.XSHG'],
    '债券防御': ['511260.XSHG', '511090.XSHG', '511010.XSHG', '511380.XSHG'],
    '黄金海外': ['518880.XSHG', '513100.XSHG', '513500.XSHG', '513520.XSHG'],
}
CASH_PROXY_CANDIDATES = ['511360.XSHG', '511880.XSHG']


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

    g.allocator = 'erc'          # 'erc' (Spinu 精确风险平价) | 'hrp' (分层风险平价)
    g.cov_window = 90            # 协方差估计回看交易日
    g.target_vol = 0.08          # 目标年化波动率（无杠杆上限 1.0；设为 0 关闭缩放）
    g.abs_band = 0.03            # 绝对偏离缓冲带（3%）
    g.rel_band = 0.15            # 相对偏离缓冲带（15%）
    g.asset_groups = ASSET_GROUPS

    run_monthly(rebalance_erc, monthday=1, time='open')


def _pick_tradable_universe(context):
    cur = get_current_data()
    picked = []
    for _, codes in ASSET_GROUPS.items():
        grp_picked = []
        for c in codes:
            try:
                u = cur[c]
                if not u.paused and u.last_price and np.isfinite(u.last_price) and u.last_price > 0:
                    grp_picked.append(c)
            except Exception:
                continue
        picked.extend(grp_picked[:2])
    return picked


def _pick_cash_proxy(context):
    cur = get_current_data()
    for c in CASH_PROXY_CANDIDATES:
        try:
            u = cur[c]
            if not u.paused and u.last_price and np.isfinite(u.last_price) and u.last_price > 0:
                return c
        except Exception:
            continue
    return None


def rebalance_erc(context):
    codes = _pick_tradable_universe(context)
    if len(codes) < 2:
        return

    win = max(30, int(getattr(g, 'cov_window', 90)))
    series_map = {}
    for c in codes:
        df = attribute_history(c, win + 5, '1d', ['close'], skip_paused=True, fq='pre')
        if df is None or len(df) < 25:
            continue
        s = df['close'].dropna()
        if len(s) >= 25:
            series_map[c] = s

    valid_codes = list(series_map.keys())
    if len(valid_codes) < 2:
        return

    px_df = pd.DataFrame(series_map).dropna()
    if len(px_df) < 25:
        return
    ret_df = px_df.pct_change().dropna().iloc[-win:]
    if len(ret_df) < 20:
        return

    cov_mat = ledoit_wolf_cov(ret_df, annualize=244.0)
    cov_df = pd.DataFrame(cov_mat, index=valid_codes, columns=valid_codes)

    alloc_mode = str(getattr(g, 'allocator', 'erc')).lower()
    if alloc_mode == 'hrp':
        w_vec = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    else:
        w_vec = risk_parity_erc(cov_mat)

    raw_weights = {c: float(w) for c, w in zip(valid_codes, w_vec)}

    # 无杠杆目标波动率缩放（预测波动率超标时自动转入短融/现金）
    t_vol = float(getattr(g, 'target_vol', 0.08))
    if t_vol > 0:
        scaled, _ex_ante_vol = apply_volatility_target(raw_weights, cov_df, target_vol=t_vol, max_leverage=0.98)
        target_weights = {c: float(scaled.get(c, 0.0)) for c in valid_codes if float(scaled.get(c, 0.0)) > 0}
    else:
        target_weights = {c: w * 0.98 for c, w in raw_weights.items()}

    # 将剩余现金余量可选放入短融/货币 ETF（若本地库已含）
    cash_proxy = _pick_cash_proxy(context)
    invested_risk = sum(target_weights.values())
    if cash_proxy and invested_risk < 0.95:
        target_weights[cash_proxy] = max(0.0, 0.98 - invested_risk)

    # 偏离带低换手缓冲（必须显式带入 CASH 权重避免归一化抹掉降仓）
    total_val = context.portfolio.total_value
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

    # 先卖后买执行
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

    # 输出组合级遥测序列
    w_arr = np.array([final_weights.get(c, 0.0) for c in valid_codes], dtype=float)
    pred_vol_pct = round(float(np.sqrt(max(0.0, float(w_arr @ cov_mat @ w_arr)))) * 100.0, 2)
    eq_set = set(ASSET_GROUPS['权益宽基'] + ASSET_GROUPS['红利价值'])
    bond_set = set(ASSET_GROUPS['债券防御'])
    eq_pct = round(sum(final_weights.get(c, 0.0) for c in eq_set) * 100.0, 2)
    bond_pct = round(sum(final_weights.get(c, 0.0) for c in bond_set) * 100.0, 2)
    cash_pct = round(max(0.0, (1.0 - sum(final_weights.values())) * 100.0), 2)
    record(
        pred_vol=pred_vol_pct,
        equity_weight=eq_pct,
        bond_weight=bond_pct,
        cash_weight=cash_pct,
    )
