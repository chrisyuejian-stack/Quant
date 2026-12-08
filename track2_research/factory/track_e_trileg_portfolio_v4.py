# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track E: 全 ETF 三腿/四腿正交母组合耦合 v4（Wave 4 四赛道冠军全耦合）
=================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 4 验证了两个重要事实：
    1. 未升级前母组合 `w04_e1`（60/25/15）已达 **`+8.45% / -6.13% / Calmar 1.379 / Sharpe 1.810`**（手续费仅 `V2` 1/7.5）；
       而 `w04_e3` 虽以 `25%EW` 突破 `+9.01%` CAGR，但证明等权核心损伤了 Sharpe（跌至 `1.623`）与回撤纪律；
    2. 与此同时，Wave 4 各独立子赛道全面完成代际跃迁：
       - **Core 跃迁 (`w04_d2`)**：`50% LW + 50% EWMA30` 真 HRP 将 Core 自身推升至 **Sharpe `1.974` / MaxDD `-4.18%`**；
       - **TSMOM 跃迁 (`w04_a4`)**：`continuous_z + ewma30 + ortho_cn_tilt=0.45` 将 Sharpe 推至 **`1.681`**，相关性降至 **`0.446`**；
       - **Sector 跃迁 (`w04_c4`)**：`60+120d Dual-Window + EWMA20 8%封顶` 将行业腿推至 **`+10.92% / Sharpe 1.234`** 并首次正增厚 V2；
       - **Stock 跃迁 (`w04_b3`)**：月频 `cashcow_div_mom + 7%控波` 将回撤砍至 `-11.96%`、Sharpe 升至 `0.917`、成交减半。
  v4 将四条 Wave 4 冠军引擎全部接入统一 25 万现金池，实测四组配置：
    1. `60/25/15` 原位升级对照（检验仅替换成 Wave 4 冠军子腿后相对 `w04_e1` 的纯粹净增厚）；
    2. `45/30/25` 前沿纯 ETF 配方（R2 2,185 日拼装模拟：`CAGR +8.41% / -6.08% / Sharpe 2.043`）；
    3. `40/35/25 + 高原 + 2x 成本压力` 进取纯 ETF 配方（`tv=0.075`, `sector_cap=0.095`, `cost_stress_mult=2.0`），正面冲击 `CAGR >= 9.0%` + `MaxDD <= -6.5%` + `Sharpe >= 1.85`；
    4. `50/25/15/10` 升级四腿融合版（接入月频 `w04_b3 cashcow_div_mom 7%` 股票腿），检验在大幅削减股票换手后 Calmar 能否突破 `1.45`。

严格防未来函数设计：
  - 所有收盘价、成分股、PIT 基本面均严格使用 `context.previous_date` 截断数据；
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
)


