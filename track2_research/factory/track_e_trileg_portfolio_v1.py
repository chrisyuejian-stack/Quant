# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track E: 全 ETF 三腿正交母组合耦合实验 v1（Core + TSMOM + SectorSharpe）
=====================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 1 发现三条纯 ETF 腿具备高度互补的正交经济学来源，且曲线两两相关仅 0.45~0.66：
    1. **Core 压舱石腿（HRP v4 + B4 长债顶 30% 转短融 `511360`）**：负责全天候风险平价与低回撤底仓；
    2. **Track A 跨资产 TSMOM CTA-Lite 腿（`comm9` 60/120/240d 趋势跟随）**：负责危机 Alpha 与低相关对冲；
    3. **Track C 18 行业夏普动量轮动腿（Top2 + MA60 + 波动封顶）**：负责景气周期结构性高增长超额，
       且全部基于高流动性场内 ETF（零小盘股选股滑点与流动性黑天鹅）。
  本策略在 25 万真账户统一现金池（先卖后买 + 511360/511880 合池现金管理 + 整手滑点）上实测
  60/25/15、50/30/20、70/30/0 三种真实耦合配比，正面挑战冻结基准 `BENCHMARK_V2`（78/22, 17~25年化
  +8.87% / MaxDD -7.27% / Calmar 1.220 / Sharpe 1.588）。

