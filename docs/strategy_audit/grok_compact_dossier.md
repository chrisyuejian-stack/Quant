# 省流量单轮红队盲审压缩档案（Grok Compact Dossier）

> **省额度铁律**：本文件已由脚本从源码、`spec.json` 与 `origin/runner-results` 逐字抽取核心代码段（含精确行号）与真值指标。请**仅凭本文件在 1 轮内直接输出完整红队盲审报告**，**严禁调用工具通读全仓库或跑命令行/pytest**（省 90%+ 额度）。
> 背景：仓库累计已跑 **358 项** 回测实验（存在多重检验背景）；研究窗口严格 `<= 2025-12-31`。

## 1. 六大优势模型机械指标与参数规模一览（`origin/runner-results` 真值）
| 模型 | 源码 | spec参数数 | 源码缺失键 | 年化 | MaxDD (日期) | Calmar | Sharpe(0) | 成交 / 费用 | 逐年收益 |
|---|---|---:|---|---:|---|---:|---:|---|---|
| **TriLeg_V1.1 (live, w11_e4)** | `track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py` | 24 | `[]` | 8.93% | -4.15% (`2018-02-09`) | 2.154 | 2.178 | 1349笔 / ¥1681 | 2017:+11.6% 2018:+1.8% 2019:+8.3% 2020:+12.8% 2021:+7.2% 2022:+0.3% 2023:+7.5% 2024:+15.7% 2025:+15.8% |
| **w14_e8 (Track E v13)** | `track2_research/factory/track_e_trileg_portfolio_v13.py` | 43 | `[]` | 10.14% | -4.56% (`2018-02-09`) | 2.225 | 2.118 | 1460笔 / ¥1985 | 2017:+11.6% 2018:+2.5% 2019:+9.0% 2020:+15.0% 2021:+7.7% 2022:+0.9% 2023:+8.0% 2024:+19.2% 2025:+18.4% |
| **w16_e10 (Track E v15)** | `track2_research/factory/track_e_trileg_portfolio_v15.py` | 49 | `[]` | 9.96% | -4.58% (`2018-02-09`) | 2.173 | 2.12 | 1547笔 / ¥2159 | 2017:+11.3% 2018:+2.5% 2019:+8.8% 2020:+14.9% 2021:+7.9% 2022:+0.7% 2023:+8.3% 2024:+19.3% 2025:+16.9% |
| **w16_d9 (Track D v16)** | `track2_research/factory/track_d_core_next_v16.py` | 23 | `[]` | 7.78% | -2.87% (`2016-12-15`) | 2.707 | 2.242 | 452笔 / ¥859 | 2015:+6.8% 2016:+9.5% 2017:+5.9% 2018:+4.2% 2019:+10.3% 2020:+11.7% 2021:+6.3% 2022:+1.2% 2023:+5.2% 2024:+16.2% 2025:+8.8% |
| **w16_c1 (Track C v15)** | `track2_research/factory/track_c_sector_etf_v15.py` | 24 | `[]` | 12.65% | -10.2% (`2022-12-26`) | 1.241 | 1.502 | 849笔 / ¥4795 | 2017:+15.3% 2018:+1.0% 2019:+11.5% 2020:+26.0% 2021:+5.7% 2022:-6.5% 2023:+9.8% 2024:+32.8% 2025:+23.2% |
| **w08_a1 (Track A v8)** | `track2_research/factory/track_a_tsmom_cta_v8.py` | 13 | `[]` | 6.06% | -2.76% (`2018-02-09`) | 2.197 | 1.954 | 488笔 / ¥2461 | 2015:+4.2% 2016:+2.8% 2017:+7.6% 2018:+3.8% 2019:+5.0% 2020:+9.9% 2021:+10.3% 2022:+3.2% 2023:+4.3% 2024:+4.8% 2025:+10.9% |

