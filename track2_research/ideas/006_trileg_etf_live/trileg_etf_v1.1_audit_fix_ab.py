# -*- coding: utf-8 -*-
"""
[实验 A/B 工程对照版 — 未完成全景验收，不得直接上线]
来源：基于冻结版 `trileg_etf_v1.1_jq_standalone.py`（策略参数 0 改动），仅验证 GPT PR #99/#101 指出的工程修复：
  1. 统一日期索引对齐 `_align_returns_matrix` 同时覆盖 TSMOM ERC 与目标波动率缩放（锁定 60 日窗口，彻底删除位置错拼回退）；
  2. 跨时区 QDII 精确中国交易日 T-2 截断 + 失败 `log.warn`；
  3. 方向性涨跌停过滤（买查 high_limit*0.999、卖查 low_limit*1.001，属保守执行边界，非零行为改变）；
  4. `record()` 记录下单时刻账户可见持仓占比（非目标权重）。
================================================================================
注意：本文件尚未取代冻结实盘版 `trileg_etf_v1.1_jq_standalone.py`，所有实证表现以实际重跑结果为准。

经济学假设（Economic Hypothesis）：
  1. 压舱石腿（35% Core 五象限 + 抗通胀商品 + 城投信用债 HRP）：以 LW + EWMA30 混合协方差执行分层风险平价，
     叠加“下行日股债相关性飙升防御（仅缩权益、不砍国债黄金）”与“利率债 30% / 信用债 16% / 总债 38% 硬顶 → 短融 511360 盾牌”，
     提供低波动全天候底仓并封堵低利率债熊左尾。
  2. 危机 Alpha 腿（45% TSMOM 双速一致共振 ERC）：覆盖 A 股/红利/黄金/豆粕/有色/能化/美股/亚欧 QDII 与单槽择优债券，
     叠加债券专属相对银华日利（511880）60 日超额 carry 门槛与 7.5% 组合目标波动率，在熊市与滞胀期提供极低相关性趋势保护。
  3. 进攻增强腿（20% 18 行业 ETF 轮动）：以 60d/120d 相对沪深 300 超额夏普 + 序列贪心去相关选 Top 3，
     用 LW+EWMA20 HRP 分配权重并设 8% 组合波动率上限；闲置防空资金动态停泊于趋势占优的 10Y/30Y 国债 + 黄金 + 短融盾牌。
  4. 合并净额执行：三腿目标权重按 35/45/20 合并后统一计算净变动，先卖盾牌/超配、再买风险资产、最后由 511880/511360 吸收余量现金，
     极大降低换手并支持 10 万~30 万个人账户零拒单运行。

聚宽云端零依赖与防未来函数设计：
  - 零外部 `models.*` 导入，所有协方差/HRP/ERC/偏离带/溢价守卫算子均已纯 NumPy 内联；
  - 显式恢复被 `from jqdata import *` 覆盖的 Python 内置 `sum/min/max/abs/round`；
  - 所有行情与净值严格基于 `context.previous_date` 截断；跨时区 QDII 溢价采用 T-2 滞后保护，并在聚宽云端自动回退至 `unit_net_value + fq=None close` 复算。
================================================================================
"""
import builtins as _builtins
import datetime
import numpy as np
import pandas as pd

try:
    from jqdata import *  # noqa: F401,F403
except ImportError:
    pass

# 聚宽云端 `from jqdata import *` 会覆盖内置 sum/min/max/abs/round，显式恢复避免 sum(dict.values()) 报错
sum = _builtins.sum
min = _builtins.min
max = _builtins.max
abs = _builtins.abs
round = _builtins.round


__QUANT_META__ = {
    'name': '全 ETF 三腿正交母组合 v1.1 (冻结冠军 w11_e4 · 聚宽模拟盘静音版)',
    'category': 'trileg_etf_live',
    'description': '零外部依赖聚宽模拟盘静音直贴单文件 v1.1（冻结 w11_e4，0报错日志+首日自动建仓）：35% Core信用全天候HRP + 45% TSMOM双速信用商品ERC + 20% 18行业HRP全天候动态债停泊（0个股纯ETF，10/10全正年）',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


# ==============================================================================
# 一、纯 NumPy 内联配置算子（与 models/allocation/optimizers.py 逐比特数值等价）
# ==============================================================================

def _ledoit_wolf_cov(returns, annualize=244.0):
    x = np.asarray(returns, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError('returns must be a 2D array (n_samples, n_assets)')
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


def _ewma_cov(returns, halflife=30.0, annualize=244.0):
    x = np.asarray(returns, dtype=np.float64)
    valid = np.all(np.isfinite(x), axis=1)
    x = x[valid]
    t, n = x.shape
    if t <= 2:
        return np.eye(n, dtype=np.float64) * 0.04
    alpha = 1.0 - np.exp(-np.log(2.0) / max(1.0, float(halflife)))
    weights = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=np.float64)
    weights /= np.sum(weights)
    mean = np.sum(x * weights[:, None], axis=0, keepdims=True)
    xc = x - mean
    cov = (xc * weights[:, None]).T @ xc
    cov += max(1e-10, 1e-6 * (np.trace(cov) / max(1, n))) * np.eye(n, dtype=np.float64)
    return cov * float(annualize)


def _risk_parity_erc(cov, risk_budget=None, max_iter=500, tol=1e-9):
    sigma = np.asarray(cov, dtype=np.float64)
    n = sigma.shape[0]
    if n == 0:
        return np.array([], dtype=np.float64)
    if n == 1:
        return np.array([1.0], dtype=np.float64)

    if risk_budget is None:
        b = np.full(n, 1.0 / n, dtype=np.float64)
    else:
        b = np.asarray(risk_budget, dtype=np.float64)
        if len(b) != n or np.any(b < 0) or np.sum(b) <= 0:
            raise ValueError('risk_budget must be non-negative with length n and positive sum')
        b = b / np.sum(b)

    active = b > 1e-12
    if not np.all(active):
        w_full = np.zeros(n, dtype=np.float64)
        sub_cov = sigma[np.ix_(active, active)]
        w_full[active] = _risk_parity_erc(sub_cov, risk_budget=b[active], max_iter=max_iter, tol=tol)
        return w_full

    diag = np.clip(np.diag(sigma), 1e-12, None)
    y = 1.0 / np.sqrt(diag)
    y = y / np.sum(y)
    sy = sigma @ y

    for _ in range(max_iter):
        y_prev = y.copy()
        for i in range(n):
            aii = max(float(sigma[i, i]), 1e-12)
            cross = float(sy[i] - sigma[i, i] * y[i])
            disc = max(0.0, cross * cross + 4.0 * aii * float(b[i]))
            y_new = (-cross + np.sqrt(disc)) / (2.0 * aii)
            diff = y_new - y[i]
            if abs(diff) > 0:
                y[i] = y_new
                sy = sy + diff * sigma[:, i]
        if np.max(np.abs(y - y_prev)) <= tol:
            break

    w = np.clip(y, 0.0, None)
    s = float(np.sum(w))
    return w / s if s > 0 else np.full(n, 1.0 / n, dtype=np.float64)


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

        merged_leaves = clusters.pop(ca) + clusters.pop(cb)
        clusters[next_id] = merged_leaves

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


def _hierarchical_risk_parity_hrp(returns_or_cov, is_cov=False):
    cov = np.asarray(returns_or_cov, dtype=np.float64) if is_cov else _ledoit_wolf_cov(returns_or_cov)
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


def _apply_no_trade_band(current_weights, target_weights, abs_band=0.04, rel_band=0.20, cash_inflow_ratio=0.0):
    all_keys = sorted(set(current_weights.keys()) | set(target_weights.keys()))
    cur = {k: max(0.0, float(current_weights.get(k, 0.0))) for k in all_keys}
    tgt = {k: max(0.0, float(target_weights.get(k, 0.0))) for k in all_keys}

    cur_sum = sum(cur.values())
    cur = {k: (v / cur_sum if cur_sum > 0 else 0.0) for k, v in cur.items()}
    tgt_sum = sum(tgt.values())
    tgt = {k: (v / tgt_sum if tgt_sum > 0 else 0.0) for k, v in tgt.items()}

    inflow = max(0.0, float(cash_inflow_ratio))
    if inflow > 0:
        deficits = {k: max(0.0, (1.0 + inflow) * tgt[k] - cur[k]) for k in all_keys}
        def_sum = sum(deficits.values())
        if def_sum > 0:
            cur = {
                k: (cur[k] + inflow * (deficits[k] / def_sum)) / (1.0 + inflow)
                for k in all_keys
            }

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


def _apply_qdii_premium_guard(target_weights, premium_rates_pct, soft_cap_pct=3.0, hard_halt_pct=6.0, fallback_key='CASH'):
    if hard_halt_pct <= soft_cap_pct:
        raise ValueError('hard_halt_pct must exceed soft_cap_pct')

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


# ==============================================================================
# 二、标的池定义（0 个股纯 ETF，上市前自动跳过）
# ==============================================================================

RATE_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG'}
CREDIT_BOND_CODES = {'511220.XSHG'}
LONG_BOND_CODES = RATE_BOND_CODES | CREDIT_BOND_CODES
SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
COMMODITY_EXTRA_CODES = {'159985.XSHE', '159980.XSHE', '159981.XSHE'}
GOLD_CODE = '518880.XSHG'
TREASURY_CODE = '511260.XSHG'
LONG30_CODE = '511090.XSHG'
DEFENSIVE_KEEP_CODES = LONG_BOND_CODES | {GOLD_CODE, '159934.XSHE'} | set(SHIELD_CANDIDATES)
CASH_PROXY = '511880.XSHG'
CN_EQUITY_CODES = {'510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG', '515080.XSHG'}
BOND_CANDIDATES = ['511090.XSHG', '511260.XSHG', '511220.XSHG', '511010.XSHG']
BOND_CODE_SET = set(BOND_CANDIDATES)
CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')
PREMIUM_GUARD_CODES = {
    '513500.XSHG', '513100.XSHG', '513520.XSHG', '513030.XSHG',
    GOLD_CODE, '159934.XSHE', '159985.XSHE', '159980.XSHE', '159981.XSHE',
}

CORE_QUADRANTS = [
    ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
    ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
    ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
    ('黄金商品', 1, [GOLD_CODE]),
    ('海外QDII', 2, ['513500.XSHG', '513100.XSHG']),
]

TSMOM_BUCKETS_NON_BOND = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('黄金避险', [GOLD_CODE]),
    ('商品豆粕', ['159985.XSHE']),
    ('商品有色', ['159980.XSHE']),
    ('商品能化', ['159981.XSHE']),
    ('美股标普', ['513500.XSHG']),
    ('美股纳指', ['513100.XSHG']),
    ('亚欧QDII', ['513520.XSHG', '513030.XSHG']),
]

