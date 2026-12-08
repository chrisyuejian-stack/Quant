# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track E: 全 ETF 三腿/四腿正交母组合耦合 v3（Wave 3 冠军腿升级 + DeMiguel核心 + 四腿股票试炼）
=============================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 3 实证了两项重要规律：
    1. `w03_e1`（60% True HRP + 25% TSMOM + 15% c4 行业）将回撤压低至 `-6.36%`（vs `BENCHMARK_V2` `-7.27%`）、
       Sharpe 抬升至 `1.752`（vs `V2` `1.588`），手续费仅 `V2` 的 1/8；但由于彼时未接入 Wave 3 新晋冠军腿
       （`w03_a4 Dual-Top5 TSMOM` 与 `w03_c4 ExcessSharpe Top3 + 10%控波`），年化（`+8.01%`）微幅落后 `V2`（`+8.87%`）；
    2. 对 Wave 3 独立冠军曲线做日频数学拼装显示：`60% True HRP(B4) + 25% a4_DualTop5 + 15% c4_ExcessSharpe`
       理论年化 **`+8.64%`**、MaxDD **`-6.11%`**、Calmar **`1.413`**、Sharpe **`1.880`**；若再加入 `10% w03_b1` 现金牛，
       MaxDD 进一步收窄至 **`-5.88%`**、Calmar **`1.466`**。
  v3 在 25 万统一现金池（先卖后买 + 净额轧差 + `511360/511880` 合池管理）正面实测四组配置：
    1. `60/25/15` 全 ETF 冠军升级版（True HRP B4 + `a4 Dual-Top5` + `c4 ExcessSharpe 72d Top3`）；
    2. `50/30/20 + 2x成本压力` 进取全 ETF 版（验证双倍交易摩擦与参数高原韧性）；
    3. `55/25/20 + 25%EW收缩核`（`core_ew_alpha=0.25` 温和释放 HRP 纯债倾斜，冲击 CAGR >= 9.0% + MaxDD <= -6.5%）；
    4. `55/20/10/15` 四腿全天候融合版（叠加 15% Track B `w03_b1` 纯净现金牛月频选股，检验股票正交 Alpha 实盘增厚）。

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
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
)


