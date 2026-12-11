# -*- coding: utf-8 -*-
"""Strictly Causal Factor Decay, Half-Life & Crowding / Absorption Monitor.

Two production uses:
1. Offline & Live Strategy Health Audit (`tools/factory_audit.py health`):
   - Rolling 1Y / 2Y / 3Y Sharpe ratios & annualized linear decay slope
   - One-sided Page-Hinkley / CUSUM structural drift detector
   - Drawdown headroom ratio & personal-fund Traffic Light (`🟢 GREEN / 🟡 YELLOW / 🔴 RED`)
   - Cross-asset / multi-leg rolling pairwise correlation & Kritzman-Li Absorption Ratio
2. In-Strategy Strictly Causal Risk / Crowding Guard (zero lookahead):
   - `compute_turnover_crowding_pct`: asset dollar-volume share trailing historical percentile
   - `compute_cross_asset_absorption`: rolling pairwise correlation & top-eigenvalue absorption z-score
"""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd


def compute_turnover_crowding_pct(
    money_df: pd.DataFrame,
    short_win: int = 20,
    hist_win: int = 504,
    min_periods: int = 120,
) -> pd.DataFrame:
    """Compute strictly causal turnover-share crowding percentile (0..100) per asset.

    At date t, uses ONLY information <= t:
      1. Smooth each asset's daily dollar turnover with a trailing `short_win`-day mean.
      2. Divide by cross-sectional sum across all active assets on day t -> turnover share.
      3. Rank today's share within its own trailing `hist_win`-day history -> [0, 100].
         The paper dashboard displays >=70 as warm and >=85 as hot (no operational penalty).
    """
    if money_df is None or money_df.empty:
        return pd.DataFrame()
    clean = money_df.astype(float).clip(lower=0.0)
    smooth = clean.rolling(window=max(1, int(short_win)), min_periods=1).mean()
    total = smooth.sum(axis=1).replace(0.0, np.nan)
    share = smooth.div(total, axis=0)

    n_rows, n_cols = share.shape
    arr = share.to_numpy(dtype=float)
    out = np.full((n_rows, n_cols), np.nan, dtype=float)
    hw = max(2, int(hist_win))
    mp = max(2, min(int(min_periods), hw))

    for col in range(n_cols):
        s = arr[:, col]
        for i in range(mp - 1, n_rows):
            cur = s[i]
            if not np.isfinite(cur):
                continue
            lo = max(0, i - hw + 1)
            win = s[lo:i + 1]
            valid = win[np.isfinite(win)]
            if len(valid) < mp:
                continue
            # Strictly causal empirical CDF percentile (<= cur)
            out[i, col] = float(np.mean(valid <= cur) * 100.0)

    return pd.DataFrame(out, index=share.index, columns=share.columns)


