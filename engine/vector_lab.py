# -*- coding: utf-8 -*-
"""
Mac mini 本地向量化配置秒级实验室与防过拟合检验器 (`engine/vector_lab.py`)：

与事件驱动精算引擎 (`engine/backtester.py`) 形成“双速互补”：
1. `simulate_weights_fast`：含每日持仓自然漂移、偏离带阈值过滤、双边手续费+滑点摩擦的多资产向量化快速回测（2,200 天 < 2ms）；
2. `sweep_2d_plateau`：1 秒内扫完数百组参数网格，自动计算 3x3 邻域稳健高原得分（惩罚孤立过拟合尖峰）；
3. `walk_forward_validate`：滚动样本外检验（Train -> OOS 严格无缝拼接），量化样本内外衰减比；
4. `block_bootstrap_stress`：保留波动率聚集与序列相关性的循环区块自助法（Circular Block Bootstrap），输出个人资金 95%/99% 极端回撤与最长水下期分布。
"""
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd


def compute_allocation_summary(daily_returns: pd.Series, turnovers: Optional[pd.Series] = None, rf: float = 0.02) -> Dict[str, Any]:
    r = daily_returns.dropna().to_numpy(dtype=np.float64)
    n = len(r)
    if n == 0:
        return {
            'total_return_pct': 0.0,
            'annualized_return_pct': 0.0,
            'annualized_vol_pct': 0.0,
            'sharpe': 0.0,
            'max_drawdown_pct': 0.0,
            'calmar_ratio': 0.0,
            'max_underwater_days': 0,
            'annual_turnover_x': 0.0,
        }
    eq = np.cumprod(1.0 + r)
    peaks = np.maximum.accumulate(np.maximum(1.0, eq))
    dd = eq / peaks - 1.0
    yrs = max(n / 244.0, 1e-6)

    tot_ret = float((eq[-1] - 1.0) * 100.0)
    ann_ret = float(((eq[-1] ** (1.0 / yrs)) - 1.0) * 100.0) if eq[-1] > 0 else -100.0
    std = float(np.std(r, ddof=1)) if n > 1 else 0.0
    ann_vol = float(std * np.sqrt(244.0) * 100.0)
    rf_d = float(rf) / 244.0
    sharpe = float(((np.mean(r) - rf_d) / std) * np.sqrt(244.0)) if std > 1e-12 else 0.0
    max_dd = float(np.min(dd) * 100.0)
    calmar = float(ann_ret / abs(max_dd)) if max_dd < -1e-6 else 0.0

    max_uw = 0
    cur_uw = 0
    for under in (dd < -1e-9):
        if under:
            cur_uw += 1
            if cur_uw > max_uw:
                max_uw = cur_uw
        else:
            cur_uw = 0

    ann_to = 0.0
    if turnovers is not None and len(turnovers) > 0:
        # Single-sided turnover = 0.5 * sum(|delta_w|) annualized
        ann_to = float(np.sum(turnovers.to_numpy(dtype=np.float64)) * 0.5 / yrs)

    return {
        'total_return_pct': round(tot_ret, 2),
        'annualized_return_pct': round(ann_ret, 2),
        'annualized_vol_pct': round(ann_vol, 2),
        'sharpe': round(sharpe, 3),
        'max_drawdown_pct': round(max_dd, 2),
        'calmar_ratio': round(calmar, 3),
        'max_underwater_days': int(max_uw),
        'annual_turnover_x': round(ann_to, 3),
    }


def simulate_weights_fast(
    returns_df: pd.DataFrame,
    target_weights_by_date: pd.DataFrame,
    fee_bps: float = 2.0,
    slippage_bps: float = 5.0,
    no_trade_abs_band: float = 0.0,
) -> Dict[str, Any]:
    """
    Fast drift-accurate portfolio simulation over `returns_df` (T x N asset daily returns).
    `target_weights_by_date` contains desired weights at rebalance dates (sparse or daily);
    residual `1 - sum(w)` is assumed parked in zero-fee cash.
    """
    cols = list(returns_df.columns)
    ret_mat = np.nan_to_num(returns_df.to_numpy(dtype=np.float64), nan=0.0)
    t_len, n_assets = ret_mat.shape
    dates = returns_df.index

    rebal_map: Dict[int, np.ndarray] = {}
    date_to_pos = {d: i for i, d in enumerate(dates)}
    for dt_idx, row in target_weights_by_date.iterrows():
        pos = date_to_pos.get(dt_idx)
        if pos is not None:
            w = np.array([max(0.0, float(row.get(c, 0.0))) for c in cols], dtype=np.float64)
            s = float(np.sum(w))
            if s > 1.0 + 1e-8:
                w /= s
            rebal_map[pos] = w

    cost_rate = float(fee_bps + slippage_bps) * 1e-4
    cur_w = np.zeros(n_assets, dtype=np.float64)
    port_rets = np.zeros(t_len, dtype=np.float64)
    gross_turnovers = np.zeros(t_len, dtype=np.float64)
    realized_weights = np.zeros((t_len, n_assets), dtype=np.float64)

    for t in range(t_len):
        day_cost = 0.0
        if t in rebal_map:
            tgt = rebal_map[t]
            max_drift = float(np.max(np.abs(tgt - cur_w))) if n_assets > 0 else 0.0
            if np.sum(cur_w) == 0.0 or max_drift > float(no_trade_abs_band):
                gross_to = float(np.sum(np.abs(tgt - cur_w)))
                gross_turnovers[t] = gross_to
                day_cost = gross_to * cost_rate
                cur_w = tgt.copy()

        realized_weights[t] = cur_w
        r_vec = ret_mat[t]
        gross_r = float(np.dot(cur_w, r_vec))
        net_r = gross_r - day_cost
        port_rets[t] = net_r

        # Natural end-of-day weight drift
        denom = 1.0 + gross_r
        if denom > 1e-9:
            cur_w = cur_w * (1.0 + r_vec) / denom
        else:
            cur_w = np.zeros(n_assets, dtype=np.float64)

    ret_s = pd.Series(port_rets, index=dates, name='portfolio_ret')
    to_s = pd.Series(gross_turnovers, index=dates, name='gross_turnover')
    metrics = compute_allocation_summary(ret_s, turnovers=to_s)
    return {
        'metrics': metrics,
        'daily_returns': ret_s,
        'equity_curve': (1.0 + ret_s).cumprod(),
        'weights_df': pd.DataFrame(realized_weights, index=dates, columns=cols),
    }