### 各模型完整 `params_override`（自由度审计）
- **TriLeg_V1.1 (live, w11_e4)** (`2026-12-08_rf_w11_e4_trileg_d3_a104_c104_35_45_20`, 24 个参数): `{"w_core": 0.35, "w_tsmom": 0.45, "w_sector": 0.2, "core_include_commodity_quad": true, "core_include_credit_quad": true, "core_max_long_bond": 0.3, "core_max_credit_bond": 0.16, "core_max_total_bond": 0.38, "core_corr_guard_mode": "downside_days", "core_corr_exclude_commodities": true, "core_corr_thresh": 0.3, "core_corr_trim": 0.3, "tsmom_universe_mode": "comm11_credit", "tsmom_bond_bucket_mode": "best_bond_single", "tsmom_bond_hurdle_mode": "excess_short_bond", "tsmom_bond_hurdle_win": 60, "tsmom_trend_windows": "24,60,120,240", "tsmom_trend_mode": "dual_speed_agree", "tsmom_concentrate_alpha": 0.5, "tsmom_target_vol": 0.075, "tsmom_select_top_k": 5, "sector_hrp_cov_mode": "lw_ewma20", "sector_breadth_mode": "none", "sector_shield_park_mode": "allweather_dyn_bond"}`
- **w14_e8 (Track E v13)** (`2026-12-09_rf_w14_e8_trileg_d131_a123_c124_35_40_25`, 43 个参数): `{"w_core": 0.35, "w_tsmom": 0.4, "w_sector": 0.25, "core_cov_window": 72, "core_ewma_weight": 0.6, "core_ewma_halflife": 36.0, "core_include_commodity_quad": true, "core_include_credit_quad": true, "core_max_long_bond": 0.29, "core_max_credit_bond": 0.16, "core_max_total_bond": 0.38, "core_excess_reinvest_frac": 0.58, "core_corr_guard_mode": "downside_days", "core_corr_exclude_commodities": true, "core_corr_thresh": 0.27, "core_corr_trim": 0.35, "core_abs_band": 0.06, "core_rel_band": 0.18, "tsmom_universe_mode": "comm11_credit", "tsmom_bond_bucket_mode": "best_bond_single", "tsmom_bond_hurdle_mode": "excess_short_bond", "tsmom_bond_hurdle_win": 48, "tsmom_trend_windows": "24,60,120,240", "tsmom_vol_window": 60, "tsmom_trend_mode": "dual_speed_agree", "tsmom_vol_mode": "downside_ewma30", "tsmom_concentrate_alpha": 0.5, "tsmom_target_vol": 0.075, "tsmom_select_top_k": 5, "tsmom_ortho_cn_tilt": 0.2, "tsmom_max_single_weight": 0.26, "sector_lookback": 60, "sector_lookback2": 120, "sector_abs_ma_window": 72, "sector_fast_exit_ma": 30, "sector_hrp_cov_mode": "lw_downside20", "sector_breadth_mode": "none", "sector_shield_park_mode": "allweather_dyn_bond", "sector_decorr_penalty": 0.2, "sector_vol_cap": 0.16, "sector_port_vol_cap": 0.08, "sector_mkt_ma_window": 120, "sector_mkt_bear_cap": 0.5}`
- **w16_e10 (Track E v15)** (`2026-12-09_rf_w16_e10_trileg_w14e8_sector_crowding`, 49 个参数): `{"w_core": 0.35, "w_tsmom": 0.4, "w_sector": 0.25, "core_cov_window": 72, "core_ewma_weight": 0.6, "core_ewma_halflife": 36.0, "core_include_commodity_quad": true, "core_include_credit_quad": true, "core_max_long_bond": 0.29, "core_max_credit_bond": 0.16, "core_max_total_bond": 0.38, "core_excess_reinvest_frac": 0.58, "core_corr_guard_mode": "downside_days", "core_corr_exclude_commodities": true, "core_corr_thresh": 0.27, "core_corr_trim": 0.35, "core_abs_band": 0.06, "core_rel_band": 0.18, "tsmom_universe_mode": "comm11_credit", "tsmom_bond_bucket_mode": "best_bond_single", "tsmom_bond_hurdle_mode": "excess_short_bond", "tsmom_bond_hurdle_win": 48, "tsmom_trend_windows": "24,60,120,240", "tsmom_vol_window": 60, "tsmom_trend_mode": "dual_speed_agree", "tsmom_vol_mode": "downside_ewma30", "tsmom_concentrate_alpha": 0.5, "tsmom_target_vol": 0.075, "tsmom_select_top_k": 5, "tsmom_ortho_cn_tilt": 0.2, "tsmom_max_single_weight": 0.26, "sector_lookback": 60, "sector_lookback2": 120, "sector_abs_ma_window": 72, "sector_fast_exit_ma": 30, "sector_hrp_cov_mode": "lw_downside20", "sector_breadth_mode": "none", "sector_shield_park_mode": "allweather_dyn_bond", "sector_decorr_penalty": 0.2, "sector_vol_cap": 0.16, "sector_port_vol_cap": 0.08, "sector_mkt_ma_window": 120, "sector_mkt_bear_cap": 0.5, "core_alloc_mode": "hrp", "core_bond_bear_mode": "none", "sector_vol_shock_mode": "none", "sector_crowding_mode": "turnover_taper", "leg_tilt_mode": "none", "leg_absorption_guard": false}`
- **w16_d9 (Track D v16)** (`2026-12-09_rf_w16_d9_core_or_ar_soft_guard`, 23 个参数): `{"cov_window": 86, "ewma_weight": 0.6, "ewma_halflife": 36.0, "core_alloc_mode": "hrp_cvar_tilt", "cvar_tilt_alpha": 0.45, "equity_only_corr_guard": true, "corr_guard_mode": "downside_or_ar_soft", "corr_exclude_commodities": true, "corr_spike_thresh": 0.27, "corr_trim_frac": 0.35, "max_long_bond_weight": 0.29, "max_credit_bond_weight": 0.16, "max_total_bond_weight": 0.38, "excess_reinvest_frac": 0.58, "bond_bear_mode": "none", "abs_band": 0.06, "rel_band": 0.18, "include_commodity_quad": true, "include_credit_quad": true, "include_global_polar_quad": false, "include_cb_quad": false, "include_reit_quad": false, "include_em_energy_quad": false}`
- **w16_c1 (Track C v15)** (`2026-12-09_rf_w16_c1_w15c8_crowdingpctthres85p0`, 24 个参数): `{"pool_mode": "base19", "rot_mode": "decorr_excess_sharpe", "alloc_mode": "hrp", "hrp_cov_mode": "lw_downside20", "vol_shock_mode": "downside_vol_ratio", "vol_shock_thresh": 1.2, "vol_shock_floor": 0.45, "breadth_mode": "none", "shield_park_mode": "allweather_dyn_bond", "decorr_penalty": 0.2, "lookback_win": 60, "lookback_win2": 120, "abs_ma_window": 72, "fast_exit_ma": 30, "top_k": 3, "vol_scale_target": 0.16, "port_vol_cap": 0.08, "cov_mode": "ewma20", "mkt_ma_window": 120, "mkt_bear_cap": 0.5, "rebal_band": 0.04, "crowding_mode": "turnover_taper", "absorption_guard": false, "crowding_pct_thresh": 85.0}`
- **w08_a1 (Track A v8)** (`2026-12-08_rf_w08_a1_credit_expand_plat_lo_cost2x`, 13 个参数): `{"universe_mode": "comm11_credit", "bond_bucket_mode": "multi_bucket", "trend_windows": "40,80,160", "vol_mode": "ewma30", "trend_mode": "continuous_z", "risk_mode": "erc_ortho", "select_top_k": 4, "ortho_cn_tilt": 0.3, "concentrate_alpha": 0.35, "target_vol_ann": 0.05, "max_single_weight": 0.22, "rebal_band": 0.02, "cost_stress_mult": 2.0}`

