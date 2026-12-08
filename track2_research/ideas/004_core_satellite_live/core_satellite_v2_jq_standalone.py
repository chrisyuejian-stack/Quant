# -*- coding: utf-8 -*-
"""
Core + Satellite 一体化实盘/模拟盘单文件策略（聚宽云端零外部依赖直贴版）
========================================================================
核心架构：78% Track 2 五象限全天候 HRP v4（压舱石） + 22% Track 1 V2.24 UltraSat MMF（纯 A 股高锐度 Alpha 卫星）

核心设计特点：
1. **一文件直贴聚宽**：零外部 `models.*` 导入，仅依赖聚宽内置 `jqdata / numpy / pandas / datetime / math`；
2. **两腿天然零持仓冲突**：
   - Core (HRP v4) 管辖五象限正交 ETF：510300 / 510500 / 510880 / 511260 / 518880 / 513500 / 513100（每月第 1 个交易日开盘调仓，支持年中首日自动建仓）；
   - Satellite (V2.24 UltraSat) 管辖：主动小盘股 + 7 只成长主题 ETF（每 5 日 10:30 调仓 + 每日 10:30 成长熔断），已彻底剥离重复红利与转债；
   - 两腿共享统一现金池：闲置资金合池扫入银华日利（511880.XSHG），卖出 511880 优先于买入风险资产，买入 511880 放在最后，确保零资金不足拒单；
3. **10万~30万实盘资金自适应**：
   - 卫星主动小盘股最小交易额、ETF 最小交易额、持股数量按卫星实际预算自动缩放；
   - 内置聚宽云端 T-2 QDII 溢价率双环境回退（`unit_net_value` + 未复权收盘价）与 `g.__` 29M pickle 瘦身；
4. **一键切换配比**：只需修改下方 `init_strategy_params` 第一行 `g.core_weight`（默认 `0.78`，可选 `0.92` / `0.78` / `0.60` / `1.00`）。
========================================================================
"""

try:
    from jqdata import *  # noqa: F401, F403
    from jqdata import finance
    from jqdata import bond
    from jqdata import macro
except ImportError:
    pass

# 聚宽云端环境会用 numpy.sum 等覆盖内置 sum，导致 sum(dict.values()) 报错，显式恢复 Python 内置函数
import builtins as _builtins
sum = _builtins.sum
min = _builtins.min
max = _builtins.max
abs = _builtins.abs
round = _builtins.round

import pandas as pd
import numpy as np
import datetime
import math
import time


