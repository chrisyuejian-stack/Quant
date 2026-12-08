# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track E: 全 ETF 三腿正交母组合耦合 v2（真 HRP is_cov=True + c4 盾牌行业腿）
====================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 2 全 ETF 三腿耦合测试（`w02_e2/e3/e4`）虽因 `_compute_core_targets` 遗漏 `is_cov=True` 而
  意外使用了 1/N 核心，却依然实现年化 `+10.19%~+11.11%`、Sharpe `1.641~1.826`（`w02_e4` 仅 620 笔、
  费用 ¥804 仅为 `BENCHMARK_V2` 的 1/10！）及 20% 拼装 ΔSharpe `+0.0984`。
  与此同时，Wave 2 Track C 突破性验证 `w02_c4`（14% 控波 + 沪深300 MA120 熊市半仓切短融）将行业腿
  回撤从 -27.5% 腰斩至 -13.19%（Sharpe 0.991）。
  v2 修复两大关键引擎/模型升级，正面检验纯场内 ETF 母组合能否全面击败 `BENCHMARK_V2`：
    1. 修复 `hierarchical_risk_parity_hrp(cov_mat, is_cov=True)`：恢复真正五象限全天候 HRP + B4（30%长债顶）压舱石；
    2. 升级行业腿为 `c4` 风险控制版（14% 单腿控波 + 沪深300 MA120 熊市半仓切短融），压平 2020/2022 左尾；
    3. 并行验证 `60/25/15`、`70/30/0`、`50/30/20` 以及 `65/20/15 + TSMOM半集中 + 2x成本压力`，
       检验真 HRP 全 ETF 母组合能否在 **2017–2025 严封闭窗** 实现 `CAGR >= 9.5%, MaxDD >= -6.5%, Calmar >= 1.45, Sharpe >= 1.75`。

严格防未来函数设计：
  - 所有收盘价与沪深300 均线均通过 `attribute_history(..., df=True)` 严格取 T-1 截断数据；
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
    'name': 'Track E: 全 ETF 三腿正交母组合 v2 (True HRP + c4 Shielded Sector)',
    'category': 'factory_track_e',
    'description': '修复is_cov=True真HRP Core + TSMOM(可选半集中) + c4风控行业腿(14%控波+MA120盾牌) + 2x成本压力检验',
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
    g.core_max_long_bond = 0.30
    g.core_cov_window = 60
    g.core_abs_band = 0.05
    g.core_rel_band = 0.15
    g.tsmom_concentrate_alpha = 0.0
    g.sector_lookback = 60
    g.sector_vol_cap = 0.14
    g.sector_top_k = 2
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
        'Core全天候': ['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '511010.XSHG', '518880.XSHG', '513500.XSHG', '513100.XSHG'],
        'TSMOM商品全球': ['159985.XSHE', '159980.XSHE', '159981.XSHE', '513520.XSHG', '513030.XSHG'],
        '行业夏普轮动': list(SECTOR_POOL),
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


def _solve_core_hrp_from_rets(rets_df):
    """Explicitly pass is_cov=True so HRP operates on true annualized covariance."""
    cov_mat = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    return hierarchical_risk_parity_hrp(cov_mat, is_cov=True)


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

    w_arr = _solve_core_hrp_from_rets(rets_df)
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
    alpha = float(np.clip(float(getattr(g, 'tsmom_concentrate_alpha', 0.0)), 0.0, 1.0))

    w_base = {c: min((inv_vols[c] / tot_iv) * scores.get(c, 0.0), 0.30) for c in inv_vols}
    act = {c: inv_vols[c] * scores.get(c, 0.0) for c in inv_vols if scores.get(c, 0.0) > 0.0}
    act_sum = sum(act.values())
    w_conc = {c: min(act.get(c, 0.0) / act_sum, 0.32) for c in inv_vols} if act_sum > 0 else {c: 0.0 for c in inv_vols}

    tgt = {}
    for c in inv_vols:
        w = (1.0 - alpha) * w_base.get(c, 0.0) + alpha * w_conc.get(c, 0.0)
        if w > 0.01:
            tgt[c] = w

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

    lb = max(20, int(getattr(g, 'sector_lookback', 60)))
    mkt_ma = int(getattr(g, 'sector_mkt_ma_window', 120))
    regime_cap = 1.0
    if mkt_ma > 0:
        mdf = attribute_history('000300.XSHG', mkt_ma + 5, '1d', ['close'], skip_paused=True, df=True)
        if mdf is not None and len(mdf) >= mkt_ma:
            mc = mdf['close'].dropna().astype(float)
            if len(mc) >= mkt_ma and float(mc.iloc[-1]) < float(mc.iloc[-mkt_ma:].mean()):
                regime_cap = float(getattr(g, 'sector_mkt_bear_cap', 0.50))

    rows = []
    need_bars = max(lb + 10, 70)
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
        rows.append({'code': c, 'sharpe_lb': rlb / vlb, 'vol_20': v20, 'above_ma': above_ma})

    tgt = {}
    if rows:
        fdf = pd.DataFrame(rows).set_index('code')
        top_k = max(1, int(getattr(g, 'sector_top_k', 2)))
        cands = fdf[(fdf['above_ma']) & (fdf['sharpe_lb'] > 0.0)].sort_values('sharpe_lb', ascending=False).head(top_k)
        vol_cap = float(getattr(g, 'sector_vol_cap', 0.14))
        if not cands.empty:
            iv = 1.0 / cands['vol_20'].clip(lower=0.08)
            bw = iv / iv.sum()
            for c, b in bw.items():
                sc = min(1.0, vol_cap / float(cands.loc[c, 'vol_20'])) if vol_cap > 0 else 1.0
                tgt[c] = float(b) * sc * regime_cap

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
        elif cv - tv >= min_diff:
            sells.append((c, tv, cv - tv))
        elif tv - cv >= min_diff:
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