def compute_cross_asset_absorption(
    returns_df: pd.DataFrame,
    corr_win: int = 60,
    z_win: int = 252,
    min_assets: int = 2,
) -> pd.DataFrame:
    """Compute strictly causal rolling mean pairwise correlation & Absorption Ratio.

    Based on Kritzman, Li, Page & Rigobon (2011) Absorption Ratio:
      AR(t) = lambda_max(Corr_t) / N_active
    where Corr_t is the correlation matrix over trailing `corr_win` daily returns.
    When diversification breaks down during deleveraging/crowding unwinds,
    both `mean_pairwise_corr` and `absorption_ratio` spike toward 1.0.
    """
    cols = ['mean_pairwise_corr', 'absorption_ratio', 'absorption_zscore', 'n_active']
    if returns_df is None or returns_df.empty or returns_df.shape[1] < min_assets:
        return pd.DataFrame(columns=cols)

    arr = returns_df.to_numpy(dtype=float)
    n_rows, n_cols = arr.shape
    cw = max(10, int(corr_win))
    zw = max(20, int(z_win))

    mean_corr = np.full(n_rows, np.nan, dtype=float)
    ar = np.full(n_rows, np.nan, dtype=float)
    ar_z = np.full(n_rows, np.nan, dtype=float)
    n_act = np.zeros(n_rows, dtype=int)

    for i in range(cw - 1, n_rows):
        win = arr[i - cw + 1:i + 1, :]
        # Keep columns with >= 80% finite observations and non-zero std
        valid_cols = []
        for c in range(n_cols):
            col_v = win[:, c]
            fin = col_v[np.isfinite(col_v)]
            if len(fin) >= max(10, int(0.8 * cw)) and float(np.std(fin)) > 1e-12:
                valid_cols.append(c)
        k = len(valid_cols)
        n_act[i] = k
        if k < min_assets:
            continue
        sub = win[:, valid_cols]
        # Fill occasional isolated NaN with column mean inside causal window only
        col_means = np.nanmean(sub, axis=0)
        nan_mask = ~np.isfinite(sub)
        if nan_mask.any():
            sub = sub.copy()
            sub[nan_mask] = np.take(col_means, np.where(nan_mask)[1])
        cmat = np.corrcoef(sub, rowvar=False)
        if not np.all(np.isfinite(cmat)):
            continue
        # Off-diagonal mean pairwise correlation
        off_sum = float(np.sum(cmat) - np.trace(cmat))
        mean_corr[i] = off_sum / (k * (k - 1))
        # Top eigenvalue share of standardized variance (= trace = k)
        eigvals = np.linalg.eigvalsh(cmat)
        ar[i] = float(np.max(eigvals) / k)

        # Causal z-score of AR over trailing z_win days
        lo = max(0, i - zw + 1)
        ar_hist = ar[lo:i + 1]
        fin_ar = ar_hist[np.isfinite(ar_hist)]
        if len(fin_ar) >= 30:
            sd = float(np.std(fin_ar, ddof=1))
            if sd > 1e-9:
                ar_z[i] = float((ar[i] - float(np.mean(fin_ar))) / sd)

    return pd.DataFrame(
        {
            'mean_pairwise_corr': mean_corr,
            'absorption_ratio': ar,
            'absorption_zscore': ar_z,
            'n_active': n_act,
        },
        index=returns_df.index,
    )


def _rolling_sharpe(rets: np.ndarray, win: int, trading_days: int = 244) -> np.ndarray:
    n = len(rets)
    out = np.full(n, np.nan, dtype=float)
    if n < win or win < 20:
        return out
    csum = np.concatenate([[0.0], np.cumsum(rets)])
    csum2 = np.concatenate([[0.0], np.cumsum(rets * rets)])
    w_sum = csum[win:] - csum[:-win]
    w_sum2 = csum2[win:] - csum2[:-win]
    mean = w_sum / win
    var = np.maximum(0.0, (w_sum2 - (w_sum * w_sum) / win) / max(1, win - 1))
    std = np.sqrt(var)
    scale = math.sqrt(float(trading_days))
    with np.errstate(divide='ignore', invalid='ignore'):
        vals = np.where(std > 1e-12, (mean / std) * scale, np.nan)
    out[win - 1:] = vals
    return out


def _ols_slope_per_year(series: np.ndarray, trading_days: int = 244) -> float | None:
    idx = np.where(np.isfinite(series))[0]
    if len(idx) < 60:
        return None
    x = idx.astype(float) / float(trading_days)
    y = series[idx].astype(float)
    xm = float(np.mean(x))
    ym = float(np.mean(y))
    denom = float(np.sum((x - xm) ** 2))
    if denom <= 1e-12:
        return None
    return float(np.sum((x - xm) * (y - ym)) / denom)