__QUANT_META__ = {
    'name': 'Track E: 全 ETF 三腿/四腿正交母组合 v3',
    'category': 'factory_track_e',
    'description': 'True HRP(可选25%EW收缩) + Dual-Top5 TSMOM + ExcessSharpe Top3 行业 + 可选Track B现金牛四腿真实账户耦合',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

LONG_BOND_CODES = {'511260.XSHG', '511010.XSHG', '511090.XSHG', '511220.XSHG'}
SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
CASH_PROXY = '511880.XSHG'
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

    g.w_core = 0.60
    g.w_tsmom = 0.25
    g.w_sector = 0.15
    g.w_stock = 0.0

    g.core_max_long_bond = 0.30
    g.core_cov_window = 60
    g.core_abs_band = 0.05
    g.core_rel_band = 0.15
    g.core_ew_alpha = 0.0

    g.tsmom_select_top_k = 5
    g.tsmom_concentrate_alpha = 0.50
    g.tsmom_target_vol = 0.065

    g.sector_lookback = 72
    g.sector_top_k = 3
    g.sector_vol_cap = 0.16
    g.sector_port_vol_cap = 0.10
    g.sector_mkt_ma_window = 120
    g.sector_mkt_bear_cap = 0.50

    g.stock_hold_num = 8
    g.stock_vol_target = 0.10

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


def _solve_core_hrp_from_rets(rets_df, ew_alpha=0.0):
    """Explicitly pass is_cov=True so HRP operates on true annualized covariance."""
    cov_mat = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_hrp = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    alpha = float(np.clip(float(ew_alpha), 0.0, 1.0))
    if alpha > 0.0 and len(w_hrp) > 0:
        w_ew = np.full(len(w_hrp), 1.0 / len(w_hrp), dtype=np.float64)
        return (1.0 - alpha) * w_hrp + alpha * w_ew
    return w_hrp


def _compute_core_targets(context, cur):
    w_core = float(getattr(g, 'w_core', 0.60))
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

    w_arr = _solve_core_hrp_from_rets(rets_df, ew_alpha=getattr(g, 'core_ew_alpha', 0.0))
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
    w_tsmom = float(getattr(g, 'w_tsmom', 0.25))
    if w_tsmom <= 1e-6:
        g.tsmom_targets = {}
        return

    windows = (60, 120, 240)
    need_bars = 245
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
        vol_ann = max(float(rets.iloc[-60:].std() * np.sqrt(252.0)), 0.025)
        inv_vols[c] = 1.0 / vol_ann
        rets_map[c] = rets.iloc[-60:].values
        ssum, scnt = 0.0, 0
        sh_vals = []
        for w in windows:
            if len(s) > w and s.iloc[-1 - w] > 0:
                rw = float(s.iloc[-1] / s.iloc[-1 - w] - 1.0)
                ssum += 1.0 if rw > 0.0 else 0.0
                scnt += 1
                sh_vals.append(rw / max(vol_ann * np.sqrt(w / 252.0), 0.02))
        sc = (ssum / scnt) if scnt > 0 else 0.0
        sharpe_ranks[c] = float(np.mean(sh_vals)) if sh_vals else 0.0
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
    w_sec = float(getattr(g, 'w_sector', 0.15))
    if w_sec <= 1e-6:
        g.sector_targets = {}
        g._sector_inited = True
        return

    lb = max(20, int(getattr(g, 'sector_lookback', 72)))
    mkt_ma = int(getattr(g, 'sector_mkt_ma_window', 120))
    regime_cap = 1.0
    mkt_ret_lb = 0.0
    mdf = attribute_history('000300.XSHG', max(mkt_ma + 5, lb + 10), '1d', ['close'], skip_paused=True, df=True)
    if mdf is not None and not mdf.empty:
        mc = mdf['close'].dropna().astype(float)
        if len(mc) > lb and mc.iloc[-1 - lb] > 0:
            mkt_ret_lb = float(mc.iloc[-1] / mc.iloc[-1 - lb] - 1.0)
        if mkt_ma > 0 and len(mc) >= mkt_ma and float(mc.iloc[-1]) < float(mc.iloc[-mkt_ma:].mean()):
            regime_cap = float(getattr(g, 'sector_mkt_bear_cap', 0.50))

    rows = []
    rets_map = {}
    need_bars = max(lb + 10, 80)
    for c in SECTOR_POOL:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, need_bars, '1d', ['close'], skip_paused=True, df=True)
        if df is None or len(df) < lb + 2:
            continue
        s = df['close'].dropna().astype(float)
        if len(s) < lb + 2 or s.iloc[-1] <= 0:
            continue
        rets = s.pct_change().dropna()
        vlb = max(float(rets.iloc[-lb:].std() * np.sqrt(252.0)), 0.05)
        v20 = max(float(rets.iloc[-20:].std() * np.sqrt(252.0)), 0.05)
        rlb = float(s.iloc[-1] / s.iloc[-1 - lb] - 1.0)
        above_ma = bool(s.iloc[-1] > float(s.iloc[-lb:].mean()))
        rets_map[c] = rets.iloc[-20:]
        rows.append({'code': c, 'excess_sharpe': (rlb - 0.5 * mkt_ret_lb) / vlb, 'vol_20': v20, 'above_ma': above_ma})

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

    port_vol_cap = float(getattr(g, 'sector_port_vol_cap', 0.10) or 0.0)
    if port_vol_cap > 0.0 and tgt:
        pick_codes = [c for c in tgt if c in rets_map]
        if pick_codes:
            rmat = pd.DataFrame({c: rets_map[c] for c in pick_codes}).dropna()
            if len(rmat) >= 12:
                wv = np.array([tgt[c] for c in pick_codes], dtype=float)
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
    hold_num = int(getattr(g, 'stock_hold_num', 8))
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
                valuation.pb_ratio,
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
    df = df[(df['pe_ratio'] > 0) & (df['pe_ratio'] < 40) & (df['roe'] > 5.0)]
    if len(df) < 15:
        g.stock_targets = {shield: 0.98} if shield else {}
        return

    px = get_price(list(df.index), end_date=prev, count=70, fields=['close'], panel=False)
    if px is None or px.empty:
        g.stock_targets = {shield: 0.98} if shield else {}
        return

    time_col = 'time' if 'time' in px.columns else 'date'
    piv = px.pivot(index=time_col, columns='code', values='close')
    valid_codes = [c for c in df.index if c in piv.columns]
    if len(valid_codes) < 12:
        g.stock_targets = {shield: 0.98} if shield else {}
        return

    rets = piv[valid_codes].pct_change()
    vol_60 = rets.iloc[-60:].std() * np.sqrt(252.0)
    sub = df.loc[valid_codes].copy()
    sub['vol_60'] = vol_60
    sub['ep'] = 1.0 / sub['pe_ratio']
    sub['bp'] = np.where(sub['pb_ratio'] > 0, 1.0 / sub['pb_ratio'], 0.0)
    score = (
        0.30 * _zscore(sub['ep'])
        + 0.20 * _zscore(sub['bp'])
        + 0.25 * _zscore(sub['ocf_to_revenue'])
        - 0.25 * _zscore(sub['vol_60'])
    ).dropna().sort_values(ascending=False)

    ranked = list(score.index)
    cur_holds = [c for c in context.portfolio.positions if (not _is_fund_code(c)) and context.portfolio.positions[c].total_amount > 0]
    buf_rank = int(round(hold_num * 1.6))
    keep = [c for c in cur_holds if c in ranked[:buf_rank]]
    picks = list(keep)
    for c in ranked:
        if len(picks) >= hold_num:
            break
        if c not in picks:
            picks.append(c)
    picks = picks[:hold_num]

    if not picks:
        g.stock_targets = {shield: 0.98} if shield else {}
        return

    eq_budget = 0.98
    vol_tgt = float(getattr(g, 'stock_vol_target', 0.10) or 0.0)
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
    w_core = float(getattr(g, 'w_core', 0.60))
    w_tsmom = float(getattr(g, 'w_tsmom', 0.25))
    w_sector = float(getattr(g, 'w_sector', 0.15))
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
