# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track C: 行业 ETF 风险控制轮动 v25（洁净 EM 拆桶+能源白银池 & 下行半波动 Sortino 除噪评分）
=============================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 27–28 验证了 `w27_c5`（Sharpe **`1.759`**, `corr 0.460`）与 `w28_c10`（`hrp_cvar_tilt`, 2023–2025 验证 **`+58.98%`**, `2x` `1.580`），
  但 `em_phase3` 仍混入高弹性 A 股主题（黄金股 `517520`/AI `159819`），未直接接入洁净拆桶 `em_split` + 全球能源白银（`501018/161226`）；
  且现役打分 `_calc_sector_excess_score` 使用双边总波动率，会将强势资产向上突破波动误伤为风险。
  `v25` 严格遵守奥卡姆剃刀零参数膨胀原则（默认向后兼容 `v24`），新增两项纯正交设计：
    1. **`pool_mode = 'base19_div_reit_em_split_energy'`**：剔除 A 股矿业/AI 高 Beta 噪音，将洁净 EM 拆桶（印/日/纳指科/油气/东盟/沙特）
       与 Phase 3 全球原油/白银 QDII（`501018/161226`，严格 T-2 滞后溢价护栏）合并，强化通胀/滞胀期正交凸性；
    2. **`rot_mode = 'decorr_sortino'`**：将超额打分分母替换为截断下行半波动率（Sortino-style downside deviation），避免惩罚稳健上行突破。

严格防未来函数设计：
  - 全部收盘价与成交额 `money` 均通过 `attribute_history(..., df=True)` 获取 T-1 截断数据，并调用 `engine/crowding_monitor.py` 严格因果函数；
  - 跨境 QDII 溢价率严格采用 `get_trade_days(end_date=context.previous_date, count=2)[0]` 精确 T-2 滞后保护。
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

from engine.crowding_monitor import compute_cross_asset_absorption, compute_turnover_crowding_pct
from models.allocation import apply_qdii_premium_guard, hierarchical_risk_parity_hrp, ledoit_wolf_cov


