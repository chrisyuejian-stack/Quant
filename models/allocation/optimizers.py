# -*- coding: utf-8 -*-
"""
纯 NumPy/Pandas 个人资金金融工程与大类资产配置标准算子库（零外部编译依赖、微秒级确定性求解）：

1. 协方差估计：`ledoit_wolf_cov`（解析线性收缩协方差）、`ewma_cov`（指数加权协方差）
2. 风险预算优化：`risk_parity_erc`（Spinu 坐标下降精确等风险贡献/自定义风险预算）、`hierarchical_risk_parity_hrp`（López de Prado 分层风险平价）
3. 组合波动率与宏观政体：`apply_volatility_target`（无杠杆目标波动率缩放）、`erp_regime_tilt`（股债性价比 ERP 逆周期倾斜）、`dual_momentum_weights`（双重动量 + 绝对趋势过滤）
4. 个人实盘摩擦控制：`apply_no_trade_band`（偏离带低换手缓冲 + 现金流入免卖再平衡）、`apply_qdii_premium_guard`（QDII/商品场内高溢价自动规避器）
"""
from typing import Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd


def ledoit_wolf_cov(returns: Union[pd.DataFrame, np.ndarray], annualize: float = 244.0) -> np.ndarray:
    """
    Analytical Ledoit & Wolf (2004) shrinkage covariance estimator toward scaled identity/diagonal target.
    Prevents small-sample correlation matrix inversion instability on 60~250 trading-day windows.
    """
    x = np.asarray(returns, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError('returns must be a 2D array (n_samples, n_assets)')
    # Drop rows with NaNs; if too few rows remain, return regularized diagonal
    valid = np.all(np.isfinite(x), axis=1)
    x = x[valid]
    t, n = x.shape
    if n == 0:
        return np.zeros((0, 0), dtype=np.float64)
    if t <= 2:
        return np.eye(n, dtype=np.float64) * 0.04

    x = x - np.mean(x, axis=0, keepdims=True)
    sample_cov = (x.T @ x) / float(t)

    # Target F = mu * I where mu = trace(S) / n
    mu = np.trace(sample_cov) / float(n)
    f_target = mu * np.eye(n, dtype=np.float64)

    delta_mat = sample_cov - f_target
    dist_sq = float(np.sum(delta_mat ** 2))
    if dist_sq <= 1e-18:
        return sample_cov * float(annualize)

    # Asymptotic variance of entries of S: (1/T^2) * sum_k ||x_k x_k^T - S||_F^2
    x2 = x ** 2
    beta_num = float(np.sum((x2.T @ x2) / float(t) - sample_cov ** 2))
    beta = max(0.0, min(dist_sq, beta_num / float(t)))
    shrinkage = beta / dist_sq

    shrunk = (1.0 - shrinkage) * sample_cov + shrinkage * f_target
    # Guarantee strict positive-definiteness ridge
    ridge = max(1e-10, 1e-6 * mu)
    shrunk = shrunk + ridge * np.eye(n, dtype=np.float64)
    return shrunk * float(annualize)


def ewma_cov(returns: Union[pd.DataFrame, np.ndarray], halflife: float = 30.0, annualize: float = 244.0) -> np.ndarray:
    """Exponentially weighted moving covariance matrix for fast crisis regime adaptation."""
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


def risk_parity_erc(
    cov: Union[pd.DataFrame, np.ndarray],
    risk_budget: Optional[Sequence[float]] = None,
    max_iter: int = 500,
    tol: float = 1e-9,
) -> np.ndarray:
    """
    Exact Long-Only Risk Budgeting / Equal Risk Contribution (ERC) solver via Spinu (2013)
    Cyclical Coordinate Descent (pure NumPy, strictly convex closed-form quadratic step per coordinate).

    Guarantees Euler Risk Contribution RC_i / Total_Var == b_i (where sum(b) == 1, b_i > 0).
    """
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

    # Handle zero-budget assets cleanly by solving on active positive-budget subset
    active = b > 1e-12
    if not np.all(active):
        w_full = np.zeros(n, dtype=np.float64)
        sub_cov = sigma[np.ix_(active, active)]
        w_full[active] = risk_parity_erc(sub_cov, risk_budget=b[active], max_iter=max_iter, tol=tol)
        return w_full

    diag = np.clip(np.diag(sigma), 1e-12, None)
    y = (1.0 / np.sqrt(diag))
    y = y / np.sum(y)
    sy = sigma @ y

    for _ in range(max_iter):
        y_prev = y.copy()
        for i in range(n):
            aii = max(float(sigma[i, i]), 1e-12)
            # Sum_{j != i} sigma_{ij} * y_j
            cross = float(sy[i] - sigma[i, i] * y[i])
            # Solve aii * y_i^2 + cross * y_i - b_i == 0 for y_i > 0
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


def _single_linkage_order(dist: np.ndarray) -> List[int]:
    """Pure-NumPy agglomerative single-linkage clustering & tree seriation for HRP."""
    n = dist.shape[0]
    if n <= 2:
        return list(range(n))

    clusters: Dict[int, List[int]] = {i: [i] for i in range(n)}
    dmat = dist.astype(np.float64).copy()
    np.fill_diagonal(dmat, np.inf)
    active_ids = list(range(n))
    next_id = n

    while len(active_ids) > 1:
        # Find minimum pair among active clusters
        sub = dmat[np.ix_(active_ids, active_ids)]
        flat_idx = int(np.argmin(sub))
        ia, ib = divmod(flat_idx, len(active_ids))
        if ia == ib:
            ib = (ia + 1) % len(active_ids)
        ca, cb = active_ids[min(ia, ib)], active_ids[max(ia, ib)]

        merged_leaves = clusters.pop(ca) + clusters.pop(cb)
        clusters[next_id] = merged_leaves

        # Expand distance matrix by 1 row/col using single-linkage min(d(ca, k), d(cb, k))
        new_d = np.minimum(dmat[ca, :], dmat[cb, :])
        padded = np.full((next_id + 1, next_id + 1), np.inf, dtype=np.float64)
        padded[:next_id, :next_id] = dmat
        padded[next_id, :next_id] = new_d
        padded[:next_id, next_id] = new_d
        dmat = padded

        active_ids = [cid for cid in active_ids if cid not in (ca, cb)] + [next_id]
        next_id += 1

    return clusters[active_ids[0]]


def _cluster_var(cov: np.ndarray, indices: Sequence[int]) -> float:
    sub = cov[np.ix_(indices, indices)]
    inv_diag = 1.0 / np.clip(np.diag(sub), 1e-12, None)
    w = inv_diag / np.sum(inv_diag)
    return float(w @ sub @ w)


def hierarchical_risk_parity_hrp(
    returns_or_cov: Union[pd.DataFrame, np.ndarray],
    is_cov: bool = False,
) -> np.ndarray:
    """
    Marcos López de Prado (2016) Hierarchical Risk Parity (HRP) in pure NumPy.
    Robust to collinear sleeves (e.g., Nasdaq + S&P500 + Hang Seng Tech, or 10Y + 30Y Treasury)
    without inverting an ill-conditioned covariance matrix.
    """
    cov = np.asarray(returns_or_cov, dtype=np.float64) if is_cov else ledoit_wolf_cov(returns_or_cov)
    n = cov.shape[0]
    if n == 0:
        return np.array([], dtype=np.float64)
    if n == 1:
        return np.array([1.0], dtype=np.float64)

    std = np.sqrt(np.clip(np.diag(cov), 1e-12, None))
    corr = np.clip(cov / np.outer(std, std), -1.0, 1.0)
    np.fill_diagonal(corr, 1.0)
    dist = np.sqrt(np.clip(0.5 * (1.0 - corr), 0.0, 1.0))
    # Euclidean distance of distance profiles (de Prado Step 1)
    pdist = np.sqrt(np.sum((dist[:, None, :] - dist[None, :, :]) ** 2, axis=-1))

    sort_ix = _single_linkage_order(pdist)
    weights = np.ones(n, dtype=np.float64)
    clusters: List[List[int]] = [sort_ix]

    while clusters:
        next_clusters: List[List[int]] = []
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


def apply_volatility_target(
    weights: Dict[str, float],
    cov_df: pd.DataFrame,
    target_vol: float = 0.08,
    max_leverage: float = 1.0,
    cash_key: str = 'CASH',
) -> Tuple[Dict[str, float], float]:
    """
    Scale risky portfolio weights so ex-ante annualized volatility <= target_vol.
    Default max_leverage=1.0 enforces personal unlevered capital constraint, routing unused weight to cash_key.
    Returns (scaled_weights_dict, ex_ante_annual_vol).
    """
    risky_keys = [k for k in weights if k != cash_key and k in cov_df.index and weights[k] > 0]
    if not risky_keys:
        return {cash_key: 1.0}, 0.0

    w_vec = np.array([float(weights[k]) for k in risky_keys], dtype=np.float64)
    sub_cov = cov_df.loc[risky_keys, risky_keys].to_numpy(dtype=np.float64)
    raw_vol = float(np.sqrt(max(0.0, float(w_vec @ sub_cov @ w_vec))))
    w_sum = float(np.sum(w_vec))

    if raw_vol <= 1e-9:
        scale = min(1.0, max_leverage / max(w_sum, 1e-9))
    else:
        scale = min(float(target_vol) / raw_vol, float(max_leverage) / max(w_sum, 1e-9))

    out: Dict[str, float] = {}
    invested = 0.0
    for k in risky_keys:
        wk = round(float(weights[k]) * scale, 6)
        if wk > 0:
            out[k] = wk
            invested += wk
    cash_w = max(0.0, round(1.0 - invested, 6))
    if cash_w > 0 or cash_key in weights:
        out[cash_key] = cash_w
    return out, round(raw_vol * scale, 6)


def erp_regime_tilt(
    equity_pe: float,
    bond_10y_yield_pct: float,
    history_erp_pct: Optional[Sequence[float]] = None,
    base_eq_weight: float = 0.40,
    min_eq_weight: float = 0.15,
    max_eq_weight: float = 0.75,
) -> Dict[str, float]:
    """
    Counter-cyclical Equity Risk Premium (ERP = 100/PE - CN10Y_Yield%) tactical allocation tilt.
    When ERP is high (equities cheap vs bonds), tilts toward max_eq_weight; when ERP is compressed, cuts to min_eq_weight.
    """
    if equity_pe is None or not np.isfinite(equity_pe) or equity_pe <= 0 or not np.isfinite(bond_10y_yield_pct):
        return {'erp_pct': float('nan'), 'erp_percentile': 0.5, 'target_equity_weight': float(base_eq_weight)}

    erp = (100.0 / float(equity_pe)) - float(bond_10y_yield_pct)
    if history_erp_pct is not None:
        hist = np.asarray(list(history_erp_pct), dtype=np.float64)
        hist = hist[np.isfinite(hist)]
    else:
        hist = np.array([], dtype=np.float64)

    if len(hist) >= 20:
        pctl = float(np.mean(hist <= erp))
    else:
        # Empirical CN CSI300/CSI-All ERP anchor: ~1.5% (expensive, pctl=0) to ~6.0% (deep value, pctl=1)
        pctl = float(np.clip((erp - 1.5) / 4.5, 0.0, 1.0))

    # Smooth piecewise S-curve around base_eq_weight at pctl=0.5
    if pctl >= 0.5:
        ratio = (pctl - 0.5) / 0.5
        eq_w = base_eq_weight + ratio * (max_eq_weight - base_eq_weight)
    else:
        ratio = (0.5 - pctl) / 0.5
        eq_w = base_eq_weight - ratio * (base_eq_weight - min_eq_weight)

    eq_w = float(np.clip(eq_w, min_eq_weight, max_eq_weight))
    return {
        'erp_pct': round(erp, 4),
        'erp_percentile': round(pctl, 4),
        'target_equity_weight': round(eq_w, 4),
    }


def dual_momentum_weights(
    prices_df: pd.DataFrame,
    lookback_days: int = 120,
    top_k: int = 3,
    abs_return_hurdle: float = 0.0,
    defensive_code: str = 'CASH',
) -> Dict[str, float]:
    """
    Gary Antonacci Dual Momentum:
    1) Cross-sectional rank across candidate assets over lookback_days -> select top_k;
    2) Time-series absolute momentum filter -> any selected asset with return <= abs_return_hurdle
       has its slice redirected to defensive_code (e.g. short-duration bond ETF or cash).
    """
    if prices_df.empty or len(prices_df) < 2:
        return {defensive_code: 1.0}
    win = min(int(lookback_days), len(prices_df) - 1)
    p_now = prices_df.iloc[-1]
    p_old = prices_df.iloc[-1 - win]
    valid = (p_now > 0) & (p_old > 0) & p_now.notna() & p_old.notna()
    rets = (p_now[valid] / p_old[valid] - 1.0).drop(labels=[defensive_code], errors='ignore')
    if rets.empty:
        return {defensive_code: 1.0}

    ranked = rets.sort_values(ascending=False)
    k = max(1, min(int(top_k), len(ranked)))
    slot_w = 1.0 / float(k)
    out: Dict[str, float] = {}
    def_w = 0.0
    for code, r_val in ranked.iloc[:k].items():
        if float(r_val) > float(abs_return_hurdle):
            out[str(code)] = round(slot_w, 6)
        else:
            def_w += slot_w
    if def_w > 0:
        out[defensive_code] = round(out.get(defensive_code, 0.0) + def_w, 6)
    return out


def apply_no_trade_band(
    current_weights: Dict[str, float],
    target_weights: Dict[str, float],
    abs_band: float = 0.04,
    rel_band: float = 0.20,
    cash_inflow_ratio: float = 0.0,
) -> Dict[str, float]:
    """
    Personal-capital turnover & fee optimizer:
    - If `cash_inflow_ratio > 0` (new savings or cash dividends added to account), routes new cash
      proportionally into underweighted sleeves FIRST without triggering sells!
    - Suppresses rebalancing when every sleeve's drift satisfies `|w_cur - w_tgt| <= abs_band`
      AND `|w_cur - w_tgt| / max(w_tgt, 0.05) <= rel_band`.
    """
    all_keys = sorted(set(current_weights.keys()) | set(target_weights.keys()))
    cur = {k: max(0.0, float(current_weights.get(k, 0.0))) for k in all_keys}
    tgt = {k: max(0.0, float(target_weights.get(k, 0.0))) for k in all_keys}

    cur_sum = sum(cur.values())
    cur = {k: (v / cur_sum if cur_sum > 0 else 0.0) for k, v in cur.items()}
    tgt_sum = sum(tgt.values())
    tgt = {k: (v / tgt_sum if tgt_sum > 0 else 0.0) for k, v in tgt.items()}

    # Step 1: Apply positive cash inflow (buy-only top-up toward target)
    inflow = max(0.0, float(cash_inflow_ratio))
    if inflow > 0:
        # Post-inflow portfolio total is (1 + inflow); desired post-inflow dollar value is (1 + inflow) * tgt[k]
        deficits = {k: max(0.0, (1.0 + inflow) * tgt[k] - cur[k]) for k in all_keys}
        def_sum = sum(deficits.values())
        if def_sum > 0:
            cur = {
                k: (cur[k] + inflow * (deficits[k] / def_sum)) / (1.0 + inflow)
                for k in all_keys
            }

    # Step 2: Check whether any sleeve breaches the absolute OR relative drift band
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


def apply_qdii_premium_guard(
    target_weights: Dict[str, float],
    premium_rates_pct: Dict[str, float],
    soft_cap_pct: float = 3.0,
    hard_halt_pct: float = 6.0,
    fallback_key: str = 'CASH',
) -> Dict[str, float]:
    """
    Personal-investor QDII / Commodity secondary-market premium circuit breaker:
    - `premium <= soft_cap_pct` (e.g. 3%): keep 100% of target weight;
    - `soft_cap_pct < premium < hard_halt_pct`: linearly taper weight down;
    - `premium >= hard_halt_pct` (e.g. 6% frenzy): cut target weight to 0 and park in `fallback_key`.
    """
    if hard_halt_pct <= soft_cap_pct:
        raise ValueError('hard_halt_pct must exceed soft_cap_pct')

    out: Dict[str, float] = {}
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