def _page_hinkley_downward(rets: np.ndarray, trading_days: int = 244) -> tuple[float, bool]:
    """One-sided Page-Hinkley / CUSUM detector for downward mean-return regime break.

    Calibrates baseline mean & std on the first 50% of history (min 244d), then tracks
    cumulative standardized shortfall relative to (mu_0 - 0.25*sigma_0) on the second half.
    """
    n = len(rets)
    if n < trading_days * 2:
        return 0.0, False
    split = max(trading_days, n // 2)
    base = rets[:split]
    mu0 = float(np.mean(base))
    sd0 = float(np.std(base, ddof=1))
    if sd0 <= 1e-12:
        return 0.0, False

    # Standardized downward CUSUM on post-baseline half
    # Allowance k = 0.05 sigma/day (~0.78 Sharpe cushion); alarm h = 18.0 sigma-days
    k_allow = 0.05
    h_thresh = 18.0
    cusum = 0.0
    max_cusum = 0.0
    for r in rets[split:]:
        z_drop = (mu0 - float(r)) / sd0 - k_allow
        cusum = max(0.0, cusum + z_drop)
        if cusum > max_cusum:
            max_cusum = cusum
    # Alert only if current tail CUSUM is elevated (active decay, not recovered old dip)
    return round(float(cusum), 2), bool(cusum >= h_thresh)


def analyze_strategy_decay(
    daily_returns: Mapping[str, float] | pd.Series,
    ref_max_dd_pct: float | None = None,
    trading_days: int = 244,
    corr_warning: float | None = None,
) -> dict[str, Any]:
    """Evaluate factor/strategy validity, rolling Sharpe decay slope, CUSUM drift & traffic light."""
    if isinstance(daily_returns, pd.Series):
        ser = daily_returns.dropna().sort_index()
        dates = [str(d)[:10] for d in ser.index]
        rets = ser.to_numpy(dtype=float)
    else:
        items = sorted((str(k)[:10], float(v)) for k, v in daily_returns.items() if np.isfinite(v))
        dates = [k for k, _ in items]
        rets = np.array([v for _, v in items], dtype=float)

    n = len(rets)
    if n < 30:
        return {
            'n_days': n,
            'traffic_light': '⚪ INSUFFICIENT_DATA',
            'reasons': [f'样本不足（仅 {n} 交易日）'],
        }

    # Equity curve & drawdown
    nav = np.cumprod(1.0 + rets)
    peaks = np.maximum.accumulate(nav)
    dd_arr = (nav / peaks - 1.0) * 100.0
    full_max_dd = float(np.min(dd_arr))
    cur_dd = float(dd_arr[-1])
    # Current underwater duration in trading days
    uw_days = 0
    for d_val in reversed(dd_arr):
        if d_val < -1e-6:
            uw_days += 1
        else:
            break

    sd_full = float(np.std(rets, ddof=1))
    full_sharpe = float((np.mean(rets) / sd_full) * math.sqrt(trading_days)) if sd_full > 1e-12 else 0.0

    r1y = _rolling_sharpe(rets, trading_days, trading_days)
    r2y = _rolling_sharpe(rets, trading_days * 2, trading_days)
    r3y = _rolling_sharpe(rets, trading_days * 3, trading_days)

    def _last_finite(a: np.ndarray) -> float | None:
        fin = a[np.isfinite(a)]
        return round(float(fin[-1]), 3) if len(fin) else None

    def _min_finite(a: np.ndarray) -> float | None:
        fin = a[np.isfinite(a)]
        return round(float(np.min(fin)), 3) if len(fin) else None

    s1_last = _last_finite(r1y)
    s2_last = _last_finite(r2y)
    s3_last = _last_finite(r3y)

    # Prefer 2Y rolling Sharpe slope for stability (fallback to 1Y if < 3 years of data)
    slope_2y = _ols_slope_per_year(r2y, trading_days)
    slope_1y = _ols_slope_per_year(r1y, trading_days)
    decay_slope = slope_2y if slope_2y is not None else slope_1y
    cusum_val, cusum_alert = _page_hinkley_downward(rets, trading_days)

    ref_dd = float(ref_max_dd_pct) if ref_max_dd_pct is not None else full_max_dd
    dd_ratio = round(abs(cur_dd) / max(0.5, abs(ref_dd)), 2) if ref_dd < 0 else 0.0

    # Personal-fund Traffic Light Governance
    red_reasons: list[str] = []
    yellow_reasons: list[str] = []

    if ref_dd < -1.0 and abs(cur_dd) >= abs(ref_dd) * 2.0:
        red_reasons.append(f'当前回撤 {cur_dd:.2f}% 突破历史参考 MaxDD ({ref_dd:.2f}%) 的 2.0x 红线')
    elif ref_dd < -1.0 and abs(cur_dd) >= abs(ref_dd) * 1.5:
        yellow_reasons.append(f'当前回撤 {cur_dd:.2f}% 突破历史参考 MaxDD ({ref_dd:.2f}%) 的 1.5x 黄线')

    if s1_last is not None and s2_last is not None and s1_last < -0.25 and s2_last < 0.20:
        red_reasons.append(f'1Y 滚动 Sharpe ({s1_last:.2f}) 与 2Y 滚动 Sharpe ({s2_last:.2f}) 双双失速')
    elif s1_last is not None and s1_last < 0.30:
        yellow_reasons.append(f'1Y 滚动 Sharpe 降至 {s1_last:.2f} (< 0.30 黄灯阈值)')

    if cusum_alert and (s1_last is not None and s1_last < 0.20):
        red_reasons.append(f'CUSUM 下行漂移警报 ({cusum_val:.1f}) 且近 1 年夏普疲软 ({s1_last:.2f})')
    elif cusum_alert:
        yellow_reasons.append(f'CUSUM 检测到收益均值下行漂移 ({cusum_val:.1f})')

    if decay_slope is not None and decay_slope < -0.35:
        yellow_reasons.append(f'滚动 Sharpe 衰减斜率 {decay_slope:+.2f}/年 (< -0.35/年)')

    if corr_warning is not None and corr_warning > 0.55:
        yellow_reasons.append(f'跨腿 120 日相关性飙升至 {corr_warning:.2f} (> 0.55 分散失效警告)')

    if red_reasons:
        light = '🔴 RED'
        reasons = red_reasons + yellow_reasons
    elif yellow_reasons:
        light = '🟡 YELLOW'
        reasons = yellow_reasons
    else:
        light = '🟢 GREEN'
        reasons = ['滚动夏普、回撤边界与漂移检验全部健康']

    return {
        'n_days': n,
        'start_date': dates[0],
        'end_date': dates[-1],
        'full_sharpe': round(full_sharpe, 3),
        'full_max_dd_pct': round(full_max_dd, 2),
        'current_dd_pct': round(cur_dd, 2),
        'current_uw_days': uw_days,
        'dd_headroom_ratio': dd_ratio,
        'rolling_1y_sharpe': s1_last,
        'rolling_1y_sharpe_min': _min_finite(r1y),
        'rolling_2y_sharpe': s2_last,
        'rolling_3y_sharpe': s3_last,
        'decay_slope_per_yr': round(decay_slope, 3) if decay_slope is not None else None,
        'cusum_downward': cusum_val,
        'cusum_alert': cusum_alert,
        'traffic_light': light,
        'reasons': reasons,
    }


def compute_prior_cusum(
    rets, prior_daily_mean, prior_daily_vol, min_days=60, k_allow=0.05, h_thresh=18.0,
) -> dict[str, Any]:
    """Causal short-sample CUSUM using an externally frozen strategy prior.

    The legacy detector is untouched; >=488 observations use its self-calibration.
    This is a market diagnostic, never an operational-health verdict.
    """
    arr = np.asarray(rets, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < max(60, int(min_days)):
        return dict(available=False, cusum_downward=None, cusum_alert=False, mode='insufficient_sample')
    if len(arr) >= 488:
        value, alert = _page_hinkley_downward(arr)
        return dict(available=True, cusum_downward=value, cusum_alert=alert, mode='self_calibrated')
    if not np.isfinite(prior_daily_mean) or not np.isfinite(prior_daily_vol) or prior_daily_vol <= 0:
        return dict(available=False, cusum_downward=None, cusum_alert=False, mode='invalid_prior')
    value = 0.0
    for ret in arr:
        value = max(0.0, value + (prior_daily_mean - float(ret)) / prior_daily_vol - k_allow)
    return dict(available=True, cusum_downward=round(value, 2), cusum_alert=bool(value >= h_thresh), mode='prior')


def compute_realized_volatility(rets, window=60, trading_days=244) -> float | None:
    """Trailing realized annual volatility in percentage points; no partial window."""
    arr = np.asarray(rets, dtype=float)[-window:]
    if len(arr) < window or not np.isfinite(arr).all():
        return None
    return float(np.std(arr, ddof=1) * math.sqrt(trading_days) * 100.0)


def compute_diversification_ratio(
    returns_df: pd.DataFrame, weights: Mapping[str, float], window=60, hist_win=252,
) -> dict[str, Any]:
    """DR and trailing empirical percentile at fixed *current* noncash weights.

    Each historical observation uses only its own trailing window. No filling or
    dropping whole dates across gaps: incomplete windows remain unavailable.
    Caller must truncate the input to its settlement date.
    """
    out = dict(diversification_ratio=None, dr_percentile=None)
    codes = [c for c, w in weights.items() if np.isfinite(w) and w > 0]
    if not codes or any(c not in returns_df for c in codes):
        return out
    frame = returns_df[codes].astype(float).replace([np.inf, -np.inf], np.nan).sort_index()
    w = np.array([weights[c] for c in codes], dtype=float)
    w /= w.sum()
    values = []
    current = None
    for end in range(max(window, len(frame) - hist_win + 1), len(frame) + 1):
        mat = frame.iloc[end-window:end].to_numpy()
        dr = None
        if len(mat) == window and np.isfinite(mat).all():
            marginal = np.std(mat, axis=0, ddof=1)
            port_sd = float(np.std(mat @ w, ddof=1))
            if port_sd > 1e-12:
                dr = float(np.dot(w, marginal) / port_sd)
                values.append(dr)
        if end == len(frame):
            current = dr
    if current is not None:
        out['diversification_ratio'] = current
        # A percentile needs a distribution, not one or two observations.
        if len(values) >= 60:
            out['dr_percentile'] = float(np.mean(np.array(values) <= current) * 100.0)
    return out


def compute_volume_multiples(money_df: pd.DataFrame, short_win=20, hist_win=252) -> dict[str, float | None]:
    """Own turnover mean(20d)/median(252d), independent of any reference basket."""
    out = {}
    for code in money_df:
        tail = money_df[code].astype(float).iloc[-hist_win:]
        valid = np.isfinite(tail) & (tail >= 0)
        median = float(tail.median()) if len(tail) == hist_win and valid.all() else 0.0
        out[str(code)] = float(tail.iloc[-short_win:].mean() / median) if median > 0 else None
    return out


def compute_premium_exposure(nav_df: pd.DataFrame, weights: Mapping[str, float], as_of, max_age_days=10) -> dict[str, Any]:
    """Latest finite point-in-time premium per held ETF, aged from settlement date."""
    out = dict(weighted_premium_pct=None, max_premium_pct=None, max_premium_code=None, premium_coverage_pct=0.0)
    if nav_df.empty or not {'time', 'code', 'premium_rate_pct'}.issubset(nav_df.columns):
        return out
    cutoff = pd.Timestamp(as_of).normalize()
    frame = nav_df.copy()
    frame['_date'] = pd.to_datetime(frame['time'], errors='coerce').dt.normalize()
    frame = frame[(frame['_date'] <= cutoff) & (frame['_date'] >= cutoff - pd.Timedelta(days=max_age_days))]
    frame = frame.sort_values('_date').drop_duplicates('code', keep='last')
    premiums = {}
    for row in frame.to_dict('records'):
        code = str(row['code'])
        val = pd.to_numeric(row['premium_rate_pct'], errors='coerce')
        if weights.get(code, 0) > 0 and np.isfinite(val):
            premiums[code] = float(val)
    if premiums:
        denom = sum(weights[c] for c in premiums)
        total_weight = sum(w for w in weights.values() if np.isfinite(w) and w > 0)
        out['premium_coverage_pct'] = 100 * denom / total_weight if total_weight > 0 else 0.0
        out['weighted_premium_pct'] = sum(weights[c] * v for c, v in premiums.items()) / denom
        code = max(premiums, key=premiums.get)
        out.update(max_premium_code=code, max_premium_pct=premiums[code])
    return out