__QUANT_META__ = {
    'name': 'Track E: 全 ETF 三腿/四腿正交母组合 v4',
    'category': 'factory_track_e',
    'description': 'Wave 4 四赛道冠军全耦合：LW+EWMA30真HRP + Ortho-CN连续TSMOM + Dual-EWMA20行业 + 月频Cashcow-Div股票',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

LONG_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG'}
SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
CASH_PROXY = '511880.XSHG'
CN_EQUITY_CODES = {'510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG', '515080.XSHG'}
CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')
PREMIUM_GUARD_CODES = {
    '513500.XSHG', '513100.XSHG', '513520.XSHG', '513030.XSHG',
    '518880.XSHG', '159934.XSHE', '159985.XSHE', '159980.XSHE', '159981.XSHE',
}

CORE_QUADRANTS = [
    ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
    ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
    ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
    ('黄金商品', 1, ['518880.XSHG', '159934.XSHE']),
    ('海外QDII', 2, ['513500.XSHG', '513100.XSHG']),
]

TSMOM_BUCKETS = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('利率国债', ['511260.XSHG', '511010.XSHG', '511380.XSHG']),
    ('黄金避险', ['518880.XSHG']),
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


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.w_core = 0.45
    g.w_tsmom = 0.30
    g.w_sector = 0.25
    g.w_stock = 0.0

    # Core v4 champion (w04_d2: LW + EWMA30 -> True HRP + B4)
    g.core_max_long_bond = 0.30
    g.core_cov_window = 60
    g.core_abs_band = 0.05
    g.core_rel_band = 0.15
    g.core_ewma_weight = 0.50
    g.core_ewma_halflife = 30.0

    # TSMOM v4 champion (w04_a4: continuous_z + ewma30 + ortho_cn_tilt)
    g.tsmom_select_top_k = 5
    g.tsmom_concentrate_alpha = 0.50
    g.tsmom_target_vol = 0.065
    g.tsmom_ortho_cn_tilt = 0.45
    g.tsmom_trend_mode = 'continuous_z'
    g.tsmom_vol_mode = 'ewma30'

    # Sector v4 champion (w04_c4: dual-window 60+120 + EWMA20 cap)
    g.sector_lookback = 60
    g.sector_lookback2 = 120
    g.sector_abs_ma_window = 72
    g.sector_top_k = 3
    g.sector_vol_cap = 0.16
    g.sector_port_vol_cap = 0.08
    g.sector_cov_mode = 'ewma20'
    g.sector_mkt_ma_window = 120
    g.sector_mkt_bear_cap = 0.50

    # Stock v4 champion (w04_b3: monthly cashcow_div_mom + 7% vol target)
    g.stock_hold_num = 10
    g.stock_vol_target = 0.07

    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0
    g.cost_stress_mult = 1.0

    g.core_targets = {}
    g.tsmom_targets = {}
    g.sector_targets = {}
    g.stock_targets = {}
    g._core_inited = False
    g._sector_inited = False
    g._week_tick = 0

    g.asset_groups = {
        'Core全天候': ['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '511010.XSHG', '518880.XSHG', '513500.XSHG', '513100.XSHG'],
        'TSMOM商品全球': ['159985.XSHE', '159980.XSHE', '159981.XSHE', '513520.XSHG', '513030.XSHG'],
        '行业超额夏普': list(SECTOR_POOL),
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
    set_slippage(PriceRelatedSlippage(0.002 * mult), type='stock')
    set_order_cost(
        OrderCost(
            open_tax=0,
            close_tax=0.0005 * mult,
            open_commission=0.00015 * mult,
            close_commission=0.00015 * mult,
            min_commission=5.0 * mult,
        ),
        type='stock',
    )


def _is_fund_code(code):
    return str(code or '').startswith(('51', '15', '56', '58'))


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
    if str(vol_mode).lower() == 'ewma30':
        t = len(tail)
        alpha = 1.0 - np.exp(-np.log(2.0) / 30.0)
        w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
        w /= w.sum()
        mu = float(np.sum(w * tail))
        var = float(np.sum(w * (tail - mu) ** 2))
        return max(float(np.sqrt(max(var, 0.0) * 252.0)), 0.025)
    return max(float(np.std(tail, ddof=1) * np.sqrt(252.0)), 0.025)


def _solve_core_hrp_from_rets(rets_df, ewma_weight=0.50, ewma_halflife=30.0):
    """Explicitly pass is_cov=True so HRP operates on blended LW+EWMA annualized covariance."""
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_ew = float(np.clip(float(ewma_weight), 0.0, 1.0))
    if w_ew > 0.0:
        cov_ew = ewma_cov(rets_df.values, halflife=float(ewma_halflife), annualize=244.0)
        cov_mat = (1.0 - w_ew) * cov_lw + w_ew * cov_ew
    else:
        cov_mat = cov_lw
    return hierarchical_risk_parity_hrp(cov_mat, is_cov=True)


def _compute_core_targets(context, cur):
    w_core = float(getattr(g, 'w_core', 0.45))
    if w_core <= 1e-6:
        g.core_targets = {}
        return

    cov_win = int(getattr(g, 'core_cov_window', 60))
    fetch_bars = max(cov_win + 10, 75)
    series_map = {}
    valid_codes = []
    bond_fallback = None
    for qname, max_picks, cands in CORE_QUADRANTS:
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
        ewma_weight=getattr(g, 'core_ewma_weight', 0.50),
        ewma_halflife=getattr(g, 'core_ewma_halflife', 30.0),
    )
    tgt = {c: float(w) * 0.98 for c, w in zip(rets_df.columns, w_arr)}

    shield = _pick_shield(cur)
    prem_map = _get_t2_premium_map(context, list(tgt.keys()))
    if prem_map:
        tgt = apply_qdii_premium_guard(
            tgt,
            prem_map,
            soft_cap_pct=float(getattr(g, 'qdii_soft_cap', 3.0)),
            hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
            fallback_key=bond_fallback or shield or 'CASH',
        )
        tgt.pop('CASH', None)

    max_lb = float(getattr(g, 'core_max_long_bond', 0.30))
    lb_sum = sum(tgt.get(c, 0.0) for c in LONG_BOND_CODES)
    if lb_sum > max_lb and lb_sum > 1e-9:
        scale = max_lb / lb_sum
        excess = lb_sum - max_lb
        for c in list(tgt.keys()):
            if c in LONG_BOND_CODES:
                tgt[c] *= scale
        if shield:
            tgt[shield] = tgt.get(shield, 0.0) + excess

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
            abs_band=float(getattr(g, 'core_abs_band', 0.05)),
            rel_band=float(getattr(g, 'core_rel_band', 0.15)),
        )
        g.core_targets = {k: v for k, v in banded.items() if k != 'CASH'}
    else:
        g.core_targets = tgt
    g._core_inited = True


def _compute_tsmom_targets(context, cur):
    w_tsmom = float(getattr(g, 'w_tsmom', 0.30))
    if w_tsmom <= 1e-6:
        g.tsmom_targets = {}
        return

    windows = (60, 120, 240)
    need_bars = 245
    vol_mode = str(getattr(g, 'tsmom_vol_mode', 'ewma30')).lower()
    trend_mode = str(getattr(g, 'tsmom_trend_mode', 'continuous_z')).lower()
    cn_tilt = float(getattr(g, 'tsmom_ortho_cn_tilt', 0.45))

    active = []
    hist_map = {}
    for _, cands in TSMOM_BUCKETS:
        for c in cands:
            if not _is_tradable(cur, c):
                continue
            df = attribute_history(c, need_bars, '1d', ['close'], skip_paused=True, df=True)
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
        rets_map[c] = rets.iloc[-60:].values
        ssum, scnt = 0.0, 0
        sh_vals = []
        for w in windows:
            if len(s) > w and s.iloc[-1 - w] > 0:
                rw = float(s.iloc[-1] / s.iloc[-1 - w] - 1.0)
                zw = rw / max(vol_ann * np.sqrt(w / 252.0), 0.02)
                if trend_mode == 'continuous_z':
                    ssum += float(np.clip(zw / 1.5, 0.0, 1.0)) if rw > 0.0 else 0.0
                else:
                    ssum += 1.0 if rw > 0.0 else 0.0
                scnt += 1
                sh_vals.append(zw)
        sc = (ssum / scnt) if scnt > 0 else 0.0
        sharpe_ranks[c] = (float(np.mean(sh_vals)) * mult) if sh_vals else 0.0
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

    w_base = {c: min((inv_vols[c] / tot_iv) * scores.get(c, 0.0), 0.30) for c in inv_vols}
    act = {c: inv_vols[c] * scores.get(c, 0.0) for c in inv_vols if scores.get(c, 0.0) > 0.0}
    act_sum = sum(act.values())
    w_conc = {c: min(act.get(c, 0.0) / act_sum, 0.30) for c in inv_vols} if act_sum > 0 else {c: 0.0 for c in inv_vols}

    tgt = {}
    for c in inv_vols:
        w = (1.0 - alpha) * w_base.get(c, 0.0) + alpha * w_conc.get(c, 0.0)
        if w > 0.01:
            tgt[c] = w

    tv_ann = float(getattr(g, 'tsmom_target_vol', 0.065) or 0.0)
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
    w_sec = float(getattr(g, 'w_sector', 0.25))
    if w_sec <= 1e-6:
        g.sector_targets = {}
        g._sector_inited = True
        return

    lb1 = max(20, int(getattr(g, 'sector_lookback', 60)))
    lb2 = int(getattr(g, 'sector_lookback2', 120) or 0)
    ma_win = max(20, int(getattr(g, 'sector_abs_ma_window', 72)))
    mkt_ma = int(getattr(g, 'sector_mkt_ma_window', 120))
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
    rets_map = {}
    need_bars = max(lb1 + 10, lb2 + 10, ma_win + 10, 80)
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
        rets_map[c] = rets.iloc[-40:]
        rows.append({'code': c, 'excess_sharpe': ex_sh, 'vol_20': v20, 'above_ma': above_ma})

    tgt = {}
    if rows:
        fdf = pd.DataFrame(rows).set_index('code')
        top_k = max(1, int(getattr(g, 'sector_top_k', 3)))
        cands = fdf[(fdf['above_ma']) & (fdf['excess_sharpe'] > 0.0)].sort_values('excess_sharpe', ascending=False).head(top_k)
        vol_cap = float(getattr(g, 'sector_vol_cap', 0.16))
        if not cands.empty:
            iv = 1.0 / cands['vol_20'].clip(lower=0.08)
            bw = iv / iv.sum()
            for c, b in bw.items():
                sc = min(1.0, vol_cap / float(cands.loc[c, 'vol_20'])) if vol_cap > 0 else 1.0
                tgt[c] = float(b) * sc * regime_cap

    port_vol_cap = float(getattr(g, 'sector_port_vol_cap', 0.08) or 0.0)
    cov_mode = str(getattr(g, 'sector_cov_mode', 'ewma20')).lower()
    if port_vol_cap > 0.0 and tgt:
        pick_codes = [c for c in tgt if c in rets_map]
        if pick_codes:
            rmat = pd.DataFrame({c: rets_map[c] for c in pick_codes}).dropna()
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
    if shield and rem > 0.01:
        tgt[shield] = tgt.get(shield, 0.0) + rem
    g.sector_targets = tgt
    g._sector_inited = True


def _zscore(ser):
    s = pd.to_numeric(ser, errors='coerce')
    med = s.median()
    if not np.isfinite(med):
        return pd.Series(0.0, index=s.index)
    mad = (s - med).abs().median()
    if np.isfinite(mad) and mad > 1e-9:
        s = s.clip(med - 3.5 * 1.4826 * mad, med + 3.5 * 1.4826 * mad)
    std = s.std()
    if not np.isfinite(std) or std < 1e-9:
        return pd.Series(0.0, index=s.index)
    return ((s - s.mean()) / std).fillna(0.0)


def _compute_stock_targets(context, cur):
    w_stk = float(getattr(g, 'w_stock', 0.0))
    if w_stk <= 1e-6:
        g.stock_targets = {}
        return

    shield = _pick_shield(cur)
    prev = context.previous_date
    total_val = float(context.portfolio.total_value)
    hold_num = int(getattr(g, 'stock_hold_num', 10))
    slot_val = (total_val * w_stk) / max(1, hold_num)

    try:
        codes = list(set(get_index_stocks('000300.XSHG', date=prev)) | set(get_index_stocks('000905.XSHG', date=prev)))
    except Exception:
        codes = []

    clean = []
    for c in codes:
        if c.startswith(('688', '8', '4')):
            continue
        try:
            u = cur[c]
            if u.paused or u.is_st:
                continue
            name = str(getattr(u, 'name', '') or '')
            if 'ST' in name or '退' in name:
                continue
            lp = float(u.last_price)
            if not np.isfinite(lp) or lp <= 1.5 or lp * 102.0 > slot_val:
                continue
            if lp >= float(u.high_limit) * 0.995 or lp <= float(u.low_limit) * 1.005:
                continue
            clean.append(c)
        except Exception:
            continue

    df = pd.DataFrame()
    if clean:
        try:
            q = query(
                valuation.code,
                valuation.pe_ratio,
                valuation.dividend_ratio,
                valuation.turnover_ratio,
                indicator.roe,
                indicator.ocf_to_revenue,
            ).filter(valuation.code.in_(clean))
            df = get_fundamentals(q, date=prev)
        except Exception:
            try:
                q = query(
                    valuation.code,
                    valuation.pe_ratio,
                    valuation.turnover_ratio,
                    indicator.roe,
                    indicator.ocf_to_revenue,
                ).filter(valuation.code.in_(clean))
                df = get_fundamentals(q, date=prev)
            except Exception:
                df = pd.DataFrame()

    if df is None or df.empty:
        g.stock_targets = {shield: 0.98} if shield else {}
        return

    df = df.drop_duplicates(subset=['code']).set_index('code')
    df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 42) & (df['roe'] > 5.0)]
    if len(df) < 15:
        g.stock_targets = {shield: 0.98} if shield else {}
        return

    px = get_price(list(df.index), end_date=prev, count=130, fields=['close'], panel=False)
    if px is None or px.empty:
        g.stock_targets = {shield: 0.98} if shield else {}
        return

    time_col = 'time' if 'time' in px.columns else 'date'
    piv = px.pivot(index=time_col, columns='code', values='close')
    valid_codes = [c for c in df.index if c in piv.columns]
    if len(valid_codes) < 12:
        g.stock_targets = {shield: 0.98} if shield else {}
        return

    sub_px = piv[valid_codes]
    rets = sub_px.pct_change()
    vol_60 = rets.iloc[-60:].std() * np.sqrt(252.0)
    mom_120 = (sub_px.iloc[-1] / sub_px.iloc[-121] - 1.0) if len(sub_px) > 121 else (sub_px.iloc[-1] / sub_px.iloc[0] - 1.0)

    sub = df.loc[valid_codes].copy()
    if 'dividend_ratio' not in sub.columns:
        sub['dividend_ratio'] = 0.0
    sub['vol_60'] = vol_60
    sub['mom_120'] = mom_120
    sub['ep'] = 1.0 / sub['pe_ratio']
    sub['div_y'] = pd.to_numeric(sub['dividend_ratio'], errors='coerce').fillna(0.0).clip(lower=0.0, upper=12.0)
    score = (
        0.22 * _zscore(sub['ep'])
        + 0.20 * _zscore(sub['ocf_to_revenue'])
        + 0.18 * _zscore(sub['div_y'])
        + 0.15 * _zscore(sub['mom_120'])
        - 0.15 * _zscore(sub['vol_60'])
        - 0.10 * _zscore(sub['turnover_ratio'])
    ).dropna().sort_values(ascending=False)

    ranked = list(score.index)
    cur_holds = [c for c in context.portfolio.positions if (not _is_fund_code(c)) and context.portfolio.positions[c].total_amount > 0]
    buf_rank = int(round(hold_num * 2.0))
    ind_map = {}
    try:
        raw_ind = get_industry(ranked[:max(60, hold_num * 5)], date=prev)
        for c, info in (raw_ind or {}).items():
            sw = info.get('sw_l1') if isinstance(info, dict) else None
            if isinstance(sw, dict) and sw.get('industry_code'):
                ind_map[c] = str(sw['industry_code'])
    except Exception:
        pass

    ind_cnt = {}
    picks = []
    for c in cur_holds:
        if len(picks) >= hold_num:
            break
        if c in ranked[:buf_rank]:
            ic = ind_map.get(c, c)
            if ind_cnt.get(ic, 0) < 2:
                picks.append(c)
                ind_cnt[ic] = ind_cnt.get(ic, 0) + 1
    for c in ranked:
        if len(picks) >= hold_num:
            break
        if c in picks:
            continue
        ic = ind_map.get(c, c)
        if ind_cnt.get(ic, 0) < 2:
            picks.append(c)
            ind_cnt[ic] = ind_cnt.get(ic, 0) + 1

    if not picks:
        g.stock_targets = {shield: 0.98} if shield else {}
        return

    eq_budget = 0.98
    vol_tgt = float(getattr(g, 'stock_vol_target', 0.07) or 0.0)
    if vol_tgt > 0.0:
        sub_r = rets[picks].dropna().iloc[-20:]
        if len(sub_r) >= 10:
            pvol = float(sub_r.mean(axis=1).std(ddof=1) * np.sqrt(244.0))
            if np.isfinite(pvol) and pvol > 1e-6:
                eq_budget = min(eq_budget, vol_tgt / pvol)
    eq_budget = float(np.clip(eq_budget, 0.20, 0.98))

    tgt = {c: eq_budget / len(picks) for c in picks}
    rem = max(0.0, 0.98 - eq_budget)
    if shield and rem > 0.02:
        tgt[shield] = rem
    g.stock_targets = tgt