## 2. 关键源码逐字摘录（精确行号，专供排查未来函数 / 逻辑 Bug / 实盘陷阱）
### 2.1 共用因果拥挤度与吸收率：`engine/crowding_monitor.py` (L23-L143)
```python
  23: def compute_turnover_crowding_pct(
  24:     money_df: pd.DataFrame,
  25:     short_win: int = 20,
  26:     hist_win: int = 504,
  27:     min_periods: int = 120,
  28: ) -> pd.DataFrame:
  29:     """Compute strictly causal turnover-share crowding percentile (0..100) per asset.
  30: 
  31:     At date t, uses ONLY information <= t:
  32:       1. Smooth each asset's daily dollar turnover with a trailing `short_win`-day mean.
  33:       2. Divide by cross-sectional sum across all active assets on day t -> turnover share.
  34:       3. Rank today's share within its own trailing `hist_win`-day history -> [0, 100].
  35:          Values >= 90 indicate top-decile crowding / liquidity overheat.
  36:     """
  37:     if money_df is None or money_df.empty:
  38:         return pd.DataFrame()
  39:     clean = money_df.astype(float).clip(lower=0.0)
  40:     smooth = clean.rolling(window=max(1, int(short_win)), min_periods=1).mean()
  41:     total = smooth.sum(axis=1).replace(0.0, np.nan)
  42:     share = smooth.div(total, axis=0)
  43: 
  44:     n_rows, n_cols = share.shape
  45:     arr = share.to_numpy(dtype=float)
  46:     out = np.full((n_rows, n_cols), np.nan, dtype=float)
  47:     hw = max(2, int(hist_win))
  48:     mp = max(2, min(int(min_periods), hw))
  49: 
  50:     for col in range(n_cols):
  51:         s = arr[:, col]
  52:         for i in range(mp - 1, n_rows):
  53:             cur = s[i]
  54:             if not np.isfinite(cur):
  55:                 continue
  56:             lo = max(0, i - hw + 1)
  57:             win = s[lo:i + 1]
  58:             valid = win[np.isfinite(win)]
  59:             if len(valid) < mp:
  60:                 continue
  61:             # Strictly causal empirical CDF percentile (<= cur)
  62:             out[i, col] = float(np.mean(valid <= cur) * 100.0)
  63: 
  64:     return pd.DataFrame(out, index=share.index, columns=share.columns)
  65: 
  66: 
  67: def compute_cross_asset_absorption(
  68:     returns_df: pd.DataFrame,
  69:     corr_win: int = 60,
  70:     z_win: int = 252,
  71:     min_assets: int = 2,
  72: ) -> pd.DataFrame:
  73:     """Compute strictly causal rolling mean pairwise correlation & Absorption Ratio.
  74: 
  75:     Based on Kritzman, Li, Page & Rigobon (2011) Absorption Ratio:
  76:       AR(t) = lambda_max(Corr_t) / N_active
  77:     where Corr_t is the correlation matrix over trailing `corr_win` daily returns.
  78:     When diversification breaks down during deleveraging/crowding unwinds,
  79:     both `mean_pairwise_corr` and `absorption_ratio` spike toward 1.0.
  80:     """
  81:     cols = ['mean_pairwise_corr', 'absorption_ratio', 'absorption_zscore', 'n_active']
  82:     if returns_df is None or returns_df.empty or returns_df.shape[1] < min_assets:
  83:         return pd.DataFrame(columns=cols)
  84: 
  85:     arr = returns_df.to_numpy(dtype=float)
  86:     n_rows, n_cols = arr.shape
  87:     cw = max(10, int(corr_win))
  88:     zw = max(20, int(z_win))
  89: 
  90:     mean_corr = np.full(n_rows, np.nan, dtype=float)
  91:     ar = np.full(n_rows, np.nan, dtype=float)
  92:     ar_z = np.full(n_rows, np.nan, dtype=float)
  93:     n_act = np.zeros(n_rows, dtype=int)
  94: 
  95:     for i in range(cw - 1, n_rows):
  96:         win = arr[i - cw + 1:i + 1, :]
  97:         # Keep columns with >= 80% finite observations and non-zero std
  98:         valid_cols = []
  99:         for c in range(n_cols):
 100:             col_v = win[:, c]
 101:             fin = col_v[np.isfinite(col_v)]
 102:             if len(fin) >= max(10, int(0.8 * cw)) and float(np.std(fin)) > 1e-12:
 103:                 valid_cols.append(c)
 104:         k = len(valid_cols)
 105:         n_act[i] = k
 106:         if k < min_assets:
 107:             continue
 108:         sub = win[:, valid_cols]
 109:         # Fill occasional isolated NaN with column mean inside causal window only
 110:         col_means = np.nanmean(sub, axis=0)
 111:         nan_mask = ~np.isfinite(sub)
 112:         if nan_mask.any():
 113:             sub = sub.copy()
 114:             sub[nan_mask] = np.take(col_means, np.where(nan_mask)[1])
 115:         cmat = np.corrcoef(sub, rowvar=False)
 116:         if not np.all(np.isfinite(cmat)):
 117:             continue
 118:         # Off-diagonal mean pairwise correlation
 119:         off_sum = float(np.sum(cmat) - np.trace(cmat))
 120:         mean_corr[i] = off_sum / (k * (k - 1))
 121:         # Top eigenvalue share of standardized variance (= trace = k)
 122:         eigvals = np.linalg.eigvalsh(cmat)
 123:         ar[i] = float(np.max(eigvals) / k)
 124: 
 125:         # Causal z-score of AR over trailing z_win days
 126:         lo = max(0, i - zw + 1)
 127:         ar_hist = ar[lo:i + 1]
 128:         fin_ar = ar_hist[np.isfinite(ar_hist)]
 129:         if len(fin_ar) >= 30:
 130:             sd = float(np.std(fin_ar, ddof=1))
 131:             if sd > 1e-9:
 132:                 ar_z[i] = float((ar[i] - float(np.mean(fin_ar))) / sd)
 133: 
 134:     return pd.DataFrame(
 135:         {
 136:             'mean_pairwise_corr': mean_corr,
 137:             'absorption_ratio': ar,
 138:             'absorption_zscore': ar_z,
 139:             'n_active': n_act,
 140:         },
 141:         index=returns_df.index,
 142:     )
 143: 
```