__QUANT_META__ = {
    'name': 'Core+Satellite 一体化实盘单文件 v2 (78% HRP v4+长债顶30%转短融 + 22% V2.25 反转低换手)',
    'category': 'core_satellite',
    'description': '零外部依赖聚宽直贴单文件 v2：78%五象限HRP v4+30%长债硬顶转短融511360(债熊左尾砍半) + 22%纯A股V2.25反转低换手卫星 + 511880合池现金管理',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


# ============================================================
# 资产池定义（Core 与 Satellite 风险标的完全正交无重叠）
# ============================================================

CORE_QUADRANT_CONFIG = [
    ('Core-A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG']),
    ('Core-红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
    ('Core-利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
    ('Core-黄金商品', 1, ['518880.XSHG', '159934.XSHE', '159985.XSHE']),
    ('Core-海外QDII', 2, ['513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG']),
]

CORE_LONG_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG', '511520.XSHG'}
CORE_SHORT_BOND_SHIELD = '511360.XSHG'  # 短融 ETF（~0.5Y超短久期盾牌，2020前自动回退至合池511880）

CORE_ALL_ETFS = list(dict.fromkeys(
    [c for _, _, codes in CORE_QUADRANT_CONFIG for c in codes] + [CORE_SHORT_BOND_SHIELD]
))
CASH_PROXY_CANDIDATES = ['511880.XSHG']
PREMIUM_GUARD_CODES = {
    '513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG', '513520.XSHG',
    '518880.XSHG', '159934.XSHE', '159985.XSHE',
}
CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')


# ============================================================
# 初始化与调度
# ============================================================

def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)

    set_slippage(PriceRelatedSlippage(0.003), type='stock')
    set_slippage(PriceRelatedSlippage(0.001), type='fund')

    set_order_cost(OrderCost(
        open_tax=0, close_tax=0.001,
        open_commission=0.0003, close_commission=0.0003,
        min_commission=5
    ), type='stock')

    set_order_cost(OrderCost(
        open_tax=0, close_tax=0,
        open_commission=0.0001, close_commission=0.0001,
        min_commission=0.1
    ), type='fund')

    try:
        set_order_cost(OrderCost(
            open_tax=0, close_tax=0,
            open_commission=0.0001, close_commission=0.0001,
            min_commission=0.1
        ), type='bond')
    except Exception:
        pass

    log.set_level('order', 'error')

    init_strategy_params(context)
    reset_schedule()


def after_code_changed(context):
    log.info('检测到代码替换，重新初始化参数和定时任务')
    init_strategy_params(context)
    reset_schedule()


def reset_schedule():
    try:
        unschedule_all()
    except Exception:
        pass
    run_monthly(rebalance_core_hrp, monthday=1, time='open')
    run_daily(rebalance_satellite_daily, time='10:30')


def init_strategy_params(context):
    g.version = 'Core+Satellite V2 (78% HRP v4+长债顶30%转短融 + 22% V2.25 反转低换手 JQ Standalone)'

    # ---------- [1] 顶层母组合配比参数（只需改这一行即可切档） ----------
    # 0.78 = 全能黄金甜点 (78/22) | 0.92 = 极稳档 | 0.60 = 双位数进取档 | 1.00 = 纯核心
    g.core_weight = 0.78
    g.core_cov_window = 60        # Core HRP 协方差窗口（60=高卡玛 / 90=纯核心12/12全正）
    g.core_abs_band = 0.05        # Core 绝对偏离带（0.05 配 w60 / 0.03 配 w90）
    g.core_rel_band = 0.15        # Core 相对偏离带
    g.core_qdii_soft_cap = 3.0    # QDII/黄金溢价 > 3% 线性降仓
    g.core_qdii_hard_halt = 6.0   # QDII/黄金溢价 >= 6% 清零转入国债/短融
    g.core_max_long_bond_weight = 0.30  # [V2 方向3冠军] Core 内部中长债权重硬顶30%，超额自动转入511360短融/511880货币

    # ---------- [2] 双腿协调状态槽 ----------
    g.core_initialized = False
    g.core_risk_targets = {}          # Core 风险 ETF 组合级目标权重
    g.sat_etf_targets = {}            # Satellite 风险 ETF 组合级目标权重
    g.sat_active_target_weight = 0.0  # Satellite 主动小盘股组合级目标权重

    # ---------- [3] Satellite (V2.24 UltraSat MMF) 参数 ----------
    g.csi1000_code = '000852.XSHG'
    g.sse50_code = '000016.XSHG'
    g.hs300_code = '000300.XSHG'

    g.rebalance_days = 5
    g.day_count = 0

    g.rel_strength_window = 60
    g.rel_strength_ma = 20
    g.rel_strength_upper = 0.05
    g.rel_strength_lower = -0.05

    g.turnover_lookback = 250
    g.turnover_pctl_high = 0.80
    g.turnover_pctl_low = 0.20
    g.turnover_signal_direction = 'contrarian'

    g.min_turnover_ratio = 1.0
    g.quintile_n = 5
    g.factor_rolling_periods = 4
    g.factor_positive_threshold = 0.0
    g.factor_negative_threshold = -0.02

    g.position_attack_periods = 1
    g.position_defend_periods = 3
    g.factor_attack_periods = 3
    g.factor_defend_periods = 1

    g.base_position_ratio = 0.95
    g.enable_conbond_signal = True
    g.enable_turnover_signal = True
    g.enable_factor_health_signal = True

    g.min_smallcap_active_weight = 0.08
    g.min_trade_value = 5000
    g.min_etf_trade_value = 3000

    g.enable_smallcap_passive_etf = True
    g.smallcap_passive_etf = '512100.XSHG'
    g.enable_growth_etf = True
    g.growth_etf = '159915.XSHE'

    g.enable_growth_rotation = True
    g.growth_candidates = {
        '159915.XSHE': '创业板ETF(宽基兜底)',
        '512480.XSHG': '半导体ETF',
        '159995.XSHE': '芯片ETF',
        '515880.XSHG': '通信ETF(光模块)',
        '562500.XSHG': '机器人ETF',
        '159992.XSHE': '创新药ETF',
        '512660.XSHG': '军工ETF',
    }
    g.growth_mom_short = 20
    g.growth_mom_long = 60
    g.growth_hold_num = 2
    g.growth_rank_weights = [0.65, 0.35]
    g.growth_min_score = 0.0
    g.growth_rotation_periods = 3
    g.growth_breaker_1d = -0.06
    g.growth_breaker_3d = -0.12
    g.growth_breaker_wait_bounce_confirm = True
    g.growth_breaker_bounce_threshold = 0.01
    g.growth_cycle_count = 0
    g.growth_current_holdings = {}
    g.growth_breaker_cooldown = {}
    g.growth_force_rerank = False

    g.fix_defend_confirm_stuck = False
    g.growth_single_max_share = 1.0
    g.growth_breaker_cooldown_days = 0
    g.disable_active_stocks = False

    # UltraSat MMF 定稿参数
    g.cross_leg_sell_first = True
    g.defensive_mode = 'mmf_only'
    g.enable_2018_compat = True
    g.defensive_bond_etf = '511260.XSHG'
    g.defensive_bond_fallback = '511010.XSHG'
    g.defensive_gold_etf = '518880.XSHG'
    g.defensive_qdii_etfs = ['513100.XSHG', '513500.XSHG']
    g.qdii_premium_hard_halt_pct = 6.0
    g.value_etf_legacy = '510880.XSHG'
    g.defensive_mmf_etf = '511880.XSHG'
    g.growth_vol_target_ann = 0.20
    g.growth_vol_window = 20
    g.growth_vol_min_scale = 0.25
    g.active_min_allocation = 1.0
    g.slim_pickle_caches = True

    g.enable_buffer_value = False
    g.value_etf = '515080.XSHG'
    g.buffer_value_max_smallcap = 0.50
    g.buffer_value_ratio = {0.95: 0.0, 0.76: 0.70, 0.57: 0.85, 0.285: 0.35}
    g.buffer_value_confirm_periods = 2

    g.cb_backtest_use_etf = True
    g.cb_proxy_etf = '511380.XSHG'
    g.cb_log_candidates_in_etf_mode = False
    g.enable_conbond_dynamic_weight = False
    g.conbond_fixed_weight = 0.0
    g.enable_conbond_execution = False

    g.cb_target_num = 8
    g.cb_max_target_num = 10
    g.cb_min_price = 95
    g.cb_max_price = 130
    g.cb_min_premium = -10
    g.cb_max_premium = 60
    g.cb_min_money_20 = 100
    g.cb_max_single_weight = 0.05
    g.cb_min_trade_value = 3000
    g.cb_min_remaining_years = 0.5
    g.cb_min_remaining_size = 3000
    g.cb_check_issuer_quality = True
    g.cb_issuer_min_roe = -15

    # 小市值主动 Alpha 选股参数
    g.exclude_star_bj = True
    g.exclude_chinext = True
    g.min_list_days = 250
    g.use_circulating_cap = False
    g.min_market_cap = 3
    g.max_market_cap = 28
    g.min_avg_money_20 = 1000
    g.max_avg_money_20 = 200000
    g.max_pe = 120
    g.max_pb = 20
    g.min_roe = -20
    g.min_gross_profit_margin = 0
    g.weight_size = 0.65
    g.weight_liquidity = 0.25
    g.weight_risk = 0.05
    g.weight_resid_risk = 0.05
    g.quality_penalty_weight = 0.02
    g.weight_reversal = 0.15          # [V2 方向1冠军S5] 20日超跌反转因子 (-z(ret_20))
    g.weight_turnover = 0.15          # [V2 方向1冠军S7] 低换手拥挤度因子 (-z(turnover_ratio))
    g.max_single_weight = 0.10
    g.target_hold_num = 10
    g.buffer_num = 2
    g.extra_keep_buffer = 2
    g.max_position_to_money20 = 0.08

    # 合并登记全部 ETF（杜绝主动小盘股腿误清任何 Core ETF）
    g.etf_codes = list(dict.fromkeys(
        CORE_ALL_ETFS
        + CASH_PROXY_CANDIDATES
        + [g.smallcap_passive_etf, g.growth_etf, g.cb_proxy_etf, g.value_etf]
        + list(g.growth_candidates.keys())
    ))

    # Web 控制台与产物遥测资产分组
    groups = {name: list(codes) for name, _, codes in CORE_QUADRANT_CONFIG}
    groups['Core-短融盾牌'] = [CORE_SHORT_BOND_SHIELD]
    groups['Sat-成长轮动'] = list(dict.fromkeys([g.growth_etf] + list(g.growth_candidates.keys())))
    groups['货币现金'] = list(CASH_PROXY_CANDIDATES)
    g.asset_groups = groups

    # 在线确认状态与缓存
    g.confirm_states = {}
    g.conbond_cache = {}
    g.cb_day_cache = {}
    g.turnover_cache = {}
    g.turnover_day_cache = {}
    g.factor_cache = {}
    g.factor_spread_cache = {}
    g.cb_basic_info_df = None
    g.cb_convert_day_cache = {}

    log.info('初始化完成: %s | Core=%.0f%% / Sat=%.0f%%'
             % (g.version, g.core_weight * 100, (1.0 - g.core_weight) * 100))


def get_cap_field():
    return 'circulating_market_cap' if g.use_circulating_cap else 'market_cap'


# ============================================================
# Core Engine：内联纯 NumPy Ledoit-Wolf + HRP v4 算子库
# ============================================================

def _ledoit_wolf_cov(returns, annualize=244.0):
    x = np.asarray(returns, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError('returns must be 2D')
    valid = np.all(np.isfinite(x), axis=1)
    x = x[valid]
    t, n = x.shape
    if n == 0:
        return np.zeros((0, 0), dtype=np.float64)
    if t <= 2:
        return np.eye(n, dtype=np.float64) * 0.04

    x = x - np.mean(x, axis=0, keepdims=True)
    sample_cov = (x.T @ x) / float(t)
    mu = np.trace(sample_cov) / float(n)
    f_target = mu * np.eye(n, dtype=np.float64)

    delta_mat = sample_cov - f_target
    dist_sq = float(np.sum(delta_mat ** 2))
    if dist_sq <= 1e-18:
        return sample_cov * float(annualize)

    x2 = x ** 2
    beta_num = float(np.sum((x2.T @ x2) / float(t) - sample_cov ** 2))
    beta = max(0.0, min(dist_sq, beta_num / float(t)))
    shrinkage = beta / dist_sq

    shrunk = (1.0 - shrinkage) * sample_cov + shrinkage * f_target
    ridge = max(1e-10, 1e-6 * mu)
    shrunk = shrunk + ridge * np.eye(n, dtype=np.float64)
    return shrunk * float(annualize)


def _single_linkage_order(dist):
    n = dist.shape[0]
    if n <= 2:
        return list(range(n))
    clusters = {i: [i] for i in range(n)}
    dmat = dist.astype(np.float64).copy()
    np.fill_diagonal(dmat, np.inf)
    active_ids = list(range(n))
    next_id = n

    while len(active_ids) > 1:
        sub = dmat[np.ix_(active_ids, active_ids)]
        flat_idx = int(np.argmin(sub))
        ia, ib = divmod(flat_idx, len(active_ids))
        if ia == ib:
            ib = (ia + 1) % len(active_ids)
        ca, cb = active_ids[min(ia, ib)], active_ids[max(ia, ib)]

        clusters[next_id] = clusters.pop(ca) + clusters.pop(cb)
        new_d = np.minimum(dmat[ca, :], dmat[cb, :])
        padded = np.full((next_id + 1, next_id + 1), np.inf, dtype=np.float64)
        padded[:next_id, :next_id] = dmat
        padded[next_id, :next_id] = new_d
        padded[:next_id, next_id] = new_d
        dmat = padded
        active_ids = [cid for cid in active_ids if cid not in (ca, cb)] + [next_id]
        next_id += 1
    return clusters[active_ids[0]]


def _cluster_var(cov, indices):
    sub = cov[np.ix_(indices, indices)]
    inv_diag = 1.0 / np.clip(np.diag(sub), 1e-12, None)
    w = inv_diag / np.sum(inv_diag)
    return float(w @ sub @ w)


def _hierarchical_risk_parity_hrp(cov_mat):
    cov = np.asarray(cov_mat, dtype=np.float64)
    n = cov.shape[0]
    if n == 0:
        return np.array([], dtype=np.float64)
    if n == 1:
        return np.array([1.0], dtype=np.float64)

    std = np.sqrt(np.clip(np.diag(cov), 1e-12, None))
    corr = np.clip(cov / np.outer(std, std), -1.0, 1.0)
    np.fill_diagonal(corr, 1.0)
    dist = np.sqrt(np.clip(0.5 * (1.0 - corr), 0.0, 1.0))
    pdist = np.sqrt(np.sum((dist[:, None, :] - dist[None, :, :]) ** 2, axis=-1))

    sort_ix = _single_linkage_order(pdist)
    weights = np.ones(n, dtype=np.float64)
    clusters = [sort_ix]
    while clusters:
        next_clusters = []
        for cl in clusters:
            if len(cl) <= 1:
                continue
            mid = len(cl) // 2
            left, right = cl[:mid], cl[mid:]
            v_left = _cluster_var(cov, left)
            v_right = _cluster_var(cov, right)
            denom = v_left + v_right
            alpha = 1.0 - v_left / denom if denom > 0 else 0.5
            weights[left] *= alpha
            weights[right] *= (1.0 - alpha)
            if len(left) > 1:
                next_clusters.append(left)
            if len(right) > 1:
                next_clusters.append(right)
        clusters = next_clusters

    s = float(np.sum(weights))
    return weights / s if s > 0 else np.full(n, 1.0 / n, dtype=np.float64)


def _apply_no_trade_band(current_weights, target_weights, abs_band=0.05, rel_band=0.15):
    all_keys = sorted(set(current_weights.keys()) | set(target_weights.keys()))
    cur = {k: max(0.0, float(current_weights.get(k, 0.0))) for k in all_keys}
    tgt = {k: max(0.0, float(target_weights.get(k, 0.0))) for k in all_keys}
    cur_sum = sum(cur.values())
    cur = {k: (v / cur_sum if cur_sum > 0 else 0.0) for k, v in cur.items()}
    tgt_sum = sum(tgt.values())
    tgt = {k: (v / tgt_sum if tgt_sum > 0 else 0.0) for k, v in tgt.items()}

    breached = False
    for k in all_keys:
        if k == 'CASH':
            continue
        diff = abs(cur[k] - tgt[k])
        rel = diff / max(tgt[k], 0.05)
        if diff > float(abs_band) and rel > float(rel_band):
            breached = True
            break
    return {k: round(v, 6) for k, v in (tgt if breached else cur).items() if v > 1e-8}


def _apply_qdii_premium_guard(target_weights, premium_rates_pct,
                              soft_cap_pct=3.0, hard_halt_pct=6.0, fallback_key='CASH'):
    out = {}
    redirected = 0.0
    for code, w in target_weights.items():
        wf = float(w)
        if wf <= 0 or code == fallback_key:
            if wf > 0:
                out[code] = out.get(code, 0.0) + wf
            continue
        prem = premium_rates_pct.get(code)
        if prem is None or not np.isfinite(prem) or prem <= soft_cap_pct:
            out[code] = wf
        elif prem >= hard_halt_pct:
            redirected += wf
        else:
            keep_ratio = (hard_halt_pct - float(prem)) / (hard_halt_pct - soft_cap_pct)
            kept = wf * keep_ratio
            out[code] = round(kept, 6)
            redirected += (wf - kept)

    if redirected > 1e-8:
        out[fallback_key] = round(out.get(fallback_key, 0.0) + redirected, 6)
    return {k: round(v, 6) for k, v in out.items() if v > 1e-8}


def _core_is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def _core_pick_quadrant_universe(min_bars, fetch_bars):
    cur = get_current_data()
    picked_by_quad = {}
    series_map = {}
    for qname, max_picks, candidates in CORE_QUADRANT_CONFIG:
        q_codes = []
        for c in candidates:
            if len(q_codes) >= max_picks:
                break
            if not _core_is_tradable(cur, c):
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


def _pick_cash_proxy():
    cur = get_current_data()
    for c in CASH_PROXY_CANDIDATES:
        if _core_is_tradable(cur, c):
            return c, float(cur[c].last_price)
    return None, 0.0


def _query_premium_pct_at(codes, end_date):
    out = {}
    if not codes:
        return out
    try:
        prem_df = get_extras('premium_rate', codes, end_date=end_date, count=5)
        if prem_df is not None and not prem_df.empty:
            latest = prem_df.ffill().iloc[-1]
            for c in codes:
                val = latest.get(c, np.nan)
                if pd.notna(val) and np.isfinite(val):
                    out[c] = float(val)
            if out:
                return out
    except Exception:
        pass
    try:
        nav_df = get_extras('unit_net_value', codes, end_date=end_date, count=5, df=True)
        px_df = get_price(codes, end_date=end_date, count=5, fields=['close'], fq=None, panel=False)
        if nav_df is not None and not nav_df.empty and px_df is not None and not px_df.empty:
            latest_nav = nav_df.ffill().iloc[-1]
            if 'code' in px_df.columns:
                latest_px = px_df.dropna(subset=['close']).groupby('code')['close'].last()
            elif 'close' in px_df.columns and len(codes) == 1:
                latest_px = {codes[0]: px_df['close'].ffill().iloc[-1]}
            else:
                latest_px = {}
            for c in codes:
                nav_v = latest_nav.get(c, np.nan)
                px_v = latest_px.get(c, np.nan) if hasattr(latest_px, 'get') else np.nan
                if pd.notna(nav_v) and pd.notna(px_v) and float(nav_v) > 0 and float(px_v) > 0:
                    out[c] = (float(px_v) / float(nav_v) - 1.0) * 100.0
    except Exception:
        pass
    return out


def _fetch_latest_premium_map(context, codes):
    watch = [c for c in codes if c in PREMIUM_GUARD_CODES]
    if not watch:
        return {}
    out = {}
    domestic = [c for c in watch if not str(c).startswith(CROSS_TZ_QDII_PREFIXES)]
    qdii = [c for c in watch if str(c).startswith(CROSS_TZ_QDII_PREFIXES)]
    if domestic:
        out.update(_query_premium_pct_at(domestic, context.previous_date))
    if qdii:
        try:
            prev_days = list(get_trade_days(end_date=context.previous_date, count=2))
            if len(prev_days) >= 2:
                out.update(_query_premium_pct_at(qdii, prev_days[0]))
        except Exception:
            pass
    return out


# ============================================================
# 统一两腿现金池（511880 银华日利）与遥测协调器
# ============================================================

def _compute_unified_mmf_plan(context):
    """计算 Core + Satellite 合池后的银华日利（511880）目标市值。"""
    cash_proxy, proxy_px = _pick_cash_proxy()
    if not cash_proxy or proxy_px <= 0:
        return None, 0.0, 0.0
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return cash_proxy, 0.0, proxy_px

    used_risk_w = (
        sum(g.core_risk_targets.values())
        + sum(g.sat_etf_targets.values())
        + float(getattr(g, 'sat_active_target_weight', 0.0))
    )
    residual_w = max(0.0, 0.975 - used_risk_w)
    min_lot_val = proxy_px * 102.0
    if total_val * residual_w >= min_lot_val:
        return cash_proxy, total_val * residual_w, proxy_px
    return cash_proxy, 0.0, proxy_px


def _sell_mmf_first_if_needed(context, cash_proxy, target_mmf_val, min_diff=2000.0):
    if not cash_proxy:
        return
    cur_val = get_position_value(context, cash_proxy)
    if cur_val <= 0:
        return
    if target_mmf_val <= 0:
        log.info('[合池现金] 清仓货币ETF释放资金: %s (当前 %.0f)' % (cash_proxy, cur_val))
        order_target_value(cash_proxy, 0.0)
    elif cur_val - target_mmf_val >= min_diff:
        log.info('[合池现金] 调减货币ETF释放资金: %s (%.0f -> %.0f)' % (cash_proxy, cur_val, target_mmf_val))
        order_target_value(cash_proxy, target_mmf_val)


def _buy_mmf_last_if_needed(context, cash_proxy, target_mmf_val, proxy_px, min_diff=2000.0):
    if not cash_proxy or target_mmf_val <= 0 or proxy_px <= 0:
        return
    cur_val = get_position_value(context, cash_proxy)
    avail = float(getattr(context.portfolio, 'available_cash', 0.0))
    # 留出 2% 安全缓冲，绝不因整手舍入触发现金不足拒单
    safe_cap = cur_val + max(0.0, avail - float(context.portfolio.total_value) * 0.015)
    eff_target = min(target_mmf_val, safe_cap)
    lot_val = proxy_px * 102.0
    if eff_target < lot_val:
        return
    if eff_target - cur_val >= min_diff:
        log.info('[合池现金] 闲置资金扫入货币ETF: %s (%.0f -> %.0f)' % (cash_proxy, cur_val, eff_target))
        order_target_value(cash_proxy, eff_target)


def _record_unified_telemetry(context):
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    core_set = set(CORE_ALL_ETFS)
    sat_growth_set = set(g.growth_candidates.keys()) | {g.growth_etf}
    mmf_set = set(CASH_PROXY_CANDIDATES)
    core_v, sat_v, mmf_v = 0.0, 0.0, 0.0
    for code, pos in context.portfolio.positions.items():
        v = float(getattr(pos, 'value', 0.0) or 0.0)
        if v <= 0:
            continue
        if code in mmf_set:
            mmf_v += v
        elif code in core_set:
            core_v += v
        elif code in sat_growth_set or not str(code).startswith(('51', '56', '58', '15', '16')):
            sat_v += v
    record(
        core_wt=round(core_v / total_val * 100.0, 2),
        sat_wt=round(sat_v / total_val * 100.0, 2),
        mmf_wt=round(mmf_v / total_val * 100.0, 2),
    )


# ============================================================
# Core 月度调仓：五象限正交 HRP v4（仅操作 Core ETF + 合池 511880）
# ============================================================

def rebalance_core_hrp(context):
    _is_first_core = not getattr(g, 'core_initialized', False)
    _t0 = time.time() if _is_first_core else 0.0
    if _is_first_core:
        log.info('[首日诊断] Core HRP 开始执行')
    w_core = float(np.clip(getattr(g, 'core_weight', 0.78), 0.0, 1.0))
    if w_core <= 1e-6:
        g.core_risk_targets = {}
        g.core_initialized = True
        return

    cov_win = max(30, int(getattr(g, 'core_cov_window', 60)))
    fetch_bars = cov_win + 10
    min_bars = min(40, cov_win)

    picked_by_quad, series_map = _core_pick_quadrant_universe(min_bars=min_bars, fetch_bars=fetch_bars)
    valid_codes = [c for q_codes in picked_by_quad.values() for c in q_codes]
    if len(valid_codes) < 2:
        return

    px_df = pd.DataFrame({c: series_map[c] for c in valid_codes}).dropna()
    if len(px_df) < 25:
        return
    ret_df = px_df.pct_change().dropna().iloc[-cov_win:]
    if len(ret_df) < 20:
        return

    cov_mat = _ledoit_wolf_cov(ret_df, annualize=244.0)
    w_vec = _hierarchical_risk_parity_hrp(cov_mat)
    raw_inner = {c: float(w) * 0.98 for c, w in zip(valid_codes, w_vec) if float(w) > 0}

    safe_fallback = picked_by_quad['Core-利率国债'][0] if 'Core-利率国债' in picked_by_quad else 'CASH'
    soft_cap = float(getattr(g, 'core_qdii_soft_cap', 3.0))
    hard_halt = float(getattr(g, 'core_qdii_hard_halt', 6.0))
    prem_map = {}
    if hard_halt > soft_cap > 0:
        prem_map = _fetch_latest_premium_map(context, list(raw_inner.keys()))
        if prem_map:
            raw_inner = _apply_qdii_premium_guard(
                raw_inner, prem_map,
                soft_cap_pct=soft_cap, hard_halt_pct=hard_halt, fallback_key=safe_fallback,
            )
            raw_inner.pop('CASH', None)

    # [V2 方向3冠军 B4] Core 内部中长久期国债硬顶（默认30%，同步封堵 QDII 溢价保护向10Y国债倒灌）
    max_lb = float(getattr(g, 'core_max_long_bond_weight', 0.30) or 1.0)
    if 0.0 < max_lb < 0.98:
        cur_lb = sum(v for k, v in raw_inner.items() if k in CORE_LONG_BOND_CODES)
        if cur_lb > max_lb:
            scale = max_lb / cur_lb
            excess = cur_lb - max_lb
            for k in list(raw_inner.keys()):
                if k in CORE_LONG_BOND_CODES:
                    raw_inner[k] = round(raw_inner[k] * scale, 6)
            cur_data_sb = get_current_data()
            if _core_is_tradable(cur_data_sb, CORE_SHORT_BOND_SHIELD):
                raw_inner[CORE_SHORT_BOND_SHIELD] = round(
                    raw_inner.get(CORE_SHORT_BOND_SHIELD, 0.0) + excess, 6
                )
            # 2020年前511360未上市时，excess 留作 Core 未分配现金，自动并入合池 511880 银华日利

    total_val = float(context.portfolio.total_value)
    core_budget = max(total_val * w_core, 1.0)

    # 在 Core 子账户内部坐标系（和=1.0）下检查偏离带，避免受卫星波动干扰
    core_keys = sorted(set(list(raw_inner.keys()) + [c for c in CORE_ALL_ETFS if get_position_value(context, c) > 0]))
    cur_inner = {}
    held_inner_sum = 0.0
    for c in core_keys:
        # 若某标的也出现在卫星目标里，扣除卫星目标部分以计算纯 Core 持仓
        cur_w_port = get_position_value(context, c) / max(total_val, 1.0)
        pure_core_w = max(0.0, cur_w_port - g.sat_etf_targets.get(c, 0.0))
        iw = pure_core_w / max(w_core, 1e-6)
        cur_inner[c] = iw
        held_inner_sum += iw
    cur_inner['CASH'] = max(0.0, 1.0 - held_inner_sum)

    tgt_inner = {c: raw_inner.get(c, 0.0) for c in core_keys}
    tgt_inner['CASH'] = max(0.0, 1.0 - sum(tgt_inner.values()))

    if not g.core_initialized:
        banded_inner = tgt_inner
    else:
        banded_inner = _apply_no_trade_band(
            cur_inner, tgt_inner,
            abs_band=float(getattr(g, 'core_abs_band', 0.05)),
            rel_band=float(getattr(g, 'core_rel_band', 0.15)),
        )

    new_core_port = {c: float(v) * w_core for c, v in banded_inner.items() if c != 'CASH' and float(v) > 1e-6}
    g.core_risk_targets = new_core_port
    g.core_initialized = True

    cash_proxy, target_mmf_val, proxy_px = _compute_unified_mmf_plan(context)
    eff_band_val = max(1500.0, core_budget * 0.008)

    # 日志摘要
    prem_str = ', '.join('%s:%.2f%%' % (k, v) for k, v in sorted(prem_map.items())) if prem_map else '无'
    wt_str = ' | '.join('%s:%.1f%%' % (k, v * 100.0) for k, v in sorted(new_core_port.items(), key=lambda x: -x[1]))
    log.info('[Core HRP v4 月度调仓] 总资产 %.0f (Core %.0f%%) | 溢价(%s) | 组合权重: %s'
             % (total_val, w_core * 100.0, prem_str, wt_str))

    # 阶段 1：先卖（Core 减仓/清仓 + 若需释放现金则先卖 511880）
    _sell_mmf_first_if_needed(context, cash_proxy, target_mmf_val, min_diff=eff_band_val)

    managed_core = list(dict.fromkeys(list(new_core_port.keys()) + CORE_ALL_ETFS))
    buys = []
    for c in managed_core:
        if c in CASH_PROXY_CANDIDATES:
            continue
        # 聚合目标 = Core 目标 + Satellite 若碰巧持有同一 ETF 的目标
        comb_w = new_core_port.get(c, 0.0) + g.sat_etf_targets.get(c, 0.0)
        t_val = total_val * comb_w
        cur_val = get_position_value(context, c)
        if comb_w < 0.005:
            if cur_val > 0:
                order_target_value(c, 0.0)
        elif cur_val - t_val >= eff_band_val:
            order_target_value(c, t_val)
        elif t_val - cur_val >= eff_band_val:
            buys.append((c, t_val))

    # 阶段 2：再买 Core 风险 ETF
    for c, t_val in sorted(buys, key=lambda kv: kv[1], reverse=True):
        order_target_value(c, t_val)

    # 阶段 3：最后将闲置现金扫入 511880
    _buy_mmf_last_if_needed(context, cash_proxy, target_mmf_val, proxy_px, min_diff=eff_band_val)
    _record_unified_telemetry(context)
    if _is_first_core:
        log.info('[首日诊断] Core HRP 建仓完成，耗时 %.2fs' % (time.time() - _t0))


# ============================================================
# Satellite 每日/每 5 日调仓：V2.24 UltraSat MMF（仅操作股票+成长ETF+合池511880）
# ============================================================

def _is_etf_tradable_on(code, signal_date):
    if not code:
        return False
    try:
        info = get_security_info(code)
        if info is not None:
            sd = to_date_safe(getattr(info, 'start_date', None))
            ed = to_date_safe(getattr(info, 'end_date', None))
            sig = to_date_safe(signal_date)
            if sd is not None and sig < sd:
                return False
            if ed is not None and sig > ed:
                return False
    except Exception:
        pass
    px = get_latest_price(code, signal_date)
    return px is not None and px > 0


def _calc_etf_realized_vol(code, signal_date, window=20):
    try:
        px = get_price(code, end_date=signal_date, count=int(window) + 1,
                       fields=['close'], panel=False)
        if px is None or px.empty or len(px) < max(6, int(window) // 2):
            return None
        close = px['close'].dropna()
        rets = close.pct_change().dropna()
        if len(rets) < 5:
            return None
        rv = float(rets.std(ddof=1) * math.sqrt(252.0))
        return rv if np.isfinite(rv) and rv > 1e-6 else None
    except Exception:
        return None


def _plan_growth_rotation_targets(context, signal_date, growth_weight):
    managed_growth = list(dict.fromkeys(
        list(g.growth_candidates.keys()) + list(g.growth_current_holdings.keys())
    ))
    is_rotation_day = ((g.growth_cycle_count % g.growth_rotation_periods == 0)
                       or getattr(g, 'growth_force_rerank', False))
    g.growth_cycle_count += 1

    if growth_weight <= 0:
        g.growth_current_holdings = {}
        return {}, 0.0, managed_growth

    if is_rotation_day or not g.growth_current_holdings:
        ranked = rank_growth_candidates(signal_date)
        g.growth_force_rerank = False
        positive = [r for r in ranked if r[1] > g.growth_min_score]
        new_holdings = {}
        if positive:
            n_hold = min(g.growth_hold_num, len(positive))
            raw_weights = g.growth_rank_weights[:n_hold]
            weight_sum = sum(raw_weights)
            for i in range(n_hold):
                new_holdings[positive[i][0]] = raw_weights[i] / weight_sum
        g.growth_current_holdings = new_holdings

    if not g.growth_current_holdings:
        return {}, growth_weight, managed_growth

    vol_target = float(getattr(g, 'growth_vol_target_ann', 0.20) or 0.0)
    vol_window = int(getattr(g, 'growth_vol_window', 20) or 20)
    vol_min_scale = float(getattr(g, 'growth_vol_min_scale', 0.25) or 0.0)

    targets = {}
    used_share = 0.0
    for etf, share in g.growth_current_holdings.items():
        used_share += share
        scale = 1.0
        if vol_target > 0.0:
            rv = _calc_etf_realized_vol(etf, signal_date, window=vol_window)
            if rv is not None and rv > 0.0:
                scale = min(1.0, max(vol_min_scale, vol_target / rv))
        targets[etf] = targets.get(etf, 0.0) + growth_weight * share * scale

    return targets, growth_weight * max(0.0, 1.0 - used_share), managed_growth


def _plan_smallcap_stock_orders_scaled(context, target_stocks, target_weight, eff_min_trade):
    sells = []
    buys = []
    current_data = get_current_data()
    current_positions = get_current_active_stock_positions(context)
    total_value = float(context.portfolio.total_value)
    target_total_value = total_value * target_weight

    if not target_stocks or target_total_value <= 0:
        for stock in current_positions:
            if is_sellable(stock, current_data):
                sells.append((stock, 0, '小市值主动归零，卖出: %s' % stock))
        return sells, buys

    target_num = len(target_stocks)
    single_target_value = min(target_total_value / float(target_num), total_value * g.max_single_weight)

    for stock in current_positions:
        if stock not in target_stocks and is_sellable(stock, current_data):
            sells.append((stock, 0, '卖出非目标持仓: %s' % stock))

    for stock in target_stocks:
        if stock not in current_data:
            continue
        if not is_buyable(stock, current_data) and stock not in current_positions:
            continue
        price = current_data[stock].last_price
        if price is None or price <= 0:
            continue
        target_shares = int(single_target_value / price / 100) * 100
        target_value_rounded = target_shares * price
        current_value = get_position_value(context, stock)

        if target_shares < 100:
            if current_value > 0 and is_sellable(stock, current_data):
                sells.append((stock, 0, '目标不足100股清仓: %s' % stock))
            continue

        if abs(target_value_rounded - current_value) < eff_min_trade:
            continue

        if target_value_rounded > current_value:
            if price >= current_data[stock].high_limit:
                continue
            buys.append((stock, target_shares, '买入/加仓: %s | %.0f -> %.0f' % (stock, current_value, target_value_rounded)))
        else:
            if price <= current_data[stock].low_limit:
                continue
            sells.append((stock, target_shares, '减仓: %s | %.0f -> %.0f' % (stock, current_value, target_value_rounded)))

    return sells, buys


def rebalance_satellite_daily(context):
    w_core = float(np.clip(getattr(g, 'core_weight', 0.78), 0.0, 1.0))
    w_sat = max(0.0, 1.0 - w_core)

    # 若首日不是月初第1个交易日（如年中启动模拟盘/实盘），首日自动建仓 Core
    if w_core > 1e-6 and not getattr(g, 'core_initialized', False):
        rebalance_core_hrp(context)

    if w_sat <= 1e-6:
        return

    # 成长腿每日熔断检查
    if getattr(g, 'enable_growth_rotation', False):
        check_growth_circuit_breaker(context)

    if g.day_count % g.rebalance_days != 0:
        g.day_count += 1
        return

    signal_date = to_date_safe(context.previous_date)
    _is_first_sat = (g.day_count == 0)
    _ts0 = time.time() if _is_first_sat else 0.0
    if _is_first_sat:
        log.info('[首日诊断] Satellite 开始预热宏观/转债/拥挤度缓存...')
    try:
        market_state = get_market_state(signal_date)
        allocation = get_target_allocation(market_state)
    except Exception as e:
        log.error('Satellite Kernel 信号计算异常，明日自动重试: %s' % e)
        return
    if _is_first_sat:
        log.info('[首日诊断] Satellite Market State 完成，累计耗时 %.2fs' % (time.time() - _ts0))

    total_val = float(context.portfolio.total_value)
    sat_val = total_val * w_sat
    eff_min_stock_trade = min(float(g.min_trade_value), max(1200.0, sat_val * 0.05))
    eff_min_etf_trade = min(float(g.min_etf_trade_value), max(1000.0, sat_val * 0.03))

    # 1. 小市值主动腿（在卫星内部口径判断是否达标，再乘 w_sat 得组合权重）
    sat_active_inner = float(allocation['smallcap_active_final_actual'])
    sat_passive_inner = float(allocation['smallcap_passive_final_actual'])
    sat_active_port_w = sat_active_inner * w_sat
    sat_passive_port_w = sat_passive_inner * w_sat

    active_plan_ok = True
    active_target_stocks = []
    try:
        if (getattr(g, 'disable_active_stocks', False)
                or sat_active_inner < g.min_smallcap_active_weight
                or total_val * sat_active_port_w < 3000.0):
            sat_passive_port_w += sat_active_port_w
            sat_active_port_w = 0.0
            active_target_stocks = []
        else:
            active_target_stocks = _select_smallcap_active_targets(
                context, signal_date, sat_active_port_w
            )
    except Exception as e:
        active_plan_ok = False
        log.error('Satellite 主动小盘选股异常: %s' % e)

    # 2. Satellite ETF 计划（成长轮动 + 如有被动 1000ETF）
    sat_etf_targets = {}
    managed_sat_etfs = list(dict.fromkeys(
        list(g.growth_candidates.keys()) + [g.growth_etf, g.smallcap_passive_etf]
    ))
    if sat_passive_port_w > 0:
        sat_etf_targets[g.smallcap_passive_etf] = sat_etf_targets.get(g.smallcap_passive_etf, 0.0) + sat_passive_port_w

    try:
        growth_port_w = float(allocation['growth_final_actual']) * w_sat
        if getattr(g, 'enable_growth_rotation', False):
            g_targets, _, g_managed = _plan_growth_rotation_targets(context, signal_date, growth_port_w)
            for etf, w in g_targets.items():
                sat_etf_targets[etf] = sat_etf_targets.get(etf, 0.0) + w
            managed_sat_etfs = list(dict.fromkeys(managed_sat_etfs + g_managed))
        elif growth_port_w > 0:
            sat_etf_targets[g.growth_etf] = sat_etf_targets.get(g.growth_etf, 0.0) + growth_port_w
    except Exception as e:
        log.error('Satellite 成长腿计划异常: %s' % e)

    g.sat_etf_targets = sat_etf_targets
    g.sat_active_target_weight = sat_active_port_w

    # 3. 合池计算银华日利（511880）目标
    cash_proxy, target_mmf_val, proxy_px = _compute_unified_mmf_plan(context)

    stock_sells, stock_buys = (
        _plan_smallcap_stock_orders_scaled(context, active_target_stocks, sat_active_port_w, eff_min_stock_trade)
        if active_plan_ok else ([], [])
    )

    etf_sells, etf_buys = [], []
    for etf in managed_sat_etfs:
        if etf in CASH_PROXY_CANDIDATES:
            continue
        # 聚合目标 = Core 目标（如有）+ Satellite 目标，杜绝互相覆盖
        comb_w = g.core_risk_targets.get(etf, 0.0) + sat_etf_targets.get(etf, 0.0)
        t_val = total_val * comb_w
        cur_val = get_position_value(context, etf)
        if comb_w <= 1e-6:
            if cur_val > 0:
                etf_sells.append((etf, 0.0))
        elif abs(t_val - cur_val) >= eff_min_etf_trade:
            if t_val < cur_val:
                etf_sells.append((etf, t_val))
            else:
                etf_buys.append((etf, t_val))

    log.info('[Satellite UltraSat 调仓] 总资产 %.0f (Sat %.0f%%) | 小盘=%.1f%%(%d只) | 成长=%.1f%%'
             % (total_val, w_sat * 100.0, sat_active_port_w * 100.0, len(active_target_stocks),
                sum(sat_etf_targets.values()) * 100.0))

    # 阶段 1：全部卖出（先卖 511880 + 成长 ETF 减仓 + 小盘股卖出释放现金）
    _sell_mmf_first_if_needed(context, cash_proxy, target_mmf_val, min_diff=max(2000.0, eff_min_etf_trade))
    for etf, t_val in etf_sells:
        order_target_value(etf, t_val)
    for stock, t_sh, msg in stock_sells:
        log.info(msg)
        order_target(stock, t_sh)

    # 阶段 2：全部买入（小盘股 + 成长 ETF）
    for stock, t_sh, msg in stock_buys:
        log.info(msg)
        order_target(stock, t_sh)
    for etf, t_val in etf_buys:
        order_target_value(etf, t_val)

    # 阶段 3：最后将合池余钱扫入 511880
    _buy_mmf_last_if_needed(context, cash_proxy, target_mmf_val, proxy_px, min_diff=max(2000.0, eff_min_etf_trade))
    _record_unified_telemetry(context)
    if _is_first_sat:
        log.info('[首日诊断] Satellite 首日建仓全部完成，总耗时 %.2fs' % (time.time() - _ts0))

    g.day_count += 1


# ============================================================
# Kernel：非对称确认延迟
# ============================================================

def apply_confirmation_delay_online(name, raw_value, attack_periods, defend_periods):
    if raw_value is None or pd.isna(raw_value):
        state = g.confirm_states.get(name, None)
        if state is None:
            return np.nan
        return state['confirmed']

    if name not in g.confirm_states:
        g.confirm_states[name] = {
            'confirmed': raw_value, 'pending': None, 'pending_count': 0, 'defend_streak': [],
        }
        return raw_value

    state = g.confirm_states[name]
    confirmed = state['confirmed']

    if raw_value == confirmed:
        state['pending'] = None
        state['pending_count'] = 0
        state['defend_streak'] = []
        return confirmed

    # [V2.20 A/B] 修复防守方向因在两个更低档位交替导致的卡档问题
    if getattr(g, 'fix_defend_confirm_stuck', False) and raw_value < confirmed:
        streak = state.get('defend_streak', [])
        streak.append(raw_value)
        state['defend_streak'] = streak
        state['pending'] = raw_value
        state['pending_count'] = len(streak)
        if len(streak) >= defend_periods:
            # 降到连续 N 期更低读数中的最高（最温和）档位
            state['confirmed'] = max(streak[-defend_periods:])
            state['pending'] = None
            state['pending_count'] = 0
            state['defend_streak'] = []
        return state['confirmed']

    state['defend_streak'] = []
    if state['pending'] == raw_value:
        state['pending_count'] += 1
    else:
        state['pending'] = raw_value
        state['pending_count'] = 1

    required_periods = attack_periods if raw_value > confirmed else defend_periods

    if state['pending_count'] >= required_periods:
        state['confirmed'] = raw_value
        state['pending'] = None
        state['pending_count'] = 0

    return state['confirmed']


# ============================================================
# Kernel：Market State
# ============================================================

def get_market_state(signal_date):
    _diag = (getattr(g, 'day_count', 1) == 0)
    # Layer1：总仓位（四个信号，失败返回None）
    _t = time.time()
    score_liq = get_liquidity_score(signal_date)
    if _diag:
        log.info('[首日诊断]   liq=%s (%.2fs)' % (score_liq, time.time() - _t))
    _t = time.time()
    score_margin = get_margin_score(signal_date)
    if _diag:
        log.info('[首日诊断]   margin=%s (%.2fs)' % (score_margin, time.time() - _t))
    _t = time.time()
    score_conbond = get_conbond_score(signal_date)
    if _diag:
        log.info('[首日诊断]   conbond=%s (%.2fs)' % (score_conbond, time.time() - _t))
    _t = time.time()
    score_trend = get_trend_score(signal_date)   # [V2.9] 第四个信号：价格趋势
    if _diag:
        log.info('[首日诊断]   trend=%s (%.2fs)' % (score_trend, time.time() - _t))

    # [V2.9] 失败即保守：四信号中失败>=2个触发强制防御
    layer1_signals = [score_liq, score_margin, score_conbond, score_trend]
    failed_count = sum(1 for s in layer1_signals if s is None)

    layer1_score_total = (
        safe_score(score_liq) + safe_score(score_margin) +
        safe_score(score_conbond) + safe_score(score_trend)
    )

    raw_total_position = map_position_coefficient(layer1_score_total)
    raw_total_position = raw_total_position * g.base_position_ratio

    if failed_count >= 2:
        raw_total_position = 0.3 * g.base_position_ratio
        log.warning(
            '!!! Layer1 四信号中 %s 个计算失败，触发"失败即保守"，'
            '总仓位强制降至防御档 %.2f%% !!!'
            % (failed_count, raw_total_position * 100)
        )

    confirmed_total_position = apply_confirmation_delay_online(
        'total_position', raw_total_position,
        g.position_attack_periods, g.position_defend_periods
    )

    # Layer2A：小盘 vs 成长
    _t = time.time()
    score_rel = get_relative_strength_score(signal_date)
    if _diag:
        log.info('[首日诊断]   rel_strength=%s (%.2fs)' % (score_rel, time.time() - _t))
    _t = time.time()
    score_turnover = get_turnover_score(signal_date)
    if _diag:
        log.info('[首日诊断]   turnover=%s (%.2fs)' % (score_turnover, time.time() - _t))
    layer2_score_total = safe_score(score_rel) + safe_score(score_turnover)
    raw_smallcap_weight = map_smallcap_weight(layer2_score_total)

    confirmed_smallcap_weight = apply_confirmation_delay_online(
        'smallcap_weight', raw_smallcap_weight,
        g.position_attack_periods, g.position_defend_periods
    )

    # Layer2B：可转债腿
    raw_conbond_weight = map_conbond_weight(safe_score(score_conbond))
    confirmed_conbond_weight = apply_confirmation_delay_online(
        'conbond_weight', raw_conbond_weight,
        g.position_attack_periods, g.position_defend_periods
    )

    # Factor Health
    factor_score = get_factor_health_score(signal_date)
    raw_active_allocation = map_active_allocation(safe_score(factor_score))
    confirmed_active_allocation = apply_confirmation_delay_online(
        'active_allocation', raw_active_allocation,
        g.factor_attack_periods, g.factor_defend_periods
    )

    return {
        'signal_date': signal_date,
        'score_liquidity': score_liq,
        'score_margin': score_margin,
        'score_conbond': score_conbond,
        'layer1_failed_count': failed_count,
        'layer1_score_total': layer1_score_total,
        'raw_total_position': raw_total_position,
        'confirmed_total_position': confirmed_total_position,
        'score_rel': score_rel,
        'score_turnover': score_turnover,
        'layer2_score_total': layer2_score_total,
        'raw_smallcap_weight': raw_smallcap_weight,
        'confirmed_smallcap_weight': confirmed_smallcap_weight,
        'confirmed_growth_weight': 1.0 - confirmed_smallcap_weight,
        'raw_conbond_weight': raw_conbond_weight,
        'confirmed_conbond_weight': confirmed_conbond_weight,
        'factor_score': factor_score,
        'raw_active_allocation': raw_active_allocation,
        'confirmed_active_allocation': confirmed_active_allocation,
        'score_trend': score_trend,  # [V2.9]
    }


def get_target_allocation(market_state):
    total_position = market_state['confirmed_total_position']

    # [V2.13.2] 转债腿权重来源切换：固定值 or 2B动态信号
    if getattr(g, 'enable_conbond_dynamic_weight', True):
        conbond_weight = market_state['confirmed_conbond_weight']
    else:
        conbond_weight = g.conbond_fixed_weight

    smallcap_weight = market_state['confirmed_smallcap_weight']
    growth_weight = 1.0 - smallcap_weight
    active_allocation = market_state['confirmed_active_allocation']

    non_conbond = 1.0 - conbond_weight
    smallcap_active_final = non_conbond * smallcap_weight * active_allocation
    smallcap_passive_final = non_conbond * smallcap_weight * (1.0 - active_allocation)
    growth_final = non_conbond * growth_weight

    return {
        'total_position_coef': total_position,
        'conbond_final': conbond_weight,
        'smallcap_active_final': smallcap_active_final,
        'smallcap_passive_final': smallcap_passive_final,
        'growth_final': growth_final,
        'conbond_final_actual': conbond_weight * total_position,
        'smallcap_active_final_actual': smallcap_active_final * total_position,
        'smallcap_passive_final_actual': smallcap_passive_final * total_position,
        'growth_final_actual': growth_final * total_position,
        'cash_buffer': 1.0 - total_position,
    }


# ============================================================
# Kernel：Layer1 三信号
# [FIX V2.4] 所有信号函数失败时返回 None（不再静默返回0），
# 由上层统计失败数量并触发"失败即保守"
# ============================================================

def get_trend_score(signal_date):
    """
    [V2.9] 价格趋势信号：沪深300 vs 200日移动平均线
    Layer1第四个信号，唯一回答"价格在往哪走"的维度。

    设计选择：
    - 用沪深300而非中证1000：Layer1是全市场环境判断，沪深300是A股
      最权威的全市场基准，与流动性/两融/转债估值三个全市场信号逻辑一致
    - 不加确认延迟：200日均线本身是长窗口信号，穿越低频（年均2-3次），
      自带平滑效果，不需要额外延迟
    - 阈值±3%：价格需要显著穿越均线才触发，避免在均线附近频繁抖动

    对2024年8月满仓问题的修复效果：
    8月13日确认满仓时，沪深300价格仍在200日均线下方约8%，趋势信号
    打-1，Layer1总分从+1降到0，仓位从95%降到60%，避免了满仓冲进
    下降通道的问题。
    """
    try:
        count = 210  # 200日均线 + 10日余量
        price_df = get_price(
            '000300.XSHG',
            end_date=signal_date,
            count=count,
            fields=['close'],
            panel=False
        )

        if price_df is None or price_df.empty or len(price_df) < 200:
            log.warning('趋势信号：沪深300价格数据不足200日，返回None')
            return None

        close = price_df['close'].dropna()
        if len(close) < 200:
            return None

        current_price = close.iloc[-1]
        ma200 = close.tail(200).mean()

        if ma200 <= 0:
            return None

        ratio = current_price / ma200 - 1.0  # 相对均线偏离度

        if ratio > 0.03:
            return 1    # 价格显著在均线上方：趋势向上
        elif ratio < -0.03:
            return -1   # 价格显著在均线下方：趋势向下
        else:
            return 0    # 在±3%区间内：中性

    except Exception as e:
        log.warning('趋势信号计算失败 | %s' % e)
        return None


def get_liquidity_score(signal_date):
    try:
        end_date = date_to_str(signal_date)
        start_date = date_to_str(signal_date - datetime.timedelta(days=100))

        q = query(macro.MAC_LEND_RATE).filter(
            macro.MAC_LEND_RATE.day >= start_date,
            macro.MAC_LEND_RATE.day <= end_date,
            macro.MAC_LEND_RATE.market_id == 5,
            macro.MAC_LEND_RATE.term_id == 7
        )
        df = macro.run_query(q)

        if df is None or df.empty:
            log.warning('流动性信号：MAC_LEND_RATE 查询为空')
            return None

        df['day'] = pd.to_datetime(df['day'])
        shibor_1w = df.set_index('day')['interest_rate'].sort_index()

        policy_rate = get_policy_rate(signal_date)
        spread = shibor_1w - policy_rate
        spread_ma20 = spread.rolling(20).mean().iloc[-1]

        if pd.isna(spread_ma20):
            return None

        if spread_ma20 <= 0:
            return 1
        elif spread_ma20 > 0.20:
            return -1
        else:
            return 0

    except Exception as e:
        log.warning('流动性信号计算失败 | %s' % e)
        return None


def get_policy_rate(date):
    d = to_date_safe(date)
    policy_rate_changes = [
        (datetime.date(2022, 8, 15), 2.00),
        (datetime.date(2023, 6, 13), 1.90),
        (datetime.date(2023, 8, 15), 1.80),
        (datetime.date(2024, 7, 22), 1.70),
        (datetime.date(2024, 9, 27), 1.50),
        (datetime.date(2025, 5,  8), 1.40),
    ]
    if getattr(g, 'enable_2018_compat', False):
        policy_rate_changes = [
            (datetime.date(2017, 2,   3), 2.35),
            (datetime.date(2017, 3,  16), 2.45),
            (datetime.date(2017, 12, 14), 2.50),
            (datetime.date(2018, 3,  22), 2.55),
            (datetime.date(2019, 11, 18), 2.50),
            (datetime.date(2020, 2,   3), 2.40),
            (datetime.date(2020, 3,  30), 2.20),
            (datetime.date(2022, 1,  17), 2.10),
        ] + policy_rate_changes
        current_rate = 2.25
    else:
        current_rate = 2.00
    for change_date, rate in policy_rate_changes:
        if d >= change_date:
            current_rate = rate
    return current_rate


def get_margin_score(signal_date):
    try:
        end_date = date_to_str(signal_date)
        start_date = date_to_str(signal_date - datetime.timedelta(days=160))

        q = query(finance.STK_MT_TOTAL).filter(
            finance.STK_MT_TOTAL.date >= start_date,
            finance.STK_MT_TOTAL.date <= end_date
        )
        df = finance.run_query(q)

        if df is None or df.empty:
            log.warning('两融信号：STK_MT_TOTAL 查询为空')
            return None

        # [FIX V2.4] 移除"自动取最后一个数值列"的危险猜测：
        # fin_sec_value 不存在就明确失败，绝不静默用错误的列
        if 'fin_sec_value' not in df.columns:
            log.warning('!!! 两融信号：fin_sec_value 字段不存在，'
                        '表结构可能已变更，请核对聚宽文档。columns=%s !!!'
                        % list(df.columns))
            return None

        df['date'] = pd.to_datetime(df['date'])
        daily_total = df.groupby('date')['fin_sec_value'].sum().sort_index()

        change_nd = daily_total.diff(10)
        rolling_mean = change_nd.rolling(60).mean()
        rolling_std = change_nd.rolling(60).std()
        z = ((change_nd - rolling_mean) / rolling_std).iloc[-1]

        if pd.isna(z):
            return None

        if z >= 0.5:
            return 1
        elif z <= -0.5:
            return -1
        else:
            return 0

    except Exception as e:
        log.warning('两融信号计算失败 | %s' % e)
        return None


def get_conbond_score(signal_date):
    if not g.enable_conbond_signal:
        return 0

    key = date_to_str(signal_date)
    if key in g.conbond_cache:
        return g.conbond_cache[key]

    try:
        trade_days = get_trade_days(end_date=signal_date, count=760)
        if trade_days is None or len(trade_days) < 60:
            return None

        records = []
        sampled_days = list(trade_days[::5])
        if trade_days[-1] not in sampled_days:
            sampled_days.append(trade_days[-1])

        missing_days = [d for d in sampled_days if date_to_str(d) not in g.cb_day_cache]
        if len(missing_days) >= 3:
            # 聚宽云端安全批量预热（每批3日约1500行 < 3000行上限；首批异常或超4秒立即熔断退回单日查询）
            _batch_hits = 0
            for i in range(0, len(missing_days), 3):
                chunk = missing_days[i:i + 3]
                chunk_strs = [date_to_str(d) for d in chunk]
                _tb = time.time()
                try:
                    qc = query(
                        bond.CONBOND_DAILY_CONVERT.date,
                        bond.CONBOND_DAILY_CONVERT.convert_premium_rate,
                    ).filter(bond.CONBOND_DAILY_CONVERT.date.in_(chunk_strs))
                    dfc = bond.run_query(qc)
                    qp = query(
                        bond.CONBOND_DAILY_PRICE.date,
                        bond.CONBOND_DAILY_PRICE.close,
                    ).filter(bond.CONBOND_DAILY_PRICE.date.in_(chunk_strs))
                    dfp = bond.run_query(qp)
                    _dt_b = time.time() - _tb
                    if (dfc is not None and not dfc.empty and len(dfc) < 2900
                            and dfp is not None and not dfp.empty and len(dfp) < 2900):
                        dfc = dfc.copy()
                        dfp = dfp.copy()
                        dfc['_dk'] = dfc['date'].apply(date_to_str)
                        dfp['_dk'] = dfp['date'].apply(date_to_str)
                        prem_med = dfc.groupby('_dk')['convert_premium_rate'].median().to_dict()
                        px_med = dfp.groupby('_dk')['close'].median().to_dict()
                        _matched = 0
                        for dk in chunk_strs:
                            if dk in prem_med and dk in px_med:
                                g.cb_day_cache[dk] = (prem_med[dk], px_med[dk])
                                _matched += 1
                        _batch_hits += _matched
                        if i == 0 and (_matched == 0 or _dt_b > 4.0):
                            log.info('[首日诊断]   conbond 首批批量预热未达速(matched=%d, %.2fs)，自动切回单日查询' % (_matched, _dt_b))
                            break
                    elif i == 0:
                        log.info('[首日诊断]   conbond 首批批量返回超限或空(c=%s, p=%s)，自动切回单日查询'
                                 % (len(dfc) if dfc is not None else -1, len(dfp) if dfp is not None else -1))
                        break
                except Exception as _be:
                    if i == 0:
                        log.info('[首日诊断]   conbond 批量预热异常(%s)，自动切回单日查询' % _be)
                        break
            if getattr(g, 'day_count', 1) == 0:
                log.info('[首日诊断]   conbond 批量预热命中 %d/%d 日' % (_batch_hits, len(missing_days)))

        for d in sampled_days:
            # [FIX V2.4] 增量缓存：每个采样日的中位数只算一次，跨调仓日复用
            d_key = date_to_str(d)
            if d_key in g.cb_day_cache:
                premium, price = g.cb_day_cache[d_key]
            else:
                premium = get_conbond_daily_median_premium(d)
                price = get_conbond_daily_median_price(d)
                g.cb_day_cache[d_key] = (premium, price)

            if premium is None or price is None:
                continue
            records.append({'date': d, 'premium': premium, 'price': price})

        if len(records) < 30:
            g.conbond_cache[key] = None
            return None

        df = pd.DataFrame(records).sort_values('date')
        premium_series = df['premium']
        price_series = df['price']

        current_premium = premium_series.iloc[-1]
        current_price = price_series.iloc[-1]

        premium_pctl = (premium_series <= current_premium).mean()
        price_pctl = (price_series <= current_price).mean()

        if premium_pctl >= 0.70 and price_pctl >= 0.70:
            score = -1
        elif premium_pctl <= 0.30 and price_pctl <= 0.30:
            score = 1
        else:
            score = 0

        g.conbond_cache[key] = score
        return score

    except Exception as e:
        log.warning('可转债估值信号计算失败 | %s' % e)
        g.conbond_cache[key] = None
        return None


def get_conbond_daily_median_premium(date):
    try:
        q = query(bond.CONBOND_DAILY_CONVERT).filter(
            bond.CONBOND_DAILY_CONVERT.date == date
        )
        df = bond.run_query(q)
        if df is None or df.empty:
            return None
        premium_col = find_first_existing_col(df, ['convert_premium_rate', 'premium_rate'])
        if premium_col is None:
            return None
        return df[premium_col].median()
    except Exception:
        return None


def get_conbond_daily_median_price(date):
    try:
        q = query(bond.CONBOND_DAILY_PRICE).filter(
            bond.CONBOND_DAILY_PRICE.date == date
        )
        df = bond.run_query(q)
        if df is None or df.empty:
            return None
        price_col = find_first_existing_col(df, ['close', 'price', 'last_price'])
        if price_col is None:
            return None
        return df[price_col].median()
    except Exception:
        return None


# ============================================================
# Kernel：Layer2A
# ============================================================

def get_relative_strength_score(signal_date):
    try:
        count = g.rel_strength_window + g.rel_strength_ma + 5

        csi = get_price(g.csi1000_code, end_date=signal_date, count=count,
                        fields=['close'], panel=False)
        sse = get_price(g.sse50_code, end_date=signal_date, count=count,
                        fields=['close'], panel=False)

        if csi is None or sse is None or csi.empty or sse.empty:
            return None

        csi_close = csi['close']
        sse_close = sse['close']

        csi_ret60 = csi_close.pct_change(g.rel_strength_window)
        sse_ret60 = sse_close.pct_change(g.rel_strength_window)

        diff = csi_ret60 - sse_ret60
        diff_ma = diff.rolling(g.rel_strength_ma).mean()
        slope = diff_ma.diff()

        latest_diff = diff.iloc[-1]
        latest_slope = slope.iloc[-1]

        if pd.isna(latest_diff) or pd.isna(latest_slope):
            return None

        if latest_diff >= g.rel_strength_upper and latest_slope > 0:
            return 1
        elif latest_diff <= g.rel_strength_lower and latest_slope < 0:
            return -1
        else:
            return 0

    except Exception as e:
        log.warning('相对强弱信号计算失败 | %s' % e)
        return None


def get_turnover_score(signal_date):
    if not g.enable_turnover_signal:
        return 0

    key = date_to_str(signal_date)
    if key in g.turnover_cache:
        return g.turnover_cache[key]

    try:
        trade_days = get_trade_days(end_date=signal_date, count=g.turnover_lookback + 5)
        if trade_days is None or len(trade_days) < 60:
            g.turnover_cache[key] = None
            return None

        avg_turnovers = []
        sampled_days = list(trade_days[::5])
        if trade_days[-1] not in sampled_days:
            sampled_days.append(trade_days[-1])

        for d in sampled_days:
            # [FIX V2.4] 增量缓存
            d_key = date_to_str(d)
            if d_key in g.turnover_day_cache:
                avg_t = g.turnover_day_cache[d_key]
            else:
                avg_t = get_index_avg_turnover(g.csi1000_code, d)
                g.turnover_day_cache[d_key] = avg_t

            if avg_t is not None:
                avg_turnovers.append(avg_t)

        if len(avg_turnovers) < 30:
            g.turnover_cache[key] = None
            return None

        current = avg_turnovers[-1]
        pctl = (pd.Series(avg_turnovers) <= current).mean()

        # [V2.13.3] 拥挤度信号方向开关，用于单变量对照实验
        # 'contrarian'(默认，原设计)：换手率历史高位=拥挤=风险高=-1；
        #   历史低位=不拥挤=有空间=+1。逻辑是"避免追高、逢冷布局"的
        #   逆向风控思路。
        # 'momentum'：换手率历史高位=资金关注度高=+1；历史低位=无人
        #   问津=-1。逻辑是"追随资金真实兴趣"的顺势思路，和成长腿的
        #   动量轮动、趋势信号保持同一套哲学。
        # 切换方式：把 g.turnover_signal_direction 从 'contrarian' 改成
        # 'momentum'，其余代码不动，跑一遍对比两版历史表现。
        if getattr(g, 'turnover_signal_direction', 'contrarian') == 'momentum':
            if pctl >= g.turnover_pctl_high:
                score = 1
            elif pctl <= g.turnover_pctl_low:
                score = -1
            else:
                score = 0
        else:
            if pctl >= g.turnover_pctl_high:
                score = -1
            elif pctl <= g.turnover_pctl_low:
                score = 1
            else:
                score = 0

        g.turnover_cache[key] = score
        return score

    except Exception as e:
        log.warning('拥挤度信号计算失败 | %s' % e)
        g.turnover_cache[key] = None
        return None


def get_index_avg_turnover(index_code, date):
    try:
        stocks = get_index_stocks(index_code, date=date)
        if not stocks:
            return None

        vals = []
        batch_size = 1000
        for i in range(0, len(stocks), batch_size):
            batch = stocks[i:i + batch_size]
            val = get_valuation(batch, start_date=date, end_date=date,
                                fields=['turnover_ratio'])
            if val is not None and not val.empty:
                vals.append(val['turnover_ratio'])

        if not vals:
            return None
        return pd.concat(vals).mean()
    except Exception:
        return None


# ============================================================
# Kernel：Factor Health
# ============================================================

def get_factor_health_score(signal_date):
    if not g.enable_factor_health_signal:
        return 1
    # 当 active_min_allocation >= 1.0 时 map_active_allocation 恒返回 1.0，跳过全市场耗时回算（结果100%一致，聚宽提速5倍+）
    if float(getattr(g, 'active_min_allocation', 0.0) or 0.0) >= 1.0:
        return 1

    key = date_to_str(signal_date)
    if key in g.factor_cache:
        return g.factor_cache[key]

    try:
        need_periods = g.factor_rolling_periods + 2
        count_days = need_periods * g.rebalance_days + 30

        trade_days = list(get_trade_days(end_date=signal_date, count=count_days))
        if len(trade_days) < (g.factor_rolling_periods + 1) * g.rebalance_days:
            g.factor_cache[key] = None
            return None

        rebalance_dates = trade_days[::g.rebalance_days]
        spread_list = []

        for i in range(len(rebalance_dates) - 1):
            rebal_date = rebalance_dates[i]
            next_rebal_date = rebalance_dates[i + 1]

            if to_date_safe(next_rebal_date) > signal_date:
                continue

            # [FIX V2.4] 增量缓存：同一对(起始日,结束日)的价差只算一次
            spread_key = (date_to_str(rebal_date), date_to_str(next_rebal_date))
            if spread_key in g.factor_spread_cache:
                spread = g.factor_spread_cache[spread_key]
            else:
                spread = calc_smallcap_size_spread(rebal_date, next_rebal_date)
                g.factor_spread_cache[spread_key] = spread

            if spread is not None and not pd.isna(spread):
                spread_list.append(spread)

        if len(spread_list) < g.factor_rolling_periods:
            g.factor_cache[key] = None
            return None

        recent_spreads = spread_list[-g.factor_rolling_periods:]
        rolling_cum_spread = np.prod([1.0 + x for x in recent_spreads]) - 1.0

        if rolling_cum_spread > g.factor_positive_threshold:
            score = 1
        elif rolling_cum_spread < g.factor_negative_threshold:
            score = -1
        else:
            score = 0

        g.factor_cache[key] = score
        return score

    except Exception as e:
        log.warning('因子有效性信号计算失败 | %s' % e)
        g.factor_cache[key] = None
        return None


def calc_smallcap_size_spread(rebal_date, next_rebal_date):
    try:
        constituents = get_index_stocks(g.csi1000_code, date=rebal_date)
        if not constituents:
            return None

        val_list = []
        batch_size = 200
        for i in range(0, len(constituents), batch_size):
            batch = constituents[i:i + batch_size]
            val = get_valuation(batch, start_date=rebal_date, end_date=rebal_date,
                                fields=['circulating_market_cap', 'turnover_ratio'])
            if val is not None and not val.empty:
                val_list.append(val)

        if not val_list:
            return None

        val_df = pd.concat(val_list)
        val_df = val_df[val_df['turnover_ratio'] >= g.min_turnover_ratio]

        if len(val_df) < g.quintile_n * 10:
            return None

        val_df = val_df.sort_values('circulating_market_cap')
        val_df['quintile'] = pd.qcut(val_df['circulating_market_cap'],
                                     g.quintile_n, labels=False, duplicates='drop')

        smallest = val_df[val_df['quintile'] == 0]['code'].tolist()
        largest = val_df[val_df['quintile'] == val_df['quintile'].max()]['code'].tolist()

        small_ret = get_group_holding_return(smallest, rebal_date, next_rebal_date)
        large_ret = get_group_holding_return(largest, rebal_date, next_rebal_date)

        if pd.isna(small_ret) or pd.isna(large_ret):
            return None

        return small_ret - large_ret
    except Exception:
        return None


def get_group_holding_return(stock_list, start_date, end_date):
    if not stock_list:
        return np.nan
    try:
        price_df = get_price(stock_list, start_date=start_date, end_date=end_date,
                             fields=['close'], panel=False)
        if price_df is None or price_df.empty:
            return np.nan

        pivot = price_df.pivot(index='time', columns='code', values='close')
        if len(pivot) < 2:
            return np.nan

        returns = pivot.iloc[-1] / pivot.iloc[0] - 1.0
        return returns.replace([np.inf, -np.inf], np.nan).dropna().mean()
    except Exception:
        return np.nan


# ============================================================
# Kernel：映射函数
# ============================================================

def map_position_coefficient(score):
    """
    [V2.9] 四信号总分(-4到+4)映射到仓位系数，新增0.8中间进攻档。
    满仓门槛从≥+1提升到≥+2，需要至少两个信号同时正向才满仓。
    这直接修复了"资金面转好但价格趋势仍向下时被满仓"的问题。

    ≥ +2 → 1.0  满仓（多维度确认的进攻）
      +1 → 0.8  中间进攻档（单维度转好，谨慎加仓）
       0 → 0.6  中性
      -1 → 0.3  防御
    ≤ -2 → 0.3  防御
    """
    if score >= 2:
        return 1.0
    elif score == 1:
        return 0.8
    elif score <= -1:
        return 0.3
    else:
        return 0.6


def map_conbond_weight(score):
    if score >= 1:
        return 0.40
    elif score <= -1:
        return 0.15
    else:
        return 0.30


def map_smallcap_weight(score):
    if score >= 1:
        return 0.70
    elif score <= -1:
        return 0.30
    else:
        return 0.50


def map_active_allocation(factor_score):
    floor = float(getattr(g, 'active_min_allocation', 0.0) or 0.0)
    floor = min(1.0, max(0.0, floor))
    if factor_score >= 1:
        return 1.0
    elif factor_score <= -1:
        return floor
    else:
        return max(0.5, floor)


def safe_score(x):
    if x is None or pd.isna(x):
        return 0
    return int(x)


# ============================================================
# 小市值主动 Alpha Engine
# ============================================================

def _select_smallcap_active_targets(context, signal_date, target_weight):
    log.info('')
    log.info('========== 小市值主动分支选股 ==========')

    stocks = get_base_stock_pool(signal_date)
    log.info('原始股票池数量: %s' % len(stocks))

    stocks = filter_trade_status(context, stocks, signal_date)
    log.info('交易状态过滤后数量: %s' % len(stocks))

    if not stocks:
        return []

    df = get_fundamental_data(stocks, signal_date)
    if df is None or df.empty:
        log.info('基本面数据为空，清理主动持仓。')
        return []

    df = apply_fundamental_filters(df)
    if df is None or df.empty:
        log.info('基本面过滤后为空，清理主动持仓。')
        return []

    df = add_price_money_factors(df, signal_date)
    if df is None or df.empty:
        log.info('价格成交额数据为空，清理主动持仓。')
        return []

    df = apply_price_filters(df)
    if df is None or df.empty:
        log.info('价格过滤后为空，清理主动持仓。')
        return []

    df = calc_factor_scores(df)
    df = add_light_quality_penalty(df)
    df = apply_stopfall_and_rotation_penalty(df)

    df = df.sort_values('score', ascending=False)
    log_top_candidates(df)

    target_num = get_dynamic_hold_num(context, target_weight)
    g.buffer_num, g.extra_keep_buffer = get_dynamic_buffer_params(target_num)

    log.info('小市值主动动态持仓数: %s' % target_num)
    log.info('动态buffer参数: target %s | buffer %s | extra_buffer %s'
             % (target_num, g.buffer_num, g.extra_keep_buffer))

    return select_with_buffer(context, df, target_num)


def run_smallcap_active_branch(context, signal_date, target_weight):
    target_stocks = _select_smallcap_active_targets(context, signal_date, target_weight)
    if not target_stocks:
        clear_smallcap_active_positions(context)
        return
    rebalance_smallcap_positions(context, target_stocks, target_weight)


def get_base_stock_pool(date):
    all_sec = get_all_securities(types=['stock'], date=date)
    stocks = list(all_sec.index)
    filtered = []

    for s in stocks:
        if g.exclude_star_bj:
            if s.startswith('688') or s.startswith('8') or s.startswith('4'):
                continue
        if g.exclude_chinext:
            if s.startswith('300') or s.startswith('301'):
                continue

        try:
            start_date = all_sec.loc[s, 'start_date']
            if isinstance(start_date, pd.Timestamp):
                start_date = start_date.date()
            listed_days = (to_date_safe(date) - start_date).days
            if listed_days < g.min_list_days:
                continue
        except Exception:
            pass

        filtered.append(s)

    return filtered


def filter_trade_status(context, stocks, signal_date):
    current_data = get_current_data()
    result = []

    for stock in stocks:
        try:
            cd = current_data[stock]
            if cd.paused:
                continue
            name = cd.name
            if 'ST' in name or '*' in name or '退' in name:
                continue
            if cd.last_price >= cd.high_limit:
                continue
            if cd.last_price <= cd.low_limit:
                continue
            result.append(stock)
        except Exception:
            continue

    return result


def get_fundamental_data(stocks, date):
    try:
        q = query(
            valuation.code, valuation.market_cap, valuation.circulating_market_cap,
            valuation.pe_ratio, valuation.pb_ratio, valuation.turnover_ratio,
            indicator.roe, indicator.roa,
            indicator.gross_profit_margin, indicator.net_profit_margin
        ).filter(valuation.code.in_(stocks))

        df = get_fundamentals(q, date=date)
        if df is None or df.empty:
            return pd.DataFrame()

        df = df.drop_duplicates('code').set_index('code')
        return df
    except Exception as e:
        log.info('基本面数据获取失败 | %s' % e)
        return pd.DataFrame()


def apply_fundamental_filters(df):
    cap_field = get_cap_field()   # [FIX V2.4] 市值口径由开关决定，默认总市值

    before = len(df)
    df = df.copy()
    df = df.dropna(subset=[cap_field])

    df1 = df[
        (df[cap_field] >= g.min_market_cap) &
        (df[cap_field] <= g.max_market_cap)
    ]
    log.info('市值过滤(%s): %s -> %s' % (cap_field, before, len(df1)))

    before = len(df1)
    df2 = df1.copy()
    if 'pe_ratio' in df2.columns:
        df2 = df2[((df2['pe_ratio'] > 0) & (df2['pe_ratio'] <= g.max_pe)) |
                  (df2['pe_ratio'].isna())]
    if 'pb_ratio' in df2.columns:
        df2 = df2[((df2['pb_ratio'] > 0) & (df2['pb_ratio'] <= g.max_pb)) |
                  (df2['pb_ratio'].isna())]
    log.info('估值过滤: %s -> %s' % (before, len(df2)))

    before = len(df2)
    df3 = df2.copy()
    if 'roe' in df3.columns:
        df3 = df3[(df3['roe'].isna()) | (df3['roe'] >= g.min_roe)]
    if 'gross_profit_margin' in df3.columns:
        df3 = df3[(df3['gross_profit_margin'].isna()) |
                  (df3['gross_profit_margin'] >= g.min_gross_profit_margin)]
    log.info('盈利质量过滤: %s -> %s' % (before, len(df3)))

    return df3


def add_price_money_factors(df, date):
    stocks = list(df.index)
    price_data = get_price_panel(stocks, date, count=80)

    if price_data is None:
        return pd.DataFrame()

    close_panel = price_data.get('close', None)
    money_panel = price_data.get('money', None)

    if close_panel is None or money_panel is None or close_panel.empty or money_panel.empty:
        return pd.DataFrame()

    # [FIX V2.4] resid_vol_20 造假修复：恢复真实的"相对中证1000回归残差
    # 波动率"计算。先取基准指数同窗口收益序列，逐股做一元回归取残差std。
    bench_ret20 = get_benchmark_ret_series(date, count=80)

    result = df.copy()
    records = []

    for stock in stocks:
        if stock not in close_panel.columns:
            continue

        close = close_panel[stock].dropna()
        money = money_panel[stock].dropna() if stock in money_panel.columns else pd.Series(dtype=float)

        if len(close) < 61 or len(money) < 20:
            continue

        ret_3 = close.iloc[-1] / close.iloc[-4] - 1.0 if len(close) >= 4 else np.nan
        ret_5 = close.iloc[-1] / close.iloc[-6] - 1.0 if len(close) >= 6 else np.nan
        ret_10 = close.iloc[-1] / close.iloc[-11] - 1.0 if len(close) >= 11 else np.nan
        ret_20 = close.iloc[-1] / close.iloc[-21] - 1.0 if len(close) >= 21 else np.nan
        ret_60 = close.iloc[-1] / close.iloc[-61] - 1.0 if len(close) >= 61 else np.nan

        daily_ret = close.pct_change().dropna()
        vol_20 = daily_ret.tail(20).std()

        # [FIX V2.4] 真实残差波动率
        resid_vol_20 = calc_resid_vol_single(daily_ret.tail(20), bench_ret20)
        if pd.isna(resid_vol_20):
            resid_vol_20 = vol_20  # 回归失败时才退化为总波动率，并非默认

        avg_money_20 = money.tail(20).mean() / 10000.0

        ma20 = close.tail(20).mean()
        ma_gap = close.iloc[-1] / ma20 - 1.0 if ma20 > 0 else np.nan

        max20 = close.tail(20).max()
        drawdown20 = close.iloc[-1] / max20 - 1.0 if max20 > 0 else np.nan

        stop_fall_score = 0
        if ret_3 > 0:
            stop_fall_score += 1
        if ret_5 > -0.03:
            stop_fall_score += 1
        if ma_gap > -0.05:
            stop_fall_score += 1

        records.append({
            'code': stock,
            'ret_3': ret_3, 'ret_5': ret_5, 'ret_10': ret_10,
            'ret_20': ret_20, 'ret_60': ret_60,
            'vol_20': vol_20, 'resid_vol_20': resid_vol_20,
            'avg_money_20': avg_money_20,
            'ma_gap': ma_gap, 'drawdown20': drawdown20,
            'stop_fall_score': stop_fall_score,
        })

    if not records:
        return pd.DataFrame()

    factor_df = pd.DataFrame(records).set_index('code')
    result = result.join(factor_df, how='inner')
    return result


def get_benchmark_ret_series(date, count=80):
    """[FIX V2.4] 获取基准(中证1000)日收益序列，供残差波动率回归使用"""
    try:
        bench = get_price(g.csi1000_code, end_date=date, count=count,
                          fields=['close'], panel=False)
        if bench is None or bench.empty:
            return None
        bench_close = bench['close']
        return bench_close.pct_change().dropna().tail(20)
    except Exception:
        return None


def calc_resid_vol_single(stock_ret, bench_ret):
    """[FIX V2.4] 单只股票相对基准的回归残差波动率"""
    try:
        if bench_ret is None or len(bench_ret) < 10:
            return np.nan

        joined = pd.concat([stock_ret, bench_ret], axis=1, join='inner').dropna()
        if len(joined) < 10:
            return np.nan

        y = joined.iloc[:, 0].values
        x = joined.iloc[:, 1].values

        var_x = np.var(x)
        if var_x == 0:
            return np.nan

        beta = np.mean((x - np.mean(x)) * (y - np.mean(y))) / var_x
        alpha = np.mean(y) - beta * np.mean(x)
        resid = y - alpha - beta * x
        return np.std(resid)
    except Exception:
        return np.nan


def get_price_panel(stocks, date, count=80):
    if not stocks:
        return None

    all_raw = []
    batch_size = 200
    for i in range(0, len(stocks), batch_size):
        batch = stocks[i:i + batch_size]
        try:
            raw = get_price(batch, end_date=date, count=count,
                            fields=['close', 'money'], panel=False)
            if raw is not None and not raw.empty:
                all_raw.append(raw)
        except Exception:
            continue

    if not all_raw:
        return None

    raw = pd.concat(all_raw)
    if 'time' not in raw.columns or 'code' not in raw.columns:
        raw = raw.reset_index()
    if 'time' not in raw.columns or 'code' not in raw.columns:
        return None

    try:
        close_panel = raw.pivot(index='time', columns='code', values='close')
        money_panel = raw.pivot(index='time', columns='code', values='money')
    except Exception:
        return None

    return {'close': close_panel, 'money': money_panel}


def apply_price_filters(df):
    df = df.copy()

    before = len(df)
    df = df[(df['avg_money_20'] >= g.min_avg_money_20) &
            (df['avg_money_20'] <= g.max_avg_money_20)]
    log.info('流动性过滤: %s -> %s' % (before, len(df)))

    before = len(df)
    df = df[(df['ret_5'] < 0.35) & (df['ret_20'] < 0.70) &
            (df['ret_20'] > -0.45) & (df['ret_60'] > -0.60)]
    log.info('短期过热/过弱过滤: %s -> %s' % (before, len(df)))

    before = len(df)
    df = df[(df['ret_20'] > -0.15) | (df['stop_fall_score'] >= 1)]
    log.info('个股止跌确认过滤: %s -> %s' % (before, len(df)))

    before = len(df)
    if len(df) > 20:
        vol_cut = df['vol_20'].quantile(0.95)
        df = df[df['vol_20'] <= vol_cut]
    log.info('极端波动过滤: %s -> %s' % (before, len(df)))

    return df


def calc_factor_scores(df):
    df = df.copy()
    cap_field = get_cap_field()   # [FIX V2.4] 打分口径与过滤口径保持一致

    df['score_size'] = -zscore_winsorize(df[cap_field])
    df['score_liquidity'] = -zscore_winsorize(df['avg_money_20'])
    df['score_risk'] = -zscore_winsorize(df['vol_20'])
    df['score_resid_risk'] = -zscore_winsorize(df['resid_vol_20'])

    w_rev = float(getattr(g, 'weight_reversal', 0.0) or 0.0)
    w_turn = float(getattr(g, 'weight_turnover', 0.0) or 0.0)

    base_score = (
        g.weight_size * df['score_size'] +
        g.weight_liquidity * df['score_liquidity'] +
        g.weight_risk * df['score_risk'] +
        g.weight_resid_risk * df['score_resid_risk']
    )
    if (w_rev + w_turn) <= 0.0:
        df['score'] = base_score
        return df

    extra = pd.Series(0.0, index=df.index)
    if w_rev > 0.0 and 'ret_20' in df.columns:
        df['score_reversal'] = -zscore_winsorize(df['ret_20']).fillna(0.0)
        extra = extra + w_rev * df['score_reversal']
    if w_turn > 0.0 and 'turnover_ratio' in df.columns and not df['turnover_ratio'].isna().all():
        df['score_turnover'] = -zscore_winsorize(df['turnover_ratio']).fillna(0.0)
        extra = extra + w_turn * df['score_turnover']

    total_w = g.weight_size + g.weight_liquidity + g.weight_risk + g.weight_resid_risk + w_rev + w_turn
    df['score'] = (base_score + extra) / max(total_w, 1e-6)
    return df


def add_light_quality_penalty(df):
    df = df.copy()
    penalty = pd.Series(0.0, index=df.index)

    if 'roe' in df.columns:
        penalty += np.where(df['roe'].fillna(0) < 0, 1.0, 0.0)
    if 'roa' in df.columns:
        penalty += np.where(df['roa'].fillna(0) < 0, 0.8, 0.0)
    if 'gross_profit_margin' in df.columns:
        penalty += np.where(df['gross_profit_margin'].fillna(0) < 5, 0.5, 0.0)
    if 'net_profit_margin' in df.columns:
        penalty += np.where(df['net_profit_margin'].fillna(0) < 0, 0.8, 0.0)

    df['quality_penalty'] = penalty
    df['score'] = df['score'] - g.quality_penalty_weight * df['quality_penalty']
    return df


def apply_stopfall_and_rotation_penalty(df):
    df = df.copy()
    penalty_mask = (df['ret_20'] < -0.10) & (df['stop_fall_score'] <= 1)
    penalty_count = int(penalty_mask.sum())
    df.loc[penalty_mask, 'score'] = df.loc[penalty_mask, 'score'] - 0.15
    log.info('轮动轻惩罚股票数量: %s' % penalty_count)
    return df


def get_dynamic_hold_num(context, target_weight):
    total_value = context.portfolio.total_value
    target_value = total_value * target_weight

    if target_value < 12000:
        return 1
    elif target_value < 25000:
        return 2
    elif target_value < 45000:
        return 3
    elif target_value < 70000:
        return 5
    else:
        return min(g.target_hold_num, 8)


def get_dynamic_buffer_params(target_num):
    if target_num <= 1:
        return 2, 2
    elif target_num <= 3:
        return 2, 2
    elif target_num <= 5:
        return 3, 3
    else:
        return 5, 5


def select_with_buffer(context, score_df, target_num):
    ranked = list(score_df.index)

    if target_num <= 0 or len(ranked) == 0:
        log.info('buffer保留数量: 0')
        log.info('最终目标组合数量: 0')
        return []

    current_positions = get_current_active_stock_positions(context)

    keep_zone_n = min(len(ranked), target_num + g.buffer_num + g.extra_keep_buffer)
    keep_zone = set(ranked[:keep_zone_n])

    selected = []
    for stock in current_positions:
        if len(selected) >= target_num:
            break
        if stock in keep_zone and stock in ranked and stock not in selected:
            selected.append(stock)

    keep_count = len(selected)

    for stock in ranked:
        if len(selected) >= target_num:
            break
        if stock not in selected:
            selected.append(stock)

    selected = selected[:target_num]

    log.info('buffer保留数量: %s' % keep_count)
    log.info('最终目标组合数量: %s' % len(selected))
    return selected


# ============================================================
# 执行层：主动股票
# ============================================================

def get_current_active_stock_positions(context):
    etf_set = set(getattr(g, 'etf_codes', []))
    result = []

    for stock in context.portfolio.positions.keys():
        pos = context.portfolio.positions[stock]
        if pos.total_amount <= 0:
            continue
        if stock in etf_set:
            continue
        if is_conbond_code(stock):
            continue
        if str(stock).startswith(('51', '56', '58', '15', '16')):
            continue
        result.append(stock)

    return result


def clear_smallcap_active_positions(context):
    current_positions = get_current_active_stock_positions(context)
    if not current_positions:
        log.info('当前无小市值主动持仓，无需清理。')
        return

    current_data = get_current_data()
    for stock in current_positions:
        if not is_sellable(stock, current_data):
            log.info('小市值主动归零，但暂不可卖出: %s' % stock)
            continue
        log.info('小市值主动归零，卖出: %s' % stock)
        order_target(stock, 0)


def rebalance_smallcap_positions(context, target_stocks, target_weight):
    log.info('')
    log.info('========== 小市值主动分支调仓执行 ==========')

    current_data = get_current_data()
    current_positions = get_current_active_stock_positions(context)

    total_value = context.portfolio.total_value
    target_total_value = total_value * target_weight

    if not target_stocks or target_total_value <= 0:
        clear_smallcap_active_positions(context)
        return

    target_num = len(target_stocks)
    single_target_value_raw = target_total_value / float(target_num)
    max_single_value = total_value * g.max_single_weight
    single_target_value = min(single_target_value_raw, max_single_value)

    log.info('组合总资产: %.2f' % total_value)
    log.info('小市值主动目标仓位: %.2f%%' % (target_weight * 100))
    log.info('目标持仓数量: %s' % target_num)
    log.info('单票目标权重: %.2f%%' % (single_target_value / total_value * 100))
    log.info('单票目标市值: %.2f' % single_target_value)

    for stock in current_positions:
        if stock not in target_stocks:
            if is_sellable(stock, current_data):
                log.info('卖出非目标持仓: %s' % stock)
                order_target(stock, 0)
            else:
                log.info('非目标持仓暂不可卖出: %s' % stock)

    for stock in target_stocks:
        if stock not in current_data:
            continue

        if not is_buyable(stock, current_data):
            if stock not in current_positions:
                log.info('目标股不可买入且当前无持仓，跳过: %s' % stock)
                continue

        price = current_data[stock].last_price
        if price is None or price <= 0:
            continue

        target_value = single_target_value
        target_shares = int(target_value / price / 100) * 100
        target_value_rounded = target_shares * price
        current_value = get_position_value(context, stock)

        if target_shares < 100:
            if current_value > 0 and is_sellable(stock, current_data):
                log.info('目标股数低于100股，清仓: %s' % stock)
                order_target(stock, 0)
            continue

        diff_value = abs(target_value_rounded - current_value)
        if diff_value < g.min_trade_value:
            continue

        if target_value_rounded > current_value:
            if price >= current_data[stock].high_limit:
                log.info('目标股涨停，无法买入: %s' % stock)
                continue
            log.info('买入/加仓: %s | 当前 %.2f -> 目标 %.2f'
                     % (stock, current_value, target_value_rounded))
        else:
            if price <= current_data[stock].low_limit:
                log.info('目标股跌停，无法卖出: %s' % stock)
                continue
            log.info('减仓: %s | 当前 %.2f -> 目标 %.2f'
                     % (stock, current_value, target_value_rounded))

        order_target(stock, target_shares)


def is_sellable(stock, current_data):
    try:
        cd = current_data[stock]
        if cd.paused:
            return False
        if cd.last_price <= cd.low_limit:
            return False
        return True
    except Exception:
        return False


def is_buyable(stock, current_data):
    try:
        cd = current_data[stock]
        if cd.paused:
            return False
        name = cd.name
        if 'ST' in name or '*' in name or '退' in name:
            return False
        if cd.last_price >= cd.high_limit:
            return False
        if cd.last_price <= cd.low_limit:
            return False
        return True
    except Exception:
        return False


# ============================================================
# 执行层：ETF
# ============================================================

def rebalance_etf_by_weight(context, etf, target_weight, label='ETF'):
    total_value = context.portfolio.total_value
    target_value = total_value * target_weight
    current_value = get_position_value(context, etf)

    log.info('%s 当前市值: %.2f | 目标市值: %.2f' % (label, current_value, target_value))

    if target_weight <= 0 or target_value <= 0:
        if current_value > 0:
            log.info('%s 目标归零，卖出: %s' % (label, etf))
            order_target_value(etf, 0)
        else:
            log.info('%s 目标为0，当前无持仓。' % label)
        return

    if target_value < g.min_etf_trade_value and current_value <= 0:
        log.info('%s 目标市值 %.2f 低于最小交易额 %.2f，且当前无持仓，跳过。'
                 % (label, target_value, g.min_etf_trade_value))
        return

    diff_value = abs(target_value - current_value)
    if diff_value < g.min_etf_trade_value:
        log.info('%s 调仓差额 %.2f 低于最小交易额 %.2f，跳过。'
                 % (label, diff_value, g.min_etf_trade_value))
        return

    price = get_latest_price(etf, context.previous_date)
    if price is None or price <= 0:
        log.info('%s 无法取得有效价格，跳过: %s' % (label, etf))
        return

    if target_value > current_value:
        log.info('买入/调增%s: %s | 当前 %.2f -> 目标 %.2f'
                 % (label, etf, current_value, target_value))
    else:
        log.info('卖出/调减%s: %s | 当前 %.2f -> 目标 %.2f'
                 % (label, etf, current_value, target_value))

    order_target_value(etf, target_value)


# ============================================================
# [V2.10] 缓冲池管理器：红利ETF条件性部署
# ============================================================

def get_buffer_value_weight(allocation, market_state):
    """
    计算红利ETF在总账户中的目标权重。
    逻辑：
    1. 满仓时缓冲池<5%，直接返回0不操作
    2. 大盘风格不占优时（confirmed_smallcap != 30%），返回0
    3. 两个条件同时满足：缓冲池 × 对应比例 = 红利实际仓位权重
    """
    if not getattr(g, 'enable_buffer_value', False):
        return 0.0

    total_pos = allocation['total_position_coef']

    # [V2.12] 移除smallcap风格条件，只看总仓位档位
    # 移除理由：total_pos和smallcap_w在本系统里高度正相关（都由市场
    # 情绪驱动），"仓位中性"和"小盘不占优"很少同时发生，V2.11加了
    # 风格条件后175个调仓日只触发7次(4.0%)，形同虚设。
    #
    # 更根本的逻辑修正："小盘强势时红利表现差"是机会成本问题，
    # 不是绝对亏损问题——小盘强势期红利多数时候仍在上涨，只是涨幅
    # 不如小盘。而缓冲池的对照组是货基(年化约1.5%)，不是小盘。
    # 只要红利涨幅>货基，部署就是划算的。
    # 真正需要规避的"红利绝对下跌"场景，已由总仓位信号管理。

    # 找最接近的档位比例（处理浮点数精度）
    ratio = 0.0
    for pos_key, r in g.buffer_value_ratio.items():
        if abs(total_pos - pos_key) < 0.01:
            ratio = r
            break

    if ratio <= 0:
        return 0.0

    buffer_pool = 1.0 - total_pos           # 缓冲池占总账户比例
    value_weight = buffer_pool * ratio       # 红利ETF目标权重
    return value_weight


def run_buffer_value_branch(context, allocation, market_state, extra_weight=0.0):
    """
    [V2.10] 缓冲池管理器执行函数。
    在四条主腿执行完之后调用，资金来自账户剩余现金。

    [V2.13.2] 新增 extra_weight 参数：接收成长腿在候选池动量全负时
    重定向过来的预算(见 run_growth_rotation_branch)，与缓冲池自身
    算出的权重合并成一次买入，避免两个来源分别对515080下单互相覆盖。
    extra_weight的触发逻辑独立于total_pos档位——即使总仓位是满仓
    (0.95，缓冲池自身权重为0)，只要成长候选全负，这笔预算依然应该
    找到红利ETF这个归宿，而不是空转。
    """
    raw_weight = get_buffer_value_weight(allocation, market_state)

    log.info('')
    log.info('========== 缓冲池红利部署 ==========')

    # [V2.13] 修复：移除缓冲池自己的确认延迟。
    # 根因：total_position_coef 本身已经过Layer1的确认延迟处理(只有
    # 0/0.285/0.57/0.76/0.95五个稳定值)，raw_weight是它的直接换算。
    # 但total_pos本身仍会在这五个值之间较频繁切换(V2.9加入趋势信号后
    # 更明显)，导致raw_weight的目标值几乎每个检查点都不同，缓冲池自己
    # 的确认延迟永远等不到"连续两次相同读数"，confirmed_weight被锁死
    # 在初始值附近不动——这是V2.11/V2.12触发次数始终是7次(4.0%)不变
    # 的真正原因，不是smallcap条件的问题。
    # 修复：直接使用raw_weight，不再叠加第二层确认延迟。
    confirmed_weight = raw_weight
    total_weight = confirmed_weight + extra_weight

    log.info(
        '条件: total_pos=%.2f | 缓冲池自身权重=%.2f%% | 成长重定向=%.2f%% | 合计=%.2f%%'
        % (allocation['total_position_coef'], confirmed_weight * 100,
           extra_weight * 100, total_weight * 100)
    )

    if total_weight <= 0:
        # 条件不满足，清仓红利ETF（如果有持仓）
        current_value = get_position_value(context, g.value_etf)
        if current_value > 0:
            log.info('条件不满足，清仓红利ETF: %s' % g.value_etf)
            order_target_value(g.value_etf, 0)
        else:
            log.info('条件不满足，无红利持仓。')
        return

    rebalance_etf_by_weight(
        context, g.value_etf, total_weight, '缓冲池+成长重定向红利ETF'
    )


# ============================================================
# [V2.6] 执行层：Growth腿主题轮动
# ============================================================

def rank_growth_candidates(signal_date):
    """
    对候选ETF池做动量排名：0.5×20日收益 + 0.5×60日收益。
    数据不足(上市太短/取不到价格)的候选跳过。
    返回按动量分降序的 [(etf, score, ret20, ret60), ...]
    """
    ranked = []
    need = g.growth_mom_long + 5

    for etf in g.growth_candidates:
        try:
            px = get_price(etf, end_date=signal_date, count=need,
                           fields=['close'], panel=False)
            if px is None or px.empty or len(px) < g.growth_mom_long + 1:
                log.info('轮动候选 %s 数据不足，跳过' % etf)
                continue

            close = px['close'].dropna()
            if len(close) < g.growth_mom_long + 1:
                continue

            ret_s = close.iloc[-1] / close.iloc[-(g.growth_mom_short + 1)] - 1.0
            ret_l = close.iloc[-1] / close.iloc[-(g.growth_mom_long + 1)] - 1.0
            score = 0.5 * ret_s + 0.5 * ret_l
            ranked.append((etf, score, ret_s, ret_l))
        except Exception as e:
            log.info('轮动候选 %s 动量计算失败: %s' % (etf, e))
            continue

    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked


def run_growth_rotation_branch(context, signal_date, growth_weight):
    """
    Growth腿主题轮动执行：
    - 每 growth_rotation_periods 个调仓周期(默认3×5=15个交易日)是正常
      轮动周期；但候选池处于"全负重定向"状态时，每个调仓检查点(5个
      交易日)都会重新评估一次，不必等满15天——见函数末尾的说明
    - 持有动量前 growth_hold_num 名(默认3，[V2.15]起)，按
      growth_rank_weights 归一化分配权重——正分候选不足N个时自动
      退化(1个候选拿满100%，2个按前两档权重归一化)

    [V2.13.2] 重定向机制，解决"2A信号错配"问题：
    2A信号衡量的是中证1000 vs 上证50(大盘蓝筹)的相对强弱，不是
    "小盘 vs AI成长"。growth_weight=1-smallcap_weight这个写法隐含了
    "小盘弱=AI成长该加仓"的假设，但从未被验证——上证50走强时，更可能
    对应银行/中特估/红利这类价值股行情，而不是AI成长股行情，这两者
    经常是反向的。
    原逻辑在候选池动量全负时把growth_weight空转成现金，这只是把"买错
    方向"降级为"机会成本"，没有真正解决问题。现在改为：动量全负时，
    不再让这笔预算空转，而是返回给调用方，由缓冲池红利分支统一并入
    对515080的买入——因为"AI没在涨"恰恰是"该去红利/价值股"的信号，
    这笔钱更可能真正找到它该去的地方，而不是趴着等下一个轮动日。

    [V2.13.3] 修复"熔断卖出当场买回"漏洞：如果今天既是调仓日又触发了
    熔断，growth_force_rerank会让本函数在同一次market_open调用里立刻
    重新排名——但排名用的是前一交易日收盘价，根本看不到今天盘中的
    暴跌，被熔断卖掉的标的完全可能因为"昨天的动量还是正的"而被原样
    买回来，熔断形同虚设。修复：候选排名时排除正处于熔断冷却期内的
    标的，冷却期与熔断函数共用同一套g.day_count计数体系(但用两个不同
    的时长参数——见下方[V2.13.4]说明，逻辑自洽)。

    [V2.13.4] 排除时长从3天缩短为1天(g.growth_rotation_exclude_days)：
    V2.13.3上线后回测发现，3天排除在2026年6-7月AI芯片股反复暴跌又
    反弹的震荡行情里代价过大——连续3个交易日拦截该标的，正好错过
    中途的真实反弹，被迫把钱停在红利ETF里，最大回撤从15.18%涨到
    17.51%。缩短到1天后，只堵住"当场用过时数据买回"这一个具体漏洞，
    次日排名会用上包含崩盘当天收盘价的真实数据，动量分数自然会如实
    反映，不需要再人为拦截更久。熔断自身"防止连续反复触发"的冷却
    (g.growth_breaker_retrigger_days)维持3天不变，两者时长不再绑定。

    返回值：本期需要重定向给红利ETF的权重(0表示不重定向，正常持有)
    """
    is_rotation_day = ((g.growth_cycle_count % g.growth_rotation_periods == 0)
                       or getattr(g, 'growth_force_rerank', False))
    g.growth_cycle_count += 1

    if growth_weight <= 0:
        for etf in list(g.growth_current_holdings.keys()):
            if get_position_value(context, etf) > 0:
                log.info('成长腿仓位归零，卖出: %s' % etf)
                order_target_value(etf, 0)
        g.growth_current_holdings = {}
        return 0.0

    if is_rotation_day or not g.growth_current_holdings:
        ranked = rank_growth_candidates(signal_date)
        g.growth_force_rerank = False  # [V2.7] 重排已执行，清除强制标志

        # [V2.13.7] 彻底撤回：连"仅当天排除"这个最小化处理也去掉了。
        # 完整的四版对照实验结果：
        #   V2.13.2(零排除)：          83.84%总收益 / 15.18%最大回撤 ← 最优
        #   V2.13.3(3天排除)：         73.06% / 17.51%
        #   V2.13.4(1天排除)：         75.43% / 17.54%
        #   V2.13.5(1天+20日动量闸)：  69.69% / 18.07%
        #   V2.13.6(仅当天排除)：      75.43% / 17.54%(与V2.13.4完全相同，
        #     因为day_count每天只增1次、检查发生在同一次调用内，
        #     "1天"和"仅当天"在数学上是同一个条件，只是换了个写法)
        # 四种不同强度的排除逻辑，没有一个打平"完全不排除"的基线，
        # 差距最小也有8.4个百分点。结论很明确：Q1指出的"同一天用过时
        # 数据买回"这个bug理论上真实存在，但在这段历史数据里，防止它
        # 发生的代价，永远大于它本身的破坏力——因为轮动本来就是5个
        # 交易日一次的低频动作，"当天恰好也是调仓日"的重合本就少见，
        # 而每次堵上这个重合窗口，损失的是"买回的标的后续真涨回来了"
        # 这部分场景，这类场景显然比"买回后又崩了"更常发生。
        # 结论：这是一个理论上成立、但经验证不值得修的边界case。保持
        # 零特判，让熔断只做它最擅长的事(止损)，轮动只做它最擅长的事
        # (按最新可得数据选最强动量)，两者不互相干扰。

        log.info('--- 成长腿动量排名(轮动日) ---')
        for etf, score, r20, r60 in ranked:
            log.info('%s %s | 动量分 %.4f | 20日 %.2f%% | 60日 %.2f%%'
                     % (etf, g.growth_candidates.get(etf, ''), score,
                        r20 * 100, r60 * 100))

        # [V2.16] 核心原则修正：从"score>0就算数"改成"score>有意义的最小
        # 强度门槛才算数"。
        # 起因：V2.15把hold_num从2放宽到3之后，总收益连续第三次下滑
        # (89.86%→85.74%→83.17%)，复盘发现问题不在"该不该多留位置"，
        # 而在"多留的位置被噪音级别的弱信号占用了"——原来score>0这个
        # 门槛太松，随便一个+0.01的弱信号也会被当成"够格买入"，导致
        # 78%的调仓日都在用三档分配稀释最强信号的仓位。
        # 修正后的设计原则：只有当某个方向真正强势(score超过有意义的
        # 门槛)才建仓，不是"其他方向弱就矮子里拔将军选一个凑数"。
        # 门槛之上有几个合格候选，就分几档(hold_num仍是上限)；一个都
        # 不够格，全部预算重定向到红利，不勉强凑数。
        # 这样hold_num设多高已经不重要——真正做筛选工作的是这道门槛，
        # 不是"最多选几个"这个数量限制。
        cd_days = int(getattr(g, 'growth_breaker_cooldown_days', 0) or 0)
        if cd_days > 0:
            eligible = []
            for r in ranked:
                last_cd = g.growth_breaker_cooldown.get(r[0], None)
                if last_cd is not None and (g.day_count - last_cd) < cd_days:
                    log.info('成长腿冷却排除: %s (距熔断 %d/%d 日)'
                             % (r[0], g.day_count - last_cd, cd_days))
                    continue
                eligible.append(r)
        else:
            eligible = ranked

        positive = [r for r in eligible if r[1] > g.growth_min_score]

        new_holdings = {}
        if not positive:
            log.info('候选池无标的达到最小强度门槛(%.3f)，成长腿本期预算'
                     '(%.2f%%)重定向至大盘红利ETF，不勉强凑数'
                     % (g.growth_min_score, growth_weight * 100))
        else:
            n_hold = min(g.growth_hold_num, len(positive))
            raw_weights = g.growth_rank_weights[:n_hold]
            weight_sum = sum(raw_weights)
            single_cap = float(getattr(g, 'growth_single_max_share', 1.0))
            if n_hold == 1 and 0.0 < single_cap < 1.0:
                new_holdings[positive[0][0]] = single_cap
            else:
                for i in range(n_hold):
                    new_holdings[positive[i][0]] = raw_weights[i] / weight_sum

            log.info('本期持仓分配(%d档): %s' % (
                n_hold,
                ' / '.join('%s %.1f%%' % (g.growth_candidates.get(etf, etf), w * 100)
                          for etf, w in new_holdings.items())
            ))

        # 卖出不再持有的
        for etf in list(g.growth_current_holdings.keys()):
            if etf not in new_holdings and get_position_value(context, etf) > 0:
                log.info('轮动卖出: %s' % etf)
                order_target_value(etf, 0)

        g.growth_current_holdings = new_holdings

    if not g.growth_current_holdings:
        return growth_weight

    used_share = 0.0
    for etf, share in g.growth_current_holdings.items():
        used_share += share
        leg_weight = growth_weight * share
        rebalance_etf_by_weight(
            context, etf, leg_weight,
            '成长腿-%s' % g.growth_candidates.get(etf, etf)
        )

    unused_share = max(0.0, 1.0 - used_share)
    return growth_weight * unused_share


def check_growth_circuit_breaker(context):
    """
    [V2.6] Growth腿独立熔断——每日检查，不等调仓日。

    [V2.13.1] 修复检测滞后：原逻辑只用"昨收vs前几日"判断，10:30检查时
    看不到当天的价格，如果急跌发生在当天，要等到明天10:30(此时"今天"
    变成了"昨天")才能检测到，晚了整整一个交易日。
    修复：新增"今日盘中(截至检查时点)相对昨收"的即时对比分支——因为
    调仓在10:30执行，这时已经有当天开盘到10:30的真实成交价，能捕捉
    "今天已经在崩"的情况，当天就触发，不必等明天。
    残余限制：如果急跌发生在10:30之后(比如午后跳水)，依然要等到次日
    10:30才能检测到——这是单一每日检查点架构的固有局限，不做另一个
    盘中检查点(比如14:30)之前无法完全消除。

    [V2.13.3] 曾经尝试修复冷却期计时单位(日历日→交易日)、并给轮动加过
    多轮排除逻辑，试图防止"熔断卖出后被同一轮次用过时数据买回"。
    [V2.13.7] 经过V2.13.3-6四轮对照实验(见run_growth_rotation_branch
    函数内的完整数据记录)，证实所有版本的排除/冷却逻辑都跑输"完全不
    做特殊处理"的基线，已全部撤回。现在此函数只负责纯粹的止损：检测
    到达阈值就清仓，不再关心"多久之后才允许轮动买回"——那件事完全
    交给轮动函数自己的动量排名去决定，两个函数不再共享冷却状态。
    g.growth_breaker_cooldown 这个字典目前仍在写入(记录触发时的
    g.day_count)但已没有代码读取它做判断，纯粹是可选的日志/审计
    信息，不影响任何交易决策。
    """
    if not g.growth_current_holdings:
        return

    current_data = get_current_data()

    for etf in list(g.growth_current_holdings.keys()):
        if get_position_value(context, etf) <= 0:
            continue

        # [V2.13.6] 撤回"重触发冷却"检查。原逻辑：熔断后3天内不再检查
        # 同一标的。但这个冷却唯一会真正生效的场景，是该标的在冷却期
        # 内被轮动重新买回——这时"不检查"恰恰意味着这个新买回的仓位
        # 在冷却期剩余时间里完全不受熔断保护，是反效果的。只要还在
        # g.growth_current_holdings里(上面已经检查过持仓>0)，就应该
        # 始终受到熔断保护，不管它是不是"老仓位"还是"刚买回的新仓位"。

        try:
            px = get_price(etf, end_date=context.previous_date, count=5,
                           fields=['close'], panel=False)
            if px is None or px.empty or len(px) < 4:
                continue

            close = px['close'].dropna()
            ret_1d = close.iloc[-1] / close.iloc[-2] - 1.0
            ret_3d = close.iloc[-1] / close.iloc[-4] - 1.0

            # [V2.13.1] 今日盘中即时对比：截至10:30的价格 vs 昨日收盘
            ret_intraday = None
            try:
                cd = current_data[etf]
                if cd.last_price and close.iloc[-1] and close.iloc[-1] > 0:
                    ret_intraday = cd.last_price / close.iloc[-1] - 1.0
            except Exception:
                pass

            triggered = False
            reason = ''
            if ret_1d <= g.growth_breaker_1d:
                # [V2.13.8] 反弹确认开关(默认关闭，需先回测验证再启用)：
                # Chris在模拟盘观察到的真实模式——昨日暴跌，次日盘中
                # 往往已经在修复，但熔断在10:30就把仓位割在了反弹刚要
                # 发生的位置，导致踏空当天甚至整周的补涨。
                # 开启后：仅针对"昨日收盘触发"这一种情况，如果今天盘中
                # (截至检查时点)相对昨日收盘已经转正，说明反弹正在发生，
                # 跳过本次熔断，继续持有；如果今天依然走弱，正常触发。
                # 不影响"3日累计"和"今日盘中新增暴跌"这两种更强的信号，
                # 避免被早盘一次小波动误导、放过真正在持续恶化的情况。
                if (getattr(g, 'growth_breaker_wait_bounce_confirm', False)
                        and ret_intraday is not None
                        and ret_intraday >= g.growth_breaker_bounce_threshold):
                    log.info('%s 昨日收盘单日%.2f%%触发预警，但今日盘中已'
                             '现反弹(%.2f%%)，跳过本次熔断，继续持有'
                             % (etf, ret_1d * 100, ret_intraday * 100))
                else:
                    triggered = True
                    reason = '昨日收盘单日 %.2f%%' % (ret_1d * 100)
            elif ret_3d <= g.growth_breaker_3d:
                triggered = True
                reason = '3日累计 %.2f%%' % (ret_3d * 100)
            elif ret_intraday is not None and ret_intraday <= g.growth_breaker_1d:
                triggered = True
                reason = '今日盘中(截至检查时点) %.2f%%' % (ret_intraday * 100)

            if triggered:
                log.info('!!! 成长腿熔断触发: %s | %s | 立即清仓该标的 !!!'
                         % (etf, reason))
                order_target_value(etf, 0)
                g.growth_breaker_cooldown[etf] = g.day_count  # [V2.13.3]
                g.growth_current_holdings.pop(etf, None)
                if hasattr(g, 'sat_etf_targets'):
                    g.sat_etf_targets.pop(etf, None)
                g.growth_force_rerank = True  # [V2.7] 下一检查点强制重排部署

        except Exception as e:
            log.info('熔断检查异常 %s: %s' % (etf, e))
            continue


# ============================================================
# 执行层：可转债双低篮子
# ============================================================

def run_conbond_double_low_branch(context, signal_date, target_weight):
    if not getattr(g, 'enable_conbond_execution', False):
        return

    # [FIX V2.4.3] ETF代理模式：回测中转债个券不可交易，用可转债ETF
    # 承接该腿仓位。仍可选打印双低候选清单以核对选券逻辑。
    if getattr(g, 'cb_backtest_use_etf', False):
        log.info('[ETF代理模式] 聚宽回测不支持可转债个券交易，'
                 '本腿仓位 %.2f%% 以 %s 代理执行'
                 % (target_weight * 100, g.cb_proxy_etf))

        if getattr(g, 'cb_log_candidates_in_etf_mode', False):
            cb_df = get_conbond_double_low_candidates(signal_date)
            if cb_df is not None and not cb_df.empty:
                cb_df = cb_df.sort_values('double_low_score', ascending=True)
                log_conbond_candidates(cb_df)
                log.info('(以上为实盘时应手动买入的双低候选，回测中不实际交易个券)')

        rebalance_etf_by_weight(context, g.cb_proxy_etf, target_weight, '可转债ETF代理')
        return

    total_value = context.portfolio.total_value
    target_total_value = total_value * target_weight

    log.info('可转债双低目标仓位: %.2f%% | 目标市值: %.2f'
             % (target_weight * 100, target_total_value))

    if target_weight <= 0 or target_total_value < g.cb_min_trade_value:
        log.info('可转债目标仓位过低，清理可转债持仓。')
        clear_conbond_positions(context)
        return

    cb_num = get_dynamic_cb_num(context, target_weight)
    if cb_num <= 0:
        log.info('可转债目标市值过低，不新开仓，清理可转债持仓。')
        clear_conbond_positions(context)
        return

    cb_df = get_conbond_double_low_candidates(signal_date)
    if cb_df is None or cb_df.empty:
        log.info('可转债候选为空，清理可转债持仓。')
        clear_conbond_positions(context)
        return

    cb_df = cb_df.sort_values('double_low_score', ascending=True)
    log_conbond_candidates(cb_df)

    target_bonds = select_conbond_with_buffer(context, cb_df, cb_num)
    rebalance_conbond_positions(context, target_bonds, cb_df, target_weight)


def get_dynamic_cb_num(context, target_weight):
    target_value = context.portfolio.total_value * target_weight

    if target_value < 10000:
        return 0
    elif target_value < 20000:
        return 3
    elif target_value < 40000:
        return 5
    elif target_value < 80000:
        return 8
    else:
        return min(g.cb_max_target_num, 10)


def get_conbond_double_low_candidates(signal_date):
    try:
        price_df = get_conbond_price_table(signal_date)
        convert_df = get_conbond_convert_table(signal_date)

        if price_df is None or price_df.empty:
            log.info('可转债价格表为空。')
            return pd.DataFrame()
        if convert_df is None or convert_df.empty:
            log.info('可转债转股溢价表为空。')
            return pd.DataFrame()

        price_code_col = find_code_column(price_df)
        convert_code_col = find_code_column(convert_df)

        if price_code_col is None or convert_code_col is None:
            log.info('可转债表无法识别代码字段。')
            return pd.DataFrame()

        price_col = find_first_existing_col(price_df, ['close', 'price', 'last_price'])
        premium_col = find_first_existing_col(convert_df,
                                              ['convert_premium_rate', 'premium_rate'])

        if price_col is None:
            log.info('可转债价格表无法识别收盘价字段。')
            return pd.DataFrame()
        if premium_col is None:
            log.info('可转债转股溢价表无法识别溢价率字段。')
            return pd.DataFrame()

        price_df = price_df.rename(columns={price_code_col: 'code', price_col: 'close'})
        convert_df = convert_df.rename(columns={convert_code_col: 'code',
                                                premium_col: 'convert_premium_rate'})

        price_df['code'] = price_df['code'].apply(normalize_conbond_code)
        convert_df['code'] = convert_df['code'].apply(normalize_conbond_code)

        df = price_df[['code', 'close']].merge(
            convert_df[['code', 'convert_premium_rate']], on='code', how='inner'
        )

        df = df.dropna(subset=['code', 'close', 'convert_premium_rate'])
        df = df.drop_duplicates('code')

        before = len(df)
        df = df[
            (df['close'] >= g.cb_min_price) &
            (df['close'] <= g.cb_max_price) &
            (df['convert_premium_rate'] >= g.cb_min_premium) &
            (df['convert_premium_rate'] <= g.cb_max_premium)
        ]
        log.info('可转债价格/溢价率过滤: %s -> %s' % (before, len(df)))

        if df.empty:
            return df

        df = add_conbond_money_20(df, signal_date)

        # [FIX V2.4] 可转债池清空bug修复：
        # 如果成交额字段全部缺失(全NaN)，说明行情表里没有可用的成交额
        # 字段，此时跳过流动性过滤并打大写警告，绝不 fillna(0) 后全部
        # 过滤掉——那样会导致候选池被静默清空、反复清仓
        if df['avg_money_20'].isna().all():
            log.warning('!!! 可转债成交额字段全部缺失，本期跳过流动性过滤。'
                        '请核对 CONBOND_DAILY_PRICE 表的成交额字段名，'
                        '流动性风控当前处于缺位状态 !!!')
        elif g.cb_min_money_20 > 0:
            before = len(df)
            # 只过滤有数据且低于阈值的；数据缺失(NaN)的单券保留并警告
            nan_count = int(df['avg_money_20'].isna().sum())
            if nan_count > 0:
                log.warning('可转债中有 %s 只成交额数据缺失，保留但请留意流动性风险'
                            % nan_count)
            df = df[df['avg_money_20'].isna() | (df['avg_money_20'] >= g.cb_min_money_20)]
            log.info('可转债流动性过滤: %s -> %s' % (before, len(df)))

        if df.empty:
            return df

        # [V2.5] 双低四层筛选：存续/期限/剩余规模/信用代理
        df = apply_conbond_four_layer_filters(df, signal_date)
        if df is None or df.empty:
            return df

        df['double_low_score'] = df['close'] + df['convert_premium_rate']

        return df

    except Exception as e:
        log.info('可转债双低候选池构建失败 | %s' % e)
        return pd.DataFrame()


def get_conbond_price_table(signal_date):
    try:
        q = query(bond.CONBOND_DAILY_PRICE).filter(
            bond.CONBOND_DAILY_PRICE.date == signal_date
        )
        return bond.run_query(q)
    except Exception as e:
        log.info('读取可转债价格表失败 | %s' % e)
        return pd.DataFrame()


def get_conbond_convert_table(signal_date):
    try:
        q = query(bond.CONBOND_DAILY_CONVERT).filter(
            bond.CONBOND_DAILY_CONVERT.date == signal_date
        )
        return bond.run_query(q)
    except Exception as e:
        log.info('读取可转债转股表失败 | %s' % e)
        return pd.DataFrame()


def add_conbond_money_20(df, signal_date):
    df = df.copy()

    try:
        trade_days = get_trade_days(end_date=signal_date, count=25)
        if trade_days is None or len(trade_days) == 0:
            df['avg_money_20'] = np.nan
            return df

        start_date = trade_days[0]
        end_date = trade_days[-1]

        q = query(bond.CONBOND_DAILY_PRICE).filter(
            bond.CONBOND_DAILY_PRICE.date >= start_date,
            bond.CONBOND_DAILY_PRICE.date <= end_date
        )
        px = bond.run_query(q)

        if px is None or px.empty:
            log.info('可转债20日行情表为空，avg_money_20置为NaN。')
            df['avg_money_20'] = np.nan
            return df

        code_col = find_code_column(px)
        if code_col is None:
            log.info('可转债20日行情表无法识别代码字段，columns=%s' % list(px.columns))
            df['avg_money_20'] = np.nan
            return df

        money_col = find_first_existing_col(px, [
            'money', 'turnover', 'turnover_value', 'amount',
            'deal_amount', 'transaction_amount'
        ])
        volume_col = find_first_existing_col(px, ['volume', 'vol'])
        close_col = find_first_existing_col(px, ['close', 'price', 'last_price'])

        px = px.rename(columns={code_col: 'code'})
        px['code'] = px['code'].apply(normalize_conbond_code)

        target_codes = set(df['code'])
        px = px[px['code'].isin(target_codes)]

        if px.empty:
            log.info('可转债20日行情表与候选池代码无交集。')
            df['avg_money_20'] = np.nan
            return df

        if money_col is not None:
            px['money_value'] = px[money_col].astype(float)
            median_money = px['money_value'].replace([np.inf, -np.inf], np.nan).dropna().median()
            if pd.notna(median_money) and median_money > 100000:
                px['money_value'] = px['money_value'] / 10000.0

            money_df = px.groupby('code')['money_value'].mean().reset_index()
            money_df = money_df.rename(columns={'money_value': 'avg_money_20'})
            df = df.merge(money_df, on='code', how='left')
            return df

        elif volume_col is not None and close_col is not None:
            px['money_value'] = px[volume_col].astype(float) * px[close_col].astype(float)
            median_money = px['money_value'].replace([np.inf, -np.inf], np.nan).dropna().median()
            if pd.notna(median_money) and median_money > 100000:
                px['money_value'] = px['money_value'] / 10000.0

            money_df = px.groupby('code')['money_value'].mean().reset_index()
            money_df = money_df.rename(columns={'money_value': 'avg_money_20'})
            df = df.merge(money_df, on='code', how='left')
            return df

        else:
            log.info('可转债行情表未找到成交额/成交量字段，columns=%s' % list(px.columns))
            df['avg_money_20'] = np.nan
            return df

    except Exception as e:
        log.info('计算可转债avg_money_20失败 | %s' % e)
        df['avg_money_20'] = np.nan
        return df


# ============================================================
# [V2.5] 双低四层筛选
# ============================================================

def _get_cb_basic_cache():
    if getattr(g, 'slim_pickle_caches', True):
        return getattr(g, '__cb_basic_info_df', None)
    return getattr(g, 'cb_basic_info_df', None)


def _set_cb_basic_cache(df):
    if getattr(g, 'slim_pickle_caches', True):
        g.__cb_basic_info_df = df
        g.cb_basic_info_df = None
    else:
        g.cb_basic_info_df = df


def _get_cb_convert_cache():
    if getattr(g, 'slim_pickle_caches', True):
        cache = getattr(g, '__cb_convert_day_cache', None)
        if cache is None:
            cache = {}
            g.__cb_convert_day_cache = cache
        g.cb_convert_day_cache = {}
        return cache
    return g.cb_convert_day_cache


def load_conbond_basic_info():
    """
    加载可转债基本资料全表并缓存(静态数据，整个回测只查一次)。
    包含 maturity_date(到期日)/actual_raise_fund(发行总量万元)/
    company_code(正股代码)/delist_Date(退市日) 等四层筛选所需字段。
    """
    cached = _get_cb_basic_cache()
    if cached is not None:
        return cached

    try:
        df = bond.run_query(query(bond.CONBOND_BASIC_INFO))
        if df is None or df.empty:
            log.warning('!!! CONBOND_BASIC_INFO 查询为空 !!!')
            empty = pd.DataFrame()
            _set_cb_basic_cache(empty)
            return empty

        code_col = find_code_column(df)
        if code_col is None:
            log.warning('!!! CONBOND_BASIC_INFO 无法识别代码字段 !!!')
            empty = pd.DataFrame()
            _set_cb_basic_cache(empty)
            return empty

        df = df.rename(columns={code_col: 'code'})
        df['code'] = df['code'].apply(normalize_conbond_code)
        df = df.drop_duplicates('code').set_index('code')

        _set_cb_basic_cache(df)
        log.info('可转债基本资料已加载并缓存: %s 条' % len(df))
        return df

    except Exception as e:
        log.warning('加载CONBOND_BASIC_INFO失败 | %s' % e)
        empty = pd.DataFrame()
        _set_cb_basic_cache(empty)
        return empty


def get_latest_acc_convert_ratio(codes, signal_date, max_lookback=10):
    """
    查询候选券的累计转股比例(%)：取signal_date往前max_lookback个交易日内
    每只券最近一条记录。
    注意披露特性：深交所每日披露，上交所仅当日发生转股才披露——因此
    回看期内无记录的沪市券大概率是近期无转股，按0处理(视为发行量全额
    存续)，这是保守方向的近似(不会把大规模券误杀)。
    [V2.23] 开启 slim_pickle_caches 时缓存写入 g.__cb_convert_day_cache 并仅保留最近 15 日，
    彻底根治聚宽模拟盘 29.06M/30M 状态序列化爆仓隐患。
    """
    result = {}
    conv_cache = _get_cb_convert_cache()
    try:
        trade_days = get_trade_days(end_date=signal_date, count=max_lookback)
        # 从最近的交易日往回找，每只券只记录第一次遇到的(即最新一条)
        for d in reversed(list(trade_days)):
            d_key = date_to_str(d)
            if d_key in conv_cache:
                day_df = conv_cache[d_key]
            else:
                q = query(bond.CONBOND_DAILY_CONVERT).filter(
                    bond.CONBOND_DAILY_CONVERT.date == d
                )
                day_df = bond.run_query(q)
                if day_df is not None and not day_df.empty:
                    cc = find_code_column(day_df)
                    if cc is not None:
                        day_df = day_df.rename(columns={cc: 'code'})
                        day_df['code'] = day_df['code'].apply(normalize_conbond_code)
                conv_cache[d_key] = day_df
                if getattr(g, 'slim_pickle_caches', True) and len(conv_cache) > 15:
                    for old_k in sorted(conv_cache.keys())[:-15]:
                        conv_cache.pop(old_k, None)

            if day_df is None or day_df.empty or 'acc_convert_ratio' not in day_df.columns:
                continue

            for _, row in day_df.iterrows():
                c = row.get('code')
                if c in codes and c not in result:
                    ratio = row.get('acc_convert_ratio')
                    if pd.notna(ratio):
                        result[c] = float(ratio)

    except Exception as e:
        log.warning('查询累计转股比例失败 | %s' % e)

    return result


def apply_conbond_four_layer_filters(df, signal_date):
    """
    [V2.5] 双低候选四层风控筛选(当前数据条件下的最完整实现)：
    1. 存续过滤：delist_Date早于signal_date的(已退市)剔除
    2. 剩余期限过滤：距到期日不足 cb_min_remaining_years 的临期券剔除
    3. 剩余规模过滤：发行总量×(1-累计转股比例) < cb_min_remaining_size 剔除
    4. 信用代理过滤：聚宽无评级数据，用正股质量(非ST/退 + ROE下限)间接
       筛信用；配合 cb_min_price 已提至95

    已知局限(数据不存在,无法弥补)：无真实信用评级、无强赎公告状态。
    强赎风险靠 cb_max_price=130 间接防御；极端暴雷券不能100%过滤，
    单券上限 cb_max_single_weight 是最后防线，不可放松。
    """
    if df is None or df.empty:
        return df

    basic = load_conbond_basic_info()
    if basic is None or basic.empty:
        log.warning('!!! 基本资料不可用，四层筛选整体跳过，'
                    '候选池未经期限/规模/信用过滤 !!!')
        return df

    df = df.copy()
    sig_d = to_date_safe(signal_date)

    delist_col = find_first_existing_col(basic, ['delist_Date', 'delist_date'])

    # ---- 第1+2层：存续与剩余期限 ----
    before = len(df)
    keep_flags = []
    for _, row in df.iterrows():
        code = row['code']
        if code not in basic.index:
            keep_flags.append(True)   # 资料缺失不误杀
            continue

        b = basic.loc[code]
        ok = True

        if delist_col is not None and pd.notna(b.get(delist_col)):
            try:
                if to_date_safe(b[delist_col]) <= sig_d:
                    ok = False
            except Exception:
                pass

        if ok and pd.notna(b.get('maturity_date')):
            try:
                remain_days = (to_date_safe(b['maturity_date']) - sig_d).days
                if remain_days < g.cb_min_remaining_years * 365:
                    ok = False
            except Exception:
                pass

        keep_flags.append(ok)

    df = df[pd.Series(keep_flags, index=df.index)]
    log.info('可转债存续/期限过滤: %s -> %s' % (before, len(df)))
    if df.empty:
        return df

    # ---- 第3层：剩余规模 ----
    before = len(df)
    codes = set(df['code'])
    ratio_map = get_latest_acc_convert_ratio(codes, signal_date)

    remaining_list = []
    for _, row in df.iterrows():
        code = row['code']
        if code in basic.index and pd.notna(basic.loc[code].get('actual_raise_fund')):
            raise_fund = float(basic.loc[code]['actual_raise_fund'])   # 万元
            ratio = ratio_map.get(code, 0.0)                           # %
            remaining_list.append(raise_fund * (1.0 - ratio / 100.0))
        else:
            remaining_list.append(np.nan)

    df['remaining_size'] = remaining_list
    df = df[df['remaining_size'].isna() |
            (df['remaining_size'] >= g.cb_min_remaining_size)]
    log.info('可转债剩余规模过滤: %s -> %s' % (before, len(df)))
    if df.empty:
        return df

    # ---- 第4层：信用代理(正股质量) ----
    if getattr(g, 'cb_check_issuer_quality', False):
        before = len(df)

        stock_map = {}
        for _, row in df.iterrows():
            code = row['code']
            if code in basic.index and pd.notna(basic.loc[code].get('company_code')):
                stock_map[code] = basic.loc[code]['company_code']

        stock_codes = list(set(stock_map.values()))
        bad_stocks = set()

        # (a) 正股ST/退市风险名称检查
        try:
            cdata = get_current_data()
            for s in stock_codes:
                try:
                    nm = cdata[s].name
                    if 'ST' in nm or '退' in nm or '*' in nm:
                        bad_stocks.add(s)
                except Exception:
                    continue
        except Exception:
            pass

        # (b) 正股ROE下限
        try:
            if stock_codes:
                qf = query(valuation.code, indicator.roe).filter(
                    valuation.code.in_(stock_codes)
                )
                fdf = get_fundamentals(qf, date=signal_date)
                if fdf is not None and not fdf.empty:
                    for _, r in fdf.iterrows():
                        if pd.notna(r['roe']) and r['roe'] < g.cb_issuer_min_roe:
                            bad_stocks.add(r['code'])
        except Exception as e:
            log.warning('正股质量查询失败，本层跳过ROE检查 | %s' % e)

        df = df[~df['code'].map(stock_map).isin(bad_stocks)]
        log.info('可转债正股质量过滤(信用代理): %s -> %s' % (before, len(df)))

    return df


def select_conbond_with_buffer(context, cb_df, target_num):
    ranked = list(cb_df['code'])
    if not ranked or target_num <= 0:
        return []

    current_bonds = get_current_conbond_positions(context)

    keep_zone_n = min(len(ranked), target_num + 3)
    keep_zone = set(ranked[:keep_zone_n])

    selected = []
    for cb in current_bonds:
        if len(selected) >= target_num:
            break
        if cb in keep_zone and cb not in selected:
            selected.append(cb)

    keep_count = len(selected)

    for cb in ranked:
        if len(selected) >= target_num:
            break
        if cb not in selected:
            selected.append(cb)

    selected = selected[:target_num]

    log.info('可转债目标持债数: %s | buffer保留: %s | 最终数量: %s'
             % (target_num, keep_count, len(selected)))
    return selected


def rebalance_conbond_positions(context, target_bonds, cb_df, target_weight):
    total_value = context.portfolio.total_value
    target_total_value = total_value * target_weight

    if not target_bonds:
        clear_conbond_positions(context)
        return

    target_num = len(target_bonds)
    single_target_value_raw = target_total_value / float(target_num)
    max_single_value = total_value * g.cb_max_single_weight
    single_target_value = min(single_target_value_raw, max_single_value)

    log.info('可转债目标总市值: %.2f | 目标数量: %s | 单债目标市值: %.2f'
             % (target_total_value, target_num, single_target_value))

    current_bonds = get_current_conbond_positions(context)
    target_set = set(target_bonds)

    # [FIX V2.4] 可转债下单前增加停牌检查
    current_data = get_current_data()

    for cb in current_bonds:
        if cb not in target_set:
            if not is_conbond_tradable(cb, current_data):
                log.info('非目标可转债停牌/不可交易，暂不卖出: %s' % cb)
                continue
            log.info('卖出非目标可转债: %s' % cb)
            try:
                order_target_value(cb, 0)
            except Exception as e:
                log.info('可转债卖出失败: %s | %s' % (cb, e))

    for cb in target_bonds:
        if not is_conbond_tradable(cb, current_data):
            log.info('目标可转债停牌/不可交易，跳过: %s' % cb)
            continue

        current_value = get_position_value(context, cb)
        target_value = single_target_value

        diff_value = abs(target_value - current_value)
        if diff_value < g.cb_min_trade_value:
            continue

        latest_price = get_latest_price(cb, context.previous_date)
        if latest_price is None or latest_price <= 0:
            log.info('可转债无法取得有效价格，跳过: %s' % cb)
            continue

        if target_value > current_value:
            log.info('买入/调增可转债: %s | 当前 %.2f -> 目标 %.2f'
                     % (cb, current_value, target_value))
        else:
            log.info('卖出/调减可转债: %s | 当前 %.2f -> 目标 %.2f'
                     % (cb, current_value, target_value))

        try:
            order_target_value(cb, target_value)
        except Exception as e:
            log.info('可转债下单失败: %s | %s' % (cb, e))


def is_conbond_tradable(cb, current_data):
    """
    [FIX V2.4.2] 聚宽回测环境对可转债代码的 get_current_data() 支持不
    完整，paused 字段对可转债可能恒为 True/NaN，导致所有转债被误判停牌、
    整条腿无法建仓。可转债候选池本身来自信号日的 CONBOND_DAILY_PRICE
    行情表（当日有真实成交价，说明并未停牌），因此不再依赖 current_data
    判断，直接放行。真实停牌保护由两道兜底承担：
    1. 下单前 get_latest_price 取不到有效价格则跳过
    2. order_target_value 包裹 try/except
    另输出一次性诊断日志，确认该环境下 paused 的真实取值。
    """
    try:
        cd = current_data[cb]
        if not getattr(g, '_cb_paused_diag_done', False):
            log.info('[诊断] 可转债 %s 的 current_data.paused = %r (类型 %s)'
                     % (cb, cd.paused, type(cd.paused).__name__))
            g._cb_paused_diag_done = True
    except Exception as e:
        if not getattr(g, '_cb_paused_diag_done', False):
            log.info('[诊断] 可转债 %s 无法读取 current_data | %s' % (cb, e))
            g._cb_paused_diag_done = True
    return True


def clear_conbond_positions(context):
    current_bonds = get_current_conbond_positions(context)
    if not current_bonds:
        log.info('当前无可转债持仓，无需清理。')
        return

    current_data = get_current_data()
    for cb in current_bonds:
        if not is_conbond_tradable(cb, current_data):
            log.info('可转债停牌/不可交易，暂不清理: %s' % cb)
            continue
        log.info('清理可转债持仓: %s' % cb)
        try:
            order_target_value(cb, 0)
        except Exception as e:
            log.info('可转债清仓失败: %s | %s' % (cb, e))


def get_current_conbond_positions(context):
    result = []
    for code, pos in context.portfolio.positions.items():
        try:
            if pos.total_amount <= 0:
                continue
            if is_conbond_code(code):
                result.append(code)
        except Exception:
            continue
    return result


def is_conbond_code(code):
    pure = str(code).split('.')[0]
    return (
        pure.startswith('110') or pure.startswith('111') or
        pure.startswith('113') or pure.startswith('118') or
        pure.startswith('123') or pure.startswith('127') or
        pure.startswith('128')
    )


def normalize_conbond_code(code):
    s = str(code)
    if '.' in s:
        return s
    pure = s.zfill(6)
    if (pure.startswith('110') or pure.startswith('111') or
            pure.startswith('113') or pure.startswith('118')):
        return pure + '.XSHG'
    if pure.startswith('123') or pure.startswith('127') or pure.startswith('128'):
        return pure + '.XSHE'
    return pure


def log_conbond_candidates(cb_df, n=10):
    log.info('')
    log.info('========== Top可转债双低候选 ==========')
    show = cb_df.sort_values('double_low_score', ascending=True).head(n)
    for _, row in show.iterrows():
        money_str = ('%.2f' % row['avg_money_20']) if pd.notna(row['avg_money_20']) else 'NA'
        log.info('%s | price %.2f | premium %.2f%% | double_low %.2f | money20 %s'
                 % (row['code'], row['close'], row['convert_premium_rate'],
                    row['double_low_score'], money_str))


# ============================================================
# 日志
# ============================================================

def log_market_state(state):
    log.info('')
    log.info('========== Market Kernel 状态 ==========')

    log.info(
        'Layer1总仓位 | liquidity %s | margin %s | conbond %s | trend(hs300) %s | '
        '失败数 %s | total_score %s | raw_position %.2f%% | confirmed %.2f%%'
        % (state['score_liquidity'], state['score_margin'], state['score_conbond'],
           state['score_trend'], state['layer1_failed_count'],
           state['layer1_score_total'],
           state['raw_total_position'] * 100, state['confirmed_total_position'] * 100)
    )

    log.info(
        'Layer2风格 | rel_strength %s | turnover %s | layer2_score %s | '
        'raw_smallcap %.2f%% | confirmed_smallcap %.2f%% | growth %.2f%%'
        % (state['score_rel'], state['score_turnover'], state['layer2_score_total'],
           state['raw_smallcap_weight'] * 100, state['confirmed_smallcap_weight'] * 100,
           state['confirmed_growth_weight'] * 100)
    )

    log.info(
        'Factor Health | factor_score %s | raw_active %.2f%% | confirmed_active %.2f%%'
        % (state['factor_score'], state['raw_active_allocation'] * 100,
           state['confirmed_active_allocation'] * 100)
    )


def log_allocation(allocation):
    log.info('')
    log.info('========== Kernel 目标配置 ==========')
    log.info('总仓位: %.2f%%' % (allocation['total_position_coef'] * 100))
    log.info('可转债双低篮子 Kernel 仓位: %.2f%%'
             % (allocation['conbond_final_actual'] * 100))
    log.info('小市值主动选股 Kernel 仓位: %.2f%%'
             % (allocation['smallcap_active_final_actual'] * 100))
    log.info('小市值被动ETF Kernel 仓位: %.2f%% | 执行标的: %s'
             % (allocation['smallcap_passive_final_actual'] * 100, g.smallcap_passive_etf))
    log.info('大盘成长腿 Kernel 仓位: %.2f%%'
             % (allocation['growth_final_actual'] * 100))
    log.info('Kernel 原始现金/缓冲: %.2f%%' % (allocation['cash_buffer'] * 100))
    actual = (allocation['conbond_final_actual'] +
              allocation['smallcap_active_final_actual'] +
              allocation['smallcap_passive_final_actual'] +
              allocation['growth_final_actual'])
    log.info('本版理论实际交易仓位: %.2f%%' % (actual * 100))
    log.info('本版理论现金/缓冲仓位: %.2f%%' % ((1.0 - actual) * 100))


def log_top_candidates(df, n=10):
    log.info('')
    log.info('========== Top候选股 ==========')
    cap_field = get_cap_field()
    show = df.head(n)
    for stock, row in show.iterrows():
        log.info(
            '%s | score %.4f | mcap %.2f | money20 %.2f | ret20 %.2f%% | '
            'vol20 %.4f | resid_vol20 %.4f | qpen %.2f'
            % (stock, row.get('score', np.nan), row.get(cap_field, np.nan),
               row.get('avg_money_20', np.nan), row.get('ret_20', np.nan) * 100,
               row.get('vol_20', np.nan), row.get('resid_vol_20', np.nan),
               row.get('quality_penalty', np.nan))
        )


# ============================================================
# 工具函数
# ============================================================

def get_position_value(context, stock):
    try:
        if stock in context.portfolio.positions:
            return context.portfolio.positions[stock].value
        return 0.0
    except Exception:
        return 0.0


def get_latest_price(security, end_date):
    try:
        df = get_price(security, end_date=end_date, count=5,
                       fields=['close'], panel=False)
        if df is None or df.empty:
            return None
        price = df['close'].dropna().iloc[-1]
        if pd.isna(price) or price <= 0:
            return None
        return float(price)
    except Exception as e:
        log.info('获取价格失败: %s | %s' % (security, e))
        return None


def find_code_column(df):
    return find_first_existing_col(df, [
        'code', 'bond_code', 'sec_code', 'symbol', 'conbond_code', 'cb_code'
    ])


def find_first_existing_col(df, candidates):
    for col in candidates:
        if col in df.columns:
            return col
    return None


def to_date_safe(x):
    if isinstance(x, datetime.datetime):
        return x.date()
    if isinstance(x, datetime.date):
        return x
    if isinstance(x, pd.Timestamp):
        return x.date()
    return pd.to_datetime(x).date()


def date_to_str(x):
    return to_date_safe(x).strftime('%Y-%m-%d')


def zscore_winsorize(series):
    s = pd.Series(series).astype(float).replace([np.inf, -np.inf], np.nan)
    if s.isna().all():
        return pd.Series(0.0, index=s.index)

    lower = s.quantile(0.02)
    upper = s.quantile(0.98)
    s = s.clip(lower, upper)

    mean = s.mean()
    std = s.std()
    if std is None or std == 0 or pd.isna(std):
        return pd.Series(0.0, index=s.index)

    return (s - mean) / std
