# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track A: 跨资产时序动量（CTA-Lite / TSMOM）v15（HERC+Moskowitz超额三合一 / 因果拥挤度与吸收率守卫 / Phase 3 REITs+能源+新兴市场正交扩展）
=========================================================================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 14 在 Track A 收获三项彼此正交的显著进化：
    1. **`w14_a2`**（`comm13_split_cb` + 四象限席位上限 `max_cn=2, max_comm=2, max_fx=2`）：修复了美欧日 84% 拥挤缺陷，11 年达 **`+8.48% / -5.72% / Calmar 1.484 / Sharpe 1.653 / 11/11`**；
    2. **`w14_a3`**（`risk_mode='hrp_budget'` HERC 趋势预算 HRP）：防止相关簇重复分配风险预算，将 11 年回撤压至赛道历史最低 **`-4.15%`（`Calmar 1.803 / uw=226d / corr_v2=0.385`）**；
    3. **`w14_a4`**（`trend_excess_mode='excess_cash'` Moskowitz 纯超额动量）：统一减去同期 `511880` 短融基准，斩获 **`+9.00% CAGR / ΔSharpe=+0.2049`**。
  v15 在严格无未来函数下验证三项渐进式突破：
    1. **三强协同合并（`w15_a9`）**：将 `comm13_split_cb + cluster_caps`（`w14_a2`）+ `hrp_budget`（`w14_a3`）+ `excess_cash`（`w14_a4`）合并并适度释放 `target_vol_ann=0.080`，检验低回撤树结构能否与纯超额动量形成 1+1>2；
    2. **因果成交额拥挤度与跨资产吸收率守卫（`crowding_mode='turnover_taper'`, `absorption_guard=True`, `w15_a10`）**：
       引入 `engine/crowding_monitor.py` 严格因果函数：当单资产 20 日成交额占比升至过去 252 日 `>=90` 分位（散户/资金拥挤见顶）时将其趋势分值乘以 `0.60` 降权；当跨资产 60 日特征值吸收率 `absorption_zscore >= 1.5` 或 `AR >= 0.65`（系统性去杠杆同涨同跌）时将 `target_vol_ann` 乘以 `0.78` 切入短债盾牌；
    3. **Phase 3 正交资产全池扩展（`universe_mode='comm16_phase3_reit'`, `w15_a11`）**：
       在保留 `w14_a2` 基础上自动探测 **中国公募 REITs 篮子（`508056/508000/180101/180201/180801/508006`）**、**新兴与能源 QDII/LOF（印度 `164824` / 东南亚 `513730` / 沙特 `520830` / 标普油气 `159518` / 原油 `501018` / 白银 `161226` / 港股红利 `513690`）** 与 **30Y/公司债/地方债精细久期（`511130/511030/511270`）**（离线仓未部署 Phase 3 时自动回退，零报错）。

严格防未来函数设计：
  - 所有收盘价与成交额 `money` 均通过 `attribute_history(..., df=True)` 取 T-1 截断数据，并调用严格因果的 `compute_turnover_crowding_pct` / `compute_cross_asset_absorption`；
  - 全部跨时区 QDII 与商品 LOF（`513xxx/164824/161226/501018/520830/159518`）溢价率显式取 T-2（`count=3, iloc[-2]` 或 `timedelta(days=2)`）滞后保护。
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
from models.allocation import hierarchical_risk_parity_hrp, ledoit_wolf_cov, risk_parity_erc


