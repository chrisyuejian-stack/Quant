# -*- coding: utf-8 -*-
"""
全 ETF 三腿正交母组合实盘单文件 v1.2.1 Agg（激进档定稿 · 三方红队全闭环版 · 聚宽零依赖直贴版）
================================================================================
升级定位（零数据窥探、零新增选股/选池参数、完全保留冻结冠军 `V1.1 / w11_e4` 核心 Alpha 逻辑）：
  保留 `V1.1` 全部已对账验证的核心配置骨架：
    - 10% Core 信用全天候 HRP (`cov=60, LW+EWMA30, 利率债顶30%/信用16%/总债38% -> 短融511360`)
    - 60% TSMOM 双速一致共振 ERC (`comm11_credit + best_bond_single + 60d银华日利carry门槛 + 13%目标波 + 30%单腿上限`)
    - 30% 纯液态 19 行业 ETF HRP 轮动 (`60/120d超额夏普 + 去相关Top3 + 12%组合控波/22%单券控波 + 动态国债黄金停泊`)
  仅叠加经多轮红队审计（Grok PR #92/#120 & GPT PR #99/#101/#105/#121）与反向消融证实的 **5 项纯工程安全带**：
    1. [剪枝减负] 移除 `audit_ablate_04` 实证准冗余（`-0.04pp`）的 Core 下行相关性守卫（参数再减 4 项，比 V1.1 更简洁）；
    2. [零参消相位] 行业腿升级为 **重叠双周交错半仓（`stagger_50_50`）**——维护偶周/奇周两个独立半仓，每周一仅更新对应奇偶半仓并与另一半仓 `50%/50%` 合并，**0 新增参数**彻底削平双周奇偶采样 `6.93%` 日历相位运气；
    3. [目标硬顶+漂移防抖闭环] 全组合非现金/短融单 ETF 调仓目标 `<= 28%`（并设 `28.5%` 非调仓日防抖强减带），真实持仓优先减仓与合池更低目标/清仓取 `min` 合并执行（绝不吞掉清仓订单，检查下单返回与 T+1 整手边界），非调仓日强减释放现金立即停泊短融 `511360`；每日 `14:55` 回读真实账户持仓记录 `actual_max_single_wt`、`cap_breach_flag`（>28.01%）与 `drift_trim_breach_flag`（>28.50%）；
    4. [债熊确认护盾] Core 月度评估内置 `confirmed_ma120` 确认型债熊护盾（常态休眠；当 10Y 国债 `<= MA120` 且 60d 收益 `< -0.5%` 时降久期硬顶至 `16%/28%` 并无条件绕过 Core 偏离带，防止旧高债仓位被偏离带留住）；
    5. [三方红队工程全闭环（Grok PR #131 + DeepSeek PR #132 + GPT PR #133）]
       - 严格分离档位配置 `_TIER_CONFIG` 与运行态持仓账本，`after_code_changed` 检测到版本变更时强制同步 7 项风险预算并记录迁移日志（彻底修复 `V1.1 ↔ Safe ↔ Agg` 双向热切换静默沿用旧预算）；
       - TSMOM 与 Sector 均在**最终权重层**施加 `_apply_qdii_premium_guard`（缺失/超限真正将最终实仓减半转短融，覆盖全部 `PREMIUM_GUARD_CODES`）；
       - 溢价查询优先采用官方 `unit_net_value` + `get_price(fq=None)` 百分数计算（零单位歧义），陈旧校验拒绝负年龄并 fail-closed；
       - `_blend_staggered_tranches` 严格用 `None` vs `{}` 区分未初始化与有意空仓；`on_daily_open` 执行成功后再写日期/周锁；移出误归利率债的可转债 `511380.XSHG`；全文件禁用 pandas>=0.24 `.to_numpy()` 完美兼容聚宽云端 pandas 0.23。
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

# 显式恢复被聚宽 `from jqdata import *` 覆盖的 Python 内置函数
sum = _builtins.sum
min = _builtins.min
max = _builtins.max
abs = _builtins.abs
round = _builtins.round


__QUANT_META__ = {
    'name': '全 ETF 三腿正交母组合 v1.2.1 Agg (激进档 10/60/30 · 三方红队全闭环 · 聚宽零依赖)',
    'category': 'trileg_etf_live',
    'description': '保留冻结冠军 V1.1 (w11_e4) 全部核心 Alpha 逻辑（0 新选池、0 过度拟合），仅叠加 5 项纯工程安全带：剪除冗余 Core corr_guard、零参重叠双周交错半仓消相位、真实持仓 28% 硬顶与日终遥测、Core 确认型债熊护盾、统一价格面板对齐与单一幂等调度',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


# ==============================================================================
# 一、纯 NumPy 内联配置算子（零外部依赖，与 V1.1 数值等价）
# ==============================================================================

def _ledoit_wolf_cov(returns, annualize=244.0):
    x = np.asarray(returns, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError('returns must be a 2D array (n_samples, n_assets)')
    x = x[np.all(np.isfinite(x), axis=1)]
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
    x = x[np.all(np.isfinite(x), axis=1)]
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


def _apply_qdii_premium_guard(
    target_weights,
    premium_rates_pct,
    soft_cap_pct=3.0,
    hard_halt_pct=6.0,
    fallback_key='CASH',
    missing_mult=0.50,
):
    """QDII 溢价守卫：跨时区 QDII 溢价缺失/过期时按 `missing_mult` 保守降权，返回 `(weights, reduced_codes)`。"""
    if hard_halt_pct <= soft_cap_pct:
        raise ValueError('hard_halt_pct must exceed soft_cap_pct')
    out = {}
    reduced = set()
    redirected = 0.0
    m_mult = float(np.clip(float(missing_mult), 0.0, 1.0))
    for code, w in target_weights.items():
        wf = float(w)
        if wf <= 0 or code == fallback_key:
            if wf > 0:
                out[code] = out.get(code, 0.0) + wf
            continue
        prem = premium_rates_pct.get(code)
        is_guarded = code in PREMIUM_GUARD_CODES
        if prem is None or not np.isfinite(prem):
            if is_guarded and m_mult < 1.0:
                kept = wf * m_mult
                if kept > 1e-8:
                    out[code] = round(kept, 6)
                redirected += (wf - kept)
                reduced.add(code)
            else:
                out[code] = wf
        elif prem <= soft_cap_pct:
            out[code] = wf
        elif prem >= hard_halt_pct:
            redirected += wf
            reduced.add(code)
        else:
            keep_ratio = (hard_halt_pct - float(prem)) / (hard_halt_pct - soft_cap_pct)
            kept = wf * keep_ratio
            out[code] = round(kept, 6)
            redirected += (wf - kept)
            reduced.add(code)

    if redirected > 1e-8:
        out[fallback_key] = round(out.get(fallback_key, 0.0) + redirected, 6)
    return {k: round(v, 6) for k, v in out.items() if v > 1e-8}, reduced


# ==============================================================================
# 二、标的池定义（与 V1.1 100% 逐券一致：0 个股、0 事后新上市 REITs）
# ==============================================================================

RATE_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG'}
CREDIT_BOND_CODES = {'511220.XSHG'}
LONG_BOND_CODES = RATE_BOND_CODES | CREDIT_BOND_CODES
SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
GOLD_CODE = '518880.XSHG'
TREASURY_CODE = '511260.XSHG'
LONG30_CODE = '511090.XSHG'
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
    ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG']),
    ('黄金商品', 1, [GOLD_CODE]),
    ('海外QDII', 2, ['513500.XSHG', '513100.XSHG']),
    ('抗通胀商品', 1, ['159985.XSHE', '159980.XSHE', '159981.XSHE']),
    ('信用城投', 1, ['511220.XSHG']),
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

SECTOR_POOL = [
    '512800.XSHG', '159928.XSHE', '512480.XSHG', '159995.XSHE', '515880.XSHG',
    '159992.XSHE', '512010.XSHG', '512170.XSHG', '512660.XSHG', '515790.XSHG',
    '515030.XSHG', '512400.XSHG', '515220.XSHG', '159611.XSHE', '512880.XSHG',
    '512980.XSHG', '512690.XSHG', '512200.XSHG', '510880.XSHG',
]


# ==============================================================================
# 三、初始化与冻结参数（完全继承 V1.1，仅减除冗余 corr_guard 并加 5 项安全带）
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


_TIER_CONFIG = {
    'version': 'TriLeg ETF V1.2.1 Agg (10/60/30 Trend-Led + Tri-AI Red-Team Closed)',
    'w_core': 0.10,
    'w_tsmom': 0.60,
    'w_sector': 0.30,
    'portfolio_max_single_etf': 0.28,
    'portfolio_drift_trim_buffer': 0.005,
    'qdii_soft_cap': 3.0,
    'qdii_hard_halt': 6.0,
    'qdii_missing_mult': 0.50,
    'cost_stress_mult': 1.0,
    # Core (完全保留 V1.1 参数，剪除冗余 corr_guard，新增确认型债熊护盾)
    'core_max_long_bond': 0.30,
    'core_max_credit_bond': 0.16,
    'core_max_total_bond': 0.38,
    'core_cov_window': 60,
    'core_abs_band': 0.05,
    'core_rel_band': 0.15,
    'core_ewma_weight': 0.50,
    'core_ewma_halflife': 30.0,
    'core_bond_bear_ma': 120,
    # TSMOM (与 V1.1 100% 一致)
    'tsmom_bond_hurdle_win': 60,
    'tsmom_trend_windows': '24,60,120,240',
    'tsmom_vol_window': 60,
    'tsmom_select_top_k': 5,
    'tsmom_concentrate_alpha': 0.50,
    'tsmom_target_vol': 0.13,
    'tsmom_ortho_cn_tilt': 0.35,
    'tsmom_max_single_weight': 0.30,
    # Sector (与 V1.1 100% 一致 + 零参交错半仓消相位)
    'sector_schedule_mode': 'stagger_50_50',  # 'stagger_50_50' | 'iso_even' | 'iso_odd' | 'tick'
    'sector_lookback': 60,
    'sector_lookback2': 120,
    'sector_abs_ma_window': 72,
    'sector_top_k': 3,
    'sector_decorr_penalty': 0.20,
    'sector_vol_cap': 0.22,
    'sector_port_vol_cap': 0.12,
    'sector_mkt_ma_window': 120,
    'sector_mkt_bear_cap': 0.50,
}

_RUNTIME_STATE_DEFAULTS = {
    'core_targets': {},
    'tsmom_targets': {},
    'sector_targets': {},
    'sector_tranche_even': None,
    'sector_tranche_odd': None,
    'last_target_combined': {},
    '_core_inited': False,
    '_sector_inited': False,
    '_week_tick': 0,
    '_last_open_date': None,
    '_last_month_key': None,
    '_last_iso_week_key': None,
    'asset_groups': {
        'Core全天候': ['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '511010.XSHG', GOLD_CODE, '513500.XSHG', '513100.XSHG'],
        'TSMOM信用商品': ['511220.XSHG', '511090.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE', '513520.XSHG', '513030.XSHG'],
        '行业HRP轮动': list(SECTOR_POOL),
        '短融现金池': list(SHIELD_CANDIDATES),
    },
}


def after_code_changed(context):
    """显式版本迁移：强制同步当前档位 _TIER_CONFIG，同时保留运行态持仓账本与交错半仓。"""
    old_ver = getattr(g, 'version', None)
    _ensure_state_defaults(sync_tier_config=True)
    log.info(f'[MIGRATE] 检测到代码更新: {old_ver} -> {g.version}，已同步档位风险预算并重建定时调度')
    _apply_cost_settings()
    _reset_schedule()


def _reset_schedule():
    try:
        unschedule_all()
    except Exception as e:
        try:
            log.warn(f'[SCHEDULE] unschedule_all 异常: {e}')
        except Exception:
            pass
    run_daily(on_daily_open, time='09:30')
    run_daily(on_daily_eod_audit, time='14:55')


def _ensure_state_defaults(sync_tier_config=False):
    old_ver = getattr(g, 'version', None)
    force_cfg = bool(sync_tier_config and old_ver != _TIER_CONFIG['version'])
    updated_keys = []
    for k, v in _TIER_CONFIG.items():
        if force_cfg or not hasattr(g, k):
            old_v = getattr(g, k, None)
            new_v = v.copy() if isinstance(v, (dict, list)) else v
            setattr(g, k, new_v)
            if force_cfg and old_v != new_v:
                updated_keys.append(f'{k}:{old_v}->{new_v}')
    if updated_keys:
        try:
            log.info('[MIGRATE] 档位配置已显式更新: ' + ', '.join(updated_keys))
        except Exception:
            pass
    for k, v in _RUNTIME_STATE_DEFAULTS.items():
        if not hasattr(g, k):
            setattr(g, k, v.copy() if isinstance(v, (dict, list)) else v)
    # 若从旧版热迁移且已有非空 sector_targets 而双半仓尚未初始化（None），无缝复制进两半仓
    if getattr(g, 'sector_targets', None):
        if getattr(g, 'sector_tranche_even', None) is None:
            g.sector_tranche_even = dict(g.sector_targets)
        if getattr(g, 'sector_tranche_odd', None) is None:
            g.sector_tranche_odd = dict(g.sector_targets)


def _init_params():
    _ensure_state_defaults(sync_tier_config=True)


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
# 四、通用安全工具（精确 T-2 溢价+陈旧校验、统一价格面板对齐、有限数守卫）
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


def _resolve_t2_trade_date(prev_date):
    try:
        tds = list(get_trade_days(end_date=prev_date, count=2))
        if len(tds) >= 2:
            return tds[0]
    except Exception:
        pass
    return None


def _is_stale_obs(obs_idx, query_end, max_calendar_days=10):
    """严格校验观测日期年龄：必须满足 0 <= (query_end - obs) <= max_calendar_days，解析异常 fail-closed 返回 True。"""
    try:
        obs_d = obs_idx.date() if hasattr(obs_idx, 'date') else pd.Timestamp(obs_idx).date()
        q_d = query_end.date() if hasattr(query_end, 'date') else pd.Timestamp(query_end).date()
        age = (q_d - obs_d).days
        return (age < 0) or (age > int(max_calendar_days))
    except Exception:
        return True


def _get_t2_premium_map(context, codes):
    """精确交易日 T-2（跨时区 QDII）/ T-1（境内）溢价率查询：优先官方 unit_net_value+fq=None 计算百分数，消除单位歧义。"""
    out = {}
    t2_date = None
    t2_resolved = False
    for c in codes:
        if c not in PREMIUM_GUARD_CODES:
            continue
        is_tz = c.startswith(CROSS_TZ_QDII_PREFIXES)
        if is_tz and not t2_resolved:
            t2_date = _resolve_t2_trade_date(context.previous_date)
            t2_resolved = True
        if is_tz and t2_date is None:
            try:
                log.warn(f'[PREMIUM_GUARD] 无法解析 {context.previous_date} 交易日 T-2，对 {c} 触发保守降权')
            except Exception:
                pass
            continue
        query_end = t2_date if is_tz else context.previous_date
        got = False
        # 主路径：聚宽官方文档支持字段 unit_net_value + fq=None 原始收盘价，单位恒定为百分数 (%)
        try:
            nav = get_extras('unit_net_value', [c], end_date=query_end, count=5, df=True)
            if nav is not None and not nav.empty and c in nav.columns:
                sn = nav[c].dropna()
                if len(sn) > 0 and not _is_stale_obs(sn.index[-1], query_end):
                    px = get_price(c, end_date=sn.index[-1], count=1, fields=['close'], fq=None)
                    if px is not None and not px.empty:
                        cv = float(px['close'].iloc[-1])
                        nv = float(sn.iloc[-1])
                        if nv > 0 and np.isfinite(cv) and np.isfinite(nv):
                            out[c] = (cv / nv - 1.0) * 100.0
                            got = True
        except Exception:
            pass
        if got:
            continue
        # 备选路径：本地引擎/扩展接口直接提供的百分数 premium_rate
        try:
            df = get_extras('premium_rate', [c], end_date=query_end, count=3, df=True)
            if df is not None and not df.empty and c in df.columns:
                ser = df[c].dropna()
                if len(ser) >= 1 and not _is_stale_obs(ser.index[-1], query_end):
                    val = float(ser.iloc[-1])
                    if np.isfinite(val):
                        out[c] = val
                        got = True
        except Exception:
            pass
        if not got:
            try:
                log.warn(f'[PREMIUM_GUARD] 无法获取 {c} 截至 {query_end} 有效溢价数据，按保守规则降权')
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
        rets = closes.pct_change().replace([np.inf, -np.inf], np.nan).dropna().iloc[-60:]
        if len(rets) < 40:
            continue
        vol = max(float(rets.std() * np.sqrt(252.0)), 0.015)
        r60 = float(closes.iloc[-1] / closes.iloc[-61] - 1.0)
        sh = r60 / vol
        if np.isfinite(sh) and sh > best_sh:
            best_sh = sh
            best_code = code
    return best_code


def _resolve_sector_park(rem, treasury_ok, gold_ok):
    if rem <= 0.10:
        return 0.0, 0.0, rem
    t_share = rem * 0.40 if treasury_ok else 0.0
    g_share = rem * 0.20 if gold_ok else 0.0
    return t_share, g_share, max(0.0, rem - t_share - g_share)


def _calc_ewma_vol_ann(rets, vol_win=60):
    clean = np.asarray(rets.replace([np.inf, -np.inf], np.nan).dropna().iloc[-vol_win:].values, dtype=float)
    if len(clean) < 10:
        return 0.30
    t = len(clean)
    alpha = 1.0 - np.exp(-np.log(2.0) / 30.0)
    w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
    w /= np.sum(w)
    mu = float(np.sum(w * clean))
    var = float(np.sum(w * (clean - mu) ** 2))
    vol = float(np.sqrt(max(var, 0.0) * 252.0))
    return max(vol, 0.025) if np.isfinite(vol) else 0.30


def _calc_dual_speed_trend_score(closes, windows, vol_ann):
    sig_vals = []
    pos_flags = []
    sh_vals = []
    for w in windows:
        if len(closes) > w and closes.iloc[-1 - w] > 0:
            r_w = float(closes.iloc[-1] / closes.iloc[-1 - w] - 1.0)
            if not np.isfinite(r_w):
                continue
            z_w = r_w / max(vol_ann * np.sqrt(w / 252.0), 0.02)
            s_w = float(np.clip(z_w / 1.5, 0.0, 1.0)) if r_w > 0.0 else 0.0
            sig_vals.append(s_w)
            pos_flags.append(1.0 if r_w > 0.0 else 0.0)
            sh_vals.append(z_w)
    if not sig_vals:
        return 0.0, 0.0
    base = float(np.mean(sig_vals))
    agree = float(np.mean(pos_flags))
    if agree >= 0.99:
        score = min(1.0, base * 1.15)
    elif agree < 0.75:
        score = base * max(0.35, agree)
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
    return bool(np.isfinite(cash_r) and np.isfinite(bond_r) and bond_r > cash_r + 0.001)


def _align_price_returns_matrix(price_map, codes, window=60, min_common=20):
    """统一交易日价格面板对齐后再算收益，消除停牌导致的 2d-vs-1d 区间错位与非有限值。"""
    price_dict = {}
    for c in codes:
        s = price_map.get(c)
        if s is None or not isinstance(s, pd.Series) or len(s) == 0:
            return None, 0
        clean = s.astype(float).replace([np.inf, -np.inf], np.nan)
        clean = clean[clean > 0.0].dropna()
        if len(clean) < 2:
            return None, 0
        price_dict[c] = clean
    px_panel = pd.DataFrame(price_dict).sort_index().dropna(how='any')
    if len(px_panel) < min_common + 1:
        return None, max(0, len(px_panel) - 1)
    rets = px_panel.pct_change().replace([np.inf, -np.inf], np.nan).dropna(how='any')
    n_common = int(len(rets))
    if n_common < min_common:
        return None, n_common
    return np.asarray(rets.iloc[-window:].values, dtype=float), min(n_common, window)


def _safe_single_sigma(price_series, window=60, annualize=252.0, fallback=0.30):
    if price_series is None or len(price_series) < 3:
        return float(fallback)
    clean_px = price_series.astype(float).replace([np.inf, -np.inf], np.nan)
    clean_px = clean_px[clean_px > 0.0].dropna()
    rets = clean_px.pct_change().replace([np.inf, -np.inf], np.nan).dropna().iloc[-window:]
    if len(rets) < 2:
        return float(fallback)
    arr = np.asarray(rets.values, dtype=float)
    if not np.all(np.isfinite(arr)):
        return float(fallback)
    sd = float(np.std(arr, ddof=1) * np.sqrt(annualize))
    if not np.isfinite(sd) or sd <= 1e-5:
        return float(fallback)
    return sd


def _diagonal_cov_ann(price_map, codes, window=60, annualize=244.0):
    vars_ann = [_safe_single_sigma(price_map.get(c), window=window, annualize=annualize) ** 2 for c in codes]
    return np.diag(vars_ann)


def _solve_tsmom_erc_weights(price_map, scores, cn_tilt, max_single, window=60):
    act_codes = [c for c, sc in scores.items() if sc > 0.0 and c in price_map]
    if not act_codes:
        return {}
    if len(act_codes) == 1:
        c0 = act_codes[0]
        return {c0: min(max_single, float(scores[c0]))}
    mat, n_common = _align_price_returns_matrix(price_map, act_codes, window=window, min_common=20)
    if mat is not None:
        cov_ann = _ledoit_wolf_cov(mat, annualize=244.0)
    else:
        try:
            log.warn(f'[tsmom_erc] 共同交易日不足({n_common}<20)，安全降级为对角方差ERC: {act_codes}')
        except Exception:
            pass
        cov_ann = _diagonal_cov_ann(price_map, act_codes, window=window, annualize=244.0)
    budgets = [max(1e-4, float(scores[c]) * (cn_tilt if c in CN_EQUITY_CODES else 1.0)) for c in act_codes]
    w_erc = _risk_parity_erc(cov_ann, risk_budget=budgets)
    return {c: min(max_single, float(w)) for c, w in zip(act_codes, w_erc)}


def _scale_tsmom_target_vol(tgt, price_map, tv_ann, window=60, min_common=20):
    if tv_ann <= 0.0 or not tgt:
        return dict(tgt)
    codes = list(tgt.keys())
    wv = np.array([tgt[c] for c in codes], dtype=float)
    pvol = np.nan
    if len(codes) == 1:
        sd = _safe_single_sigma(price_map.get(codes[0]), window=window, annualize=252.0, fallback=0.30)
        pvol = float(max(abs(wv[0]) * sd, 1e-5))
    else:
        mat, n_common = _align_price_returns_matrix(price_map, codes, window=window, min_common=min_common)
        if mat is not None and np.all(np.isfinite(mat)):
            cov_ann = np.cov(mat, rowvar=False) * 252.0
            if np.all(np.isfinite(cov_ann)):
                pvar = float(wv @ cov_ann @ wv) if cov_ann.ndim == 2 else float(cov_ann) * float(wv[0] ** 2)
                if np.isfinite(pvar) and pvar > 0.0:
                    pvol = float(np.sqrt(max(pvar, 1e-10)))
        if not np.isfinite(pvol):
            try:
                log.warn(f'[tsmom_tvol] 共同交易日不足或数据异常，采用完全正相关保守波动上界: {codes}')
            except Exception:
                pass
            sigmas = [_safe_single_sigma(price_map.get(c), window=window, annualize=252.0, fallback=0.30) for c in codes]
            pvol = float(max(np.dot(np.abs(wv), np.array(sigmas, dtype=float)), 1e-5))
    if not np.isfinite(pvol):
        pvol = 0.30 * float(np.sum(np.abs(wv)))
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


def _is_confirmed_bond_bear(rate_closes, switch_ma=120, r60_thresh=-0.005):
    ma_n = int(switch_ma)
    if rate_closes is None or len(rate_closes) < max(ma_n, 62):
        return False
    below_ma = float(rate_closes.iloc[-1]) <= float(rate_closes.iloc[-ma_n:].mean())
    r60 = float(rate_closes.iloc[-1] / rate_closes.iloc[-61] - 1.0)
    return bool(below_ma and r60 < float(r60_thresh))


def _apply_portfolio_single_cap(combined, cur, max_single_etf=0.28):
    cap = float(max_single_etf or 0.0)
    if cap <= 0.0 or not combined:
        return dict(combined)
    exempt = set(SHIELD_CANDIDATES) | {CASH_PROXY}
    out = dict(combined)
    excess = 0.0
    for c in list(out.keys()):
        if c in exempt:
            continue
        w = float(out[c])
        if w > cap:
            excess += (w - cap)
            out[c] = cap
    if excess > 1e-9:
        park = _pick_shield(cur) or CASH_PROXY
        out[park] = out.get(park, 0.0) + excess
    return out


def _blend_staggered_tranches(tranche_even, tranche_odd):
    """零参数重叠双周交错半仓合并：严格用 None 区分未初始化，{} 视为有意 0% 空仓按 50% 折算。"""
    if tranche_even is None and tranche_odd is None:
        return {}
    if tranche_even is None:
        return dict(tranche_odd)
    if tranche_odd is None:
        return dict(tranche_even)
    out = {}
    for c in set(tranche_even.keys()) | set(tranche_odd.keys()):
        w = 0.5 * float(tranche_even.get(c, 0.0)) + 0.5 * float(tranche_odd.get(c, 0.0))
        if w > 1e-6:
            out[c] = w
    return out


# ==============================================================================
# 五、三腿核心计算逻辑（100% 保留 V1.1 Alpha 核 + 安全带）
# ==============================================================================

def _compute_core_targets(context, cur):
    if float(getattr(g, 'w_core', 0.10)) <= 1e-6:
        g.core_targets = {}
        g._core_inited = True
        return

    cov_win = int(getattr(g, 'core_cov_window', 60))
    switch_ma = max(60, int(getattr(g, 'core_bond_bear_ma', 120)))
    fetch_bars = max(cov_win + 10, switch_ma + 10, 130)

    series_map = {}
    bond_fallback = None
    for qname, max_picks, cands in CORE_QUADRANTS:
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
            if qname == '利率国债' and bond_fallback is None:
                bond_fallback = c
            picked += 1

    if len(series_map) < 2:
        return

    rets_df = pd.DataFrame(series_map).dropna().pct_change().replace([np.inf, -np.inf], np.nan).dropna().iloc[-cov_win:]
    if len(rets_df) < 20:
        return

    cov_lw = _ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_ew = float(np.clip(float(getattr(g, 'core_ewma_weight', 0.50)), 0.0, 1.0))
    cov_ew = _ewma_cov(rets_df.values, halflife=float(getattr(g, 'core_ewma_halflife', 30.0)), annualize=244.0)
    cov_mat = (1.0 - w_ew) * cov_lw + w_ew * cov_ew
    w_arr = _hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    tgt = {c: float(w) * 0.98 for c, w in zip(rets_df.columns, w_arr)}

    shield = _pick_shield(cur)
    prem_map = _get_t2_premium_map(context, list(tgt.keys()))
    tgt, qdii_reduced = _apply_qdii_premium_guard(
        tgt,
        prem_map,
        soft_cap_pct=float(getattr(g, 'qdii_soft_cap', 3.0)),
        hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
        fallback_key=bond_fallback or shield or 'CASH',
        missing_mult=float(getattr(g, 'qdii_missing_mult', 0.50)),
    )
    tgt.pop('CASH', None)

    max_rate = float(getattr(g, 'core_max_long_bond', 0.30))
    max_cred = float(getattr(g, 'core_max_credit_bond', 0.16))
    max_tot = float(getattr(g, 'core_max_total_bond', 0.38))
    excess = _cap_core_bonds(tgt, max_rate=max_rate, max_credit=max_cred, max_total=max_tot)

    # 确认型债熊护盾（月度评估；当 10Y 国债 <= MA120 且 60d 收益 < -0.5% 时无条件降久期至 16%/28% 并绕过偏离带）
    taper_excess = 0.0
    rate_s = series_map.get(TREASURY_CODE)
    if rate_s is None and bond_fallback:
        rate_s = series_map.get(bond_fallback)
    bond_bear_active = bool(switch_ma > 0 and _is_confirmed_bond_bear(rate_s, switch_ma=switch_ma, r60_thresh=-0.005))
    if bond_bear_active:
        taper_excess = _cap_core_bonds(tgt, max_rate=0.16, max_credit=max_cred, max_total=0.28)

    if shield and (excess + taper_excess) > 0.0:
        tgt[shield] = tgt.get(shield, 0.0) + excess + taper_excess
    rem_c = max(0.0, 0.98 - sum(tgt.values()))
    if shield and rem_c > 0.01:
        tgt[shield] = tgt.get(shield, 0.0) + rem_c

    if g._core_inited and g.core_targets and (not bond_bear_active) and (not qdii_reduced):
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
    if float(getattr(g, 'w_tsmom', 0.60)) <= 1e-6:
        g.tsmom_targets = {}
        return

    windows = [int(x.strip()) for x in str(getattr(g, 'tsmom_trend_windows', '24,60,120,240')).split(',') if x.strip()]
    max_win = max(windows) if windows else 240
    vol_win = max(30, int(getattr(g, 'tsmom_vol_window', 60)))
    hurdle_win = max(20, int(getattr(g, 'tsmom_bond_hurdle_win', 60)))
    need_bars = max(max_win + 5, vol_win + 5, hurdle_win + 10, 75)
    cn_tilt = float(getattr(g, 'tsmom_ortho_cn_tilt', 0.35))
    max_single = float(getattr(g, 'tsmom_max_single_weight', 0.30))
    missing_mult = float(getattr(g, 'qdii_missing_mult', 0.50))

    cash_closes = None
    if _is_tradable(cur, CASH_PROXY):
        cdf = _safe_attr_history(CASH_PROXY, max(need_bars, hurdle_win + 10))
        if cdf is not None and len(cdf) >= hurdle_win + 2:
            cash_closes = cdf['close'].dropna().astype(float)

    active = []
    hist_map = {}

    best_b = None
    best_b_sh = -1e9
    bond_series = {}
    for bc in BOND_CANDIDATES:
        if not _is_tradable(cur, bc):
            continue
        df = _safe_attr_history(bc, need_bars)
        if df is None or len(df) < max(vol_win + 5, 65):
            continue
        s = df['close'].dropna().astype(float)
        if len(s) < max(vol_win + 5, 65) or s.iloc[-1] <= 0:
            continue
        bond_series[bc] = s
        rets = s.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
        if len(rets) < vol_win or not _passes_bond_cash_hurdle(s, cash_closes, hurdle_win=hurdle_win):
            continue
        va = _calc_ewma_vol_ann(rets, vol_win)
        sc, raw_sh = _calc_dual_speed_trend_score(s, windows, va)
        if sc > 0.0 and raw_sh > best_b_sh:
            best_b_sh = raw_sh
            best_b = bc
    if best_b:
        active.append(best_b)
        hist_map[best_b] = bond_series[best_b]

    for _, cands in TSMOM_BUCKETS_NON_BOND:
        for c in cands:
            if not _is_tradable(cur, c) or c in hist_map:
                continue
            df = _safe_attr_history(c, need_bars)
            if df is None or len(df) < max(vol_win + 5, 65):
                continue
            s = df['close'].dropna().astype(float)
            if len(s) < max(vol_win + 5, 65) or s.iloc[-1] <= 0:
                continue
            active.append(c)
            hist_map[c] = s
            break

    if not active:
        return

    inv_vols = {}
    scores = {}
    sharpe_ranks = {}
    prem_map = _get_t2_premium_map(context, active)
    for c in active:
        s = hist_map[c]
        rets = s.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
        if len(rets) < vol_win:
            continue
        vol_ann = _calc_ewma_vol_ann(rets, vol_win)
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        inv_vols[c] = (1.0 / vol_ann) * mult

        sc, raw_sh = _calc_dual_speed_trend_score(s, windows, vol_ann)
        if c in BOND_CODE_SET and not _passes_bond_cash_hurdle(s, cash_closes, hurdle_win=hurdle_win):
            sc = 0.0
        sharpe_ranks[c] = raw_sh * mult

        # 高溢价硬停（>=hard_halt）先在入池层剔除，缺失/软顶降权统一在最终权重层执行以确保实仓真正降权
        pr = prem_map.get(c)
        if pr is not None and np.isfinite(pr) and pr >= float(getattr(g, 'qdii_hard_halt', 6.0)):
            sc = 0.0
        scores[c] = float(np.clip(sc, 0.0, 1.0))

    if not inv_vols:
        return

    top_k = int(getattr(g, 'tsmom_select_top_k', 5) or 0)
    if top_k > 0:
        pos_cands = [c for c in inv_vols if scores.get(c, 0.0) > 0.0]
        keep_set = set(sorted(pos_cands, key=lambda c: sharpe_ranks.get(c, -1e9), reverse=True)[:top_k])
        for c in list(scores.keys()):
            if c not in keep_set:
                scores[c] = 0.0

    tot_iv = sum(inv_vols.values())
    alpha = float(np.clip(float(getattr(g, 'tsmom_concentrate_alpha', 0.50)), 0.0, 1.0))
    w_base = {c: min((inv_vols[c] / tot_iv) * scores.get(c, 0.0), max_single) for c in inv_vols}
    w_conc = _solve_tsmom_erc_weights(hist_map, scores, cn_tilt, max_single, window=vol_win)
    act_frac = float(np.mean([1.0 if scores.get(c, 0.0) > 0.0 else 0.0 for c in inv_vols]))
    if len(w_conc) > 0 and act_frac < 0.35:
        scale_c = max(0.50, act_frac / 0.35)
        w_conc = {k: v * scale_c for k, v in w_conc.items()}

    tgt = {}
    for c in inv_vols:
        w = (1.0 - alpha) * w_base.get(c, 0.0) + alpha * w_conc.get(c, 0.0)
        if w > 0.01:
            tgt[c] = w

    tv_ann = float(getattr(g, 'tsmom_target_vol', 0.13) or 0.0)
    tgt = _scale_tsmom_target_vol(tgt, hist_map, tv_ann, window=vol_win, min_common=20)

    tot_r = sum(tgt.values())
    if tot_r > 0.98:
        sc = 0.98 / tot_r
        tgt = {c: v * sc for c, v in tgt.items()}
    shield = _pick_shield(cur)
    tgt, _ = _apply_qdii_premium_guard(
        tgt,
        prem_map,
        soft_cap_pct=float(getattr(g, 'qdii_soft_cap', 3.0)),
        hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
        fallback_key=shield or 'CASH',
        missing_mult=missing_mult,
    )
    tgt.pop('CASH', None)
    rem = max(0.0, 0.98 - sum(tgt.values()))
    if shield and rem > 0.01:
        tgt[shield] = tgt.get(shield, 0.0) + rem
    g.tsmom_targets = tgt


def _compute_single_sector_snapshot(context, cur):
    """计算单期纯液态 19 行业 HRP + 动态国债黄金停泊目标权重（100% 忠实于 V1.1 w10_c4 逻辑）。"""
    lb1 = max(20, int(getattr(g, 'sector_lookback', 60)))
    lb2 = int(getattr(g, 'sector_lookback2', 120) or 0)
    ma_win = max(20, int(getattr(g, 'sector_abs_ma_window', 72)))
    mkt_ma = int(getattr(g, 'sector_mkt_ma_window', 120))
    decorr_pen = float(getattr(g, 'sector_decorr_penalty', 0.20) or 0.0)

    regime_cap = 1.0
    mkt_ret_lb1 = 0.0
    mkt_ret_lb2 = 0.0
    mdf = _safe_attr_history('000300.XSHG', max(mkt_ma + 5, lb1 + 10, lb2 + 10, 130))
    if mdf is not None and not mdf.empty:
        mc = mdf['close'].dropna().astype(float)
        if len(mc) > lb1 and mc.iloc[-1 - lb1] > 0:
            mkt_ret_lb1 = float(mc.iloc[-1] / mc.iloc[-1 - lb1] - 1.0)
        if lb2 > 0 and len(mc) > lb2 and mc.iloc[-1 - lb2] > 0:
            mkt_ret_lb2 = float(mc.iloc[-1] / mc.iloc[-1 - lb2] - 1.0)
        if mkt_ma > 0 and len(mc) >= mkt_ma and float(mc.iloc[-1]) < float(mc.iloc[-mkt_ma:].mean()):
            regime_cap = float(getattr(g, 'sector_mkt_bear_cap', 0.50))

    need_bars = max(lb1 + 10, lb2 + 10, ma_win + 10, 80)
    rows = []
    px_map = {}
    for c in SECTOR_POOL:
        if not _is_tradable(cur, c):
            continue
        df = _safe_attr_history(c, need_bars)
        if df is None or len(df) < max(lb1 + 2, ma_win + 2):
            continue
        s = df['close'].dropna().astype(float)
        if len(s) < max(lb1 + 2, ma_win + 2) or s.iloc[-1] <= 0:
            continue
        rets = s.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
        if len(rets) < lb1:
            continue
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
        px_map[c] = s
        rows.append({'code': c, 'excess_sharpe': ex_sh, 'vol_20': v20, 'above_ma': above_ma})

    tgt = {}
    if rows:
        fdf = pd.DataFrame(rows).set_index('code')
        top_k = max(1, int(getattr(g, 'sector_top_k', 3)))
        pool = fdf[(fdf['above_ma']) & (fdf['excess_sharpe'] > 0.0)].sort_values('excess_sharpe', ascending=False)
        if decorr_pen > 0.0 and len(pool) > 1:
            r60_df = pd.DataFrame({c: px_map[c] for c in pool.index if c in px_map}).sort_index().dropna().pct_change().dropna().iloc[-60:]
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

        vol_cap = float(getattr(g, 'sector_vol_cap', 0.22))
        if not cands.empty:
            if len(cands) >= 2:
                r60_sub = pd.DataFrame({c: px_map[c] for c in cands.index if c in px_map}).sort_index().dropna().pct_change().dropna().iloc[-60:]
                if len(r60_sub) >= 20:
                    cov_lw = _ledoit_wolf_cov(r60_sub.values, annualize=244.0)
                    cov_ew = _ewma_cov(r60_sub.values, halflife=20.0, annualize=244.0)
                    w_hrp = _hierarchical_risk_parity_hrp(0.5 * cov_lw + 0.5 * cov_ew, is_cov=True)
                    bw = pd.Series({c: float(w) for c, w in zip(r60_sub.columns, w_hrp)})
                else:
                    iv = 1.0 / cands['vol_20'].clip(lower=0.08)
                    bw = iv / iv.sum()
            else:
                iv = 1.0 / cands['vol_20'].clip(lower=0.08)
                bw = iv / iv.sum()

            for c, b in bw.items():
                sc = min(1.0, vol_cap / float(cands.loc[c, 'vol_20'])) if vol_cap > 0 else 1.0
                tgt[c] = float(b) * sc * regime_cap

    port_vol_cap = float(getattr(g, 'sector_port_vol_cap', 0.12) or 0.0)
    if port_vol_cap > 0.0 and tgt:
        pick_codes = [c for c in tgt if c in px_map]
        if pick_codes:
            rmat = pd.DataFrame({c: px_map[c] for c in pick_codes}).sort_index().dropna().pct_change().dropna().iloc[-40:]
            if len(rmat) >= 12:
                wv = np.array([tgt[c] for c in pick_codes], dtype=float)
                cov_ann = _ewma_cov(rmat.values, halflife=20.0, annualize=244.0)
                pvar = float(wv @ cov_ann @ wv) if cov_ann.ndim == 2 else float(cov_ann) * float(wv[0] ** 2)
                pvol = float(np.sqrt(max(pvar, 1e-10)))
                if np.isfinite(pvol) and pvol > port_vol_cap:
                    sc = port_vol_cap / pvol
                    tgt = {c: v * sc for c, v in tgt.items()}

    rem = max(0.0, 0.98 - sum(tgt.values()))
    shield = _pick_shield(cur)
    if rem > 0.01:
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
        bond_park_code = picked_b or TREASURY_CODE
        g_ok = _is_tradable(cur, GOLD_CODE) and _is_above_ma60(GOLD_CODE)
        t_share, g_share, s_share = _resolve_sector_park(rem, t_ok, g_ok)
        if t_share > 0.01:
            tgt[bond_park_code] = tgt.get(bond_park_code, 0.0) + t_share
        if g_share > 0.01:
            tgt[GOLD_CODE] = tgt.get(GOLD_CODE, 0.0) + g_share
        if shield and s_share > 0.01:
            tgt[shield] = tgt.get(shield, 0.0) + s_share
    guarded_sec = [c for c in tgt if c in PREMIUM_GUARD_CODES]
    if guarded_sec:
        sec_prem = _get_t2_premium_map(context, guarded_sec)
        tgt, _ = _apply_qdii_premium_guard(
            tgt,
            sec_prem,
            soft_cap_pct=float(getattr(g, 'qdii_soft_cap', 3.0)),
            hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
            fallback_key=shield or 'CASH',
            missing_mult=float(getattr(g, 'qdii_missing_mult', 0.50)),
        )
        tgt.pop('CASH', None)
    return tgt


def _update_sector_targets(context, cur, iso_parity, is_cold_start=False):
    if float(getattr(g, 'w_sector', 0.30)) <= 1e-6:
        g.sector_targets = {}
        g._sector_inited = True
        return
    mode = str(getattr(g, 'sector_schedule_mode', 'stagger_50_50')).lower()
    snap = _compute_single_sector_snapshot(context, cur)
    if mode == 'stagger_50_50':
        if is_cold_start or (getattr(g, 'sector_tranche_even', None) is None and getattr(g, 'sector_tranche_odd', None) is None):
            g.sector_tranche_even = dict(snap)
            g.sector_tranche_odd = dict(snap)
        elif iso_parity == 0:
            g.sector_tranche_even = dict(snap)
        else:
            g.sector_tranche_odd = dict(snap)
        g.sector_targets = _blend_staggered_tranches(g.sector_tranche_even, g.sector_tranche_odd)
    else:
        g.sector_targets = dict(snap)
    g._sector_inited = True


# ==============================================================================
# 六、真实持仓 28% 硬顶优先执行、14:55 真实遥测与单日幂等调度
# ==============================================================================

def _enforce_hard_cap_sells(context, cur, cap, combined=None, park_released_cash=False):
    """硬顶优先减仓：与合池最终目标取 min（绝不吞掉更低目标/清仓），校验下单返回与 T+1 整手边界。"""
    forced_capped = set()
    if cap <= 0.0:
        return forced_capped
    total_val = float(context.portfolio.total_value)
    if total_val <= 0.0:
        return forced_capped
    exempt = set(SHIELD_CANDIDATES) | {CASH_PROXY}
    sold_cash_est = 0.0
    for c, pos in list(context.portfolio.positions.items()):
        if c in exempt or int(pos.total_amount) <= 0:
            continue
        cur_amt = int(pos.total_amount)
        cv = float(pos.value)
        if cv / total_val <= cap + 1e-6:
            continue
        if not _is_tradable(cur, c, side='sell'):
            try:
                log.warn(f'[HARD_CAP_UNEXECUTABLE] {c} 实际权重 {cv/total_val*100:.2f}% > {cap*100:.1f}%，但因停牌/跌停不可卖')
            except Exception:
                pass
            continue
        px = float(cur[c].last_price)
        if px <= 0.0 or not np.isfinite(px):
            continue
        closeable = int(getattr(pos, 'closeable_amount', cur_amt))
        cap_shares = int(np.floor((total_val * cap) / (px * 100.0))) * 100
        if combined is not None:
            tgt_val = total_val * float(combined.get(c, 0.0))
            if tgt_val < 500.0:
                desired_shares = 0
            else:
                tgt_shares = int(np.floor(tgt_val / (px * 100.0))) * 100
                desired_shares = min(cap_shares, tgt_shares)
        else:
            desired_shares = cap_shares
        if cur_amt <= desired_shares:
            continue
        min_after_t1 = max(0, cur_amt - closeable)
        target_shares = max(min_after_t1, desired_shares)
        sell_qty = cur_amt - target_shares
        # 非清仓场景卖出不足 1 手（100 股）时跳过并告警，避免云端碎股拒单
        if target_shares > 0 and sell_qty < 100:
            try:
                log.warn(f'[HARD_CAP_T1_ODDLOT] {c} 实际权重 {cv/total_val*100:.2f}% > {cap*100:.1f}%，可卖股数不足 1 手({sell_qty})')
            except Exception:
                pass
            continue
        if target_shares < cur_amt:
            if 'order_target' in globals():
                res = order_target(c, target_shares)
            else:
                res = order_target_value(c, target_shares * px)
            if res is not None:
                forced_capped.add(c)
                sold_cash_est += sell_qty * px
            else:
                try:
                    log.warn(f'[HARD_CAP_ORDER_REJECTED] {c} 硬顶减仓至 {target_shares} 股返回 None')
                except Exception:
                    pass
        else:
            try:
                log.warn(f'[HARD_CAP_T1_LOCKED] {c} 实际权重 {cv/total_val*100:.2f}% > {cap*100:.1f}%，受 T+1 限制暂不可减')
            except Exception:
                pass
    # 非调仓日硬顶强减释放的现金立即停泊至短融盾牌，避免闲置至下次调仓
    if park_released_cash and sold_cash_est > 0.0:
        shield = _pick_shield(cur)
        if shield and _is_tradable(cur, shield, side='buy'):
            spx = float(cur[shield].last_price)
            avail = float(getattr(context.portfolio, 'available_cash', 0.0))
            buy_val = min(sold_cash_est * 0.99, avail * 0.988)
            if buy_val >= max(1000.0, spx * 100.15):
                scv = float(context.portfolio.positions[shield].value) if shield in context.portfolio.positions else 0.0
                order_target_value(shield, scv + buy_val)
    return forced_capped


def _sync_master_portfolio(context, cur):
    wc = float(getattr(g, 'w_core', 0.10))
    wt = float(getattr(g, 'w_tsmom', 0.60))
    ws = float(getattr(g, 'w_sector', 0.30))
    norm = max(wc + wt + ws, 1e-9)

    combined = {}
    for leg_w, leg_map in (
        (wc / norm, g.core_targets),
        (wt / norm, g.tsmom_targets),
        (ws / norm, g.sector_targets),
    ):
        if leg_w <= 0 or not leg_map:
            continue
        for c, w in leg_map.items():
            combined[c] = combined.get(c, 0.0) + leg_w * float(w)

    cap = float(getattr(g, 'portfolio_max_single_etf', 0.28))
    combined = _apply_portfolio_single_cap(combined, cur, max_single_etf=cap)

    tot_w = sum(combined.values())
    if tot_w > 0.985:
        sc = 0.985 / tot_w
        combined = {c: v * sc for c, v in combined.items()}
    g.last_target_combined = dict(combined)

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    min_diff_etf = max(1000.0, total_val * 0.008)

    forced_capped = _enforce_hard_cap_sells(context, cur, cap, combined=combined, park_released_cash=False)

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
        if c in forced_capped:
            continue
        tv = total_val * float(combined.get(c, 0.0))
        cv = cur_vals.get(c, 0.0)
        if tv < 500.0 and cv > 0.0:
            sells.append((c, 0.0, cv))
        elif cv - tv >= min_diff_etf:
            sells.append((c, tv, cv - tv))
        elif tv - cv >= min_diff_etf:
            buys.append((c, tv, tv - cv))

    sells.sort(key=lambda x: (1 if x[0] in SHIELD_CANDIDATES else 0, -x[2]))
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
        if cur_amt >= 100 and (cv - tv) >= px * 100.0:
            order_target_value(c, tv)

    exempt_cap = set(SHIELD_CANDIDATES) | {CASH_PROXY}
    buys.sort(key=lambda x: (1 if x[0] == CASH_PROXY else 0, -x[2]))
    for c, tv, _ in buys:
        if not _is_tradable(cur, c, side='buy'):
            continue
        px = float(cur[c].last_price)
        avail = float(context.portfolio.available_cash)
        cv = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        if cap > 0.0 and c not in exempt_cap:
            max_buy_cap_val = int(np.floor((total_val * cap) / (px * 100.0))) * 100 * px
            tv = min(tv, max_buy_cap_val)
        want = tv * 0.995
        delta = want - cv
        buy_val = min(delta, avail * 0.988)
        if delta >= min_diff_etf and avail > 1000.0 and buy_val >= px * 100.15:
            order_target_value(c, cv + buy_val)


def _record_actual_risk_telemetry(context):
    total_val = float(context.portfolio.total_value)
    if total_val <= 0.0:
        return
    exempt = set(SHIELD_CANDIDATES) | {CASH_PROXY}
    cap = float(getattr(g, 'portfolio_max_single_etf', 0.28))
    drift_buf = float(getattr(g, 'portfolio_drift_trim_buffer', 0.005))

    actual_non_cash_wts = []
    actual_lb_wt = 0.0
    actual_sh_wt = 0.0
    breach_items = []
    trim_breach_items = []
    for c, pos in context.portfolio.positions.items():
        if int(pos.total_amount) <= 0:
            continue
        w = float(pos.value) / total_val
        if c in LONG_BOND_CODES:
            actual_lb_wt += w
        if c in SHIELD_CANDIDATES:
            actual_sh_wt += w
        if c not in exempt:
            actual_non_cash_wts.append(w)
            if cap > 0.0 and w > cap + 1e-4:
                breach_items.append((c, w))
            if cap > 0.0 and w > cap + drift_buf + 1e-4:
                trim_breach_items.append((c, w))

    actual_max_wt = max(actual_non_cash_wts) if actual_non_cash_wts else 0.0
    tgt_comb = getattr(g, 'last_target_combined', {}) or {}
    tgt_non_cash = [float(v) for k, v in tgt_comb.items() if k not in exempt]
    target_max_wt = max(tgt_non_cash) if tgt_non_cash else 0.0
    breach_flag = 1.0 if breach_items else 0.0
    trim_breach_flag = 1.0 if trim_breach_items else 0.0
    if trim_breach_items:
        desc = ', '.join(f'{c}={w*100:.2f}%' for c, w in trim_breach_items)
        try:
            log.warn(f'[ACTUAL_CAP_BREACH] 真实持仓超 {(cap + drift_buf)*100:.2f}% 强减容忍带: {desc}')
        except Exception:
            pass

    record(
        actual_max_single_wt=round(actual_max_wt * 100.0, 2),
        target_max_single_wt=round(target_max_wt * 100.0, 2),
        actual_long_bond_wt=round(actual_lb_wt * 100.0, 2),
        actual_shield_wt=round(actual_sh_wt * 100.0, 2),
        cap_breach_flag=breach_flag,
        drift_trim_breach_flag=trim_breach_flag,
    )


def on_daily_open(context):
    """单一 09:30 成功落盘幂等开盘调度器：零多回调竞态，失败可重试，支持任意交易日冷启动当日建仓。"""
    cur_dt = context.current_dt.date() if hasattr(context.current_dt, 'date') else context.current_dt
    if getattr(g, '_last_open_date', None) == cur_dt:
        return

    cur = get_current_data()
    month_key = (cur_dt.year, cur_dt.month)
    epoch_week = (cur_dt - datetime.date(2000, 1, 3)).days // 7
    week_key = int(epoch_week)
    iso_parity = int(epoch_week % 2)

    is_sector_cold = not getattr(g, '_sector_inited', False)
    need_monthly = (not getattr(g, '_core_inited', False)) or (getattr(g, '_last_month_key', None) != month_key)
    is_new_week = is_sector_cold or (getattr(g, '_last_iso_week_key', None) != week_key)

    need_sector = False
    next_week_tick = int(getattr(g, '_week_tick', 0))
    if is_new_week:
        mode = str(getattr(g, 'sector_schedule_mode', 'stagger_50_50')).lower()
        if mode == 'stagger_50_50':
            need_sector = True
        elif mode == 'iso_even':
            need_sector = is_sector_cold or (iso_parity == 0)
        elif mode == 'iso_odd':
            need_sector = is_sector_cold or (iso_parity == 1)
        else:
            next_week_tick += 1
            need_sector = is_sector_cold or ((next_week_tick - 1) % 2 == 0)

    if need_monthly:
        _compute_core_targets(context, cur)
        _compute_tsmom_targets(context, cur)
        g._last_month_key = month_key
    if need_sector:
        _update_sector_targets(context, cur, iso_parity=iso_parity, is_cold_start=is_sector_cold)
    if is_new_week:
        g._week_tick = next_week_tick
        g._last_iso_week_key = week_key

    if need_monthly or need_sector:
        _sync_master_portfolio(context, cur)
    else:
        cap = float(getattr(g, 'portfolio_max_single_etf', 0.28))
        drift_buf = float(getattr(g, 'portfolio_drift_trim_buffer', 0.005))
        if cap > 0.0:
            total_val = float(context.portfolio.total_value)
            exempt = set(SHIELD_CANDIDATES) | {CASH_PROXY}
            if total_val > 0.0 and any(
                (c not in exempt) and int(pos.total_amount) > 0 and (float(pos.value) / total_val > cap + drift_buf)
                for c, pos in context.portfolio.positions.items()
            ):
                _enforce_hard_cap_sells(context, cur, cap, combined=None, park_released_cash=True)

    g._last_open_date = cur_dt


def on_daily_eod_audit(context):
    """每日 14:55 回读真实账户持仓上报风控遥测。"""
    _record_actual_risk_telemetry(context)
