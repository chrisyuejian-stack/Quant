# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track E: 全 ETF 三腿正交母组合耦合 v13（w13_e5全套压测闭环 / w13_e4双翼高原2x / 全Wave13冠军耦合 w13_d1+w12_a3+w12_c4 冲+10.1% & Shp(4%)>=1.26）
=========================================================================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 13 在 Track E 取得两大重要成果：
    1. **`w12_e4`** 已全数通关 `±20%+2x`（`w13_e1`: `9/9 正年, -4.27% DD, Sharpe 1.966`；`w13_e2`: `+9.18% CAGR, -4.88% DD`）、`10万` 小资金（`w13_e3`: `+9.45% / -4.42% / Sharpe 2.058`）与 `2018-01-02` 起点敏感度（`w13_e6`: `+8.80% / -4.76%`）；
    2. 全 Wave 12 冠军耦合 **`w13_e4`**（`35/45/20`: `+9.70% / -4.49% / Calmar 2.158 / 9/9 正年`, `2022 +0.7%`, `uw 147d`）与 **`w13_e5`**（`30/45/25`: 成为全库首个突破 **`+10.01% CAGR`** 同时保持 **`-4.63% MaxDD / Calmar 2.163 / Sharpe(0) 2.053 / Sharpe(4%) 1.216 / 9/9 全正年`** 的 0 个股全 ETF 母组合）双双进入 `PLATEAU_PENDING`；
    3. 同时 Wave 13 Track D 证实 **`w13_d1`**（`w12_d2` `1x` 净费基准：`cov=72, ewma=0.60, hl=36, max_bond=0.29/0.16/0.38, reinvest=0.58, thresh=0.27, band=0.06/0.18`）全面超越旧 Core 腿 `w11_d1`（9 年 `+8.29% / Sharpe 2.092 / Sharpe(4%) 1.071` vs `+7.90% / 1.934 / 0.947`）。
  R2 `2,185` 日共同样本模拟证实，将三腿母组合的 Core 腿进一步升级至 **`w13_d1`** 后：
    - `35% w13_d1 + 45% w12_a3 + 20% w12_c4` 理论可达 **`+9.91% CAGR / -4.57% DD / Calmar 2.168 / Sharpe(0) 2.126 / Sharpe(4%) 1.253 / 9/9 正年 (2018 +2.35%, 2022 +1.77%)`**；
    - `35% w13_d1 + 40% w12_a3 + 25% w12_c4` 理论可达 **`+10.09% CAGR / -4.67% DD / Calmar 2.163 / Sharpe(0) 2.118 / Sharpe(4%) 1.263 / 9/9 正年 (2018 +2.25%, 2022 +1.26%)`**！
  v13 在严守 `<= 2025-12-31` 信息防火墙下推进八项铁闸闭环与进化实验：
    1. `w14_e1..e4`：对 **`w13_e5`**（`30/45/25`）一次性执行 **`-20%+2x`、`+20%安全高原+2x`、`10万`小资金、`2018-01-02`冷启动起点** 四大重型压测闭环；
    2. `w14_e5..e6`：对 **`w13_e4`**（`35/45/20`）执行 **`-20%+2x` 与 `+20%安全高原+2x`** 双翼高原闭环；
    3. `w14_e7..e8`：在 25 万真实账户正面验证全 Wave 13 冠军耦合 **`w13_d1 + w12_a3 + w12_c4`（`35/45/20` 与 `35/40/25`）** 能否同时刷新 **`CAGR >= +10.0%` + `Sharpe(4%) >= 1.25` + `9/9 全正年`** 纪录。

严格防未来函数设计：
  - 所有收盘价与成分均严格使用 `context.previous_date` 截断数据；
  - 跨时区 QDII 溢价严格采用 T-2（`count=3`, `iloc[-2]` 或 `timedelta(days=2)`）滞后保护。