TSMOM_BUCKETS_COMM9 = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('利率国债', ['511260.XSHG', '511010.XSHG', '511380.XSHG']),
    ('黄金避险', [GOLD_CODE]),
    ('商品豆粕', ['159985.XSHE']),
    ('商品有色', ['159980.XSHE']),
    ('商品能化', ['159981.XSHE']),
    ('美股标普', ['513500.XSHG']),
    ('美股纳指', ['513100.XSHG']),
    ('亚欧QDII', ['513520.XSHG', '513030.XSHG']),
]

TSMOM_BUCKETS_CREDIT = TSMOM_BUCKETS_COMM9 + [
    ('信用城投', ['511220.XSHG']),
    ('超长国债', ['511090.XSHG']),
]

SECTOR_POOL = [
    '512800.XSHG', '159928.XSHE', '512480.XSHG', '159995.XSHE', '515880.XSHG',
    '159992.XSHE', '512010.XSHG', '512170.XSHG', '512660.XSHG', '515790.XSHG',
    '515030.XSHG', '512400.XSHG', '515220.XSHG', '159611.XSHE', '512880.XSHG',
    '512980.XSHG', '512690.XSHG', '512200.XSHG', '510880.XSHG',
]


# ==============================================================================
# 三、初始化与冻结参数（精确对应 w11_e4）
# ==============================================================================

def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    _init_params()
    _apply_cost_settings()
    _reset_schedule()


def process_initialize(context):
    _apply_cost_settings()


def after_code_changed(context):
    log.info('检测到代码更新，重载三腿费率与定时调度')
    if not hasattr(g, 'w_core'):
        _init_params()
    _apply_cost_settings()
    _reset_schedule()


def _reset_schedule():
    try:
        unschedule_all()
    except Exception:
        pass
    run_monthly(on_monthly, monthday=1, time='open')
    run_weekly(on_weekly, weekday=1, time='open')
    run_daily(on_daily_first_init, time='open')