def _sync_master_portfolio(context, cur):
    w_core = float(getattr(g, 'w_core', 0.45))
    w_tsmom = float(getattr(g, 'w_tsmom', 0.30))
    w_sector = float(getattr(g, 'w_sector', 0.25))
    w_stock = float(getattr(g, 'w_stock', 0.0))
    norm = max(w_core + w_tsmom + w_sector + w_stock, 1e-9)

    combined = {}
    for leg_w, leg_map in (
        (w_core / norm, g.core_targets),
        (w_tsmom / norm, g.tsmom_targets),
        (w_sector / norm, g.sector_targets),
        (w_stock / norm, g.stock_targets),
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
    min_diff_etf = max(1200.0, total_val * 0.008)
    min_diff_stk = 800.0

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
        md = min_diff_etf if _is_fund_code(c) else min_diff_stk
        if tv < 500.0 and cv > 0.0:
            sells.append((c, 0.0, cv))
        elif cv - tv >= md:
            sells.append((c, tv, cv - tv))
        elif tv - cv >= md:
            buys.append((c, tv, tv - cv))

    sells.sort(key=lambda x: (0 if x[0] in SHIELD_CANDIDATES else 1, -x[2]))
    for c, tv, _ in sells:
        if not _is_tradable(cur, c):
            continue
        if not _is_fund_code(c):
            pos = context.portfolio.positions.get(c)
            if pos and pos.closeable_amount <= 0:
                continue
            try:
                if float(cur[c].last_price) <= float(cur[c].low_limit) * 1.002:
                    continue
            except Exception:
                pass
        order_target_value(c, tv)

    buys.sort(key=lambda x: (1 if x[0] == CASH_PROXY else 0, -x[2]))
    for c, tv, _ in buys:
        if not _is_tradable(cur, c):
            continue
        if not _is_fund_code(c):
            try:
                if float(cur[c].last_price) >= float(cur[c].high_limit) * 0.995:
                    continue
            except Exception:
                pass
        avail = float(context.portfolio.available_cash)
        cv = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        want = tv * 0.995
        delta = want - cv
        md = min_diff_etf if _is_fund_code(c) else min_diff_stk
        if delta >= md and avail > 1000.0:
            order_target_value(c, cv + min(delta, avail * 0.988))

    lb_wt = sum(combined.get(c, 0.0) for c in LONG_BOND_CODES)
    sh_wt = sum(combined.get(c, 0.0) for c in SHIELD_CANDIDATES)
    stk_wt = sum(v for k, v in combined.items() if not _is_fund_code(k))
    record(long_bond_wt=round(lb_wt * 100.0, 2), shield_wt=round(sh_wt * 100.0, 2), stock_wt=round(stk_wt * 100.0, 2))


def on_monthly(context):
    cur = get_current_data()
    _compute_core_targets(context, cur)
    _compute_tsmom_targets(context, cur)
    _compute_stock_targets(context, cur)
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
        _compute_stock_targets(context, cur)
    _sync_master_portfolio(context, cur)