### 2.2 `w16_d9` 核心（`-2.87% DD / Calmar 2.707`）：`track_d_core_next_v16.py`
```python
 155: def _pick_first_tradable(cur, candidates):
 156:     for c in candidates:
 157:         if _is_tradable(cur, c):
 158:             return c, float(cur[c].last_price)
 159:     return None, 0.0
 160: 
 161: 
 162: def _get_t2_premium_map(context, codes):
 163:     out = {}
 164:     for c in codes:
 165:         if c not in PREMIUM_GUARD_CODES:
 166:             continue
 167:         is_tz = c.startswith(CROSS_TZ_QDII_PREFIXES)
 168:         try:
 169:             df = get_extras('premium_rate', [c], end_date=context.previous_date, count=3 if is_tz else 1, df=True)
 170:             if df is not None and not df.empty and c in df.columns:
 171:                 ser = df[c].dropna()
 172:                 if is_tz and len(ser) >= 2:
 173:                     out[c] = float(ser.iloc[-2])
 174:                     continue
 175:                 if (not is_tz) and len(ser) >= 1:
 176:                     out[c] = float(ser.iloc[-1])
 177:                     continue
 178:         except Exception:
 179:             pass
 180:         if is_tz:
 181:             try:
 182:                 t2_end = context.previous_date - datetime.timedelta(days=2)
 183:                 nav = get_extras('unit_net_value', [c], end_date=t2_end, count=5, df=True)
 184:                 if nav is not None and not nav.empty and c in nav.columns:
 185:                     sn = nav[c].dropna()
 186:                     if len(sn) > 0:
 187:                         px = get_price(c, end_date=sn.index[-1], count=1, fields=['close'], fq=None)
 188:                         if px is not None and not px.empty:
 189:                             cv = float(px['close'].iloc[-1])
 190:                             nv = float(sn.iloc[-1])
 191:                             if nv > 0 and np.isfinite(cv):
 192:                                 out[c] = (cv / nv - 1.0) * 100.0
 193:             except Exception:
 194:                 pass
 195:     return out
# ...
 254: def _compute_avg_corr(rets_df, mode='downside_days', exclude_commodities=True):
 255:     sub_df = rets_df
 256:     if exclude_commodities:
 257:         keep_cols = [c for c in rets_df.columns if c not in COMMODITY_EXTRA_CODES and c not in CREDIT_BOND_CODES]
 258:         if len(keep_cols) >= 3:
 259:             sub_df = rets_df[keep_cols]
 260:     if str(mode).lower() in ('downside_days', 'downside_or_ar_soft'):
 261:         eq_cols = [c for c in sub_df.columns if c not in DEFENSIVE_KEEP_CODES]
 262:         if eq_cols:
 263:             eq_mean = sub_df[eq_cols].mean(axis=1)
 264:             dn = sub_df.loc[eq_mean < 0.0]
 265:             if len(dn) >= 15:
 266:                 sub_df = dn
 267:     corr_m = sub_df.corr().values
 268:     n_c = corr_m.shape[0]
 269:     if n_c < 3:
 270:         return 0.0
 271:     off_diag = [corr_m[i, j] for i in range(n_c) for j in range(i + 1, n_c) if np.isfinite(corr_m[i, j])]
 272:     return float(np.mean(off_diag)) if off_diag else 0.0
 273: 
 274: 
 275: def _compute_soft_absorption_trim(
 276:     rets_full,
 277:     corr_win=60,
 278:     z_win=252,
 279:     z_thresh=1.35,
 280:     soft_floor=0.74,
 281:     hard_floor=0.85,
 282:     exclude_commodities=True,
 283: ):
 284:     if rets_full is None or rets_full.empty:
 285:         return 0.0, 0.0, 0.0
 286:     sub = rets_full
 287:     if exclude_commodities:
 288:         keep_cols = [c for c in rets_full.columns if c not in COMMODITY_EXTRA_CODES and c not in CREDIT_BOND_CODES]
 289:         if len(keep_cols) >= 3:
 290:             sub = rets_full[keep_cols]
 291:     if sub.shape[1] < 3 or len(sub) < int(corr_win) + 5:
 292:         return 0.0, 0.0, 0.0
 293:     ab = compute_cross_asset_absorption(
 294:         sub.iloc[-(int(z_win) + int(corr_win) + 5):],
 295:         corr_win=int(corr_win),
 296:         z_win=int(z_win),
 297:         min_assets=3,
 298:     )
 299:     if ab is None or ab.empty:
 300:         return 0.0, 0.0, 0.0
 301:     ar_v = ab['absorption_ratio'].iloc[-1]
 302:     z_v = ab['absorption_zscore'].iloc[-1]
 303:     ar_f = float(ar_v) if np.isfinite(ar_v) else 0.0
 304:     z_f = float(z_v) if np.isfinite(z_v) else 0.0
 305:     trim = 0.0
 306:     if np.isfinite(ar_v) and ar_f >= float(soft_floor):
 307:         span = max(0.02, float(hard_floor) - float(soft_floor))
 308:         sev = float(np.clip((ar_f - float(soft_floor)) / span, 0.0, 1.0))
 309:         trim = max(trim, 0.15 + 0.20 * sev)
 310:     if np.isfinite(z_v) and z_f >= float(z_thresh):
 311:         trim = max(trim, 0.25)
 312:     return trim, ar_f, z_f
 313: 
 314: 
# ...
 450:     if len(valid_codes) < 3:
 451:         return
 452: 
 453:     px_df = pd.DataFrame(series_map).dropna()
 454:     rets_full = px_df.pct_change().dropna()
 455:     rets_df = rets_full.iloc[-cov_win:]
 456:     if len(rets_df) < max(30, cov_win // 2):
 457:         return
 458: 
 459:     w_arr, _ = _compute_core_weights_from_rets(
 460:         rets_df,
 461:         ewma_weight=getattr(g, 'ewma_weight', 0.60),
 462:         ewma_halflife=getattr(g, 'ewma_halflife', 36.0),
 463:         alloc_mode=getattr(g, 'core_alloc_mode', 'hrp_cvar_tilt'),
 464:         cvar_tilt_alpha=getattr(g, 'cvar_tilt_alpha', 0.45),
 465:     )
 466:     target_w = {c: float(w) * 0.98 for c, w in zip(rets_df.columns, w_arr) if float(w) > 0}
 467: 
 468:     soft_cap = float(getattr(g, 'qdii_soft_cap', 3.0))
 469:     prem_map = _get_t2_premium_map(context, list(target_w.keys()))
 470:     if prem_map:
 471:         target_w = apply_qdii_premium_guard(
 472:             target_w,
 473:             prem_map,
 474:             soft_cap_pct=soft_cap,
 475:             hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
 476:             fallback_key=bond_fallback or 'CASH',
 477:         )
 478:         target_w.pop('CASH', None)
 479: 
 480:     excl_comm = bool(getattr(g, 'corr_exclude_commodities', True))
 481:     avg_corr = _compute_avg_corr(rets_df, mode=guard_mode, exclude_commodities=excl_comm)
 482:     ar_trim = 0.0
 483:     ar_val = 0.0
 484:     if guard_mode == 'downside_or_ar_soft':
 485:         ar_trim, ar_val, _ = _compute_soft_absorption_trim(
 486:             rets_full,
 487:             corr_win=ar_corr_win,
 488:             z_win=ar_z_win,
 489:             z_thresh=float(getattr(g, 'ar_z_thresh', 1.35)),
 490:             soft_floor=float(getattr(g, 'ar_soft_floor', 0.74)),
 491:             hard_floor=float(getattr(g, 'ar_hard_floor', 0.85)),
 492:             exclude_commodities=excl_comm,
 493:         )
 494: 
 495:     shield_code, shield_px = _pick_first_tradable(cur, SHORT_BOND_SHIELD)
 496:     total_val = float(context.portfolio.total_value)
 497:     if total_val <= 0:
 498:         return
 499: 
 500:     corr_triggered = False
 501:     base_trim = float(getattr(g, 'corr_trim_frac', 0.35)) if avg_corr >= float(getattr(g, 'corr_spike_thresh', 0.27)) else 0.0
 502:     eff_trim = max(base_trim, ar_trim)
 503:     if bool(getattr(g, 'equity_only_corr_guard', True)) and eff_trim > 0.0:
 504:         corr_triggered = True
 505:         freed = 0.0
 506:         for c in list(target_w.keys()):
 507:             if c not in DEFENSIVE_KEEP_CODES:
 508:                 cut = target_w[c] * eff_trim
 509:                 target_w[c] -= cut
 510:                 freed += cut
 511:         if shield_code and freed > 0.0:
 512:             target_w[shield_code] = target_w.get(shield_code, 0.0) + freed
 513: 
 514:     max_rate = float(getattr(g, 'max_long_bond_weight', 0.29))
 515:     max_cred = float(getattr(g, 'max_credit_bond_weight', 0.16))
 516:     max_tot = float(getattr(g, 'max_total_bond_weight', 0.38))
 517:     excess_b = _cap_bond_sleeves(target_w, max_rate=max_rate, max_credit=max_cred, max_total=max_tot)
 518: 
 519:     reinvest_frac = float(getattr(g, 'excess_reinvest_frac', 0.58))
 520:     to_shield_b = _reinvest_bond_excess(
 521:         target_w,
 522:         excess_b,
 523:         reinvest_frac=reinvest_frac,
 524:         prem_map=prem_map,
 525:         soft_cap=soft_cap,
 526:         corr_triggered=corr_triggered,
 527:     )
 528: 
 529:     taper_excess = 0.0
 530:     if str(getattr(g, 'bond_bear_mode', 'none')).lower() == 'confirmed_ma120':
 531:         rate_s = series_map.get('511260.XSHG')
 532:         if rate_s is None and bond_fallback:
 533:             rate_s = series_map.get(bond_fallback)
 534:         if _is_confirmed_bond_bear(
 535:             rate_s,
 536:             switch_ma=switch_ma,
 537:             r60_thresh=float(getattr(g, 'bond_bear_r60_thresh', -0.005)),
 538:         ):
 539:             taper_excess = _cap_bond_sleeves(
 540:                 target_w,
 541:                 max_rate=float(getattr(g, 'bond_bear_rate_cap', 0.16)),
 542:                 max_credit=max_cred,
 543:                 max_total=float(getattr(g, 'bond_bear_total_cap', 0.28)),
 544:             )
 545: 
 546:     to_shield_tot = to_shield_b + taper_excess
 547:     min_sh_val = shield_px * 105.0 if shield_px > 0 else 10500.0
 548:     if shield_code and total_val * to_shield_tot >= min_sh_val:
 549:         target_w[shield_code] = target_w.get(shield_code, 0.0) + to_shield_tot
 550: 
 551:     cash_proxy, proxy_px = _pick_first_tradable(cur, CASH_PROXY_CANDIDATES)
 552:     invested_tot = sum(target_w.values())
 553:     residual_w = max(0.0, 0.98 - invested_tot)
 554:     min_lot_val = proxy_px * 105.0 if proxy_px > 0 else 10500.0
 555:     if cash_proxy and total_val * residual_w >= min_lot_val:
 556:         target_w[cash_proxy] = target_w.get(cash_proxy, 0.0) + residual_w
 557: 
 558:     cur_w = {}
 559:     held_sum = 0.0
 560:     for c in set(list(target_w.keys()) + list(context.portfolio.positions.keys())):
 561:         pos = context.portfolio.positions.get(c)
 562:         cw = (float(pos.value) / total_val) if (pos and pos.total_amount > 0) else 0.0
 563:         cur_w[c] = cw
 564:         held_sum += cw
 565:     cur_w['CASH'] = max(0.0, 1.0 - held_sum)
 566:     target_w['CASH'] = max(0.0, 1.0 - sum(target_w.values()))
 567: 
 568:     banded = apply_no_trade_band(
 569:         cur_w,
 570:         target_w,
 571:         abs_band=float(getattr(g, 'abs_band', 0.06)),
 572:         rel_band=float(getattr(g, 'rel_band', 0.18)),
 573:     )
 574:     final_w = {k: v for k, v in banded.items() if k != 'CASH'}
 575: 
 576:     for held in list(context.portfolio.positions.keys()):
 577:         if final_w.get(held, 0.0) < 0.01 and _is_tradable(cur, held):
 578:             order_target_value(held, 0)
 579: 
 580:     for c, w in sorted(final_w.items(), key=lambda kv: kv[1]):
 581:         cw = cur_w.get(c, 0.0)
 582:         if w < cw - 0.005 and _is_tradable(cur, c):
 583:             order_target_value(c, total_val * w)
 584: 
 585:     for c, w in sorted(final_w.items(), key=lambda kv: kv[1], reverse=True):
 586:         cw = cur_w.get(c, 0.0)
 587:         if w > cw + 0.005 and _is_tradable(cur, c):
 588:             avail = float(context.portfolio.available_cash)
 589:             cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
 590:             want_v = total_val * w * 0.995
 591:             delta = want_v - cur_v
 592:             if delta > 1000.0 and avail > 1000.0:
 593:                 order_target_value(c, cur_v + min(delta, avail * 0.99))
 594: 
 595:     lb_final = sum(final_w.get(c, 0.0) for c in ALL_BOND_CODES)
 596:     sh_final = sum(final_w.get(c, 0.0) for c in SHORT_BOND_SHIELD)
 597:     record(
 598:         long_bond_wt=round(lb_final * 100.0, 2),
 599:         shield_wt=round(sh_final * 100.0, 2),
 600:         avg_corr=round(avg_corr, 3),
 601:         ar_ratio=round(ar_val, 3),
 602:     )
```