"""
import builtins as _builtins
import datetime
import numpy as np
import pandas as pd

try:
    from jqdata import *  # noqa: F401,F403
except ImportError:
    pass

sum = _builtins.sum
min = _builtins.min
max = _builtins.max
abs = _builtins.abs
round = _builtins.round

from models.allocation import (
    apply_no_trade_band,
    apply_qdii_premium_guard,
    ewma_cov,
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
    risk_parity_erc,
)


__QUANT_META__ = {
    'name': 'Track E: 全 ETF 三腿正交母组合 v13',
    'category': 'factory_track_e',
    'description': 'w13_e5四重铁闸闭环 + w13_e4双翼高原2x + 全Wave13冠军耦合(w13_d1+w12_a3+w12_c4)冲击10%+ CAGR与Sharpe(4%)>=1.26',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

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


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.w_core = 0.35
    g.w_tsmom = 0.45
    g.w_sector = 0.20

    # Core defaults: upgraded w13_d1 clean anchor (overrideable for w13_e4/e5 stress)
    g.core_max_long_bond = 0.29
    g.core_max_credit_bond = 0.16
    g.core_max_total_bond = 0.38
    g.core_excess_reinvest_frac = 0.58
    g.core_cov_window = 72
    g.core_abs_band = 0.06
    g.core_rel_band = 0.18
    g.core_ewma_weight = 0.60
    g.core_ewma_halflife = 36.0
    g.core_equity_only_corr_guard = True
    g.core_corr_guard_mode = 'downside_days'
    g.core_corr_exclude_commodities = True
    g.core_corr_thresh = 0.27
    g.core_corr_trim = 0.35
    g.core_include_commodity_quad = True
    g.core_include_credit_quad = True

    # TSMOM defaults: w12_a3 champion
    g.tsmom_universe_mode = 'comm11_credit'
    g.tsmom_bond_bucket_mode = 'best_bond_single'
    g.tsmom_bond_hurdle_mode = 'excess_short_bond'
    g.tsmom_bond_hurdle_win = 48
    g.tsmom_trend_windows = '24,60,120,240'
    g.tsmom_vol_window = 60
    g.tsmom_select_top_k = 5
    g.tsmom_concentrate_alpha = 0.50
    g.tsmom_target_vol = 0.075
    g.tsmom_ortho_cn_tilt = 0.20
    g.tsmom_max_single_weight = 0.26
    g.tsmom_trend_mode = 'dual_speed_agree'
    g.tsmom_vol_mode = 'downside_ewma30'
    g.tsmom_risk_mode = 'erc_ortho'

    # Sector defaults: w12_c4 champion
    g.sector_lookback = 60
    g.sector_lookback2 = 120
    g.sector_abs_ma_window = 72
    g.sector_fast_exit_ma = 30
    g.sector_top_k = 3
    g.sector_alloc_mode = 'hrp'
    g.sector_hrp_cov_mode = 'lw_downside20'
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

    _apply_cost_settings()
    run_monthly(on_monthly, monthday=1, time='open')
    run_weekly(on_weekly, weekday=1, time='open')


def process_initialize(context):
    _apply_cost_settings()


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


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and float(u.last_price) > 0
    except Exception:
        return False


def _get_t2_premium_map(context, codes):
    out = {}
    for c in codes:
        if c not in PREMIUM_GUARD_CODES:
            continue
        is_tz = c.startswith(CROSS_TZ_QDII_PREFIXES)
        try:
            df = get_extras('premium_rate', [c], end_date=context.previous_date, count=3 if is_tz else 1, df=True)
            if df is not None and not df.empty and c in df.columns:
                ser = df[c].dropna()
                if is_tz and len(ser) >= 2:
                    out[c] = float(ser.iloc[-2])
                    continue
                if (not is_tz) and len(ser) >= 1:
                    out[c] = float(ser.iloc[-1])
                    continue
        except Exception:
            pass
        if is_tz:
            try:
                t2_end = context.previous_date - datetime.timedelta(days=2)
                nav = get_extras('unit_net_value', [c], end_date=t2_end, count=5, df=True)
                if nav is not None and not nav.empty and c in nav.columns:
                    sn = nav[c].dropna()
                    if len(sn) > 0:
                        px = get_price(c, end_date=sn.index[-1], count=1, fields=['close'], fq=None)
                        if px is not None and not px.empty:
                            cv = float(px['close'].iloc[-1])
                            nv = float(sn.iloc[-1])
                            if nv > 0 and np.isfinite(cv):
                                out[c] = (cv / nv - 1.0) * 100.0
            except Exception:
                pass
    return out


def _pick_shield(cur):
    for sc in SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            return sc
    return None


def _is_above_ma60(code):
    df = attribute_history(code, 65, '1d', ['close'], skip_paused=True, df=True)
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


def _calc_fast_exit_mult(closes, fast_ma_win=0):
    fw = int(fast_ma_win or 0)
    if fw <= 0 or closes is None or len(closes) < fw:
        return 1.0
    return 0.50 if float(closes.iloc[-1]) < float(closes.iloc[-fw:].mean()) else 1.0


def _ewma_cov_ann(mat, halflife=20.0):
    t, _ = mat.shape
    alpha = 1.0 - np.exp(-np.log(2.0) / max(1.0, float(halflife)))
    w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
    w /= w.sum()
    mu = np.sum(mat * w[:, None], axis=0, keepdims=True)
    xc = mat - mu
    cov = (xc * w[:, None]).T @ xc
    return cov * 244.0


def _downside_ewma_cov_ann(mat, halflife=20.0):
    t, _ = mat.shape
    alpha = 1.0 - np.exp(-np.log(2.0) / max(1.0, float(halflife)))
    w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
    w /= w.sum()
    neg = np.minimum(mat, 0.0)
    cov_dn = 2.0 * ((neg * w[:, None]).T @ neg) * 244.0
    cov_sym = _ewma_cov_ann(mat, halflife=halflife)
    cov = 0.75 * cov_dn + 0.25 * cov_sym
    cov = 0.5 * (cov + cov.T)
    vals, vecs = np.linalg.eigh(cov)
    vals = np.maximum(vals, 1e-6)
    return (vecs * vals) @ vecs.T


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


def _passes_bond_cash_hurdle(bond_closes, cash_closes, hurdle_win=48):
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
    hurdle_win=48,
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


def _solve_core_hrp_from_rets(rets_df, ewma_weight=0.60, ewma_halflife=36.0):
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_ew = float(np.clip(float(ewma_weight), 0.0, 1.0))
    if w_ew > 0.0:
        cov_ew = ewma_cov(rets_df.values, halflife=float(ewma_halflife), annualize=244.0)
        cov_mat = (1.0 - w_ew) * cov_lw + w_ew * cov_ew
    else:
        cov_mat = cov_lw
    return hierarchical_risk_parity_hrp(cov_mat, is_cov=True)


def _solve_sector_hrp_weights(rets_df, hrp_cov_mode='lw_downside20'):
    cols = list(rets_df.columns)
    if not cols:
        return {}
    if len(cols) == 1:
        return {cols[0]: 1.0}
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    hmode = str(hrp_cov_mode).lower()
    if hmode == 'lw_downside20' and len(rets_df) >= 12:
        cov_dn = _downside_ewma_cov_ann(rets_df.values, halflife=20.0)
        cov_mat = 0.5 * cov_lw + 0.5 * cov_dn
    elif hmode == 'lw_ewma20' and len(rets_df) >= 12:
        cov_ew = _ewma_cov_ann(rets_df.values, halflife=20.0)
        cov_mat = 0.5 * cov_lw + 0.5 * cov_ew
    else:
        cov_mat = cov_lw
    w_arr = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    return {c: float(w) for c, w in zip(cols, w_arr)}


def _solve_tsmom_erc_weights(rets_map, scores, cn_tilt, max_single):
    act_codes = [c for c, sc in scores.items() if sc > 0.0 and c in rets_map]
    if not act_codes:
        return {}
    if len(act_codes) == 1:
        c0 = act_codes[0]
        return {c0: min(max_single, float(scores[c0]))}
    mat = np.column_stack([rets_map[c] for c in act_codes])
    cov_ann = ledoit_wolf_cov(mat, annualize=244.0)
    budgets = []
    for c in act_codes:
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        budgets.append(max(1e-4, float(scores[c]) * mult))
    w_erc = risk_parity_erc(cov_ann, risk_budget=budgets)
    return {c: min(max_single, float(w)) for c, w in zip(act_codes, w_erc)}


def _cap_core_bonds(tgt, max_rate=0.29, max_credit=0.16, max_total=0.38):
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


def _reinvest_core_excess(tgt, excess_b, reinvest_frac, prem_map=None, soft_cap=3.0, corr_triggered=False):
    if excess_b <= 1e-9:
        return 0.0
    if corr_triggered or reinvest_frac <= 1e-9:
        return excess_b
    pm = prem_map or {}
    elig = [
        c for c, w in tgt.items()
        if w > 1e-6
        and c not in LONG_BOND_CODES
        and c not in SHIELD_CANDIDATES
        and float(pm.get(c, 0.0)) < float(soft_cap)
    ]
    elig_sum = sum(tgt[c] for c in elig)
    if elig_sum <= 1e-9:
        return excess_b
    reinv = float(excess_b) * float(np.clip(reinvest_frac, 0.0, 1.0))
    for c in elig:
        tgt[c] += reinv * (tgt[c] / elig_sum)
    return max(0.0, float(excess_b) - reinv)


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

    cov_win = int(getattr(g, 'core_cov_window', 72))
    fetch_bars = max(cov_win + 10, 85)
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
            df = attribute_history(c, fetch_bars, '1d', ['close'], skip_paused=True, df=True)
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
        ewma_weight=getattr(g, 'core_ewma_weight', 0.60),
        ewma_halflife=getattr(g, 'core_ewma_halflife', 36.0),
    )
    tgt = {c: float(w) * 0.98 for c, w in zip(rets_df.columns, w_arr)}

    shield = _pick_shield(cur)
    soft_cap = float(getattr(g, 'qdii_soft_cap', 3.0))
    prem_map = _get_t2_premium_map(context, list(tgt.keys()))
    if prem_map:
        tgt = apply_qdii_premium_guard(
            tgt,
            prem_map,
            soft_cap_pct=soft_cap,
            hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
            fallback_key=bond_fallback or shield or 'CASH',
        )
        tgt.pop('CASH', None)

    corr_triggered = False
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
            if avg_corr >= float(getattr(g, 'core_corr_thresh', 0.27)):
                corr_triggered = True
                trim_frac = float(getattr(g, 'core_corr_trim', 0.35))
                freed = 0.0
                for c in list(tgt.keys()):
                    if c not in DEFENSIVE_KEEP_CODES:
                        cut = tgt[c] * trim_frac
                        tgt[c] -= cut
                        freed += cut
                if shield and freed > 0.0:
                    tgt[shield] = tgt.get(shield, 0.0) + freed

    max_rate = float(getattr(g, 'core_max_long_bond', 0.29))
    if include_cred:
        excess = _cap_core_bonds(
            tgt,
            max_rate=max_rate,
            max_credit=float(getattr(g, 'core_max_credit_bond', 0.16)),
            max_total=float(getattr(g, 'core_max_total_bond', 0.38)),
        )
    else:
        excess = _cap_core_bonds(tgt, max_rate=max_rate, max_credit=0.0, max_total=max_rate)

    to_shield_b = _reinvest_core_excess(
        tgt,
        excess,
        reinvest_frac=float(getattr(g, 'core_excess_reinvest_frac', 0.58)),
        prem_map=prem_map,
        soft_cap=soft_cap,
        corr_triggered=corr_triggered,
    )
    if shield and to_shield_b > 0.0:
        tgt[shield] = tgt.get(shield, 0.0) + to_shield_b

    rem_c = max(0.0, 0.98 - sum(tgt.values()))
    if shield and rem_c > 0.01:
        tgt[shield] = tgt.get(shield, 0.0) + rem_c

    if g._core_inited and g.core_targets:
        cur_c = dict(g.core_targets)
        cur_c['CASH'] = max(0.0, 1.0 - sum(cur_c.values()))
        tgt_c = dict(tgt)
        tgt_c['CASH'] = max(0.0, 1.0 - sum(tgt_c.values()))
        banded = apply_no_trade_band(
            cur_c,
            tgt_c,
            abs_band=float(getattr(g, 'core_abs_band', 0.06)),
            rel_band=float(getattr(g, 'core_rel_band', 0.18)),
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
    hurdle_win = max(20, int(getattr(g, 'tsmom_bond_hurdle_win', 48)))
    windows = [int(x.strip()) for x in str(getattr(g, 'tsmom_trend_windows', '24,60,120,240')).split(',') if x.strip()]
    max_win = max(windows) if windows else 240
    vol_win = max(30, int(getattr(g, 'tsmom_vol_window', 60)))
    need_bars = max(max_win + 5, vol_win + 5, hurdle_win + 10, 75)
    vol_mode = str(getattr(g, 'tsmom_vol_mode', 'downside_ewma30')).lower()
    trend_mode = str(getattr(g, 'tsmom_trend_mode', 'dual_speed_agree')).lower()
    risk_mode = str(getattr(g, 'tsmom_risk_mode', 'erc_ortho')).lower()
    cn_tilt = float(getattr(g, 'tsmom_ortho_cn_tilt', 0.20))
    max_single = float(getattr(g, 'tsmom_max_single_weight', 0.26))

    cash_closes = None
    if hurdle_mode == 'excess_short_bond' and _is_tradable(cur, CASH_PROXY):
        cdf = attribute_history(CASH_PROXY, hurdle_win + 10, '1d', ['close'], skip_paused=True, df=True)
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
            df = attribute_history(bc, need_bars, '1d', ['close'], skip_paused=True, df=True)
            if df is None or len(df) < max(vol_win + 5, 65):
                continue
            s = df['close'].dropna().astype(float)
            if len(s) >= max(vol_win + 5, 65) and s.iloc[-1] > 0:
                bond_series[bc] = s
        best_b = _select_best_bond_from_series(
            bond_series,
            windows,
            vol_win,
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
            df = attribute_history(c, need_bars, '1d', ['close'], skip_paused=True, df=True)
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
    rets_map = {}
    prem_map = _get_t2_premium_map(context, active)
    for c in active:
        s = hist_map[c]
        rets = s.pct_change().dropna()
        if len(rets) < vol_win:
            continue
        vol_ann = _calc_vol_ann(rets, vol_win, vol_mode)
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        inv_vols[c] = (1.0 / vol_ann) * mult
        rets_map[c] = rets.iloc[-vol_win:].values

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
        codes = list(tgt.keys())
        mat = np.column_stack([rets_map[c] for c in codes])
        cov_ann = np.cov(mat, rowvar=False) * 252.0
        wv = np.array([tgt[c] for c in codes], dtype=float)
        pvar = float(wv @ cov_ann @ wv) if cov_ann.ndim == 2 else float(cov_ann) * float(wv[0] ** 2)
        pvol = float(np.sqrt(max(pvar, 1e-10)))
        if pvol > tv_ann:
            sc_v = tv_ann / pvol
            tgt = {c: v * sc_v for c, v in tgt.items()}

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
    fast_exit_ma = int(getattr(g, 'sector_fast_exit_ma', 30) or 0)
    mkt_ma = int(getattr(g, 'sector_mkt_ma_window', 120))
    alloc_mode = str(getattr(g, 'sector_alloc_mode', 'hrp')).lower()
    hrp_cov_mode = str(getattr(g, 'sector_hrp_cov_mode', 'lw_downside20')).lower()
    breadth_mode = str(getattr(g, 'sector_breadth_mode', 'none')).lower()
    park_mode = str(getattr(g, 'sector_shield_park_mode', 'allweather_dyn_bond')).lower()
    decorr_pen = float(getattr(g, 'sector_decorr_penalty', 0.20) or 0.0)

    regime_cap = 1.0
    mkt_ret_lb1 = 0.0
    mkt_ret_lb2 = 0.0
    mdf = attribute_history('000300.XSHG', max(mkt_ma + 5, lb1 + 10, lb2 + 10), '1d', ['close'], skip_paused=True, df=True)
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
    need_bars = max(lb1 + 10, lb2 + 10, ma_win + 10, fast_exit_ma + 10, 80)
    for c in SECTOR_POOL:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, need_bars, '1d', ['close'], skip_paused=True, df=True)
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
        fmult = _calc_fast_exit_mult(s, fast_ma_win=fast_exit_ma)
        rets_40_map[c] = rets.iloc[-40:]
        rets_60_map[c] = rets.iloc[-60:]
        rows.append({'code': c, 'excess_sharpe': ex_sh, 'vol_20': v20, 'above_ma': above_ma, 'fast_mult': fmult})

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
                fm = float(cands.loc[c, 'fast_mult'])
                tgt[c] = float(b) * sc * regime_cap * breadth_mult * fm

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
                    bdf = attribute_history(bc, 65, '1d', ['close'], skip_paused=True, df=True)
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
        if _is_tradable(cur, c):
            order_target_value(c, tv)

    buys.sort(key=lambda x: (1 if x[0] == CASH_PROXY else 0, -x[2]))
    for c, tv, _ in buys:
        if not _is_tradable(cur, c):
            continue
        avail = float(context.portfolio.available_cash)
        cv = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        want = tv * 0.995
        delta = want - cv
        if delta >= min_diff_etf and avail > 1000.0:
            order_target_value(c, cv + min(delta, avail * 0.988))

    lb_wt = sum(combined.get(c, 0.0) for c in LONG_BOND_CODES)
    sh_wt = sum(combined.get(c, 0.0) for c in SHIELD_CANDIDATES)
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