__QUANT_META__ = {
    'name': 'Track A: 跨资产时序动量 CTA-Lite v15',
    'category': 'factory_track_a',
    'description': 'TSMOM v15：HERC+excess_cash+split_cb协同、因果成交额拥挤度与吸收率守卫、Phase3 REITs/能源/新兴市场正交扩展',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

CROSS_TZ_QDII_PREFIXES = (
    '513', '159920', '159941', '159605', '159632', '159509', '159501',
    '164824', '161226', '501018', '160723', '161129', '520830', '159518',
)
SHORT_SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
CN_EQUITY_CODES = {
    '510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG',
    '515080.XSHG', '515100.XSHG', '159201.XSHE',
}
BOND_CANDIDATES = [
    '511090.XSHG', '511130.XSHG', '511260.XSHG', '511220.XSHG',
    '511010.XSHG', '511030.XSHG', '511270.XSHG',
]
BOND_CODE_SET = set(BOND_CANDIDATES)
COMM_GOLD_CODES = {
    '518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE',
    '161226.XSHE', '501018.XSHG', '159518.XSHE',
}
FX_QDII_CODES = {
    '513500.XSHG', '513100.XSHG', '513520.XSHG', '513030.XSHG',
    '164824.XSHE', '513730.XSHG', '520830.XSHG', '513690.XSHG',
}
REIT_CODES = {
    '508056.XSHG', '508000.XSHG', '180101.XSHE', '180201.XSHE',
    '180801.XSHE', '508006.XSHG', '508001.XSHG', '180301.XSHE',
}
CASH_HURDLE_REF = '511880.XSHG'

UNIVERSE_NON_BOND = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('黄金避险', ['518880.XSHG']),
    ('商品豆粕', ['159985.XSHE']),
    ('商品有色', ['159980.XSHE']),
    ('商品能化', ['159981.XSHE']),
    ('美股标普', ['513500.XSHG']),
    ('美股纳指', ['513100.XSHG']),
    ('亚欧QDII', ['513520.XSHG', '513030.XSHG']),
]

UNIVERSE_NON_BOND_SPLIT_CB = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('可转债凸', ['511380.XSHG']),
    ('黄金避险', ['518880.XSHG']),
    ('商品豆粕', ['159985.XSHE']),
    ('商品有色', ['159980.XSHE']),
    ('商品能化', ['159981.XSHE']),
    ('商品白银', ['161226.XSHE']),
    ('全球原油', ['501018.XSHG']),
    ('美股标普', ['513500.XSHG']),
    ('美股纳指', ['513100.XSHG']),
    ('欧洲德国', ['513030.XSHG']),
    ('亚太日经', ['513520.XSHG']),
    ('新兴印度', ['164824.XSHE']),
]

UNIVERSE_NON_BOND_PHASE3_REIT = UNIVERSE_NON_BOND_SPLIT_CB + [
    ('A股自由现金流', ['159201.XSHE', '515100.XSHG']),
    ('公募REITs产权', ['508056.XSHG', '508000.XSHG', '180101.XSHE']),
    ('公募REITs特许', ['180201.XSHE', '508006.XSHG', '180801.XSHE']),
    ('标普油气', ['159518.XSHE']),
    ('东盟沙特', ['513730.XSHG', '520830.XSHG']),
    ('港股红利', ['513690.XSHG']),
]

UNIVERSE_COMM9 = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('利率国债', ['511260.XSHG', '511010.XSHG']),
    ('黄金避险', ['518880.XSHG']),
    ('商品豆粕', ['159985.XSHE']),
    ('商品有色', ['159980.XSHE']),
    ('商品能化', ['159981.XSHE']),
    ('美股标普', ['513500.XSHG']),
    ('美股纳指', ['513100.XSHG']),
    ('亚欧QDII', ['513520.XSHG', '513030.XSHG']),
]