严格防未来函数设计：
  - 所有收盘价与成交量均通过 `attribute_history(..., df=True)` 严格取 T-1 截断数据；
  - 跨时区 QDII 溢价严格采用 T-2（`count=3`, `iloc[-2]`）滞后保护。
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
    'name': 'Track E: 全 ETF 三腿正交母组合 v1 (Core + TSMOM + SectorSharpe)',
    'category': 'factory_track_e',
    'description': '全ETF三腿耦合真实账户回测：Core(HRP+B4) + Track A(TSMOM CTA) + Track C(18行业夏普动量) 合池511360/511880',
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

    set_slippage(PriceRelatedSlippage(0.001), type='fund')
    set_order_cost(
        OrderCost(open_tax=0, close_tax=0, open_commission=0.0001, close_commission=0.0001, min_commission=0.1),
        type='fund',
    )

    g.w_core = 0.60
    g.w_tsmom = 0.25
    g.w_sector = 0.15
    g.core_max_long_bond = 0.30
    g.core_cov_window = 60
    g.core_abs_band = 0.05
    g.core_rel_band = 0.15
    g.sector_vol_cap = 0.18
    g.sector_top_k = 2
    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0

    g.core_targets = {}
    g.tsmom_targets = {}
    g.sector_targets = {}
    g._core_inited = False
    g._sector_inited = False
    g._week_tick = 0

    g.asset_groups = {
        'Core全天候': ['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '511010.XSHG', '518880.XSHG', '513500.XSHG', '513100.XSHG'],
        'TSMOM商品全球': ['159985.XSHE', '159980.XSHE', '159981.XSHE', '513520.XSHG', '513030.XSHG'],
        '行业夏普轮动': list(SECTOR_POOL),
        '短融现金池': ['511360.XSHG', '511880.XSHG'],
    }

    run_monthly(on_monthly, monthday=1, time='open')
    run_weekly(on_weekly, weekday=1, time='open')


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


def _compute_core_targets(context, cur):
    w_core = float(getattr(g, 'w_core', 0.60))
    if w_core <= 1e-6:
        g.core_targets = {}
        return

    cov_win = int(getattr(g, 'core_cov_window', 60))
    fetch_bars = max(cov_win + 10, 75)
    series_map = {}
    valid_codes = []
    for _, max_picks, cands in CORE_QUADRANTS:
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
            picked += 1

    if len(valid_codes) < 2:
        return

    px_df = pd.DataFrame(series_map).dropna()
    rets_df = px_df.pct_change().dropna().iloc[-cov_win:]
    if len(rets_df) < 20:
        return

    cov_mat = ledoit_wolf_cov(rets_df.values)
    w_arr = hierarchical_risk_parity_hrp(cov_mat)
    tgt = {c: float(w) * 0.98 for c, w in zip(rets_df.columns, w_arr)}

    shield = _pick_shield(cur)
    prem_map = _get_t2_premium_map(context, list(tgt.keys()))
    if prem_map:
        tgt = apply_qdii_premium_guard(
            tgt,
            prem_map,
            soft_cap_pct=float(getattr(g, 'qdii_soft_cap', 3.0)),
            hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
            fallback_key=shield or 'CASH',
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

    if g._core_inited and g.core_targets:
        banded = apply_no_trade_band(
            g.core_targets,
            tgt,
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
    prem_map = _get_t2_premium_map(context, active)
    for c in active:
        s = hist_map[c]
        rets = s.pct_change().dropna()
        if len(rets) < 60:
            continue
        vol_ann = max(float(rets.iloc[-60:].std() * np.sqrt(252.0)), 0.025)
        inv_vols[c] = 1.0 / vol_ann
        ssum, scnt = 0.0, 0
        for w in windows:
            if len(s) > w and s.iloc[-1 - w] > 0:
                ssum += 1.0 if float(s.iloc[-1] / s.iloc[-1 - w] - 1.0) > 0.0 else 0.0
                scnt += 1
        sc = (ssum / scnt) if scnt > 0 else 0.0
        pr = prem_map.get(c, 0.0)
        if pr >= float(getattr(g, 'qdii_hard_halt', 6.0)):
            sc = 0.0
        elif pr >= float(getattr(g, 'qdii_soft_cap', 3.0)):
            sc *= 0.5
        scores[c] = sc

    if not inv_vols:
        return
    tot_iv = sum(inv_vols.values())
    tgt = {}
    for c, iv in inv_vols.items():
        w = min((iv / tot_iv) * scores.get(c, 0.0), 0.30)
        if w > 0.01:
            tgt[c] = w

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

    rows = []
    for c in SECTOR_POOL:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, 70, '1d', ['close'], skip_paused=True, df=True)
        if df is None or len(df) < 62:
            continue
        s = df['close'].dropna().astype(float)
        if len(s) < 62 or s.iloc[-1] <= 0:
            continue
        rets = s.pct_change().dropna()
        v60 = max(float(rets.iloc[-60:].std() * np.sqrt(252.0)), 0.05)
        v20 = max(float(rets.iloc[-20:].std() * np.sqrt(252.0)), 0.05)
        r60 = float(s.iloc[-1] / s.iloc[-61] - 1.0)
        above_ma = bool(s.iloc[-1] > float(s.iloc[-60:].mean()))
        rows.append({'code': c, 'sharpe_60': r60 / v60, 'vol_20': v20, 'above_ma': above_ma})

    tgt = {}
    if rows:
        fdf = pd.DataFrame(rows).set_index('code')
        top_k = max(1, int(getattr(g, 'sector_top_k', 2)))
        cands = fdf[(fdf['above_ma']) & (fdf['sharpe_60'] > 0.0)].sort_values('sharpe_60', ascending=False).head(top_k)
        vol_cap = float(getattr(g, 'sector_vol_cap', 0.18))
        if not cands.empty:
            iv = 1.0 / cands['vol_20'].clip(lower=0.08)
            bw = iv / iv.sum()
            for c, b in bw.items():
                sc = min(1.0, vol_cap / float(cands.loc[c, 'vol_20'])) if vol_cap > 0 else 1.0
                tgt[c] = float(b) * sc

    rem = max(0.0, 0.98 - sum(tgt.values()))
    shield = _pick_shield(cur)
    if shield and rem > 0.01:
        tgt[shield] = tgt.get(shield, 0.0) + rem
    g.sector_targets = tgt
    g._sector_inited = True


def _sync_master_portfolio(context, cur):
    w_core = float(getattr(g, 'w_core', 0.60))
    w_tsmom = float(getattr(g, 'w_tsmom', 0.25))
    w_sector = float(getattr(g, 'w_sector', 0.15))
    norm = max(w_core + w_tsmom + w_sector, 1e-9)

    combined = {}
    for leg_w, leg_map in ((w_core / norm, g.core_targets), (w_tsmom / norm, g.tsmom_targets), (w_sector / norm, g.sector_targets)):
        if leg_w <= 0 or not leg_map:
            continue
        for c, wt in leg_map.items():
            combined[c] = combined.get(c, 0.0) + leg_w * float(wt)

    # Cap total target sum at 98.5% to guarantee zero cash-insufficiency rejections
    tot_w = sum(combined.values())
    if tot_w > 0.985:
        sc = 0.985 / tot_w
        combined = {c: v * sc for c, v in combined.items()}

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    min_diff = max(1200.0, total_val * 0.008)

    cur_vals = {
        c: float(pos.value)
        for c, pos in context.portfolio.positions.items()
        if pos.total_amount > 0
    }

    # Residual cash sweeps to 511880 if tradable and >= 102 lots
    used_w = sum(v for k, v in combined.items() if k != CASH_PROXY)
    mmf_w = combined.get(CASH_PROXY, 0.0) + max(0.0, 0.98 - used_w - combined.get(CASH_PROXY, 0.0))
    if _is_tradable(cur, CASH_PROXY):
        mmf_px = float(cur[CASH_PROXY].last_price)
        if total_val * mmf_w >= mmf_px * 102.0:
            combined[CASH_PROXY] = mmf_w
        elif CASH_PROXY in combined:
            del combined[CASH_PROXY]

    # Phase 1: Sell dropped or overweight positions (including CASH_PROXY first if reducing)
    all_codes = set(cur_vals.keys()) | set(combined.keys())
    sells = []
    buys = []
    for c in all_codes:
        tv = total_val * float(combined.get(c, 0.0))
        cv = cur_vals.get(c, 0.0)
        if tv < 500.0 and cv > 0.0:
            sells.append((c, 0.0, cv))
        elif cv - tv >= min_diff:
            sells.append((c, tv, cv - tv))
        elif tv - cv >= min_diff:
            buys.append((c, tv, tv - cv))

    # Sell cash proxy first, then risk assets
    sells.sort(key=lambda x: (0 if x[0] in SHIELD_CANDIDATES else 1, -x[2]))
    for c, tv, _ in sells:
        if _is_tradable(cur, c):
            order_target_value(c, tv)

    # Phase 2: Buy risk assets first, then cash proxy last
    buys.sort(key=lambda x: (1 if x[0] == CASH_PROXY else 0, -x[2]))
    for c, tv, _ in buys:
        if not _is_tradable(cur, c):
            continue
        avail = float(context.portfolio.available_cash)
        cv = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        want = tv * 0.995
        delta = want - cv
        if delta >= min_diff and avail > 1000.0:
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
