# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track A: 跨资产时序动量（CTA-Lite / TSMOM）v24（下行半方差协方差 HRP + 左尾 CVaR 倾斜 + 政金国开债梯）
========================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 27–28 验证了 `w27_a8`（`comm19_em_split_energy` + `id_tilt` + `hrp_budget`）在 100k/250k/1M/3x/2018 全维压测稳守
  **`-3.29% ~ -3.57%` MaxDD、`Calmar 1.75 ~ 1.93`、`8/8` 正年（🟢 GREEN）**，消融测试（`w28_a5/a6`）证实 `id_tilt` 对大宗商品脉冲滤噪有效。
  但现役 `_solve_hrp_budget_weights` 仍采用对称 `ledoit_wolf_cov`（将上行突破波动与下行崩盘波动等同惩罚，低估黄金/能源/印度的上行凸性），
  且未对 `comm19_em_split_energy` 原油/白银/新兴资产的 5% 左尾跳空风险做预算倾斜。
  `v24` 严格遵守奥卡姆剃刀零参数膨胀原则（默认向后兼容 `v23`），仅引入两项纯正交结构机制：
    1. **`risk_mode = 'hrp_downside_cvar'`**：采用 `0.5 * Ledoit-Wolf + 0.5 * Downside-Semivariance` 协方差做 HRP 层次聚类，
       并按因果 5% 左尾 Expected Shortfall（CVaR95）平滑倾斜权重（`0.65 * w_hrp + 0.35 * w_cvar`），不罚上行凸性且严控大宗左尾；
    2. **`bond_pool_mode = 'clean4_cdb'`**：将 Phase 3 政金/国开债梯（`511580.XSHG / 159649.XSHE`）精准接入洁净 4 债池，
       替代 `BASE9` 中冷门低流动性短债，测试利率轮动护城河。

严格防未来函数设计：
  - 所有收盘价与成交额 `money` 均基于 `attribute_history(..., df=True)` T-1 截断数据，并调用 `engine/crowding_monitor.py` 严格因果函数；
  - 跨时区 QDII 与商品 LOF 溢价严格基于 `get_trade_days(end_date=context.previous_date, count=2)[0]` 精确 T-2 滞后保护。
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
    'name': 'Track A: 跨资产时序动量 CTA-Lite v24',
    'category': 'factory_track_a',
    'description': 'TSMOM v24：下行半方差HRP + 因果5%左尾CVaR倾斜(hrp_downside_cvar) + 政金国开债梯(clean4_cdb)',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

LOT_BUFFER = 1.02
CROSS_TZ_QDII_PREFIXES = (
    '513', '159920', '159941', '159605', '159632', '159509', '159501',
    '164824', '161226', '501018', '160723', '161129', '520830', '159518',
)
DOMESTIC_PREMIUM_CODES = {'518880.XSHG', '159934.XSHE', '159985.XSHE', '159980.XSHE', '159981.XSHE'}
SHORT_SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
CN_EQUITY_CODES = {
    '510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG',
    '515080.XSHG', '515100.XSHG', '159201.XSHE', '512890.XSHG',
}
BOND_CANDIDATES_BASE9 = [
    '511090.XSHG', '511130.XSHG', '511260.XSHG', '511220.XSHG',
    '511010.XSHG', '511030.XSHG', '511270.XSHG', '511520.XSHG', '511060.XSHG',
]
BOND_CANDIDATES_CLEAN4_CDB = [
    '511090.XSHG', '511260.XSHG', '511220.XSHG', '511010.XSHG', '511580.XSHG', '159649.XSHE',
]
BOND_CANDIDATES = BOND_CANDIDATES_BASE9 + ['159649.XSHE', '511580.XSHG']
BOND_CODE_SET = set(BOND_CANDIDATES)
COMM_GOLD_CODES = {
    '518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE',
    '161226.XSHE', '501018.XSHG', '161129.XSHE', '159518.XSHE', '517520.XSHG',
}
SAFE_HAVEN_AR_EXCL = BOND_CODE_SET | {'518880.XSHG', '159934.XSHE'}
FX_QDII_CODES = {
    '513500.XSHG', '513100.XSHG', '513520.XSHG', '513030.XSHG', '513080.XSHG',
    '513530.XSHG', '159920.XSHE', '513050.XSHG', '513180.XSHG',
    '164824.XSHE', '513730.XSHG', '520830.XSHG', '513690.XSHG', '513880.XSHG',
}
REIT_CODES = {
    '508056.XSHG', '508000.XSHG', '180101.XSHE', '180201.XSHE',
    '180801.XSHE', '508006.XSHG', '508001.XSHG', '180301.XSHE',
}
CASH_HURDLE_REF = '511880.XSHG'