### 2.3 现役模拟盘 `TriLeg ETF V1.1`：`trileg_etf_v1.1_jq_standalone.py`
```python
 537: def _get_t2_premium_map(context, codes):
 538:     """
 539:     严格无未来函数溢价率获取：
 540:     1) 优先读取本地引擎已做 T-2 保护的 `get_extras('premium_rate')`；
 541:     2) 在聚宽云端（不支持 `premium_rate` 字段时）自动回退至 `get_extras('unit_net_value')` + 未复权收盘价 `fq=None` 复算，
 542:        跨时区 QDII 强制截断至 `previous_date - 2天`（T-2），境内商品/黄金 ETF 截断至 `previous_date`（T-1）。
 543:     """
 544:     out = {}
 545:     for c in codes:
 546:         if c not in PREMIUM_GUARD_CODES:
 547:             continue
 548:         is_tz = c.startswith(CROSS_TZ_QDII_PREFIXES)
 549:         try:
 550:             df = get_extras('premium_rate', [c], end_date=context.previous_date, count=3 if is_tz else 1, df=True)
 551:             if df is not None and not df.empty and c in df.columns:
 552:                 ser = df[c].dropna()
 553:                 if is_tz and len(ser) >= 2:
 554:                     out[c] = float(ser.iloc[-2])
 555:                     continue
 556:                 if (not is_tz) and len(ser) >= 1:
 557:                     out[c] = float(ser.iloc[-1])
 558:                     continue
 559:         except Exception:
 560:             pass
 561: 
 562:         try:
 563:             nav_end = (context.previous_date - datetime.timedelta(days=2)) if is_tz else context.previous_date
 564:             nav = get_extras('unit_net_value', [c], end_date=nav_end, count=5, df=True)
 565:             if nav is not None and not nav.empty and c in nav.columns:
 566:                 sn = nav[c].dropna()
 567:                 if len(sn) > 0:
 568:                     px = get_price(c, end_date=sn.index[-1], count=1, fields=['close'], fq=None)
 569:                     if px is not None and not px.empty:
 570:                         cv = float(px['close'].iloc[-1])
 571:                         nv = float(sn.iloc[-1])
 572:                         if nv > 0 and np.isfinite(cv):
 573:                             out[c] = (cv / nv - 1.0) * 100.0
 574:         except Exception:
 575:             pass
 576:     return out
 577: 
 578: 
# ...
1254: def _sync_master_portfolio(context, cur):
1255:     w_core = float(getattr(g, 'w_core', 0.35))
1256:     w_tsmom = float(getattr(g, 'w_tsmom', 0.45))
1257:     w_sector = float(getattr(g, 'w_sector', 0.20))
1258:     norm = max(w_core + w_tsmom + w_sector, 1e-9)
1259: 
1260:     combined = {}
1261:     for leg_w, leg_map in (
1262:         (w_core / norm, g.core_targets),
1263:         (w_tsmom / norm, g.tsmom_targets),
1264:         (w_sector / norm, g.sector_targets),
1265:     ):
1266:         if leg_w <= 0 or not leg_map:
1267:             continue
1268:         for c, wt in leg_map.items():
1269:             combined[c] = combined.get(c, 0.0) + leg_w * float(wt)
1270: 
1271:     tot_w = sum(combined.values())
1272:     if tot_w > 0.985:
1273:         sc = 0.985 / tot_w
1274:         combined = {c: v * sc for c, v in combined.items()}
1275: 
1276:     total_val = float(context.portfolio.total_value)
1277:     if total_val <= 0:
1278:         return
1279:     min_diff_etf = max(1000.0, total_val * 0.008)
1280: 
1281:     cur_vals = {
1282:         c: float(pos.value)
1283:         for c, pos in context.portfolio.positions.items()
1284:         if pos.total_amount > 0
1285:     }
1286: 
1287:     used_w = sum(v for k, v in combined.items() if k != CASH_PROXY)
1288:     mmf_w = combined.get(CASH_PROXY, 0.0) + max(0.0, 0.98 - used_w - combined.get(CASH_PROXY, 0.0))
1289:     if _is_tradable(cur, CASH_PROXY):
1290:         mmf_px = float(cur[CASH_PROXY].last_price)
1291:         if total_val * mmf_w >= mmf_px * 102.0:
1292:             combined[CASH_PROXY] = mmf_w
1293:         elif CASH_PROXY in combined:
1294:             del combined[CASH_PROXY]
1295: 
1296:     all_codes = set(cur_vals.keys()) | set(combined.keys())
1297:     sells = []
1298:     buys = []
1299:     for c in all_codes:
1300:         tv = total_val * float(combined.get(c, 0.0))
1301:         cv = cur_vals.get(c, 0.0)
1302:         if tv < 500.0 and cv > 0.0:
1303:             sells.append((c, 0.0, cv))
1304:         elif cv - tv >= min_diff_etf:
1305:             sells.append((c, tv, cv - tv))
1306:         elif tv - cv >= min_diff_etf:
1307:             buys.append((c, tv, tv - cv))
1308: 
1309:     sells.sort(key=lambda x: (0 if x[0] in SHIELD_CANDIDATES else 1, -x[2]))
1310:     for c, tv, _ in sells:
1311:         if not _is_tradable(cur, c):
1312:             continue
1313:         if tv <= 0.0:
1314:             order_target_value(c, 0.0)
1315:             continue
1316:         px = float(cur[c].last_price)
1317:         pos = context.portfolio.positions[c] if c in context.portfolio.positions else None
1318:         cv = float(pos.value) if pos is not None else 0.0
1319:         cur_amt = int(pos.total_amount) if pos is not None else 0
1320:         # 聚宽要求非清仓减仓至少 100 股，过滤百元债券 ETF 不足 1 手的无效委托，保持模拟盘日志 0 ERROR
1321:         if cur_amt >= 100 and (cv - tv) >= px * 100.0:
1322:             order_target_value(c, tv)
1323: 
1324:     buys.sort(key=lambda x: (1 if x[0] == CASH_PROXY else 0, -x[2]))
1325:     for c, tv, _ in buys:
1326:         if not _is_tradable(cur, c):
1327:             continue
1328:         px = float(cur[c].last_price)
1329:         avail = float(context.portfolio.available_cash)
1330:         cv = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
1331:         want = tv * 0.995
1332:         delta = want - cv
1333:         buy_val = min(delta, avail * 0.988)
1334:         # 聚宽要求开仓/加仓至少 100 股（含 0.1% 滑点与万一佣金缓冲），过滤不足 1 手委托
1335:         if delta >= min_diff_etf and avail > 1000.0 and buy_val >= px * 100.15:
1336:             order_target_value(c, cv + buy_val)
1337: 
1338:     lb_wt = sum(combined.get(c, 0.0) for c in LONG_BOND_CODES)
1339:     sh_wt = sum(combined.get(c, 0.0) for c in SHIELD_CANDIDATES)
1340:     record(long_bond_wt=round(lb_wt * 100.0, 2), shield_wt=round(sh_wt * 100.0, 2))
1341: 
1342: 
1343: def on_monthly(context):
1344:     cur = get_current_data()
1345:     _compute_core_targets(context, cur)
1346:     _compute_tsmom_targets(context, cur)
1347:     if not g._sector_inited:
1348:         _compute_sector_targets(context, cur)
1349:     _sync_master_portfolio(context, cur)
1350: 
1351: 
1352: def on_weekly(context):
1353:     g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
1354:     if (g._week_tick - 1) % 2 != 0:
1355:         return
1356:     cur = get_current_data()
1357:     _compute_sector_targets(context, cur)
1358:     if not g._core_inited:
1359:         _compute_core_targets(context, cur)
1360:         _compute_tsmom_targets(context, cur)
1361:     _sync_master_portfolio(context, cur)
1362: 
1363: 
1364: def on_daily_first_init(context):
1365:     """年中/周中任意交易日启动模拟盘时，首日开盘自动建仓；建仓完成后每日 O(1) 空返，不影响月初/双周节奏。"""
1366:     if getattr(g, '_core_inited', False):
1367:         return
1368:     on_monthly(context)
```