def sweep_2d_plateau(
    returns_df: pd.DataFrame,
    x_name: str,
    x_values: Sequence[Any],
    y_name: str,
    y_values: Sequence[Any],
    weight_builder_fn: Callable[[pd.DataFrame, Dict[str, Any]], pd.DataFrame],
    objective: str = 'calmar_ratio',
    fee_bps: float = 2.0,
    slippage_bps: float = 5.0,
) -> Dict[str, Any]:
    """
    Evaluate a 2D parameter grid in sub-second vectorized time and identify both the
    raw single-point peak and the anti-overfitting 3x3 neighborhood plateau center.
    """
    nx, ny = len(x_values), len(y_values)
    score_grid = np.full((ny, nx), np.nan, dtype=np.float64)
    cells: List[Dict[str, Any]] = []

    for iy, yv in enumerate(y_values):
        for ix, xv in enumerate(x_values):
            params = {x_name: xv, y_name: yv}
            w_sched = weight_builder_fn(returns_df, params)
            sim = simulate_weights_fast(returns_df, w_sched, fee_bps=fee_bps, slippage_bps=slippage_bps)
            val = float(sim['metrics'].get(objective, 0.0))
            score_grid[iy, ix] = val
            cells.append({'ix': ix, 'iy': iy, x_name: xv, y_name: yv, 'metrics': sim['metrics']})

    # Compute 3x3 neighborhood plateau score: mean(neighbors) - 0.5 * std(neighbors)
    plateau_grid = np.full((ny, nx), np.nan, dtype=np.float64)
    for iy in range(ny):
        for ix in range(nx):
            y0, y1 = max(0, iy - 1), min(ny, iy + 2)
            x0, x1 = max(0, ix - 1), min(nx, ix + 2)
            patch = score_grid[y0:y1, x0:x1]
            valid = patch[np.isfinite(patch)]
            if len(valid) > 0:
                plateau_grid[iy, ix] = float(np.mean(valid) - 0.5 * np.std(valid))

    best_raw_idx = int(np.nanargmax(score_grid))
    ry, rx = divmod(best_raw_idx, nx)
    best_plat_idx = int(np.nanargmax(plateau_grid))
    py, px = divmod(best_plat_idx, nx)

    return {
        'objective': objective,
        'x_name': x_name,
        'x_values': list(x_values),
        'y_name': y_name,
        'y_values': list(y_values),
        'score_grid': np.round(score_grid, 4).tolist(),
        'plateau_grid': np.round(plateau_grid, 4).tolist(),
        'raw_peak': {x_name: x_values[rx], y_name: y_values[ry], 'score': round(float(score_grid[ry, rx]), 4)},
        'robust_plateau_center': {
            x_name: x_values[px],
            y_name: y_values[py],
            'plateau_score': round(float(plateau_grid[py, px]), 4),
            'point_score': round(float(score_grid[py, px]), 4),
        },
        'cells': cells,
    }