def _init_params():
    g.version = 'TriLeg ETF V1.1 (Frozen w11_e4 JQ Sim-Clean Standalone)'

    # 顶层三腿配比（35% Core + 45% TSMOM + 20% 行业 HRP）
    g.w_core = 0.35
    g.w_tsmom = 0.45
    g.w_sector = 0.20

    # Core 压舱石参数（w09_d3 信用全天候）
    g.core_max_long_bond = 0.30
    g.core_max_credit_bond = 0.16
    g.core_max_total_bond = 0.38
    g.core_cov_window = 60
    g.core_abs_band = 0.05
    g.core_rel_band = 0.15
    g.core_ewma_weight = 0.50
    g.core_ewma_halflife = 30.0
    g.core_equity_only_corr_guard = True
    g.core_corr_guard_mode = 'downside_days'
    g.core_corr_exclude_commodities = True
    g.core_corr_thresh = 0.30
    g.core_corr_trim = 0.30
    g.core_include_commodity_quad = True
    g.core_include_credit_quad = True  # [冻结 w11_e4 核心开关] 启用 511220 城投信用债独立象限

    # TSMOM 趋势腿参数（w10_a4 短债超额 carry 门槛 + 双速一致共振）
    g.tsmom_universe_mode = 'comm11_credit'
    g.tsmom_bond_bucket_mode = 'best_bond_single'
    g.tsmom_bond_hurdle_mode = 'excess_short_bond'
    g.tsmom_bond_hurdle_win = 60
    g.tsmom_trend_windows = '24,60,120,240'
    g.tsmom_select_top_k = 5
    g.tsmom_concentrate_alpha = 0.50
    g.tsmom_target_vol = 0.075
    g.tsmom_ortho_cn_tilt = 0.35
    g.tsmom_max_single_weight = 0.26
    g.tsmom_trend_mode = 'dual_speed_agree'
    g.tsmom_vol_mode = 'ewma30'
    g.tsmom_risk_mode = 'erc_ortho'

    # Sector 行业轮动腿参数（w10_c4 18 行业 HRP + 动态国债黄金全天候停泊）
    g.sector_lookback = 60
    g.sector_lookback2 = 120
    g.sector_abs_ma_window = 72
    g.sector_top_k = 3
    g.sector_alloc_mode = 'hrp'
    g.sector_hrp_cov_mode = 'lw_ewma20'
    g.sector_breadth_mode = 'none'
    g.sector_shield_park_mode = 'allweather_dyn_bond'
    g.sector_decorr_penalty = 0.20
    g.sector_vol_cap = 0.16
    g.sector_port_vol_cap = 0.08
    g.sector_cov_mode = 'ewma20'
    g.sector_mkt_ma_window = 120
    g.sector_mkt_bear_cap = 0.50

    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0
    g.cost_stress_mult = 1.0

    g.core_targets = {}
    g.tsmom_targets = {}
    g.sector_targets = {}
    g._core_inited = False
    g._sector_inited = False
    g._week_tick = 0

    g.asset_groups = {
        'Core全天候': ['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '511010.XSHG', GOLD_CODE, '513500.XSHG', '513100.XSHG'],
        'TSMOM信用商品': ['511220.XSHG', '511090.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE', '513520.XSHG', '513030.XSHG'],
        '行业HRP轮动': list(SECTOR_POOL),
        '短融现金池': ['511360.XSHG', '511880.XSHG'],
    }


def _apply_cost_settings():
    mult = max(0.1, float(getattr(g, 'cost_stress_mult', 1.0)))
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
    try:
        set_order_cost(
            OrderCost(
                open_tax=0,
                close_tax=0,
                open_commission=0.0001 * mult,
                close_commission=0.0001 * mult,
                min_commission=0.1 * mult,
            ),
            type='bond',
        )
    except Exception:
        pass


# ==============================================================================
# 四、行情读取、T-2 溢价守卫与核心计算函数
# ==============================================================================

def _is_tradable(cur, code, side='any'):
    try:
        u = cur[code]
        if u.paused or not bool(u.last_price) or not np.isfinite(u.last_price) or float(u.last_price) <= 0:
            return False
        px = float(u.last_price)
        hi = getattr(u, 'high_limit', None)
        lo = getattr(u, 'low_limit', None)
        if side == 'buy' and hi is not None and np.isfinite(float(hi)) and float(hi) > 0 and px >= float(hi) * 0.999:
            return False
        if side == 'sell' and lo is not None and np.isfinite(float(lo)) and float(lo) > 0 and px <= float(lo) * 1.001:
            return False
        return True
    except Exception:
        return False


def _safe_attr_history(code, count):
    try:
        return attribute_history(code, count, '1d', ['close'], skip_paused=True, df=True)
    except Exception:
        return None


def _get_t2_premium_map(context, codes):
    """
    严格无未来函数溢价率获取：
    1) 优先读取本地引擎已做 T-2 保护的 `get_extras('premium_rate')`；
    2) 在聚宽云端（不支持 `premium_rate` 字段时）自动回退至 `get_extras('unit_net_value')` + 未复权收盘价 `fq=None` 复算，
       跨时区 QDII 强制截断至 `previous_date - 2天`（T-2），境内商品/黄金 ETF 截断至 `previous_date`（T-1）。
    """
    out = {}
    for c in codes:
        if c not in PREMIUM_GUARD_CODES:
            continue
        is_tz = c.startswith(CROSS_TZ_QDII_PREFIXES)
        # GPT 审计修复：精确交易日 T-2 截断（本地与聚宽统一口径，消除 T-3 双重退位）+ 失败告警
        t2_date = context.previous_date
        if is_tz:
            try:
                tdays = list(get_trade_days(end_date=context.previous_date, count=2))
                if len(tdays) >= 2:
                    t2_date = tdays[-2]
                else:
                    t2_date = context.previous_date - datetime.timedelta(days=2)
            except Exception:
                t2_date = context.previous_date - datetime.timedelta(days=2)
        got = False
        try:
            df = get_extras('premium_rate', [c], end_date=t2_date, count=2, df=True)
            if df is not None and not df.empty and c in df.columns:
                ser = df[c].dropna()
                if len(ser) >= 1:
                    out[c] = float(ser.iloc[-1])
                    got = True
        except Exception:
            pass
        if got:
            continue
        try:
            nav = get_extras('unit_net_value', [c], end_date=t2_date, count=5, df=True)
            if nav is not None and not nav.empty and c in nav.columns:
                sn = nav[c].dropna()
                if len(sn) > 0:
                    px = get_price(c, end_date=sn.index[-1], count=1, fields=['close'], fq=None)
                    if px is not None and not px.empty:
                        cv = float(px['close'].iloc[-1])
                        nv = float(sn.iloc[-1])
                        if nv > 0 and np.isfinite(cv):
                            out[c] = (cv / nv - 1.0) * 100.0
                            got = True
        except Exception:
            pass
        if not got:
            try:
                log.warn(f'[premium_guard] 无法获取 {c} 截至 {t2_date} 溢价数据')
            except Exception:
                pass
    return out


def _pick_shield(cur):
    for sc in SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            return sc
    return None


def _is_above_ma60(code):
    df = _safe_attr_history(code, 65)
    if df is not None and len(df) >= 60:
        c = df['close'].dropna().astype(float)
        if len(c) >= 60:
            return bool(float(c.iloc[-1]) > float(c.iloc[-60:].mean()))
    return False


def _pick_bond_park_from_series(bond_series_map):
    best_code = None
    best_sh = -1e9
    for code, closes in bond_series_map.items():
        if len(closes) < 62:
            continue
        if float(closes.iloc[-1]) <= float(closes.iloc[-60:].mean()):
            continue
        r60 = float(closes.iloc[-1] / closes.iloc[-61] - 1.0)
        rets = closes.pct_change().dropna().iloc[-60:]
        vol = max(float(rets.std() * np.sqrt(252.0)), 0.015) if len(rets) >= 20 else 0.05
        sh = r60 / vol
        if sh > best_sh:
            best_sh = sh
            best_code = code
    return best_code


def _resolve_sector_park(rem, park_mode, treasury_ok, gold_ok):
    pmode = str(park_mode).lower()
    t_share = 0.0
    g_share = 0.0
    if rem <= 0.10:
        return 0.0, 0.0, rem
    if pmode == 'treasury_blend':
        if treasury_ok:
            t_share = rem * 0.50
    elif pmode in ('allweather_blend', 'allweather_dyn_bond'):
        if treasury_ok:
            t_share = rem * 0.40
        if gold_ok:
            g_share = rem * 0.20
    return t_share, g_share, max(0.0, rem - t_share - g_share)


def _ewma_cov_ann(mat, halflife=20.0):
    t, _ = mat.shape
    alpha = 1.0 - np.exp(-np.log(2.0) / max(1.0, float(halflife)))
    w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
    w /= w.sum()
    mu = np.sum(mat * w[:, None], axis=0, keepdims=True)
    xc = mat - mu
    cov = (xc * w[:, None]).T @ xc
    return cov * 244.0


def _calc_vol_ann(rets, vol_win, vol_mode):
    tail = rets.iloc[-vol_win:].values
    mode = str(vol_mode).lower()
    if mode in ('ewma30', 'downside_ewma30'):
        t = len(tail)
        alpha = 1.0 - np.exp(-np.log(2.0) / 30.0)
        w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
        w /= w.sum()
        if mode == 'downside_ewma30':
            neg = np.minimum(tail, 0.0)
            var = 2.0 * float(np.sum(w * (neg ** 2)))
            mu = float(np.sum(w * tail))
            sym_var = float(np.sum(w * (tail - mu) ** 2))
            var = max(var, 0.30 * sym_var)
        else:
            mu = float(np.sum(w * tail))
            var = float(np.sum(w * (tail - mu) ** 2))
        return max(float(np.sqrt(max(var, 0.0) * 252.0)), 0.025)
    return max(float(np.std(tail, ddof=1) * np.sqrt(252.0)), 0.025)


def _calc_trend_score(closes, windows, vol_ann, trend_mode):
    sig_vals = []
    pos_flags = []
    sh_vals = []
    for w in windows:
        if len(closes) > w and closes.iloc[-1 - w] > 0:
            r_w = float(closes.iloc[-1] / closes.iloc[-1 - w] - 1.0)
            z_w = r_w / max(vol_ann * np.sqrt(w / 252.0), 0.02)
            s_w = float(np.clip(z_w / 1.5, 0.0, 1.0)) if r_w > 0.0 else 0.0
            sig_vals.append(s_w)
            pos_flags.append(1.0 if r_w > 0.0 else 0.0)
            sh_vals.append(z_w)
    if not sig_vals:
        return 0.0, 0.0
    base = float(np.mean(sig_vals))
    if str(trend_mode).lower() == 'dual_speed_agree':
        agree = float(np.mean(pos_flags))
        if agree >= 0.99:
            score = min(1.0, base * 1.15)
        elif agree < 0.75:
            score = base * max(0.35, agree)
        else:
            score = base
    else:
        score = base
    return score, float(np.mean(sh_vals))


def _passes_bond_cash_hurdle(bond_closes, cash_closes, hurdle_win=60):
    hw = max(20, int(hurdle_win))
    if cash_closes is None or len(cash_closes) <= hw or cash_closes.iloc[-1 - hw] <= 0:
        return True
    if bond_closes is None or len(bond_closes) <= hw or bond_closes.iloc[-1 - hw] <= 0:
        return False
    cash_r = float(cash_closes.iloc[-1] / cash_closes.iloc[-1 - hw] - 1.0)
    bond_r = float(bond_closes.iloc[-1] / bond_closes.iloc[-1 - hw] - 1.0)
    return bond_r > cash_r + 0.001


def _select_best_bond_from_series(
    series_map,
    windows,
    vol_win,
    vol_mode,
    trend_mode,
    cash_closes=None,
    hurdle_mode='none',
    hurdle_win=60,
):
    use_hurdle = str(hurdle_mode).lower() == 'excess_short_bond'
    best_code = None
    best_sh = -1e9
    for code, closes in series_map.items():
        rets = closes.pct_change().dropna()
        if len(rets) < vol_win:
            continue
        if use_hurdle and not _passes_bond_cash_hurdle(closes, cash_closes, hurdle_win=hurdle_win):
            continue
        vol_ann = _calc_vol_ann(rets, vol_win, vol_mode)
        sc, raw_sh = _calc_trend_score(closes, windows, vol_ann, trend_mode)
        if use_hurdle and sc <= 0.0:
            continue
        if raw_sh > best_sh:
            best_sh = raw_sh
            best_code = code
    return best_code


def _solve_core_hrp_from_rets(rets_df, ewma_weight=0.50, ewma_halflife=30.0):
    cov_lw = _ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_ew = float(np.clip(float(ewma_weight), 0.0, 1.0))
    if w_ew > 0.0:
        cov_ew = _ewma_cov(rets_df.values, halflife=float(ewma_halflife), annualize=244.0)
        cov_mat = (1.0 - w_ew) * cov_lw + w_ew * cov_ew
    else:
        cov_mat = cov_lw
    return _hierarchical_risk_parity_hrp(cov_mat, is_cov=True)


def _solve_sector_hrp_weights(rets_df, hrp_cov_mode='lw_ewma20'):
    cols = list(rets_df.columns)
    if not cols:
        return {}
    if len(cols) == 1:
        return {cols[0]: 1.0}
    cov_lw = _ledoit_wolf_cov(rets_df.values, annualize=244.0)
    if str(hrp_cov_mode).lower() == 'lw_ewma20' and len(rets_df) >= 12:
        cov_ew = _ewma_cov_ann(rets_df.values, halflife=20.0)
        cov_mat = 0.5 * cov_lw + 0.5 * cov_ew
    else:
        cov_mat = cov_lw
    w_arr = _hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    return {c: float(w) for c, w in zip(cols, w_arr)}


def _align_returns_matrix(rets_map, codes, window=60, min_common=20):
    """按真实日期索引严格对齐收益矩阵（绝不做无日期交集的位置拼接）。

    返回 `(mat, common_days)`；若日期交集不足 `min_common`，返回 `(None, common_days)`，
    交由调用方走保守的对角/满相关安全降级路径并记录告警。
    """
    series_dict = {}
    for c in codes:
        s = rets_map.get(c)
        if s is None or len(s) == 0:
            return None, 0
        if not isinstance(s, pd.Series):
            return None, 0
        series_dict[c] = s.dropna()
    aligned = pd.DataFrame(series_dict).dropna(how='any')
    n_common = int(len(aligned))
    if n_common < min_common:
        return None, n_common
    return aligned.iloc[-window:].to_numpy(dtype=float), min(n_common, window)


def _diagonal_cov_ann(rets_map, codes, window=60, annualize=244.0):
    """日期交集不足时的保守对角协方差（各自取最近 window 日自身方差，不做跨期错位协方差）。"""
    vars_ann = []
    for c in codes:
        s = rets_map[c].dropna().iloc[-window:]
        v = float(np.var(s.to_numpy(dtype=float), ddof=1)) * annualize if len(s) >= 2 else (0.20 ** 2)
        if not np.isfinite(v) or v <= 1e-8:
            v = 0.20 ** 2
        vars_ann.append(v)
    return np.diag(vars_ann)


def _solve_tsmom_erc_weights(rets_map, scores, cn_tilt, max_single):
    act_codes = [c for c, sc in scores.items() if sc > 0.0 and c in rets_map]
    if not act_codes:
        return {}
    if len(act_codes) == 1:
        c0 = act_codes[0]
        return {c0: min(max_single, float(scores[c0]))}
    mat, n_common = _align_returns_matrix(rets_map, act_codes, window=60, min_common=20)
    if mat is not None:
        cov_ann = _ledoit_wolf_cov(mat, annualize=244.0)
    else:
        try:
            log.warn(f'[tsmom_erc] 共同交易日不足({n_common}<20)，安全降级为对角方差ERC: {act_codes}')
        except Exception:
            pass
        cov_ann = _diagonal_cov_ann(rets_map, act_codes, window=60, annualize=244.0)
    budgets = []
    for c in act_codes:
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        budgets.append(max(1e-4, float(scores[c]) * mult))
    w_erc = _risk_parity_erc(cov_ann, risk_budget=budgets)
    return {c: min(max_single, float(w)) for c, w in zip(act_codes, w_erc)}


def _scale_tsmom_target_vol(tgt, rets_map, tv_ann, window=60, min_common=20):
    """使用与 ERC 相同的严格日期对齐 60 日窗口计算组合年化波动率并缩放；
    若共同交易日不足，按最保守的完全正相关上界 `sum(w_i * sigma_i)` 估算波动并告警。
    """
    if tv_ann <= 0.0 or not tgt:
        return dict(tgt)
    codes = list(tgt.keys())
    wv = np.array([tgt[c] for c in codes], dtype=float)
    if len(codes) == 1:
        s0 = rets_map[codes[0]].dropna().iloc[-window:]
        sd = float(np.std(s0.to_numpy(dtype=float), ddof=1)) * np.sqrt(252.0) if len(s0) >= 2 else 0.20
        pvol = float(max(abs(wv[0]) * sd, 1e-5))
    else:
        mat, n_common = _align_returns_matrix(rets_map, codes, window=window, min_common=min_common)
        if mat is not None:
            cov_ann = np.cov(mat, rowvar=False) * 252.0
            pvar = float(wv @ cov_ann @ wv) if cov_ann.ndim == 2 else float(cov_ann) * float(wv[0] ** 2)
            pvol = float(np.sqrt(max(pvar, 1e-10)))
        else:
            try:
                log.warn(f'[tsmom_tvol] 共同交易日不足({n_common}<{min_common})，采用完全正相关保守波动上界: {codes}')
            except Exception:
                pass
            sigmas = []
            for c in codes:
                sc = rets_map[c].dropna().iloc[-window:]
                sd = float(np.std(sc.to_numpy(dtype=float), ddof=1)) * np.sqrt(252.0) if len(sc) >= 2 else 0.20
                sigmas.append(sd if np.isfinite(sd) and sd > 1e-5 else 0.20)
            pvol = float(max(np.dot(np.abs(wv), np.array(sigmas, dtype=float)), 1e-5))
    if pvol > tv_ann:
        sc_v = tv_ann / pvol
        return {c: v * sc_v for c, v in tgt.items()}
    return dict(tgt)


def _cap_core_bonds(tgt, max_rate=0.30, max_credit=0.16, max_total=0.38):
    excess = 0.0
    rate_sum = sum(tgt.get(c, 0.0) for c in RATE_BOND_CODES)
    if rate_sum > max_rate and rate_sum > 1e-9:
        sc = max_rate / rate_sum
        excess += (rate_sum - max_rate)
        for c in list(tgt.keys()):
            if c in RATE_BOND_CODES:
                tgt[c] *= sc
    cred_sum = sum(tgt.get(c, 0.0) for c in CREDIT_BOND_CODES)
    if cred_sum > max_credit and cred_sum > 1e-9:
        sc = max_credit / cred_sum
        excess += (cred_sum - max_credit)
        for c in list(tgt.keys()):
            if c in CREDIT_BOND_CODES:
                tgt[c] *= sc
    tot_b = sum(tgt.get(c, 0.0) for c in LONG_BOND_CODES)
    if tot_b > max_total and tot_b > 1e-9:
        sc = max_total / tot_b
        excess += (tot_b - max_total)
        for c in list(tgt.keys()):
            if c in LONG_BOND_CODES:
                tgt[c] *= sc
    return excess


# ==============================================================================
# 五、三腿目标权重计算（Core / TSMOM / Sector）与合并净额执行
# ==============================================================================

def _compute_core_targets(context, cur):
    w_core = float(getattr(g, 'w_core', 0.35))
    if w_core <= 1e-6:
        g.core_targets = {}
        return

    quad_cfg = list(CORE_QUADRANTS)
    if bool(getattr(g, 'core_include_commodity_quad', True)):
        quad_cfg.append(('抗通胀商品', 1, ['159985.XSHE', '159980.XSHE', '159981.XSHE']))
    include_cred = bool(getattr(g, 'core_include_credit_quad', True))
    if include_cred:
        quad_cfg.append(('信用城投', 1, ['511220.XSHG']))

    cov_win = int(getattr(g, 'core_cov_window', 60))
    fetch_bars = max(cov_win + 10, 75)
    series_map = {}
    valid_codes = []
    bond_fallback = None
    for qname, max_picks, cands in quad_cfg:
        picked = 0
        for c in cands:
            if picked >= max_picks:
                break
            if not _is_tradable(cur, c):
                continue
            df = _safe_attr_history(c, fetch_bars)
            if df is None or len(df) < min(40, cov_win):
                continue
            s = df['close'].dropna().astype(float)
            if len(s) < min(40, cov_win) or s.iloc[-1] <= 0:
                continue
            series_map[c] = s
            valid_codes.append(c)
            if qname == '利率国债' and bond_fallback is None:
                bond_fallback = c
            picked += 1

    if len(valid_codes) < 2:
        return

    px_df = pd.DataFrame(series_map).dropna()
    rets_df = px_df.pct_change().dropna().iloc[-cov_win:]
    if len(rets_df) < 20:
        return

    w_arr = _solve_core_hrp_from_rets(
        rets_df,
        ewma_weight=getattr(g, 'core_ewma_weight', 0.50),
        ewma_halflife=getattr(g, 'core_ewma_halflife', 30.0),
    )
    tgt = {c: float(w) * 0.98 for c, w in zip(rets_df.columns, w_arr)}

    shield = _pick_shield(cur)
    prem_map = _get_t2_premium_map(context, list(tgt.keys()))
    if prem_map:
        tgt = _apply_qdii_premium_guard(
            tgt,
            prem_map,
            soft_cap_pct=float(getattr(g, 'qdii_soft_cap', 3.0)),
            hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
            fallback_key=bond_fallback or shield or 'CASH',
        )
        tgt.pop('CASH', None)

    if bool(getattr(g, 'core_equity_only_corr_guard', True)):
        sub_df = rets_df
        if bool(getattr(g, 'core_corr_exclude_commodities', True)):
            keep_cols = [c for c in rets_df.columns if c not in COMMODITY_EXTRA_CODES and c not in CREDIT_BOND_CODES]
            if len(keep_cols) >= 3:
                sub_df = rets_df[keep_cols]
        if str(getattr(g, 'core_corr_guard_mode', 'downside_days')).lower() == 'downside_days':
            eq_cols = [c for c in sub_df.columns if c not in DEFENSIVE_KEEP_CODES]
            if eq_cols:
                dn = sub_df.loc[sub_df[eq_cols].mean(axis=1) < 0.0]
                if len(dn) >= 15:
                    sub_df = dn
        corr_m = sub_df.corr().values
        n_c = corr_m.shape[0]
        if n_c >= 3:
            off_diag = [corr_m[i, j] for i in range(n_c) for j in range(i + 1, n_c) if np.isfinite(corr_m[i, j])]
            avg_corr = float(np.mean(off_diag)) if off_diag else 0.0
            if avg_corr >= float(getattr(g, 'core_corr_thresh', 0.30)):
                trim_frac = float(getattr(g, 'core_corr_trim', 0.30))
                freed = 0.0
                for c in list(tgt.keys()):
                    if c not in DEFENSIVE_KEEP_CODES:
                        cut = tgt[c] * trim_frac
                        tgt[c] -= cut
                        freed += cut
                if shield and freed > 0.0:
                    tgt[shield] = tgt.get(shield, 0.0) + freed

    max_rate = float(getattr(g, 'core_max_long_bond', 0.30))
    if include_cred:
        excess = _cap_core_bonds(
            tgt,
            max_rate=max_rate,
            max_credit=float(getattr(g, 'core_max_credit_bond', 0.16)),
            max_total=float(getattr(g, 'core_max_total_bond', 0.38)),
        )
    else:
        excess = _cap_core_bonds(tgt, max_rate=max_rate, max_credit=0.0, max_total=max_rate)
    if shield and excess > 0.0:
        tgt[shield] = tgt.get(shield, 0.0) + excess

    rem_c = max(0.0, 0.98 - sum(tgt.values()))
    if shield and rem_c > 0.01:
        tgt[shield] = tgt.get(shield, 0.0) + rem_c

    if g._core_inited and g.core_targets:
        cur_c = dict(g.core_targets)
        cur_c['CASH'] = max(0.0, 1.0 - sum(cur_c.values()))
        tgt_c = dict(tgt)
        tgt_c['CASH'] = max(0.0, 1.0 - sum(tgt_c.values()))
        banded = _apply_no_trade_band(
            cur_c,
            tgt_c,
            abs_band=float(getattr(g, 'core_abs_band', 0.05)),
            rel_band=float(getattr(g, 'core_rel_band', 0.15)),
        )
        g.core_targets = {k: v for k, v in banded.items() if k != 'CASH'}
    else:
        g.core_targets = tgt
    g._core_inited = True


def _compute_tsmom_targets(context, cur):
    w_tsmom = float(getattr(g, 'w_tsmom', 0.45))
    if w_tsmom <= 1e-6:
        g.tsmom_targets = {}
        return

    u_mode = str(getattr(g, 'tsmom_universe_mode', 'comm11_credit')).lower()
    b_mode = str(getattr(g, 'tsmom_bond_bucket_mode', 'best_bond_single')).lower()
    hurdle_mode = str(getattr(g, 'tsmom_bond_hurdle_mode', 'excess_short_bond')).lower()
    hurdle_win = max(20, int(getattr(g, 'tsmom_bond_hurdle_win', 60)))
    windows = [int(x.strip()) for x in str(getattr(g, 'tsmom_trend_windows', '24,60,120,240')).split(',') if x.strip()]
    max_win = max(windows) if windows else 240
    need_bars = max(max_win + 5, hurdle_win + 10, 75)
    vol_mode = str(getattr(g, 'tsmom_vol_mode', 'ewma30')).lower()
    trend_mode = str(getattr(g, 'tsmom_trend_mode', 'dual_speed_agree')).lower()
    risk_mode = str(getattr(g, 'tsmom_risk_mode', 'erc_ortho')).lower()
    cn_tilt = float(getattr(g, 'tsmom_ortho_cn_tilt', 0.35))
    max_single = float(getattr(g, 'tsmom_max_single_weight', 0.26))

    cash_closes = None
    if hurdle_mode == 'excess_short_bond' and _is_tradable(cur, CASH_PROXY):
        cdf = _safe_attr_history(CASH_PROXY, hurdle_win + 10)
        if cdf is not None and len(cdf) >= hurdle_win + 2:
            cash_closes = cdf['close'].dropna().astype(float)

    active = []
    hist_map = {}

    if b_mode == 'best_bond_single':
        buckets = TSMOM_BUCKETS_NON_BOND
        bond_series = {}
        for bc in BOND_CANDIDATES:
            if not _is_tradable(cur, bc):
                continue
            df = _safe_attr_history(bc, need_bars)
            if df is None or len(df) < 65:
                continue
            s = df['close'].dropna().astype(float)
            if len(s) >= 65 and s.iloc[-1] > 0:
                bond_series[bc] = s
        best_b = _select_best_bond_from_series(
            bond_series,
            windows,
            60,
            vol_mode,
            trend_mode,
            cash_closes=cash_closes,
            hurdle_mode=hurdle_mode,
            hurdle_win=hurdle_win,
        )
        if best_b:
            active.append(best_b)
            hist_map[best_b] = bond_series[best_b]
    else:
        buckets = TSMOM_BUCKETS_CREDIT if u_mode == 'comm11_credit' else TSMOM_BUCKETS_COMM9

    for _, cands in buckets:
        for c in cands:
            if not _is_tradable(cur, c):
                continue
            df = _safe_attr_history(c, need_bars)
            if df is None or len(df) < 65:
                continue
            s = df['close'].dropna().astype(float)
            if len(s) < 65 or s.iloc[-1] <= 0:
                continue
            active.append(c)
            hist_map[c] = s
            break

    if not active:
        return

    inv_vols = {}
    scores = {}
    sharpe_ranks = {}
    rets_map = {}
    prem_map = _get_t2_premium_map(context, active)
    for c in active:
        s = hist_map[c]
        rets = s.pct_change().dropna()
        if len(rets) < 60:
            continue
        vol_ann = _calc_vol_ann(rets, 60, vol_mode)
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        inv_vols[c] = (1.0 / vol_ann) * mult
        rets_map[c] = rets.iloc[-75:]

        sc, raw_sh = _calc_trend_score(s, windows, vol_ann, trend_mode)
        if hurdle_mode == 'excess_short_bond' and c in BOND_CODE_SET:
            if not _passes_bond_cash_hurdle(s, cash_closes, hurdle_win=hurdle_win):
                sc = 0.0
        sharpe_ranks[c] = raw_sh * mult
        pr = prem_map.get(c, 0.0)
        if pr >= float(getattr(g, 'qdii_hard_halt', 6.0)):
            sc = 0.0
        elif pr >= float(getattr(g, 'qdii_soft_cap', 3.0)):
            sc *= 0.5
        scores[c] = sc

    if not inv_vols:
        return

    top_k = int(getattr(g, 'tsmom_select_top_k', 5) or 0)
    if top_k > 0:
        pos_cands = [c for c in inv_vols if scores.get(c, 0.0) > 0.0]
        pos_cands.sort(key=lambda c: sharpe_ranks.get(c, 0.0), reverse=True)
        keep_set = set(pos_cands[:top_k])
        for c in list(scores.keys()):
            if c not in keep_set:
                scores[c] = 0.0

    tot_iv = sum(inv_vols.values())
    alpha = float(np.clip(float(getattr(g, 'tsmom_concentrate_alpha', 0.50)), 0.0, 1.0))

    w_base = {c: min((inv_vols[c] / tot_iv) * scores.get(c, 0.0), max_single) for c in inv_vols}
    if risk_mode == 'erc_ortho':
        w_conc = _solve_tsmom_erc_weights(rets_map, scores, cn_tilt, max_single)
        act_frac = float(np.mean([1.0 if scores.get(c, 0.0) > 0.0 else 0.0 for c in inv_vols]))
        if len(w_conc) > 0 and act_frac < 0.35:
            scale_c = max(0.50, act_frac / 0.35)
            w_conc = {k: v * scale_c for k, v in w_conc.items()}
    else:
        act = {c: inv_vols[c] * scores.get(c, 0.0) for c in inv_vols if scores.get(c, 0.0) > 0.0}
        act_sum = sum(act.values())
        w_conc = {c: min(act.get(c, 0.0) / act_sum, max_single) for c in inv_vols} if act_sum > 0 else {c: 0.0 for c in inv_vols}

    tgt = {}
    for c in inv_vols:
        w = (1.0 - alpha) * w_base.get(c, 0.0) + alpha * w_conc.get(c, 0.0)
        if w > 0.01:
            tgt[c] = w

    tv_ann = float(getattr(g, 'tsmom_target_vol', 0.075) or 0.0)
    if tv_ann > 0.0 and tgt:
        tgt = _scale_tsmom_target_vol(tgt, rets_map, tv_ann, window=60, min_common=20)

    tot_r = sum(tgt.values())
    if tot_r > 0.98:
        sc = 0.98 / tot_r
        tgt = {c: v * sc for c, v in tgt.items()}

    rem = max(0.0, 0.98 - sum(tgt.values()))
    shield = _pick_shield(cur)
    if shield and rem > 0.01:
        tgt[shield] = tgt.get(shield, 0.0) + rem
    g.tsmom_targets = tgt


def _compute_sector_targets(context, cur):
    w_sec = float(getattr(g, 'w_sector', 0.20))
    if w_sec <= 1e-6:
        g.sector_targets = {}
        g._sector_inited = True
        return

    lb1 = max(20, int(getattr(g, 'sector_lookback', 60)))
    lb2 = int(getattr(g, 'sector_lookback2', 120) or 0)
    ma_win = max(20, int(getattr(g, 'sector_abs_ma_window', 72)))
    mkt_ma = int(getattr(g, 'sector_mkt_ma_window', 120))
    alloc_mode = str(getattr(g, 'sector_alloc_mode', 'hrp')).lower()
    hrp_cov_mode = str(getattr(g, 'sector_hrp_cov_mode', 'lw_ewma20')).lower()
    breadth_mode = str(getattr(g, 'sector_breadth_mode', 'none')).lower()
    park_mode = str(getattr(g, 'sector_shield_park_mode', 'allweather_dyn_bond')).lower()
    decorr_pen = float(getattr(g, 'sector_decorr_penalty', 0.20) or 0.0)

    regime_cap = 1.0
    mkt_ret_lb1 = 0.0
    mkt_ret_lb2 = 0.0
    mdf = _safe_attr_history('000300.XSHG', max(mkt_ma + 5, lb1 + 10, lb2 + 10))
    if mdf is not None and not mdf.empty:
        mc = mdf['close'].dropna().astype(float)
        if len(mc) > lb1 and mc.iloc[-1 - lb1] > 0:
            mkt_ret_lb1 = float(mc.iloc[-1] / mc.iloc[-1 - lb1] - 1.0)
        if lb2 > 0 and len(mc) > lb2 and mc.iloc[-1 - lb2] > 0:
            mkt_ret_lb2 = float(mc.iloc[-1] / mc.iloc[-1 - lb2] - 1.0)
        if mkt_ma > 0 and len(mc) >= mkt_ma and float(mc.iloc[-1]) < float(mc.iloc[-mkt_ma:].mean()):
            regime_cap = float(getattr(g, 'sector_mkt_bear_cap', 0.50))

    rows = []
    rets_40_map = {}
    rets_60_map = {}
    need_bars = max(lb1 + 10, lb2 + 10, ma_win + 10, 80)
    for c in SECTOR_POOL:
        if not _is_tradable(cur, c):
            continue
        df = _safe_attr_history(c, need_bars)
        if df is None or len(df) < max(lb1 + 2, ma_win + 2):
            continue
        s = df['close'].dropna().astype(float)
        if len(s) < max(lb1 + 2, ma_win + 2) or s.iloc[-1] <= 0:
            continue
        rets = s.pct_change().dropna()
        vlb1 = max(float(rets.iloc[-lb1:].std() * np.sqrt(252.0)), 0.05)
        v20 = max(float(rets.iloc[-20:].std() * np.sqrt(252.0)), 0.05)
        rlb1 = float(s.iloc[-1] / s.iloc[-1 - lb1] - 1.0)
        ex1 = (rlb1 - 0.5 * mkt_ret_lb1) / vlb1
        if lb2 > 0 and len(s) > lb2 and s.iloc[-1 - lb2] > 0:
            vlb2 = max(float(rets.iloc[-lb2:].std() * np.sqrt(252.0)), 0.05)
            rlb2 = float(s.iloc[-1] / s.iloc[-1 - lb2] - 1.0)
            ex2 = (rlb2 - 0.5 * mkt_ret_lb2) / vlb2
            ex_sh = 0.5 * (ex1 + ex2)
        else:
            ex_sh = ex1
        above_ma = bool(s.iloc[-1] > float(s.iloc[-ma_win:].mean()))
        rets_40_map[c] = rets.iloc[-40:]
        rets_60_map[c] = rets.iloc[-60:]
        rows.append({'code': c, 'excess_sharpe': ex_sh, 'vol_20': v20, 'above_ma': above_ma})

    tgt = {}
    if rows:
        fdf = pd.DataFrame(rows).set_index('code')
        top_k = max(1, int(getattr(g, 'sector_top_k', 3)))
        pool = fdf[(fdf['above_ma']) & (fdf['excess_sharpe'] > 0.0)].sort_values('excess_sharpe', ascending=False)
        if decorr_pen > 0.0 and len(pool) > 1:
            r60_df = pd.DataFrame({c: rets_60_map[c] for c in pool.index if c in rets_60_map}).dropna()
            corr_df = r60_df.corr() if len(r60_df) >= 20 else pd.DataFrame()
            picked = []
            rem_codes = list(pool.index)
            while rem_codes and len(picked) < top_k:
                if not picked or corr_df.empty:
                    best = rem_codes[0]
                else:
                    best = None
                    best_val = -1e9
                    for c in rem_codes:
                        base_sc = float(pool.loc[c, 'excess_sharpe'])
                        if c in corr_df.index:
                            max_c = max(float(corr_df.loc[c, p]) for p in picked if p in corr_df.columns) if any(p in corr_df.columns for p in picked) else 0.0
                        else:
                            max_c = 0.0
                        adj = base_sc - decorr_pen * max(0.0, max_c)
                        if adj > best_val:
                            best_val = adj
                            best = c
                picked.append(best)
                rem_codes.remove(best)
            cands = pool.loc[picked]
        else:
            cands = pool.head(top_k)

        breadth_mult = 1.0
        if breadth_mode == 'sqrt_slot':
            breadth_mult = float(np.sqrt(min(1.0, len(cands) / float(top_k))))

        vol_cap = float(getattr(g, 'sector_vol_cap', 0.16))
        if not cands.empty:
            if alloc_mode == 'hrp' and len(cands) >= 2:
                r60_sub = pd.DataFrame({c: rets_60_map[c] for c in cands.index if c in rets_60_map}).dropna()
                if len(r60_sub) >= 20:
                    bw = pd.Series(_solve_sector_hrp_weights(r60_sub, hrp_cov_mode=hrp_cov_mode))
                else:
                    iv = 1.0 / cands['vol_20'].clip(lower=0.08)
                    bw = iv / iv.sum()
            else:
                iv = 1.0 / cands['vol_20'].clip(lower=0.08)
                bw = iv / iv.sum()

            for c, b in bw.items():
                sc = min(1.0, vol_cap / float(cands.loc[c, 'vol_20'])) if vol_cap > 0 else 1.0
                tgt[c] = float(b) * sc * regime_cap * breadth_mult

    port_vol_cap = float(getattr(g, 'sector_port_vol_cap', 0.08) or 0.0)
    cov_mode = str(getattr(g, 'sector_cov_mode', 'ewma20')).lower()
    if port_vol_cap > 0.0 and tgt:
        pick_codes = [c for c in tgt if c in rets_40_map]
        if pick_codes:
            rmat = pd.DataFrame({c: rets_40_map[c] for c in pick_codes}).dropna()
            if cov_mode != 'ewma20':
                rmat = rmat.iloc[-20:]
            if len(rmat) >= 12:
                wv = np.array([tgt[c] for c in pick_codes], dtype=float)
                if cov_mode == 'ewma20':
                    cov_ann = _ewma_cov_ann(rmat.values, halflife=20.0)
                else:
                    cov_ann = np.cov(rmat.values, rowvar=False) * 244.0
                pvar = float(wv @ cov_ann @ wv) if cov_ann.ndim == 2 else float(cov_ann) * float(wv[0] ** 2)
                pvol = float(np.sqrt(max(pvar, 1e-10)))
                if pvol > port_vol_cap:
                    sc = port_vol_cap / pvol
                    tgt = {c: v * sc for c, v in tgt.items()}

    rem = max(0.0, 0.98 - sum(tgt.values()))
    shield = _pick_shield(cur)
    if rem > 0.01:
        bond_park_code = TREASURY_CODE
        if park_mode == 'allweather_dyn_bond':
            bmap = {}
            for bc in (TREASURY_CODE, LONG30_CODE):
                if _is_tradable(cur, bc):
                    bdf = _safe_attr_history(bc, 65)
                    if bdf is not None and len(bdf) >= 62:
                        bc_s = bdf['close'].dropna().astype(float)
                        if len(bc_s) >= 62:
                            bmap[bc] = bc_s
            picked_b = _pick_bond_park_from_series(bmap)
            t_ok = picked_b is not None
            if picked_b:
                bond_park_code = picked_b
        elif park_mode in ('treasury_blend', 'allweather_blend'):
            t_ok = _is_tradable(cur, TREASURY_CODE) and _is_above_ma60(TREASURY_CODE)
        else:
            t_ok = False

        g_ok = _is_tradable(cur, GOLD_CODE) and _is_above_ma60(GOLD_CODE) if park_mode in ('allweather_blend', 'allweather_dyn_bond') else False
        t_share, g_share, s_share = _resolve_sector_park(rem, park_mode, t_ok, g_ok)
        if t_share > 0.01:
            tgt[bond_park_code] = tgt.get(bond_park_code, 0.0) + t_share
        if g_share > 0.01:
            tgt[GOLD_CODE] = tgt.get(GOLD_CODE, 0.0) + g_share
        if shield and s_share > 0.01:
            tgt[shield] = tgt.get(shield, 0.0) + s_share
    g.sector_targets = tgt
    g._sector_inited = True


def _sync_master_portfolio(context, cur):
    w_core = float(getattr(g, 'w_core', 0.35))
    w_tsmom = float(getattr(g, 'w_tsmom', 0.45))
    w_sector = float(getattr(g, 'w_sector', 0.20))
    norm = max(w_core + w_tsmom + w_sector, 1e-9)

    combined = {}
    for leg_w, leg_map in (
        (w_core / norm, g.core_targets),
        (w_tsmom / norm, g.tsmom_targets),
        (w_sector / norm, g.sector_targets),
    ):
        if leg_w <= 0 or not leg_map:
            continue
        for c, wt in leg_map.items():
            combined[c] = combined.get(c, 0.0) + leg_w * float(wt)

    tot_w = sum(combined.values())
    if tot_w > 0.985:
        sc = 0.985 / tot_w
        combined = {c: v * sc for c, v in combined.items()}

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    min_diff_etf = max(1000.0, total_val * 0.008)

    cur_vals = {
        c: float(pos.value)
        for c, pos in context.portfolio.positions.items()
        if pos.total_amount > 0
    }

    used_w = sum(v for k, v in combined.items() if k != CASH_PROXY)
    mmf_w = combined.get(CASH_PROXY, 0.0) + max(0.0, 0.98 - used_w - combined.get(CASH_PROXY, 0.0))
    if _is_tradable(cur, CASH_PROXY):
        mmf_px = float(cur[CASH_PROXY].last_price)
        if total_val * mmf_w >= mmf_px * 102.0:
            combined[CASH_PROXY] = mmf_w
        elif CASH_PROXY in combined:
            del combined[CASH_PROXY]

    all_codes = set(cur_vals.keys()) | set(combined.keys())
    sells = []
    buys = []
    for c in all_codes:
        tv = total_val * float(combined.get(c, 0.0))
        cv = cur_vals.get(c, 0.0)
        if tv < 500.0 and cv > 0.0:
            sells.append((c, 0.0, cv))
        elif cv - tv >= min_diff_etf:
            sells.append((c, tv, cv - tv))
        elif tv - cv >= min_diff_etf:
            buys.append((c, tv, tv - cv))

    sells.sort(key=lambda x: (0 if x[0] in SHIELD_CANDIDATES else 1, -x[2]))
    for c, tv, _ in sells:
        if not _is_tradable(cur, c, side='sell'):
            continue
        if tv <= 0.0:
            order_target_value(c, 0.0)
            continue
        px = float(cur[c].last_price)
        pos = context.portfolio.positions[c] if c in context.portfolio.positions else None
        cv = float(pos.value) if pos is not None else 0.0
        cur_amt = int(pos.total_amount) if pos is not None else 0
        # 聚宽要求非清仓减仓至少 100 股，过滤百元债券 ETF 不足 1 手的无效委托，保持模拟盘日志 0 ERROR
        if cur_amt >= 100 and (cv - tv) >= px * 100.0:
            order_target_value(c, tv)

    buys.sort(key=lambda x: (1 if x[0] == CASH_PROXY else 0, -x[2]))
    for c, tv, _ in buys:
        if not _is_tradable(cur, c, side='buy'):
            continue
        px = float(cur[c].last_price)
        avail = float(context.portfolio.available_cash)
        cv = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        want = tv * 0.995
        delta = want - cv
        buy_val = min(delta, avail * 0.988)
        # 聚宽要求开仓/加仓至少 100 股（含 0.1% 滑点与万一佣金缓冲），过滤不足 1 手委托
        if delta >= min_diff_etf and avail > 1000.0 and buy_val >= px * 100.15:
            order_target_value(c, cv + buy_val)

    # GPT 审计修复：记录成交后真实账户持仓占比，而非目标权重
    tv_now = max(float(context.portfolio.total_value), 1.0)
    lb_wt = sum(float(context.portfolio.positions[c].value) for c in LONG_BOND_CODES if c in context.portfolio.positions) / tv_now
    sh_wt = sum(float(context.portfolio.positions[c].value) for c in SHIELD_CANDIDATES if c in context.portfolio.positions) / tv_now
    record(long_bond_wt=round(lb_wt * 100.0, 2), shield_wt=round(sh_wt * 100.0, 2))


def on_monthly(context):
    cur = get_current_data()
    _compute_core_targets(context, cur)
    _compute_tsmom_targets(context, cur)
    if not g._sector_inited:
        _compute_sector_targets(context, cur)
    _sync_master_portfolio(context, cur)


def on_weekly(context):
    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    if (g._week_tick - 1) % 2 != 0:
        return
    cur = get_current_data()
    _compute_sector_targets(context, cur)
    if not g._core_inited:
        _compute_core_targets(context, cur)
        _compute_tsmom_targets(context, cur)
    _sync_master_portfolio(context, cur)


def on_daily_first_init(context):
    """年中/周中任意交易日启动模拟盘时，首日开盘自动建仓；建仓完成后每日 O(1) 空返，不影响月初/双周节奏。"""
    if getattr(g, '_core_inited', False):
        return
    on_monthly(context)