### 2.4 Track C `w16_c1`：`track_c_sector_etf_v15.py`
```python
 220: def _calc_vol_shock_mult(mkt_closes, mode='none', thresh=1.20, floor=0.45):
 221:     m = str(mode).lower()
 222:     if m == 'none' or mkt_closes is None or len(mkt_closes) < 122:
 223:         return 1.0
 224:     rets = mkt_closes.pct_change().dropna()
 225:     if len(rets) < 120:
 226:         return 1.0
 227:     v120 = max(float(rets.iloc[-120:].std() * np.sqrt(252.0)), 0.08)
 228:     if m == 'downside_vol_ratio':
 229:         neg20 = np.minimum(rets.iloc[-20:].values, 0.0)
 230:         v20 = float(np.sqrt(2.0 * np.mean(neg20 ** 2) * 252.0))
 231:     else:
 232:         v20 = float(rets.iloc[-20:].std() * np.sqrt(252.0))
 233:     ratio = v20 / v120
 234:     if ratio <= float(thresh):
 235:         return 1.0
 236:     return float(max(float(floor), min(1.0, float(thresh) / ratio)))
 237: 
 238: 
 239: def _calc_sector_excess_score(closes, rets, mkt_ret_lb1, mkt_ret_lb2, lb1, lb2):
 240:     vol1 = max(float(rets.iloc[-lb1:].std() * np.sqrt(252.0)), 0.05)
 241:     ret1 = float(closes.iloc[-1] / closes.iloc[-1 - lb1] - 1.0)
 242:     ex1 = (ret1 - 0.5 * mkt_ret_lb1) / vol1
 243:     if lb2 > 0 and len(closes) > lb2 and closes.iloc[-1 - lb2] > 0:
 244:         vol2 = max(float(rets.iloc[-lb2:].std() * np.sqrt(252.0)), 0.05)
 245:         ret2 = float(closes.iloc[-1] / closes.iloc[-1 - lb2] - 1.0)
 246:         ex2 = (ret2 - 0.5 * mkt_ret_lb2) / vol2
 247:         return 0.5 * (ex1 + ex2)
 248:     return ex1
 249: 
 250: 
 251: def _calc_breadth_mult(n_cands, top_k, breadth_mode='none'):
 252:     if str(breadth_mode).lower() == 'sqrt_slot':
 253:         return float(np.sqrt(min(1.0, max(0, n_cands) / max(1.0, float(top_k)))))
 254:     return 1.0
 255: 
 256: 
 257: def _calc_fast_exit_mult(closes, fast_ma_win=0):
 258:     fw = int(fast_ma_win or 0)
 259:     if fw <= 0 or closes is None or len(closes) < fw:
 260:         return 1.0
 261:     ma_f = float(closes.iloc[-fw:].mean())
 262:     return 0.50 if float(closes.iloc[-1]) < ma_f else 1.0
 263: 
 264: 
 265: def _compute_sector_crowding_flags(money_map, hist_win=252, min_periods=60, pct_thresh=90.0):
 266:     if not money_map or len(money_map) < 2:
 267:         return set()
 268:     mdf = pd.DataFrame(money_map).sort_index()
 269:     mdf = mdf.iloc[-(int(hist_win) + 25):]
 270:     pct_df = compute_turnover_crowding_pct(
 271:         mdf,
 272:         short_win=20,
 273:         hist_win=int(hist_win),
 274:         min_periods=int(min_periods),
 275:     )
 276:     if pct_df is None or pct_df.empty:
 277:         return set()
 278:     last_row = pct_df.iloc[-1]
 279:     return {
 280:         str(c) for c, val in last_row.items()
 281:         if np.isfinite(val) and float(val) >= float(pct_thresh)
 282:     }
 283: 
 284: 
 285: def _compute_sector_absorption_mult(closes_map, corr_win=60, z_win=252, z_thresh=1.60, corr_thresh=0.72, cap_mult=0.75):
 286:     if len(closes_map) < 3:
 287:         return 1.0
 288:     px_df = pd.DataFrame(closes_map).sort_index()
 289:     ret_df = px_df.pct_change().iloc[-(int(z_win) + int(corr_win) + 5):]
 290:     ab_df = compute_cross_asset_absorption(ret_df, corr_win=int(corr_win), z_win=int(z_win), min_assets=3)
 291:     if ab_df is None or ab_df.empty:
 292:         return 1.0
 293:     last_c = ab_df['mean_pairwise_corr'].iloc[-1]
 294:     last_z = ab_df['absorption_zscore'].iloc[-1]
 295:     if (np.isfinite(last_z) and float(last_z) >= float(z_thresh)) and (np.isfinite(last_c) and float(last_c) >= float(corr_thresh)):
 296:         return float(cap_mult)
 297:     return 1.0
 298: 
 299: 
 300: def _resolve_park_allocation(rem, park_mode, treasury_ok, gold_ok, treasury_min_lot_ok, gold_min_lot_ok):
 301:     pmode = str(park_mode).lower()
 302:     t_share = 0.0
 303:     g_share = 0.0
 304:     if rem <= 0.10:
 305:         return 0.0, 0.0, rem
 306:     if pmode == 'treasury_blend':
 307:         if treasury_ok and treasury_min_lot_ok:
 308:             t_share = rem * 0.50
 309:     elif pmode in ('allweather_blend', 'allweather_dyn_bond'):
 310:         if treasury_ok and treasury_min_lot_ok:
 311:             t_share = rem * 0.40
 312:         if gold_ok and gold_min_lot_ok:
 313:             g_share = rem * 0.20
 314:     s_share = max(0.0, rem - t_share - g_share)
 315:     return t_share, g_share, s_share
 316: 
 317: 
# ...
 530:                 if pvol > port_vol_cap:
 531:                     sc = port_vol_cap / pvol
 532:                     target_w = {c: v * sc for c, v in target_w.items()}
 533: 
 534:     tot_r = sum(target_w.values())
 535:     if tot_r > 0.985:
 536:         sc = 0.985 / tot_r
 537:         target_w = {c: v * sc for c, v in target_w.items()}
 538: 
 539:     total_val = float(context.portfolio.total_value)
 540:     if total_val <= 0:
 541:         return
 542: 
 543:     invested = sum(target_w.values())
 544:     rem = max(0.0, 0.985 - invested)
 545:     shield = None
 546:     for sc in SHIELD_CANDIDATES:
 547:         if _is_tradable(cur, sc):
 548:             shield = sc
 549:             break
 550: 
 551:     if rem > 0.01:
 552:         bond_park_code = TREASURY_CODE
 553:         if park_mode == 'allweather_dyn_bond':
 554:             bmap = {}
 555:             for bc in (TREASURY_CODE, LONG30_CODE):
 556:                 if _is_tradable(cur, bc):
 557:                     bdf = attribute_history(bc, 65, '1d', ['close'], skip_paused=True, df=True)
 558:                     if bdf is not None and len(bdf) >= 62:
 559:                         bc_s = bdf['close'].dropna().astype(float)
 560:                         if len(bc_s) >= 62:
 561:                             bmap[bc] = bc_s
 562:             picked_b = _pick_bond_park_from_series(bmap)
 563:             t_ok = picked_b is not None
 564:             if picked_b:
 565:                 bond_park_code = picked_b
 566:         elif park_mode in ('treasury_blend', 'allweather_blend'):
 567:             t_ok = _is_tradable(cur, TREASURY_CODE) and _is_above_ma60(TREASURY_CODE)
 568:         else:
 569:             t_ok = False
 570: 
 571:         g_trad = _is_tradable(cur, GOLD_CODE)
 572:         g_ok = g_trad and _is_above_ma60(GOLD_CODE) if park_mode in ('allweather_blend', 'allweather_dyn_bond') else False
 573:         t_share_frac = 0.40 if park_mode in ('allweather_blend', 'allweather_dyn_bond') else 0.50
 574:         t_lot_ok = _is_tradable(cur, bond_park_code) and (total_val * rem * t_share_frac >= float(cur[bond_park_code].last_price) * 102.0)
 575:         g_lot_ok = g_trad and (total_val * rem * 0.20 >= float(cur[GOLD_CODE].last_price) * 102.0)
 576:         t_share, g_share, s_share = _resolve_park_allocation(rem, park_mode, t_ok, g_ok, t_lot_ok, g_lot_ok)
 577:         if t_share > 0.01:
 578:             target_w[bond_park_code] = target_w.get(bond_park_code, 0.0) + t_share
 579:         if g_share > 0.01:
 580:             target_w[GOLD_CODE] = target_w.get(GOLD_CODE, 0.0) + g_share
 581:         if shield and s_share > 0.01:
 582:             target_w[shield] = target_w.get(shield, 0.0) + s_share
 583: 
 584:     band = float(getattr(g, 'rebal_band', 0.04))
 585:     for c, pos in list(context.portfolio.positions.items()):
 586:         if pos.total_amount <= 0:
 587:             continue
 588:         tw = float(target_w.get(c, 0.0))
 589:         cw = float(pos.value) / total_val
 590:         if tw == 0.0 or (cw - tw) > band:
 591:             if _is_tradable(cur, c):
 592:                 order_target_value(c, tw * total_val)
 593: 
 594:     for c, tw in sorted(target_w.items(), key=lambda kv: kv[1]):
 595:         if not _is_tradable(cur, c):
 596:             continue
 597:         cw = float(context.portfolio.positions[c].value) / total_val if c in context.portfolio.positions else 0.0
 598:         if (tw - cw) > band:
 599:             avail = float(context.portfolio.available_cash)
 600:             cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
 601:             want = tw * total_val * 0.995 - cur_v
 602:             if want > 1000.0 and avail > 1000.0:
 603:                 order_target_value(c, cur_v + min(want, avail * 0.99))
 604: 
 605:     record(
 606:         equity_wt=round(invested * 100.0, 2),
 607:         regime_cap=round(regime_cap * 100.0, 1),
 608:         crowded_n=len(crowded_set),
 609:     )
```