UNIVERSE_COMM11_CREDIT = UNIVERSE_COMM9 + [
    ('信用城投', ['511220.XSHG']),
    ('超长国债', ['511090.XSHG']),
]


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.universe_mode = 'comm13_split_cb'       # 'comm11_credit' | 'comm13_split_cb' | 'comm16_phase3_reit'
    g.bond_bucket_mode = 'best_bond_single'   # 'multi_bucket' | 'best_bond_single'
    g.bond_hurdle_mode = 'excess_short_bond'  # 'none' | 'excess_short_bond'
    g.bond_hurdle_win = 48
    g.trend_excess_mode = 'raw'               # 'raw' | 'excess_cash'
    g.max_bond_slots = 0
    g.max_cn_slots = 2
    g.max_comm_slots = 2
    g.max_fx_slots = 2
    g.max_reit_slots = 1
    g.trend_windows = '24,60,120,240'
    g.rebalance_freq = 'monthly'
    g.vol_window = 60
    g.vol_mode = 'downside_ewma30'            # 'sma' | 'ewma30' | 'downside_ewma30'
    g.trend_mode = 'dual_speed_agree'         # 'continuous_z' | 'dual_speed_agree'
    g.risk_mode = 'hrp_budget'                # 'erc_ortho' | 'hrp_budget' | 'vol_weighted'
    g.crowding_mode = 'none'                  # 'none' | 'turnover_taper'
    g.crowding_hist_win = 252
    g.crowding_min_periods = 60
    g.crowding_pct_thresh = 90.0
    g.crowding_penalty = 0.60
    g.absorption_guard = False
    g.ar_corr_win = 60
    g.ar_z_win = 252
    g.ar_z_thresh = 1.50
    g.ar_hard_thresh = 0.65
    g.ar_vol_scale = 0.78
    g.target_vol_ann = 0.075
    g.concentrate_alpha = 0.50
    g.select_top_k = 5
    g.ortho_cn_tilt = 0.20
    g.max_single_weight = 0.26
    g.qdii_hard_halt = 6.0
    g.rebal_band = 0.025
    g.cost_stress_mult = 1.0

    g._week_counter = 0
    g.asset_groups = {
        'A股趋势': ['510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG', '515080.XSHG', '515100.XSHG', '159201.XSHE'],
        '国债信用转债': ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511130.XSHG', '511220.XSHG', '511030.XSHG', '511270.XSHG', '511380.XSHG'],
        '商品黄金': ['518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE', '161226.XSHE', '501018.XSHG', '159518.XSHE'],
        '海外趋势': ['513500.XSHG', '513100.XSHG', '513520.XSHG', '513030.XSHG', '164824.XSHE', '513730.XSHG', '520830.XSHG', '513690.XSHG'],
        '公募REITs': ['508056.XSHG', '508000.XSHG', '180101.XSHE', '180201.XSHE', '508006.XSHG', '180801.XSHE'],
        '短债现金': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_weekly(on_weekly_tick, weekday=1, time='open')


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


def _get_t2_premium_pct(context, code):
    if not code.startswith(CROSS_TZ_QDII_PREFIXES):
        return 0.0
    try:
        df = get_extras('premium_rate', [code], end_date=context.previous_date, count=3, df=True)
        if df is not None and not df.empty and code in df.columns:
            ser = df[code].dropna()
            if len(ser) >= 2:
                return float(ser.iloc[-2])
    except Exception:
        pass
    try:
        t2_end = context.previous_date - datetime.timedelta(days=2)
        nav = get_extras('unit_net_value', [code], end_date=t2_end, count=5, df=True)
        if nav is not None and not nav.empty and code in nav.columns:
            s_nav = nav[code].dropna()
            if len(s_nav) > 0:
                dt_idx = s_nav.index[-1]
                px = get_price(code, end_date=dt_idx, count=1, fields=['close'], fq=None)
                if px is not None and not px.empty:
                    c_val = float(px['close'].iloc[-1])
                    n_val = float(s_nav.iloc[-1])
                    if n_val > 0 and np.isfinite(c_val):
                        return (c_val / n_val - 1.0) * 100.0
    except Exception:
        pass
    return 0.0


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


def _calc_trend_score(
    closes,
    windows,
    vol_ann,
    trend_mode,
    cash_closes=None,
    trend_excess_mode='raw',
):
    use_ex_cash = str(trend_excess_mode).lower() == 'excess_cash'
    sig_vals = []
    pos_flags = []
    sh_vals = []
    for w in windows:
        if len(closes) > w and closes.iloc[-1 - w] > 0:
            r_w = float(closes.iloc[-1] / closes.iloc[-1 - w] - 1.0)
            if use_ex_cash and cash_closes is not None and len(cash_closes) > w and cash_closes.iloc[-1 - w] > 0:
                rf_w = float(cash_closes.iloc[-1] / cash_closes.iloc[-1 - w] - 1.0)
                r_w -= rf_w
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
    trend_excess_mode='raw',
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
        sc, raw_sh = _calc_trend_score(
            closes,
            windows,
            vol_ann,
            trend_mode,
            cash_closes=cash_closes,
            trend_excess_mode=trend_excess_mode,
        )
        if use_hurdle and sc <= 0.0:
            continue
        if raw_sh > best_sh:
            best_sh = raw_sh
            best_code = code
    return best_code


def _asset_cluster(code):
    if code in BOND_CODE_SET:
        return 'bond'
    if code in CN_EQUITY_CODES:
        return 'cn'
    if code in COMM_GOLD_CODES:
        return 'comm'
    if code in FX_QDII_CODES:
        return 'fx'
    if code in REIT_CODES:
        return 'reit'
    return 'other'


def _pick_top_k_with_cluster_caps(
    pos_cands,
    sharpe_ranks,
    top_k,
    max_bond_slots=0,
    max_cn_slots=0,
    max_comm_slots=0,
    max_fx_slots=0,
    max_reit_slots=0,
):
    ordered = sorted(pos_cands, key=lambda c: sharpe_ranks.get(c, 0.0), reverse=True)
    if top_k <= 0:
        return set(ordered)
    caps = {
        'bond': int(max_bond_slots or 0),
        'cn': int(max_cn_slots or 0),
        'comm': int(max_comm_slots or 0),
        'fx': int(max_fx_slots or 0),
        'reit': int(max_reit_slots or 0),
    }
    if all(v <= 0 for v in caps.values()):
        return set(ordered[:top_k])
    picked = []
    counts = {'bond': 0, 'cn': 0, 'comm': 0, 'fx': 0, 'reit': 0, 'other': 0}
    for c in ordered:
        if len(picked) >= top_k:
            break
        cl = _asset_cluster(c)
        cap_c = caps.get(cl, 0)
        if cap_c > 0 and counts.get(cl, 0) >= cap_c:
            continue
        counts[cl] = counts.get(cl, 0) + 1
        picked.append(c)
    return set(picked)


def _solve_erc_cluster_weights(rets_map, scores, cn_tilt, max_single):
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


def _solve_hrp_budget_weights(rets_map, scores, cn_tilt, max_single):
    act_codes = [c for c, sc in scores.items() if sc > 0.0 and c in rets_map]
    if not act_codes:
        return {}
    if len(act_codes) == 1:
        c0 = act_codes[0]
        return {c0: min(max_single, float(scores[c0]))}

    mat = np.column_stack([rets_map[c] for c in act_codes])
    cov_ann = ledoit_wolf_cov(mat, annualize=244.0)
    w_hrp = hierarchical_risk_parity_hrp(cov_ann, is_cov=True)
    tilted = []
    for c, wh in zip(act_codes, w_hrp):
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        tilted.append(max(1e-6, float(wh) * float(scores[c]) * mult))
    tot = sum(tilted)
    if tot <= 0:
        return {}
    return {c: min(max_single, float(t / tot)) for c, t in zip(act_codes, tilted)}


def _compute_causal_crowding_mults(money_map, hist_win=252, min_periods=60, pct_thresh=90.0, penalty=0.60):
    if not money_map or len(money_map) < 2:
        return {}
    mdf = pd.DataFrame(money_map).sort_index()
    mdf = mdf.iloc[-(int(hist_win) + 25):]
    pct_df = compute_turnover_crowding_pct(
        mdf,
        short_win=20,
        hist_win=int(hist_win),
        min_periods=int(min_periods),
    )
    if pct_df is None or pct_df.empty:
        return {}
    last_row = pct_df.iloc[-1]
    out = {}
    for c, val in last_row.items():
        if np.isfinite(val) and float(val) >= float(pct_thresh):
            out[str(c)] = float(penalty)
        else:
            out[str(c)] = 1.0
    return out


def _compute_causal_absorption_scale(hist_map, corr_win=60, z_win=252, z_thresh=1.50, hard_ar=0.65, vol_scale=0.78):
    if len(hist_map) < 3:
        return 1.0, 0.0, 0.0
    px_df = pd.DataFrame(hist_map).sort_index()
    ret_df = px_df.pct_change().iloc[-(int(z_win) + int(corr_win) + 5):]
    ab_df = compute_cross_asset_absorption(ret_df, corr_win=int(corr_win), z_win=int(z_win), min_assets=3)
    if ab_df is None or ab_df.empty:
        return 1.0, 0.0, 0.0
    last_ar = ab_df['absorption_ratio'].iloc[-1]
    last_z = ab_df['absorption_zscore'].iloc[-1]
    ar_v = float(last_ar) if np.isfinite(last_ar) else 0.0
    z_v = float(last_z) if np.isfinite(last_z) else 0.0
    triggered = (np.isfinite(last_z) and z_v >= float(z_thresh)) or (np.isfinite(last_ar) and ar_v >= float(hard_ar))
    return (float(vol_scale) if triggered else 1.0), ar_v, z_v


def on_weekly_tick(context):
    freq = str(getattr(g, 'rebalance_freq', 'monthly')).lower()
    if freq == 'monthly':
        cur_ym = (context.current_dt.year, context.current_dt.month)
        if getattr(g, '_last_rebal_ym', None) == cur_ym:
            return
        g._last_rebal_ym = cur_ym
    elif freq == 'biweekly':
        g._week_counter = int(getattr(g, '_week_counter', 0)) + 1
        if g._week_counter % 2 == 0:
            return
    rebalance_tsmom_v15(context)


def rebalance_tsmom_v15(context):
    cur = get_current_data()
    u_mode = str(getattr(g, 'universe_mode', 'comm13_split_cb')).lower()
    b_mode = str(getattr(g, 'bond_bucket_mode', 'best_bond_single')).lower()
    hurdle_mode = str(getattr(g, 'bond_hurdle_mode', 'excess_short_bond')).lower()
    hurdle_win = max(20, int(getattr(g, 'bond_hurdle_win', 48)))
    trend_ex_mode = str(getattr(g, 'trend_excess_mode', 'raw')).lower()
    max_b_slots = int(getattr(g, 'max_bond_slots', 0) or 0)
    max_cn_slots = int(getattr(g, 'max_cn_slots', 2) or 0)
    max_comm_slots = int(getattr(g, 'max_comm_slots', 2) or 0)
    max_fx_slots = int(getattr(g, 'max_fx_slots', 2) or 0)
    max_reit_slots = int(getattr(g, 'max_reit_slots', 1) or 0)
    windows = [int(x.strip()) for x in str(getattr(g, 'trend_windows', '24,60,120,240')).split(',') if x.strip()]
    max_win = max(windows) if windows else 240
    vol_win = int(getattr(g, 'vol_window', 60))
    vol_mode = str(getattr(g, 'vol_mode', 'downside_ewma30')).lower()
    trend_mode = str(getattr(g, 'trend_mode', 'dual_speed_agree')).lower()
    risk_mode = str(getattr(g, 'risk_mode', 'hrp_budget')).lower()
    cn_tilt = float(getattr(g, 'ortho_cn_tilt', 0.20))

    crowd_mode = str(getattr(g, 'crowding_mode', 'none')).lower()
    crowd_hw = int(getattr(g, 'crowding_hist_win', 252))
    ab_guard = bool(getattr(g, 'absorption_guard', False))
    ab_z_win = int(getattr(g, 'ar_z_win', 252))
    ab_corr_win = int(getattr(g, 'ar_corr_win', 60))

    need_bars = max(max_win + 5, vol_win + 5, hurdle_win + 10, 75)
    if crowd_mode == 'turnover_taper':
        need_bars = max(need_bars, crowd_hw + 25)
    if ab_guard:
        need_bars = max(need_bars, ab_z_win + ab_corr_win + 5)

    cash_closes = None
    if (hurdle_mode == 'excess_short_bond' or trend_ex_mode == 'excess_cash') and _is_tradable(cur, CASH_HURDLE_REF):
        cash_bars = max(need_bars, hurdle_win + 10)
        cdf = attribute_history(CASH_HURDLE_REF, cash_bars, '1d', ['close'], skip_paused=True, df=True)
        if cdf is not None and len(cdf) >= hurdle_win + 2:
            cash_closes = cdf['close'].dropna().astype(float)

    active_assets = []
    hist_map = {}
    money_map = {}

    if b_mode == 'best_bond_single':
        if u_mode == 'comm16_phase3_reit':
            uni = UNIVERSE_NON_BOND_PHASE3_REIT
        elif u_mode == 'comm13_split_cb':
            uni = UNIVERSE_NON_BOND_SPLIT_CB
        else:
            uni = UNIVERSE_NON_BOND

        bond_series = {}
        bond_money = {}
        for bc in BOND_CANDIDATES:
            if not _is_tradable(cur, bc):
                continue
            df = attribute_history(bc, need_bars, '1d', ['close', 'money'], skip_paused=True, df=True)
            if df is None or len(df) < max(vol_win + 2, 65):
                continue
            closes = df['close'].dropna().astype(float)
            if len(closes) >= max(vol_win + 2, 65) and closes.iloc[-1] > 0:
                bond_series[bc] = closes
                if 'money' in df.columns:
                    bond_money[bc] = df['money'].astype(float)
        best_bond = _select_best_bond_from_series(
            bond_series,
            windows,
            vol_win,
            vol_mode,
            trend_mode,
            cash_closes=cash_closes,
            hurdle_mode=hurdle_mode,
            hurdle_win=hurdle_win,
            trend_excess_mode=trend_ex_mode,
        )
        if best_bond:
            active_assets.append(best_bond)
            hist_map[best_bond] = bond_series[best_bond]
            if best_bond in bond_money:
                money_map[best_bond] = bond_money[best_bond]
    else:
        if u_mode == 'comm16_phase3_reit':
            uni = UNIVERSE_NON_BOND_PHASE3_REIT + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG', '511130.XSHG'])]
        elif u_mode == 'comm13_split_cb':
            uni = UNIVERSE_NON_BOND_SPLIT_CB + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG'])]
        elif u_mode == 'comm11_credit':
            uni = UNIVERSE_COMM11_CREDIT
        else:
            uni = UNIVERSE_COMM9

    for _, cands in uni:
        for c in cands:
            if not _is_tradable(cur, c):
                continue
            df = attribute_history(c, need_bars, '1d', ['close', 'money'], skip_paused=True, df=True)
            if df is None or len(df) < max(vol_win + 2, 65):
                continue
            closes = df['close'].dropna().astype(float)
            if len(closes) < max(vol_win + 2, 65) or closes.iloc[-1] <= 0:
                continue
            active_assets.append(c)
            hist_map[c] = closes
            if 'money' in df.columns:
                money_map[c] = df['money'].astype(float)
            break

    if not active_assets:
        return

    crowd_mults = {}
    if crowd_mode == 'turnover_taper':
        crowd_mults = _compute_causal_crowding_mults(
            money_map,
            hist_win=crowd_hw,
            min_periods=int(getattr(g, 'crowding_min_periods', 60)),
            pct_thresh=float(getattr(g, 'crowding_pct_thresh', 90.0)),
            penalty=float(getattr(g, 'crowding_penalty', 0.60)),
        )

    inv_vols = {}
    trend_scores = {}
    sharpe_ranks = {}
    rets_df_dict = {}
    for c in active_assets:
        s = hist_map[c]
        rets = s.pct_change().dropna()
        if len(rets) < vol_win:
            continue
        vol_ann = _calc_vol_ann(rets, vol_win, vol_mode)
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        inv_vols[c] = (1.0 / vol_ann) * mult
        rets_df_dict[c] = rets.iloc[-vol_win:].values

        score, raw_sh = _calc_trend_score(
            s,
            windows,
            vol_ann,
            trend_mode,
            cash_closes=cash_closes,
            trend_excess_mode=trend_ex_mode,
        )
        if hurdle_mode == 'excess_short_bond' and c in BOND_CODE_SET:
            if not _passes_bond_cash_hurdle(s, cash_closes, hurdle_win=hurdle_win):
                score = 0.0
        score *= crowd_mults.get(c, 1.0)
        sharpe_ranks[c] = raw_sh * mult * crowd_mults.get(c, 1.0)

        prem = _get_t2_premium_pct(context, c)
        if prem >= float(getattr(g, 'qdii_hard_halt', 6.0)):
            score = 0.0
        elif prem >= 3.0:
            score *= 0.5
        trend_scores[c] = score

    if not inv_vols:
        return

    top_k = int(getattr(g, 'select_top_k', 0) or 0)
    if top_k > 0:
        pos_cands = [c for c in inv_vols if trend_scores.get(c, 0.0) > 0.0]
        keep_set = _pick_top_k_with_cluster_caps(
            pos_cands,
            sharpe_ranks,
            top_k,
            max_bond_slots=max_b_slots,
            max_cn_slots=max_cn_slots,
            max_comm_slots=max_comm_slots,
            max_fx_slots=max_fx_slots,
            max_reit_slots=max_reit_slots,
        )
        for c in list(trend_scores.keys()):
            if c not in keep_set:
                trend_scores[c] = 0.0

    max_single = float(getattr(g, 'max_single_weight', 0.26))
    alpha = float(np.clip(float(getattr(g, 'concentrate_alpha', 0.50)), 0.0, 1.0))

    total_iv = sum(inv_vols.values())
    w_base = {c: min((inv_vols[c] / total_iv) * trend_scores.get(c, 0.0), max_single) for c in inv_vols}

    if risk_mode == 'hrp_budget':
        w_conc = _solve_hrp_budget_weights(rets_df_dict, trend_scores, cn_tilt, max_single)
        act_frac = float(np.mean([1.0 if trend_scores.get(c, 0.0) > 0.0 else 0.0 for c in inv_vols]))
        if len(w_conc) > 0 and act_frac < 0.35:
            scale_c = max(0.50, act_frac / 0.35)
            w_conc = {k: v * scale_c for k, v in w_conc.items()}
    elif risk_mode == 'erc_ortho':
        w_conc = _solve_erc_cluster_weights(rets_df_dict, trend_scores, cn_tilt, max_single)
        act_frac = float(np.mean([1.0 if trend_scores.get(c, 0.0) > 0.0 else 0.0 for c in inv_vols]))
        if len(w_conc) > 0 and act_frac < 0.35:
            scale_c = max(0.50, act_frac / 0.35)
            w_conc = {k: v * scale_c for k, v in w_conc.items()}
    else:
        act_scores = {c: inv_vols[c] * trend_scores.get(c, 0.0) for c in inv_vols if trend_scores.get(c, 0.0) > 0.0}
        act_sum = sum(act_scores.values())
        w_conc = {c: min(act_scores.get(c, 0.0) / act_sum, max_single) for c in inv_vols} if act_sum > 0 else {c: 0.0 for c in inv_vols}

    raw_w = {}
    for c in inv_vols:
        w = (1.0 - alpha) * w_base.get(c, 0.0) + alpha * w_conc.get(c, 0.0)
        if w > 0.01:
            raw_w[c] = w

    target_vol = float(getattr(g, 'target_vol_ann', 0.075))
    ar_val = 0.0
    if ab_guard:
        ab_scale, ar_val, _ = _compute_causal_absorption_scale(
            hist_map,
            corr_win=ab_corr_win,
            z_win=ab_z_win,
            z_thresh=float(getattr(g, 'ar_z_thresh', 1.50)),
            hard_ar=float(getattr(g, 'ar_hard_thresh', 0.65)),
            vol_scale=float(getattr(g, 'ar_vol_scale', 0.78)),
        )
        target_vol *= ab_scale

    if target_vol > 0.0 and raw_w:
        codes = list(raw_w.keys())
        mat = np.column_stack([rets_df_dict[c] for c in codes])
        cov_ann = np.cov(mat, rowvar=False) * 252.0
        w_vec = np.array([raw_w[c] for c in codes], dtype=float)
        port_var = float(w_vec @ cov_ann @ w_vec) if cov_ann.ndim == 2 else float(cov_ann) * float(w_vec[0] ** 2)
        port_vol = float(np.sqrt(max(port_var, 1e-10)))
        if port_vol > target_vol:
            scale = target_vol / port_vol
            raw_w = {c: v * scale for c, v in raw_w.items()}

    tot_r = sum(raw_w.values())
    if tot_r > 0.985:
        sc = 0.985 / tot_r
        raw_w = {c: v * sc for c, v in raw_w.items()}

    invested = sum(raw_w.values())
    rem = max(0.0, 0.985 - invested)
    shield = None
    for sc in SHORT_SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            shield = sc
            break
    if shield and rem > 0.01:
        raw_w[shield] = raw_w.get(shield, 0.0) + rem

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    band = float(getattr(g, 'rebal_band', 0.025))
    cur_w = {
        code: float(pos.value) / total_val
        for code, pos in context.portfolio.positions.items()
        if pos.total_amount > 0
    }

    all_codes = set(cur_w.keys()) | set(raw_w.keys())
    sells = []
    buys = []
    for c in all_codes:
        tw = float(raw_w.get(c, 0.0))
        cw = float(cur_w.get(c, 0.0))
        if tw == 0.0 and cw > 0.0:
            sells.append((c, 0.0))
        elif abs(tw - cw) >= band:
            if tw < cw:
                sells.append((c, tw))
            else:
                buys.append((c, tw))

    for c, tw in sells:
        if _is_tradable(cur, c):
            order_target_value(c, tw * total_val)

    for c, tw in sorted(buys, key=lambda kv: kv[1]):
        if not _is_tradable(cur, c):
            continue
        avail = float(context.portfolio.available_cash)
        cur_pos_val = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        want_val = tw * total_val * 0.995
        delta = want_val - cur_pos_val
        if delta > 1000.0 and avail > 1000.0:
            order_target_value(c, cur_pos_val + min(delta, avail * 0.99))

    record(
        risky_wt=round(invested * 100.0, 2),
        shield_wt=round(rem * 100.0, 2),
        ar_ratio=round(ar_val, 3),
    )