__QUANT_META__ = {
    'name': 'Track C: 行业 ETF 风险控制轮动 v25',
    'category': 'factory_track_c',
    'description': '行业ETF轮动 v25：新增base19_div_reit_em_split_energy正交通胀池与decorr_sortino下行半波动超额评分',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

LOT_BUFFER = 1.02
CROSS_TZ_QDII_PREFIXES = ('513', '159920', '164824', '159509', '159518', '501018', '161226', '520830')
PREMIUM_GUARD_CODES = {
    '513530.XSHG', '513690.XSHG', '513180.XSHG', '513050.XSHG', '164824.XSHE',
    '513880.XSHG', '159509.XSHE', '159518.XSHE', '161226.XSHE', '501018.XSHG', '518880.XSHG',
    '513730.XSHG', '520830.XSHG',
}

SECTOR_POOL_BASE = [
    '512800.XSHG', '159928.XSHE', '512480.XSHG', '159995.XSHE', '515880.XSHG',
    '159992.XSHE', '512010.XSHG', '512170.XSHG', '512660.XSHG', '515790.XSHG',
    '515030.XSHG', '512400.XSHG', '515220.XSHG', '159611.XSHE', '512880.XSHG',
    '512980.XSHG', '512690.XSHG', '512200.XSHG', '510880.XSHG',
]

SECTOR_POOL_REIT_FCF_ONLY = [
    '512890.XSHG',  # 红利低波ETF
    '561580.XSHG',  # 央企红利ETF
    '515100.XSHG',  # 红利低波100 (Phase 3)
    '159201.XSHE',  # 自由现金流ETF (Phase 3)
    '508056.XSHG',  # 公募REITs产权 (Phase 3)
    '180101.XSHE',  # 公募REITs特许 (Phase 3)
]

SECTOR_POOL_DIV_REIT_CLEAN = SECTOR_POOL_REIT_FCF_ONLY + [
    '513530.XSHG',  # 港股通红利ETF
    '513690.XSHG',  # 港股红利ETF博时 (Phase 3)
]

SECTOR_POOL_EM_CLEAN = [
    '164824.XSHE',  # 印度基金 LOF (Phase 3)
    '513880.XSHG',  # 日经225 ETF (Phase 3)
    '159509.XSHE',  # 纳指科技 ETF (Phase 3)
    '159518.XSHE',  # 标普油气 ETF (Phase 3)
]

SECTOR_POOL_EM_SPLIT = SECTOR_POOL_EM_CLEAN + [
    '513730.XSHG',  # 东南亚科技 ETF (Phase 3)
    '520830.XSHG',  # 沙特 ETF (Phase 3)
]

SECTOR_POOL_EM_SPLIT_ENERGY = SECTOR_POOL_EM_SPLIT + [
    '161226.XSHE',  # 国投白银 LOF (Phase 3)
    '501018.XSHG',  # 南方原油 LOF (Phase 3)
]

SECTOR_POOL_EM_PHASE3 = SECTOR_POOL_EM_CLEAN + [
    '513730.XSHG',  # 东南亚科技 ETF (Phase 3)
    '520830.XSHG',  # 沙特 ETF (Phase 3)
    '517520.XSHG',  # 黄金股 ETF (Phase 3)
    '515180.XSHG',  # 红利100 ETF (Phase 3)
    '159819.XSHE',  # 人工智能 ETF (Phase 3)
]

SECTOR_POOL_EM_ENERGY = SECTOR_POOL_EM_CLEAN + [
    '161226.XSHE',  # 国投白银 LOF (Phase 3)
    '501018.XSHG',  # 南方原油 LOF (Phase 3)
]

SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
TREASURY_CODE = '511260.XSHG'
LONG30_CODE = '511090.XSHG'
BOND_PARK_EXT = ['511260.XSHG', '511010.XSHG', '511220.XSHG', '511090.XSHG', '511130.XSHG', '511030.XSHG', '511270.XSHG']
GOLD_CODE = '518880.XSHG'


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.pool_mode = 'base19_div_reit_clean'      # 'base19' | 'base19_div_reit_clean' | 'base19_reit_fcf_only' | 'base19_div_reit_em_clean' | 'base19_div_reit_em_split' | 'base19_div_reit_em_split_energy' | 'base19_div_reit_em_phase3' | 'base19_div_reit_em_energy'
    g.rot_mode = 'decorr_excess_sharpe'       # 'decorr_excess_sharpe' | 'decorr_sortino'
    g.trend_quality_mode = 'none'             # 'none' | 'id_tilt'
    g.alloc_mode = 'hrp'                      # 'hrp' | 'hrp_cvar_tilt'
    g.hrp_cov_mode = 'lw_downside20'
    g.vol_shock_mode = 'downside_vol_ratio'
    g.vol_shock_thresh = 1.20
    g.vol_shock_floor = 0.45
    g.crowding_mode = 'turnover_taper'        # 'none' | 'turnover_taper' | 'linear_taper'
    g.crowding_hist_win = 252
    g.crowding_min_periods = 60
    g.crowding_pct_thresh = 90.0
    g.crowding_lo_pct = 80.0
    g.crowding_hi_pct = 100.0
    g.crowding_score_mult = 0.55
    g.crowding_wt_mult = 0.60
    g.absorption_guard = False
    g.absorption_mode = 'hard_step'            # 'hard_step' | 'soft_taper'
    g.ar_corr_win = 60
    g.ar_z_win = 252
    g.ar_z_thresh = 1.50
    g.ar_level_thresh = 0.82
    g.ar_level_lo = 0.72
    g.ar_corr_thresh = 0.72
    g.ar_corr_lo = 0.58
    g.ar_cap_mult = 0.75
    g.breadth_guard = False
    g.breadth_floor_pct = 0.25
    g.breadth_cap_mult = 0.75
    g.shield_park_mode = 'allweather_dyn_bond' # 'allweather_dyn_bond' | 'allweather_dyn_credit'
    g.lookback_win = 60
    g.lookback_win2 = 120
    g.top_k = 3
    g.rebalance_weeks = 2
    g.rebal_schedule = 'weekly_hysteresis'     # 'iso_even' | 'iso_odd' | 'tick' | 'weekly_hysteresis'
    g.hold_bonus = 0.40
    g.use_iso_biweekly = True
    g.abs_ma_window = 72
    g.fast_exit_ma = 30
    g.vol_scale_target = 0.16
    g.port_vol_cap = 0.08
    g.cov_mode = 'ewma20'
    g.decorr_penalty = 0.20
    g.mkt_ma_window = 120
    g.mkt_bear_cap = 0.50
    g.rebal_band = 0.10
    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0
    g.cost_stress_mult = 1.0
    g._week_tick = 0

    g.asset_groups = {
        '行业轮动': list(dict.fromkeys(SECTOR_POOL_BASE + SECTOR_POOL_DIV_REIT_CLEAN + SECTOR_POOL_EM_PHASE3 + SECTOR_POOL_EM_ENERGY)),
        '短债国债金避风港': list(dict.fromkeys(BOND_PARK_EXT + [GOLD_CODE] + SHIELD_CANDIDATES)),
    }

    _apply_cost_settings()
    run_weekly(on_weekly, weekday=1, time='open')


def process_initialize(context):
    _apply_cost_settings()


def _apply_cost_settings():
    mult = float(getattr(g, 'cost_stress_mult', 1.0))
    if abs(mult - 1.0) < 1e-9 and hasattr(g, 'cost_mult'):
        mult = float(getattr(g, 'cost_mult', 1.0))
    mult = max(0.1, mult)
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


def _resolve_t2_trade_date(prev_date):
    try:
        tds = list(get_trade_days(end_date=prev_date, count=2))
        if len(tds) >= 2:
            return tds[0]
    except Exception:
        pass
    return prev_date - datetime.timedelta(days=3)


def _get_t2_premium_map(context, codes):
    out = {}
    t2_date = None
    for c in codes:
        if c not in PREMIUM_GUARD_CODES:
            continue
        is_tz = c.startswith(CROSS_TZ_QDII_PREFIXES)
        if is_tz and t2_date is None:
            t2_date = _resolve_t2_trade_date(context.previous_date)
        query_end = t2_date if is_tz else context.previous_date
        try:
            df = get_extras('premium_rate', [c], end_date=query_end, count=3, df=True)
            if df is not None and not df.empty and c in df.columns:
                ser = df[c].dropna()
                if len(ser) >= 1:
                    out[c] = float(ser.iloc[-1])
                    continue
        except Exception as e:
            try:
                log.warn(f'[PREMIUM_GUARD] get_extras(premium_rate) failed for {c}: {e}')
            except Exception:
                pass
        try:
            nav = get_extras('unit_net_value', [c], end_date=query_end, count=5, df=True)
            if nav is not None and not nav.empty and c in nav.columns:
                sn = nav[c].dropna()
                if len(sn) > 0:
                    px = get_price(c, end_date=sn.index[-1], count=1, fields=['close'], fq=None)
                    if px is not None and not px.empty:
                        cv = float(px['close'].iloc[-1])
                        nv = float(sn.iloc[-1])
                        if nv > 0 and np.isfinite(cv):
                            out[c] = (cv / nv - 1.0) * 100.0
        except Exception as e:
            try:
                log.warn(f'[PREMIUM_GUARD] unit_net_value fallback failed for {c}: {e}')
            except Exception:
                pass
    return out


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


def _calc_sector_cvar95_vec(rets_df):
    cvar_vals = []
    for c in rets_df.columns:
        r = rets_df[c].values
        q05 = float(np.quantile(r, 0.05))
        tail = r[r <= q05]
        es = float(np.mean(tail)) if len(tail) > 0 else q05
        cvar_vals.append(max(0.002, abs(min(0.0, es))))
    return np.asarray(cvar_vals, dtype=float)


def _solve_sector_hrp_weights(rets_df, hrp_cov_mode='lw_downside20', alloc_mode='hrp'):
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
    if str(alloc_mode).lower() == 'hrp_cvar_tilt' and len(rets_df) >= 20:
        cvar_v = _calc_sector_cvar95_vec(rets_df)
        inv_cvar = 1.0 / np.clip(cvar_v, 0.002, None)
        rel_safety = inv_cvar / np.mean(inv_cvar)
        w_tail = w_arr * np.clip(rel_safety, 0.55, 1.45)
        if np.sum(w_tail) > 0:
            w_tail /= np.sum(w_tail)
            w_arr = 0.65 * w_arr + 0.35 * w_tail
            w_arr /= np.sum(w_arr)
    return {c: float(w) for c, w in zip(cols, w_arr)}


def _calc_vol_shock_mult(mkt_closes, mode='none', thresh=1.20, floor=0.45):
    m = str(mode).lower()
    if m == 'none' or mkt_closes is None or len(mkt_closes) < 122:
        return 1.0
    rets = mkt_closes.pct_change().dropna()
    if len(rets) < 120:
        return 1.0
    v120 = max(float(rets.iloc[-120:].std() * np.sqrt(252.0)), 0.08)
    if m == 'downside_vol_ratio':
        neg20 = np.minimum(rets.iloc[-20:].values, 0.0)
        v20 = float(np.sqrt(2.0 * np.mean(neg20 ** 2) * 252.0))
    else:
        v20 = float(rets.iloc[-20:].std() * np.sqrt(252.0))
    ratio = v20 / v120
    if ratio <= float(thresh):
        return 1.0
    return float(max(float(floor), min(1.0, float(thresh) / ratio)))


def _calc_info_discreteness_mult(rets, win=60, strength=0.35):
    r = rets.iloc[-max(20, int(win)):]
    if len(r) < 20:
        return 1.0
    arr = r.values
    cum_ret = float(np.prod(1.0 + arr) - 1.0)
    sgn = 1.0 if cum_ret > 0.0 else (-1.0 if cum_ret < 0.0 else 0.0)
    if sgn == 0.0:
        return 1.0
    frac_neg = float(np.mean(arr < 0.0))
    frac_pos = float(np.mean(arr > 0.0))
    id_val = sgn * (frac_neg - frac_pos)
    return float(np.clip(1.0 - float(strength) * id_val, 0.65, 1.35))


def _calc_sector_excess_score(closes, rets, mkt_ret_lb1, mkt_ret_lb2, lb1, lb2, mode='decorr_excess_sharpe'):
    use_sortino = str(mode).lower() == 'decorr_sortino'
    if use_sortino:
        neg1 = np.minimum(rets.iloc[-lb1:].values, 0.0)
        vol1 = max(float(np.sqrt(2.0 * np.mean(neg1 ** 2) * 252.0)), 0.05)
    else:
        vol1 = max(float(rets.iloc[-lb1:].std() * np.sqrt(252.0)), 0.05)
    ret1 = float(closes.iloc[-1] / closes.iloc[-1 - lb1] - 1.0)
    ex1 = (ret1 - 0.5 * mkt_ret_lb1) / vol1
    if lb2 > 0 and len(closes) > lb2 and closes.iloc[-1 - lb2] > 0:
        if use_sortino:
            neg2 = np.minimum(rets.iloc[-lb2:].values, 0.0)
            vol2 = max(float(np.sqrt(2.0 * np.mean(neg2 ** 2) * 252.0)), 0.05)
        else:
            vol2 = max(float(rets.iloc[-lb2:].std() * np.sqrt(252.0)), 0.05)
        ret2 = float(closes.iloc[-1] / closes.iloc[-1 - lb2] - 1.0)
        ex2 = (ret2 - 0.5 * mkt_ret_lb2) / vol2
        return 0.5 * (ex1 + ex2)
    return ex1


def _calc_fast_exit_mult(closes, fast_ma_win=0):
    fw = int(fast_ma_win or 0)
    if fw <= 0 or closes is None or len(closes) < fw:
        return 1.0
    ma_f = float(closes.iloc[-fw:].mean())
    return 0.50 if float(closes.iloc[-1]) < ma_f else 1.0


def _compute_sector_crowding_mults(
    money_map,
    mode='turnover_taper',
    hist_win=252,
    min_periods=60,
    pct_thresh=85.0,
    lo_pct=80.0,
    hi_pct=100.0,
    score_floor=0.55,
    wt_floor=0.60,
):
    m = str(mode).lower()
    if m == 'none' or not money_map or len(money_map) < 2:
        return {}, {}
    mdf = pd.DataFrame(money_map).sort_index()
    mdf = mdf.iloc[-(int(hist_win) + 25):]
    pct_df = compute_turnover_crowding_pct(
        mdf,
        short_win=20,
        hist_win=int(hist_win),
        min_periods=int(min_periods),
    )
    if pct_df is None or pct_df.empty:
        return {}, {}
    last_row = pct_df.iloc[-1]
    sc_out = {}
    wt_out = {}
    s_fl = float(np.clip(float(score_floor), 0.25, 1.0))
    w_fl = float(np.clip(float(wt_floor), 0.25, 1.0))
    lo = float(lo_pct)
    span = max(1e-6, float(hi_pct) - lo)

    for c, val in last_row.items():
        cs = str(c)
        if not np.isfinite(val):
            sc_out[cs] = 1.0
            wt_out[cs] = 1.0
            continue
        fv = float(val)
        if m == 'linear_taper':
            if fv <= lo:
                sc_out[cs] = 1.0
                wt_out[cs] = 1.0
            else:
                frac = float(np.clip((fv - lo) / span, 0.0, 1.0))
                sc_out[cs] = float(1.0 - frac * (1.0 - s_fl))
                wt_out[cs] = float(1.0 - frac * (1.0 - w_fl))
        else:
            if fv >= float(pct_thresh):
                sc_out[cs] = s_fl
                wt_out[cs] = w_fl
            else:
                sc_out[cs] = 1.0
                wt_out[cs] = 1.0
    return sc_out, wt_out


def _compute_sector_absorption_mult(
    closes_map,
    corr_win=60,
    z_win=252,
    z_thresh=1.50,
    level_thresh=0.82,
    corr_thresh=0.72,
    cap_mult=0.75,
    mode='hard_step',
    level_lo=0.72,
    corr_lo=0.58,
):
    if len(closes_map) < 3:
        return 1.0
    px_df = pd.DataFrame(closes_map).sort_index()
    ret_df = px_df.pct_change().iloc[-(int(z_win) + int(corr_win) + 5):]
    ab_df = compute_cross_asset_absorption(ret_df, corr_win=int(corr_win), z_win=int(z_win), min_assets=3)
    if ab_df is None or ab_df.empty:
        return 1.0
    last_c = ab_df['mean_pairwise_corr'].iloc[-1]
    last_z = ab_df['absorption_zscore'].iloc[-1]
    last_ar = ab_df['absorption_ratio'].iloc[-1]
    cm = float(np.clip(float(cap_mult), 0.30, 1.0))
    if str(mode).lower() == 'soft_taper':
        if not np.isfinite(last_c) or float(last_c) <= float(corr_lo):
            return 1.0
        c_frac = float(np.clip((float(last_c) - float(corr_lo)) / max(0.02, float(corr_thresh) - float(corr_lo)), 0.0, 1.0))
        z_lo = float(z_thresh) - 0.50
        z_frac = float(np.clip((float(last_z) - z_lo) / max(0.20, float(z_thresh) - z_lo), 0.0, 1.0)) if np.isfinite(last_z) else 0.0
        ar_frac = float(np.clip((float(last_ar) - float(level_lo)) / max(0.02, float(level_thresh) - float(level_lo)), 0.0, 1.0)) if np.isfinite(last_ar) else 0.0
        sev = c_frac * max(z_frac, ar_frac)
        return float(1.0 - sev * (1.0 - cm))
    corr_ok = np.isfinite(last_c) and float(last_c) >= float(corr_thresh)
    z_trig = np.isfinite(last_z) and float(last_z) >= float(z_thresh)
    ar_trig = np.isfinite(last_ar) and float(last_ar) >= float(level_thresh)
    if corr_ok and (z_trig or ar_trig):
        return cm
    return 1.0


def _resolve_park_allocation(rem, park_mode, treasury_ok, gold_ok, treasury_min_lot_ok, gold_min_lot_ok):
    pmode = str(park_mode).lower()
    t_share = 0.0
    g_share = 0.0
    if rem <= 0.10:
        return 0.0, 0.0, rem
    if pmode == 'treasury_blend':
        if treasury_ok and treasury_min_lot_ok:
            t_share = rem * 0.50
    elif pmode in ('allweather_blend', 'allweather_dyn_bond', 'allweather_dyn_credit'):
        if treasury_ok and treasury_min_lot_ok:
            t_share = rem * 0.40
        if gold_ok and gold_min_lot_ok:
            g_share = rem * 0.20
    s_share = max(0.0, rem - t_share - g_share)
    return t_share, g_share, s_share


def _pick_bond_park_from_series(bond_series_map):
    best_code = None
    best_sh = -1e9
    for code, closes in bond_series_map.items():
        if len(closes) < 62:
            continue
        ma60 = float(closes.iloc[-60:].mean())
        if float(closes.iloc[-1]) <= ma60:
            continue
        r60 = float(closes.iloc[-1] / closes.iloc[-61] - 1.0)
        rets = closes.pct_change().dropna().iloc[-60:]
        vol = max(float(rets.std() * np.sqrt(252.0)), 0.015) if len(rets) >= 20 else 0.05
        sh = r60 / vol
        if sh > best_sh:
            best_sh = sh
            best_code = code
    return best_code


def _is_above_ma60(code):
    df = attribute_history(code, 65, '1d', ['close'], skip_paused=True, df=True)
    if df is not None and len(df) >= 60:
        c = df['close'].dropna().astype(float)
        if len(c) >= 60:
            return bool(float(c.iloc[-1]) > float(c.iloc[-60:].mean()))
    return False


def on_weekly(context):
    sched = str(getattr(g, 'rebal_schedule', 'weekly_hysteresis')).lower()
    if sched == 'iso_even':
        iso_y, iso_w, _ = context.current_dt.isocalendar()
        if (iso_y * 53 + iso_w) % 2 != 0:
            return
    elif sched == 'iso_odd':
        iso_y, iso_w, _ = context.current_dt.isocalendar()
        if (iso_y * 53 + iso_w) % 2 != 1:
            return
    elif sched == 'tick':
        g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
        every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
        if (g._week_tick - 1) % every_n != 0:
            return
    elif sched == 'weekly_hysteresis':
        pass
    elif bool(getattr(g, 'use_iso_biweekly', True)):
        iso_y, iso_w, _ = context.current_dt.isocalendar()
        if (iso_y * 53 + iso_w) % 2 != 0:
            return

    pool_mode = str(getattr(g, 'pool_mode', 'base19_div_reit_clean')).lower()
    pool_codes = list(SECTOR_POOL_BASE)
    if pool_mode == 'base19_div_reit_clean':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN)
    elif pool_mode == 'base19_reit_fcf_only':
        pool_codes = pool_codes + list(SECTOR_POOL_REIT_FCF_ONLY)
    elif pool_mode == 'base19_div_reit_em_clean':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN) + list(SECTOR_POOL_EM_CLEAN)
    elif pool_mode == 'base19_div_reit_em_split':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN) + list(SECTOR_POOL_EM_SPLIT)
    elif pool_mode == 'base19_div_reit_em_split_energy':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN) + list(SECTOR_POOL_EM_SPLIT_ENERGY)
    elif pool_mode == 'base19_div_reit_em_phase3':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN) + list(SECTOR_POOL_EM_PHASE3)
    elif pool_mode == 'base19_div_reit_em_energy':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN) + list(SECTOR_POOL_EM_ENERGY)
    pool_codes = list(dict.fromkeys(pool_codes))

    mode = str(getattr(g, 'rot_mode', 'decorr_excess_sharpe')).lower()
    alloc_mode = str(getattr(g, 'alloc_mode', 'hrp')).lower()
    hrp_cov_mode = str(getattr(g, 'hrp_cov_mode', 'lw_downside20')).lower()
    vol_shock_mode = str(getattr(g, 'vol_shock_mode', 'downside_vol_ratio')).lower()
    vol_shock_thresh = float(getattr(g, 'vol_shock_thresh', 1.20))
    vol_shock_floor = float(getattr(g, 'vol_shock_floor', 0.45))

    crowd_mode = str(getattr(g, 'crowding_mode', 'turnover_taper')).lower()
    crowd_hw = int(getattr(g, 'crowding_hist_win', 252))
    ab_guard = bool(getattr(g, 'absorption_guard', False))
    ab_corr_win = int(getattr(g, 'ar_corr_win', 60))
    ab_z_win = int(getattr(g, 'ar_z_win', 252))

    park_mode = str(getattr(g, 'shield_park_mode', 'allweather_dyn_bond')).lower()
    lb1 = max(20, int(getattr(g, 'lookback_win', 60)))
    lb2 = int(getattr(g, 'lookback_win2', 120) or 0)
    ma_win = max(20, int(getattr(g, 'abs_ma_window', 72)))
    fast_exit_ma = int(getattr(g, 'fast_exit_ma', 30) or 0)
    top_k = max(1, int(getattr(g, 'top_k', 3)))
    mkt_ma = int(getattr(g, 'mkt_ma_window', 120))
    need_bars = max(lb1 + 10, lb2 + 10, ma_win + 10, fast_exit_ma + 10, 75)
    if crowd_mode != 'none':
        need_bars = max(need_bars, crowd_hw + 25)
    if ab_guard:
        need_bars = max(need_bars, ab_z_win + ab_corr_win + 5)
    cur = get_current_data()

    mkt_ret_lb1 = 0.0
    mkt_ret_lb2 = 0.0
    regime_cap = 1.0
    bear_floor = float(getattr(g, 'mkt_bear_cap', 0.50))
    mdf = attribute_history('000300.XSHG', max(mkt_ma + 10, lb1 + 10, lb2 + 10, 130), '1d', ['close'], skip_paused=True, df=True)
    if mdf is not None and not mdf.empty:
        mc = mdf['close'].dropna().astype(float)
        if len(mc) > lb1 and mc.iloc[-1 - lb1] > 0:
            mkt_ret_lb1 = float(mc.iloc[-1] / mc.iloc[-1 - lb1] - 1.0)
        if lb2 > 0 and len(mc) > lb2 and mc.iloc[-1 - lb2] > 0:
            mkt_ret_lb2 = float(mc.iloc[-1] / mc.iloc[-1 - lb2] - 1.0)
        if mkt_ma > 0 and len(mc) >= mkt_ma and float(mc.iloc[-1]) < float(mc.iloc[-mkt_ma:].mean()):
            regime_cap = bear_floor
        shock_mult = _calc_vol_shock_mult(mc, mode=vol_shock_mode, thresh=vol_shock_thresh, floor=vol_shock_floor)
        regime_cap = max(0.30, regime_cap * shock_mult)

    rows = []
    rets_40_map = {}
    rets_60_map = {}
    closes_map = {}
    money_map = {}
    for c in pool_codes:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, need_bars, '1d', ['close', 'money'], skip_paused=True, df=True)
        if df is None or len(df) < max(lb1 + 2, ma_win + 2):
            continue
        closes = df['close'].dropna().astype(float)
        if len(closes) < max(lb1 + 2, ma_win + 2) or closes.iloc[-1] <= 0:
            continue
        rets = closes.pct_change().dropna()
        vol_20 = max(float(rets.iloc[-20:].std() * np.sqrt(252.0)), 0.05)
        ex_sh = _calc_sector_excess_score(closes, rets, mkt_ret_lb1, mkt_ret_lb2, lb1, lb2, mode=mode)
        if ex_sh > 0.0 and str(getattr(g, 'trend_quality_mode', 'none')).lower() == 'id_tilt':
            ex_sh *= _calc_info_discreteness_mult(rets, win=lb1, strength=0.35)

        ma_val = float(closes.iloc[-ma_win:].mean())
        above_ma = bool(closes.iloc[-1] > ma_val)
        fast_mult = _calc_fast_exit_mult(closes, fast_ma_win=fast_exit_ma)

        closes_map[c] = closes
        if 'money' in df.columns:
            money_map[c] = df['money'].astype(float)
        rets_40_map[c] = rets.iloc[-40:]
        rets_60_map[c] = rets.iloc[-60:]
        rows.append({'code': c, 'score': ex_sh, 'vol_20': vol_20, 'above_ma': above_ma, 'fast_mult': fast_mult})

    if not rows:
        return

    if bool(getattr(g, 'breadth_guard', False)) and len(rows) >= 4:
        above_frac = float(np.mean([1.0 if r['above_ma'] else 0.0 for r in rows]))
        if above_frac < float(getattr(g, 'breadth_floor_pct', 0.25)):
            regime_cap = max(0.30, regime_cap * float(getattr(g, 'breadth_cap_mult', 0.75)))

    sc_mults = {}
    wt_mults = {}
    if crowd_mode != 'none':
        sc_mults, wt_mults = _compute_sector_crowding_mults(
            money_map,
            mode=crowd_mode,
            hist_win=crowd_hw,
            min_periods=int(getattr(g, 'crowding_min_periods', 60)),
            pct_thresh=float(getattr(g, 'crowding_pct_thresh', 85.0)),
            lo_pct=float(getattr(g, 'crowding_lo_pct', 80.0)),
            hi_pct=float(getattr(g, 'crowding_hi_pct', 100.0)),
            score_floor=float(getattr(g, 'crowding_score_mult', 0.55)),
            wt_floor=float(getattr(g, 'crowding_wt_mult', 0.60)),
        )
        for r in rows:
            r['score'] *= sc_mults.get(r['code'], 1.0)

    if ab_guard:
        ab_mult = _compute_sector_absorption_mult(
            closes_map,
            corr_win=ab_corr_win,
            z_win=ab_z_win,
            z_thresh=float(getattr(g, 'ar_z_thresh', 1.50)),
            level_thresh=float(getattr(g, 'ar_level_thresh', 0.82)),
            corr_thresh=float(getattr(g, 'ar_corr_thresh', 0.72)),
            cap_mult=float(getattr(g, 'ar_cap_mult', 0.75)),
            mode=getattr(g, 'absorption_mode', 'hard_step'),
            level_lo=float(getattr(g, 'ar_level_lo', 0.72)),
            corr_lo=float(getattr(g, 'ar_corr_lo', 0.58)),
        )
        regime_cap = max(0.30, regime_cap * ab_mult)

    fdf = pd.DataFrame(rows).set_index('code')
    hold_bonus = float(getattr(g, 'hold_bonus', 0.40) or 0.0)
    if sched == 'weekly_hysteresis' and hold_bonus > 0.0:
        held_set = {
            c for c, pos in context.portfolio.positions.items()
            if pos.total_amount > 0
        }
        for c in fdf.index:
            if c in held_set and bool(fdf.loc[c, 'above_ma']) and float(fdf.loc[c, 'score']) > 0.0:
                fdf.loc[c, 'score'] = float(fdf.loc[c, 'score']) + hold_bonus
    pool = fdf[(fdf['above_ma']) & (fdf['score'] > 0.0)].sort_values('score', ascending=False)

    if mode in ('decorr_excess_sharpe', 'decorr_sortino') and len(pool) > 1:
        pen = float(getattr(g, 'decorr_penalty', 0.20))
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
                    base_sc = float(pool.loc[c, 'score'])
                    if c in corr_df.index:
                        max_c = max(float(corr_df.loc[c, p]) for p in picked if p in corr_df.columns) if any(p in corr_df.columns for p in picked) else 0.0
                    else:
                        max_c = 0.0
                    adj = base_sc - pen * max(0.0, max_c)
                    if adj > best_val:
                        best_val = adj
                        best = c
            picked.append(best)
            rem_codes.remove(best)
        cands = pool.loc[picked]
    else:
        cands = pool.head(top_k)

    target_w = {}
    vol_cap = float(getattr(g, 'vol_scale_target', 0.16))

    if not cands.empty:
        if alloc_mode in ('hrp', 'hrp_cvar_tilt') and len(cands) >= 2:
            r60_sub = pd.DataFrame({c: rets_60_map[c] for c in cands.index if c in rets_60_map}).dropna()
            if len(r60_sub) >= 20:
                base_w = pd.Series(_solve_sector_hrp_weights(r60_sub, hrp_cov_mode=hrp_cov_mode, alloc_mode=alloc_mode))
            else:
                iv = 1.0 / cands['vol_20'].clip(lower=0.08)
                base_w = iv / iv.sum()
        else:
            iv = 1.0 / cands['vol_20'].clip(lower=0.08)
            base_w = iv / iv.sum()

        for c, bw in base_w.items():
            v20 = float(cands.loc[c, 'vol_20'])
            fmult = float(cands.loc[c, 'fast_mult'])
            cmult = wt_mults.get(c, 1.0)
            scale = min(1.0, vol_cap / v20) if vol_cap > 0 else 1.0
            target_w[c] = float(bw) * scale * regime_cap * fmult * cmult

    port_vol_cap = float(getattr(g, 'port_vol_cap', 0.08) or 0.0)
    cov_mode = str(getattr(g, 'cov_mode', 'ewma20')).lower()
    if port_vol_cap > 0.0 and target_w:
        pick_codes = [c for c in target_w if c in rets_40_map]
        if pick_codes:
            rmat = pd.DataFrame({c: rets_40_map[c] for c in pick_codes}).dropna()
            if cov_mode != 'ewma20':
                rmat = rmat.iloc[-20:]
            if len(rmat) >= 12:
                w_vec = np.array([target_w[c] for c in pick_codes], dtype=float)
                if cov_mode == 'ewma20':
                    cov_ann = _ewma_cov_ann(rmat.values, halflife=20.0)
                else:
                    cov_ann = np.cov(rmat.values, rowvar=False) * 244.0
                pvar = float(w_vec @ cov_ann @ w_vec) if cov_ann.ndim == 2 else float(cov_ann) * float(w_vec[0] ** 2)
                pvol = float(np.sqrt(max(pvar, 1e-10)))
                if pvol > port_vol_cap:
                    sc = port_vol_cap / pvol
                    target_w = {c: v * sc for c, v in target_w.items()}

    if target_w:
        prem_map = _get_t2_premium_map(context, list(target_w.keys()))
        if prem_map:
            target_w = apply_qdii_premium_guard(
                target_w,
                prem_map,
                soft_cap_pct=float(getattr(g, 'qdii_soft_cap', 3.0)),
                hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
                fallback_key='CASH',
            )
            target_w.pop('CASH', None)

    tot_r = sum(target_w.values())
    if tot_r > 0.985:
        sc = 0.985 / tot_r
        target_w = {c: v * sc for c, v in target_w.items()}

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return

    invested = sum(target_w.values())
    rem = max(0.0, 0.985 - invested)
    shield = None
    for sc in SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            shield = sc
            break

    if rem > 0.01:
        bond_park_code = TREASURY_CODE
        if park_mode in ('allweather_dyn_bond', 'allweather_dyn_credit'):
            bcands = BOND_PARK_EXT if park_mode == 'allweather_dyn_credit' else (TREASURY_CODE, LONG30_CODE)
            bmap = {}
            for bc in bcands:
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

        g_trad = _is_tradable(cur, GOLD_CODE)
        g_ok = g_trad and _is_above_ma60(GOLD_CODE) if park_mode in ('allweather_blend', 'allweather_dyn_bond', 'allweather_dyn_credit') else False
        t_share_frac = 0.40 if park_mode in ('allweather_blend', 'allweather_dyn_bond', 'allweather_dyn_credit') else 0.50
        t_lot_ok = _is_tradable(cur, bond_park_code) and (total_val * rem * t_share_frac >= float(cur[bond_park_code].last_price) * 100.0 * LOT_BUFFER)
        g_lot_ok = g_trad and (total_val * rem * 0.20 >= float(cur[GOLD_CODE].last_price) * 100.0 * LOT_BUFFER)
        t_share, g_share, s_share = _resolve_park_allocation(rem, park_mode, t_ok, g_ok, t_lot_ok, g_lot_ok)
        if t_share > 0.01:
            target_w[bond_park_code] = target_w.get(bond_park_code, 0.0) + t_share
        if g_share > 0.01:
            target_w[GOLD_CODE] = target_w.get(GOLD_CODE, 0.0) + g_share
        if shield and s_share > 0.01:
            target_w[shield] = target_w.get(shield, 0.0) + s_share

    band = float(getattr(g, 'rebal_band', 0.04))
    for c, pos in list(context.portfolio.positions.items()):
        if pos.total_amount <= 0:
            continue
        tw = float(target_w.get(c, 0.0))
        cw = float(pos.value) / total_val
        if tw == 0.0 or (cw - tw) > band:
            if _is_tradable(cur, c):
                order_target_value(c, tw * total_val)

    for c, tw in sorted(target_w.items(), key=lambda kv: kv[1]):
        if not _is_tradable(cur, c):
            continue
        cw = float(context.portfolio.positions[c].value) / total_val if c in context.portfolio.positions else 0.0
        if (tw - cw) > band:
            avail = float(context.portfolio.available_cash)
            cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
            want = tw * total_val * 0.995 - cur_v
            if want > 1000.0 and avail > 1000.0:
                order_target_value(c, cur_v + min(want, avail * 0.99))

    record(
        equity_wt=round(invested * 100.0, 2),
        regime_cap=round(regime_cap * 100.0, 1),
    )