def walk_forward_validate(
    returns_df: pd.DataFrame,
    param_candidates: Sequence[Dict[str, Any]],
    weight_builder_fn: Callable[[pd.DataFrame, Dict[str, Any]], pd.DataFrame],
    train_days: int = 488,
    test_days: int = 244,
    objective: str = 'calmar_ratio',
    fee_bps: float = 2.0,
    slippage_bps: float = 5.0,
) -> Dict[str, Any]:
    """
    Rolling Walk-Forward Out-of-Sample Validator:
    On each fold k, selects the best parameter set strictly on `[t - train_days, t)`
    and evaluates strictly out-of-sample on `[t, t + test_days)`, stitching all OOS segments.
    """
    n_total = len(returns_df)
    if n_total <= train_days + 20:
        raise ValueError(f'Not enough history ({n_total} days) for train_days={train_days}')

    oos_segments: List[pd.Series] = []
    folds: List[Dict[str, Any]] = []
    cursor = int(train_days)

    while cursor < n_total:
        train_slice = returns_df.iloc[cursor - train_days:cursor]
        oos_end = min(n_total, cursor + int(test_days))
        # Pass lookback + OOS slice to weight_builder_fn so causal rolling lookbacks inside OOS have warm-up history,
        # then slice strictly the OOS dates!
        full_fold_slice = returns_df.iloc[cursor - train_days:oos_end]
        oos_dates = returns_df.index[cursor:oos_end]

        best_p = param_candidates[0]
        best_train_score = -np.inf
        for cand in param_candidates:
            w_tr = weight_builder_fn(train_slice, cand)
            sim_tr = simulate_weights_fast(train_slice, w_tr, fee_bps=fee_bps, slippage_bps=slippage_bps)
            sc = float(sim_tr['metrics'].get(objective, -np.inf))
            if sc > best_train_score:
                best_train_score = sc
                best_p = cand

        w_full = weight_builder_fn(full_fold_slice, best_p)
        sim_full = simulate_weights_fast(full_fold_slice, w_full, fee_bps=fee_bps, slippage_bps=slippage_bps)
        oos_ret = sim_full['daily_returns'].reindex(oos_dates).fillna(0.0)
        oos_metrics = compute_allocation_summary(oos_ret)
        oos_segments.append(oos_ret)

        folds.append({
            'train_start': str(train_slice.index[0])[:10],
            'train_end': str(train_slice.index[-1])[:10],
            'oos_start': str(oos_dates[0])[:10],
            'oos_end': str(oos_dates[-1])[:10],
            'chosen_params': dict(best_p),
            'train_objective': round(best_train_score, 4),
            'oos_objective': round(float(oos_metrics.get(objective, 0.0)), 4),
            'oos_metrics': oos_metrics,
        })
        cursor = oos_end

    stitched_oos = pd.concat(oos_segments)
    stitched_summary = compute_allocation_summary(stitched_oos)
    return {
        'folds': folds,
        'oos_summary': stitched_summary,
        'oos_daily_returns': stitched_oos,
        'oos_equity_curve': (1.0 + stitched_oos).cumprod(),
    }


def block_bootstrap_stress(
    daily_returns: pd.Series,
    block_size: int = 20,
    n_paths: int = 500,
    horizon_days: int = 244,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Circular Block Bootstrap (preserving 20-day volatility clustering & serial correlation)
    to estimate personal capital tail risk (95% / 99% Max Drawdown & Max Underwater Days).
    """
    r = daily_returns.dropna().to_numpy(dtype=np.float64)
    n = len(r)
    if n < max(10, block_size):
        raise ValueError('Insufficient return observations for block bootstrap')

    rng = np.random.default_rng(seed)
    b = int(block_size)
    n_blocks = int(np.ceil(horizon_days / float(b)))
    r_circ = np.concatenate([r, r[:b]])

    cagrs = np.zeros(n_paths, dtype=np.float64)
    max_dds = np.zeros(n_paths, dtype=np.float64)
    max_uws = np.zeros(n_paths, dtype=np.int64)

    starts = rng.integers(0, n, size=(n_paths, n_blocks))
    for p in range(n_paths):
        path = np.concatenate([r_circ[s:s + b] for s in starts[p]])[:horizon_days]
        eq = np.cumprod(1.0 + path)
        peaks = np.maximum.accumulate(np.maximum(1.0, eq))
        dd = eq / peaks - 1.0
        yrs = max(horizon_days / 244.0, 1e-6)
        cagrs[p] = ((eq[-1] ** (1.0 / yrs)) - 1.0) * 100.0 if eq[-1] > 0 else -100.0
        max_dds[p] = float(np.min(dd) * 100.0)

        uw_best = 0
        uw_cur = 0
        for under in (dd < -1e-9):
            if under:
                uw_cur += 1
                if uw_cur > uw_best:
                    uw_best = uw_cur
            else:
                uw_cur = 0
        max_uws[p] = uw_best

    return {
        'n_paths': int(n_paths),
        'horizon_days': int(horizon_days),
        'block_size': int(block_size),
        'return_p05_pct': round(float(np.percentile(cagrs, 5)), 2),
        'return_median_pct': round(float(np.percentile(cagrs, 50)), 2),
        'return_p95_pct': round(float(np.percentile(cagrs, 95)), 2),
        'max_dd_median_pct': round(float(np.percentile(max_dds, 50)), 2),
        'max_dd_p95_worst_pct': round(float(np.percentile(max_dds, 5)), 2),
        'max_dd_p99_worst_pct': round(float(np.percentile(max_dds, 1)), 2),
        'underwater_p95_days': int(np.percentile(max_uws, 95)),
    }