UNIVERSE_NON_BOND_CLEAN_COMM9 = [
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

UNIVERSE_NON_BOND_REIT_INDIA_CLEAN = UNIVERSE_NON_BOND_CLEAN_COMM9 + [
    ('新兴印度', ['164824.XSHE']),
    ('港股红利', ['513690.XSHG', '513530.XSHG']),
    ('公募REITs产权', ['508056.XSHG', '508000.XSHG', '180101.XSHE']),
    ('公募REITs特许', ['180201.XSHE', '508006.XSHG', '180801.XSHE']),
    ('A股自由现金流', ['159201.XSHE', '515100.XSHG']),
]

UNIVERSE_NON_BOND_PHASE3_CLEAN = UNIVERSE_NON_BOND_REIT_INDIA_CLEAN + [
    ('标普油气', ['159518.XSHE']),
    ('东盟沙特', ['513730.XSHG', '520830.XSHG']),
    ('亚太日经', ['513880.XSHG']),
]

UNIVERSE_NON_BOND_PHASE3_EM_SPLIT = UNIVERSE_NON_BOND_REIT_INDIA_CLEAN + [
    ('标普油气', ['159518.XSHE']),
    ('东盟科技', ['513730.XSHG']),
    ('沙特QDII', ['520830.XSHG']),
    ('亚太日经', ['513880.XSHG']),
]

UNIVERSE_NON_BOND_PHASE3_SPLIT = UNIVERSE_NON_BOND_REIT_INDIA_CLEAN + [
    ('标普油气', ['159518.XSHE']),
    ('东盟科技', ['513730.XSHG']),
    ('沙特QDII', ['520830.XSHG']),
    ('亚太日经', ['513880.XSHG']),
    ('黄金矿业', ['517520.XSHG']),
]

UNIVERSE_NON_BOND_PHASE3_EM_ENERGY = UNIVERSE_NON_BOND_PHASE3_CLEAN + [
    ('全球原油', ['501018.XSHG', '161129.XSHE']),
    ('商品白银', ['161226.XSHE']),
]

UNIVERSE_NON_BOND_PHASE3_EM_SPLIT_ENERGY = UNIVERSE_NON_BOND_PHASE3_EM_SPLIT + [
    ('全球原油', ['501018.XSHG', '161129.XSHE']),
    ('商品白银', ['161226.XSHE']),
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

    g.universe_mode = 'comm17_phase3_em_split'     # 'comm11_credit' | 'comm14_reit_india_clean' | 'comm16_phase3_clean' | 'comm18_phase3_split' | 'comm17_phase3_em_energy' | 'comm19_em_split_energy'
    g.bond_pool_mode = 'legacy'               # 'legacy' | 'clean4_cdb'
    g.bond_bucket_mode = 'best_bond_single'
    g.bond_hurdle_mode = 'excess_short_bond'
    g.bond_hurdle_win = 48
    g.trend_excess_mode = 'raw'               # 'raw' | 'excess_cash'
    g.max_bond_slots = 1
    g.max_cn_slots = 2
    g.max_comm_slots = 2
    g.max_fx_slots = 3
    g.max_reit_slots = 1
    g.trend_windows = '24,60,120,240'
    g.rebalance_freq = 'monthly'
    g.vol_window = 60
    g.vol_mode = 'downside_ewma30'
    g.trend_mode = 'dual_speed_agree'
    g.trend_quality_mode = 'none'             # 'none' | 'id_tilt'
    g.risk_mode = 'hrp_budget'                # 'erc_ortho' | 'hrp_budget' | 'hrp_downside_cvar'
    g.crowding_mode = 'turnover_taper'        # 'none' | 'turnover_taper' | 'linear_taper'
    g.crowding_hist_win = 252
    g.crowding_min_periods = 60
    g.crowding_pct_thresh = 90.0
    g.crowding_lo_pct = 80.0
    g.crowding_hi_pct = 100.0
    g.crowding_penalty = 0.60
    g.absorption_guard = True
    g.absorption_mode = 'hard_step'           # 'hard_step' | 'soft_taper'
    g.ar_subset = 'all'                       # 'all' | 'risk_on'
    g.ar_soft_lo = 0.46
    g.ar_corr_win = 60
    g.ar_z_win = 252
    g.ar_z_thresh = 1.35
    g.ar_hard_thresh = 0.64
    g.ar_vol_scale = 0.78
    g.target_vol_ann = 0.085
    g.concentrate_alpha = 0.50
    g.select_top_k = 5
    g.ortho_cn_tilt = 0.20
    g.max_single_weight = 0.26
    g.qdii_hard_halt = 6.0
    g.rebal_band = 0.025
    g.cost_stress_mult = 1.0

    g._week_counter = 0
    g.asset_groups = {
        'A股宽基': ['510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG', '515080.XSHG', '515100.XSHG', '159201.XSHE'],
        '债券转债': ['511260.XSHG', '511010.XSHG', '511220.XSHG', '511090.XSHG', '511130.XSHG', '511030.XSHG', '511380.XSHG', '511520.XSHG', '511060.XSHG', '159649.XSHE', '511580.XSHG'],
        '黄金商品': ['518880.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE', '161226.XSHE', '501018.XSHG', '161129.XSHE', '159518.XSHE', '517520.XSHG'],
        '海外全球': ['513500.XSHG', '513100.XSHG', '513520.XSHG', '513030.XSHG', '513530.XSHG', '164824.XSHE', '513690.XSHG', '513730.XSHG', '520830.XSHG', '513880.XSHG'],
        '公募REITs': ['508056.XSHG', '508000.XSHG', '180101.XSHE', '180201.XSHE', '180801.XSHE', '508006.XSHG'],
        '短债盾牌': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_weekly(on_weekly_tick, weekday=1, time='open')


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


def _get_t2_premium_pct(context, code, t2_date=None):
    is_tz = code.startswith(CROSS_TZ_QDII_PREFIXES)
    if (not is_tz) and code not in DOMESTIC_PREMIUM_CODES:
        return 0.0
    query_end = (t2_date or _resolve_t2_trade_date(context.previous_date)) if is_tz else context.previous_date
    try:
        df = get_extras('premium_rate', [code], end_date=query_end, count=3, df=True)
        if df is not None and not df.empty and code in df.columns:
            ser = df[code].dropna()
            if len(ser) >= 1:
                return float(ser.iloc[-1])
    except Exception as e:
        try:
            log.warn(f'[PREMIUM_GUARD] get_extras(premium_rate) failed for {code}: {e}')
        except Exception:
            pass
    if is_tz:
        try:
            nav = get_extras('unit_net_value', [code], end_date=query_end, count=5, df=True)
            if nav is not None and not nav.empty and code in nav.columns:
                sn = nav[code].dropna()
                if len(sn) > 0:
                    px = get_price(code, end_date=sn.index[-1], count=1, fields=['close'], fq=None)
                    if px is not None and not px.empty:
                        cv = float(px['close'].iloc[-1])
                        nv = float(sn.iloc[-1])
                        if nv > 0 and np.isfinite(cv):
                            return (cv / nv - 1.0) * 100.0
        except Exception as e:
            try:
                log.warn(f'[PREMIUM_GUARD] unit_net_value fallback failed for {code}: {e}')
            except Exception:
                pass
    return 0.0


def _calc_vol_ann(rets, vol_win, vol_mode='downside_ewma30'):
    r = rets.iloc[-vol_win:]
    m = str(vol_mode).lower()
    if m in ('ewma30', 'downside_ewma30') and len(r) >= 10:
        alpha = 1.0 - np.exp(-np.log(2.0) / 30.0)
        w = (1.0 - alpha) ** np.arange(len(r) - 1, -1, -1, dtype=float)
        w /= w.sum()
        arr = r.values
        if m == 'downside_ewma30':
            neg = np.minimum(arr, 0.0)
            var_dn = float(2.0 * np.sum(w * (neg ** 2)))
            var_sym = float(np.sum(w * ((arr - np.sum(w * arr)) ** 2)))
            vol_ann = float(np.sqrt(max(0.75 * var_dn + 0.25 * var_sym, 1e-10) * 252.0))
        else:
            mu = float(np.sum(w * arr))
            vol_ann = float(np.sqrt(max(float(np.sum(w * ((arr - mu) ** 2))), 1e-10) * 252.0))
        return max(vol_ann, 0.025)
    return max(float(r.std() * np.sqrt(252.0)), 0.025)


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


def _calc_trend_score(closes, windows, vol_ann, trend_mode='dual_speed_agree', cash_closes=None, trend_excess_mode='raw'):
    use_ex = str(trend_excess_mode).lower() == 'excess_cash' and cash_closes is not None and len(cash_closes) > 10
    if use_ex:
        c_ali, ca_ali = closes.align(cash_closes, join='inner')
        if len(c_ali) < 20:
            use_ex = False

    zs = []
    shs = []
    for w in windows:
        if len(closes) <= w:
            continue
        r = float(closes.iloc[-1] / closes.iloc[-1 - w] - 1.0)
        if use_ex and len(c_ali) > w and c_ali.iloc[-1 - w] > 0 and ca_ali.iloc[-1 - w] > 0:
            r_a = float(c_ali.iloc[-1] / c_ali.iloc[-1 - w] - 1.0)
            r_c = float(ca_ali.iloc[-1] / ca_ali.iloc[-1 - w] - 1.0)
            r = r_a - r_c
        r_ann = r * (252.0 / float(w))
        sh = r_ann / max(vol_ann, 0.025)
        shs.append(sh)
        zs.append(float(np.tanh(sh / 1.5)))
    if not zs:
        return 0.0, 0.0

    raw_sh = float(np.mean(shs))
    if str(trend_mode).lower() == 'dual_speed_agree' and len(zs) >= 2:
        fast_z = float(np.mean(zs[:max(1, len(zs) // 2)]))
        slow_z = float(np.mean(zs[max(1, len(zs) // 2):]))
        if fast_z > 0.0 and slow_z > 0.0:
            sc = float(np.clip(0.5 * (fast_z + slow_z), 0.0, 1.0))
        elif slow_z > 0.05 and fast_z > -0.15:
            sc = float(np.clip(0.45 * slow_z, 0.0, 0.5))
        else:
            sc = 0.0
        return sc, raw_sh
    return float(np.clip(np.mean(zs), 0.0, 1.0)), raw_sh


def _passes_bond_cash_hurdle(bond_closes, cash_closes, hurdle_win=48):
    if bond_closes is None or len(bond_closes) <= hurdle_win:
        return True
    if cash_closes is None or len(cash_closes) <= hurdle_win:
        return float(bond_closes.iloc[-1] / bond_closes.iloc[-1 - hurdle_win] - 1.0) > 0.0
    b_ali, c_ali = bond_closes.align(cash_closes, join='inner')
    if len(b_ali) <= hurdle_win:
        return True
    rb = float(b_ali.iloc[-1] / b_ali.iloc[-1 - hurdle_win] - 1.0)
    rc = float(c_ali.iloc[-1] / c_ali.iloc[-1 - hurdle_win] - 1.0)
    return rb > rc


def _select_best_bond_from_series(
    bond_series_map,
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
    for code, closes in bond_series_map.items():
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


def _solve_erc_cluster_weights(rets_map, trend_scores, cn_tilt, max_single):
    act_codes = [c for c, sc in trend_scores.items() if sc > 0.0 and c in rets_map]
    if not act_codes:
        return {}
    if len(act_codes) == 1:
        c0 = act_codes[0]
        return {c0: min(max_single, float(trend_scores[c0]))}
    mat = np.column_stack([rets_map[c] for c in act_codes])
    cov_ann = ledoit_wolf_cov(mat, annualize=244.0)
    budgets = []
    for c in act_codes:
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        budgets.append(max(1e-4, float(trend_scores[c]) * mult))
    w_erc = risk_parity_erc(cov_ann, risk_budget=budgets)
    return {c: min(max_single, float(w)) for c, w in zip(act_codes, w_erc)}


def _calc_tsmom_cvar95_vec(mat):
    cvar_vals = []
    for j in range(mat.shape[1]):
        arr = np.sort(mat[:, j])
        k = max(2, int(np.ceil(0.05 * len(arr))))
        es = float(np.mean(arr[:k])) if len(arr) > 0 else 0.0
        cvar_vals.append(max(0.002, abs(min(0.0, es))))
    return np.asarray(cvar_vals, dtype=float)


def _solve_hrp_budget_weights(rets_map, trend_scores, cn_tilt, max_single, downside_cvar=False):
    act_codes = [c for c, sc in trend_scores.items() if sc > 0.0 and c in rets_map]
    if not act_codes:
        return {}
    if len(act_codes) == 1:
        c0 = act_codes[0]
        return {c0: min(max_single, float(trend_scores[c0]))}
    mat = np.column_stack([rets_map[c] for c in act_codes])
    cov_ann = ledoit_wolf_cov(mat, annualize=244.0)
    if downside_cvar and len(mat) >= 12:
        neg = np.minimum(mat, 0.0)
        cov_dn = (neg.T @ neg) / float(max(1, len(mat) - 1)) * 244.0 + 1e-8 * np.eye(mat.shape[1])
        cov_ann = 0.5 * cov_ann + 0.5 * cov_dn
    w_hrp = hierarchical_risk_parity_hrp(cov_ann, is_cov=True)
    if downside_cvar and len(mat) >= 20:
        cvar_v = _calc_tsmom_cvar95_vec(mat)
        inv_cvar = 1.0 / np.clip(cvar_v, 0.002, None)
        rel_safety = inv_cvar / np.mean(inv_cvar)
        w_tail = w_hrp * np.clip(rel_safety, 0.55, 1.45)
        if np.sum(w_tail) > 0:
            w_tail /= np.sum(w_tail)
            w_hrp = 0.65 * w_hrp + 0.35 * w_tail
            w_hrp /= np.sum(w_hrp)
    tilted = []
    for c, wh in zip(act_codes, w_hrp):
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        tilted.append(max(1e-6, float(wh) * float(trend_scores[c]) * mult))
    tot = sum(tilted)
    if tot <= 0:
        return {}
    return {c: min(max_single, float(t / tot)) for c, t in zip(act_codes, tilted)}


def _compute_causal_crowding_mults(
    money_map,
    mode='turnover_taper',
    hist_win=252,
    min_periods=60,
    pct_thresh=90.0,
    lo_pct=80.0,
    hi_pct=100.0,
    penalty=0.60,
):
    m = str(mode).lower()
    if m == 'none' or not money_map or len(money_map) < 2:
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
    mults = {}
    pen = float(np.clip(float(penalty), 0.20, 1.0))
    lo = float(lo_pct)
    span = max(1e-6, float(hi_pct) - lo)
    for c, val in last_row.items():
        cs = str(c)
        if not np.isfinite(val):
            mults[cs] = 1.0
            continue
        fv = float(val)
        if m == 'linear_taper':
            if fv <= lo:
                mults[cs] = 1.0
            else:
                frac = float(np.clip((fv - lo) / span, 0.0, 1.0))
                mults[cs] = float(1.0 - frac * (1.0 - pen))
        else:
            mults[cs] = pen if fv >= float(pct_thresh) else 1.0
    return mults


def _compute_causal_absorption_scale(
    hist_map, corr_win=60, z_win=252, z_thresh=1.35, hard_ar=0.72, vol_scale=0.78,
    mode='hard_step', ar_soft_lo=0.58, ar_subset='all',
):
    sub_map = hist_map
    if str(ar_subset).lower() == 'risk_on':
        sub_map = {k: v for k, v in hist_map.items() if k not in SAFE_HAVEN_AR_EXCL}
    if len(sub_map) < 3:
        sub_map = hist_map
    if len(sub_map) < 3:
        return 1.0, 0.0, 0.0
    px_df = pd.DataFrame(sub_map).sort_index()
    ret_df = px_df.pct_change(fill_method=None).iloc[-(int(z_win) + int(corr_win) + 5):]
    ab_df = compute_cross_asset_absorption(
        ret_df,
        corr_win=int(corr_win),
        z_win=int(z_win),
        min_assets=3,
    )
    if ab_df is None or ab_df.empty:
        return 1.0, 0.0, 0.0
    last_ar = ab_df['absorption_ratio'].iloc[-1]
    last_z = ab_df['absorption_zscore'].iloc[-1]
    ar_val = float(last_ar) if np.isfinite(last_ar) else 0.0
    z_val = float(last_z) if np.isfinite(last_z) else 0.0
    vs = float(np.clip(float(vol_scale), 0.30, 1.0))
    if str(mode).lower() == 'soft_taper':
        sc_ar = 1.0
        if np.isfinite(last_ar) and ar_val > float(ar_soft_lo):
            span = max(0.02, float(hard_ar) - float(ar_soft_lo))
            frac = float(np.clip((ar_val - float(ar_soft_lo)) / span, 0.0, 1.0))
            sc_ar = 1.0 - frac * (1.0 - vs)
        sc_z = 1.0
        z_lo = float(z_thresh) - 0.35
        if np.isfinite(last_z) and z_val > z_lo:
            frac_z = float(np.clip((z_val - z_lo) / 0.85, 0.0, 1.0))
            sc_z = 1.0 - frac_z * (1.0 - vs)
        return float(min(sc_ar, sc_z)), ar_val, z_val
    trig = (np.isfinite(last_z) and z_val >= float(z_thresh)) or (np.isfinite(last_ar) and ar_val >= float(hard_ar))
    return (vs if trig else 1.0), ar_val, z_val


def on_weekly_tick(context):
    g._week_counter = int(getattr(g, '_week_counter', 0)) + 1
    freq = str(getattr(g, 'rebalance_freq', 'monthly')).lower()
    if freq == 'biweekly':
        iso_y, iso_w, _ = context.current_dt.isocalendar()
        if (iso_y * 53 + iso_w) % 2 != 0:
            return
    elif freq == 'monthly':
        cur_m = context.current_dt.month
        if getattr(g, '_last_rebal_month', None) == cur_m:
            return
        g._last_rebal_month = cur_m
    rebalance_tsmom_v24(context)


def rebalance_tsmom_v24(context):
    cur = get_current_data()
    u_mode = str(getattr(g, 'universe_mode', 'comm17_phase3_em_split')).lower()
    b_mode = str(getattr(g, 'bond_bucket_mode', 'best_bond_single')).lower()
    hurdle_mode = str(getattr(g, 'bond_hurdle_mode', 'excess_short_bond')).lower()
    hurdle_win = max(20, int(getattr(g, 'bond_hurdle_win', 48)))
    trend_ex_mode = str(getattr(g, 'trend_excess_mode', 'raw')).lower()
    max_b_slots = int(getattr(g, 'max_bond_slots', 0) or 0)
    max_cn_slots = int(getattr(g, 'max_cn_slots', 2) or 0)
    max_comm_slots = int(getattr(g, 'max_comm_slots', 2) or 0)
    max_fx_slots = int(getattr(g, 'max_fx_slots', 3) or 0)
    max_reit_slots = int(getattr(g, 'max_reit_slots', 1) or 0)
    windows = [int(x.strip()) for x in str(getattr(g, 'trend_windows', '24,60,120,240')).split(',') if x.strip()]
    max_win = max(windows) if windows else 240
    vol_win = int(getattr(g, 'vol_window', 60))
    vol_mode = str(getattr(g, 'vol_mode', 'downside_ewma30')).lower()
    trend_mode = str(getattr(g, 'trend_mode', 'dual_speed_agree')).lower()
    risk_mode = str(getattr(g, 'risk_mode', 'hrp_budget')).lower()
    cn_tilt = float(getattr(g, 'ortho_cn_tilt', 0.20))

    crowd_mode = str(getattr(g, 'crowding_mode', 'turnover_taper')).lower()
    crowd_hw = int(getattr(g, 'crowding_hist_win', 252))
    ab_guard = bool(getattr(g, 'absorption_guard', True))
    ab_z_win = int(getattr(g, 'ar_z_win', 252))
    ab_corr_win = int(getattr(g, 'ar_corr_win', 60))

    need_bars = max(max_win + 5, vol_win + 5, hurdle_win + 10, 75)
    if crowd_mode != 'none':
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
        if u_mode == 'comm19_em_split_energy':
            uni = UNIVERSE_NON_BOND_PHASE3_EM_SPLIT_ENERGY
        elif u_mode == 'comm17_phase3_em_energy':
            uni = UNIVERSE_NON_BOND_PHASE3_EM_ENERGY
        elif u_mode == 'comm17_phase3_em_split':
            uni = UNIVERSE_NON_BOND_PHASE3_EM_SPLIT
        elif u_mode == 'comm18_phase3_split':
            uni = UNIVERSE_NON_BOND_PHASE3_SPLIT
        elif u_mode == 'comm16_phase3_clean':
            uni = UNIVERSE_NON_BOND_PHASE3_CLEAN
        elif u_mode == 'comm14_reit_india_clean':
            uni = UNIVERSE_NON_BOND_REIT_INDIA_CLEAN
        else:
            uni = UNIVERSE_NON_BOND_CLEAN_COMM9

        bond_series = {}
        bond_money = {}
        bp_mode = str(getattr(g, 'bond_pool_mode', 'legacy')).lower()
        if bp_mode == 'clean4_cdb':
            b_cands = BOND_CANDIDATES_CLEAN4_CDB
        elif u_mode in ('comm16_phase3_clean', 'comm17_phase3_em_split', 'comm19_em_split_energy', 'comm14_reit_india_clean'):
            b_cands = BOND_CANDIDATES_BASE9
        else:
            b_cands = BOND_CANDIDATES
        for bc in b_cands:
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
        if u_mode == 'comm19_em_split_energy':
            uni = UNIVERSE_NON_BOND_PHASE3_EM_SPLIT_ENERGY
        elif u_mode == 'comm17_phase3_em_energy':
            uni = UNIVERSE_NON_BOND_PHASE3_EM_ENERGY
        elif u_mode == 'comm17_phase3_em_split':
            uni = UNIVERSE_NON_BOND_PHASE3_EM_SPLIT
        elif u_mode == 'comm18_phase3_split':
            uni = UNIVERSE_NON_BOND_PHASE3_SPLIT
        elif u_mode == 'comm16_phase3_clean':
            uni = UNIVERSE_NON_BOND_PHASE3_CLEAN
        elif u_mode == 'comm14_reit_india_clean':
            uni = UNIVERSE_NON_BOND_REIT_INDIA_CLEAN + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG', '511130.XSHG'])]
        else:
            uni = UNIVERSE_COMM11_CREDIT

    for _, cands in uni:
        for c in cands:
            if not _is_tradable(cur, c) or c in hist_map:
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
    if crowd_mode != 'none':
        crowd_mults = _compute_causal_crowding_mults(
            money_map,
            mode=crowd_mode,
            hist_win=crowd_hw,
            min_periods=int(getattr(g, 'crowding_min_periods', 60)),
            pct_thresh=float(getattr(g, 'crowding_pct_thresh', 90.0)),
            lo_pct=float(getattr(g, 'crowding_lo_pct', 80.0)),
            hi_pct=float(getattr(g, 'crowding_hi_pct', 100.0)),
            penalty=float(getattr(g, 'crowding_penalty', 0.60)),
        )

    t2_date = _resolve_t2_trade_date(context.previous_date)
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
        cm = crowd_mults.get(c, 1.0)
        qm = _calc_info_discreteness_mult(rets, win=vol_win, strength=0.35) if str(getattr(g, 'trend_quality_mode', 'none')).lower() == 'id_tilt' else 1.0
        score = float(np.clip(score * cm * qm, 0.0, 1.0))
        sharpe_ranks[c] = raw_sh * mult * cm * (qm if raw_sh > 0.0 else 1.0)

        prem = _get_t2_premium_pct(context, c, t2_date=t2_date)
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

    if risk_mode in ('hrp_budget', 'hrp_downside_cvar'):
        w_conc = _solve_hrp_budget_weights(rets_df_dict, trend_scores, cn_tilt, max_single, downside_cvar=(risk_mode == 'hrp_downside_cvar'))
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

    target_vol = float(getattr(g, 'target_vol_ann', 0.085))
    ar_val = 0.0
    if ab_guard:
        ab_scale, ar_val, _ = _compute_causal_absorption_scale(
            hist_map,
            corr_win=ab_corr_win,
            z_win=ab_z_win,
            z_thresh=float(getattr(g, 'ar_z_thresh', 1.35)),
            hard_ar=float(getattr(g, 'ar_hard_thresh', 0.72)),
            vol_scale=float(getattr(g, 'ar_vol_scale', 0.78)),
            mode=getattr(g, 'absorption_mode', 'hard_step'),
            ar_soft_lo=float(getattr(g, 'ar_soft_lo', 0.58)),
            ar_subset=getattr(g, 'ar_subset', 'all'),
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

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return

    invested = sum(raw_w.values())
    rem = max(0.0, 0.985 - invested)
    shield = None
    for sc in SHORT_SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            shield = sc
            break
    if shield and rem > 0.01 and total_val * rem >= float(cur[shield].last_price) * 100.0 * LOT_BUFFER:
        raw_w[shield] = raw_w.get(shield, 0.0) + rem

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