### 2.5 Track E `w16_e10` 下单与合并尾部：`track_e_trileg_portfolio_v15.py`
```python
1535: 
1536: def _sync_master_portfolio(context, cur):
1537:     w_c, w_t, w_s = _compute_dynamic_leg_weights(
1538:         (float(getattr(g, 'w_core', 0.35)), float(getattr(g, 'w_tsmom', 0.40)), float(getattr(g, 'w_sector', 0.25))),
1539:         getattr(g, '_leg_ret_records', []),
1540:         corr_win=int(getattr(g, 'leg_ar_corr_win', 60)),
1541:         mode=getattr(g, 'leg_tilt_mode', 'none'),
1542:         strength=float(getattr(g, 'leg_tilt_strength', 0.35)),
1543:         max_shift=float(getattr(g, 'leg_tilt_max_shift', 0.10)),
1544:     )
1545: 
1546:     combined = {}
1547:     for leg_w, leg_map in (
1548:         (w_c, g.core_targets),
1549:         (w_t, g.tsmom_targets),
1550:         (w_s, g.sector_targets),
1551:     ):
1552:         if leg_w <= 0 or not leg_map:
1553:             continue
1554:         for c, wt in leg_map.items():
1555:             combined[c] = combined.get(c, 0.0) + leg_w * float(wt)
1556: 
1557:     combined, leg_c, leg_ar = _apply_cross_leg_absorption_guard(combined, cur)
1558: 
1559:     tot_w = sum(combined.values())
1560:     if tot_w > 0.985:
1561:         sc = 0.985 / tot_w
1562:         combined = {c: v * sc for c, v in combined.items()}
1563: 
1564:     total_val = float(context.portfolio.total_value)
1565:     if total_val <= 0:
1566:         return
1567:     min_diff_etf = max(1000.0, total_val * 0.008)
1568: 
1569:     cur_vals = {
1570:         c: float(pos.value)
1571:         for c, pos in context.portfolio.positions.items()
1572:         if pos.total_amount > 0
1573:     }
1574: 
1575:     used_w = sum(v for k, v in combined.items() if k != CASH_PROXY)
1576:     mmf_w = combined.get(CASH_PROXY, 0.0) + max(0.0, 0.98 - used_w - combined.get(CASH_PROXY, 0.0))
1577:     if _is_tradable(cur, CASH_PROXY):
1578:         mmf_px = float(cur[CASH_PROXY].last_price)
1579:         if total_val * mmf_w >= mmf_px * 102.0:
1580:             combined[CASH_PROXY] = mmf_w
1581:         elif CASH_PROXY in combined:
1582:             del combined[CASH_PROXY]
1583: 
1584:     all_codes = set(cur_vals.keys()) | set(combined.keys())
1585:     sells = []
1586:     buys = []
1587:     for c in all_codes:
1588:         tv = total_val * float(combined.get(c, 0.0))
1589:         cv = cur_vals.get(c, 0.0)
1590:         if tv < 500.0 and cv > 0.0:
1591:             sells.append((c, 0.0, cv))
1592:         elif cv - tv >= min_diff_etf:
1593:             sells.append((c, tv, cv - tv))
1594:         elif tv - cv >= min_diff_etf:
1595:             buys.append((c, tv, tv - cv))
1596: 
1597:     sells.sort(key=lambda x: (0 if x[0] in SHIELD_CANDIDATES else 1, -x[2]))
1598:     for c, tv, _ in sells:
1599:         if _is_tradable(cur, c):
1600:             order_target_value(c, tv)
1601: 
1602:     buys.sort(key=lambda x: (1 if x[0] == CASH_PROXY else 0, -x[2]))
1603:     for c, tv, _ in buys:
1604:         if not _is_tradable(cur, c):
1605:             continue
1606:         avail = float(context.portfolio.available_cash)
1607:         cv = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
1608:         want = tv * 0.995
1609:         delta = want - cv
1610:         if delta >= min_diff_etf and avail > 1000.0:
1611:             order_target_value(c, cv + min(delta, avail * 0.988))
1612: 
1613:     lb_wt = sum(combined.get(c, 0.0) for c in LONG_BOND_CODES)
1614:     sh_wt = sum(combined.get(c, 0.0) for c in SHIELD_CANDIDATES)
1615:     record(
1616:         long_bond_wt=round(lb_wt * 100.0, 2),
1617:         shield_wt=round(sh_wt * 100.0, 2),
1618:         leg_corr=round(leg_c, 3),
1619:         leg_ar=round(leg_ar, 3),
1620:     )
1621: 
1622: 
1623: def on_monthly(context):
1624:     cur = get_current_data()
1625:     _update_realized_leg_history(context)
1626:     _compute_core_targets(context, cur)
1627:     _compute_tsmom_targets(context, cur)
1628:     if not g._sector_inited:
1629:         _compute_sector_targets(context, cur)
1630:     _sync_master_portfolio(context, cur)
1631: 
1632: 
1633: def on_weekly(context):
1634:     g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
1635:     if (g._week_tick - 1) % 2 != 0:
1636:         return
1637:     cur = get_current_data()
1638:     _update_realized_leg_history(context)
1639:     _compute_sector_targets(context, cur)
1640:     if not g._core_inited:
1641:         _compute_core_targets(context, cur)
1642:         _compute_tsmom_targets(context, cur)
1643:     _sync_master_portfolio(context, cur)
```

