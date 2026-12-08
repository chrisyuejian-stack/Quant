# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track C: 行业 ETF 风险控制轮动 v8（LW+EWMA20 HRP 双翼高原2x / sqrt_slot修复2024过度阻尼 / 国债趋势避风港）
========================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 7 在 Track C 给出两项精准结论与一处可修复缺陷：
    1. `w07_c1` 完成 `w05_c3` 纯净单变量 `2x` 成本测试（`+10.74% / -12.47% / Sharpe 1.207 / ΔSharpe +0.0271`）；
    2. `w07_c4`（`50% LW + 50% EWMA20` 输入行业 `HRP(is_cov=True)` 树）取得 **`+11.22% / -12.22% / Calmar 0.918 / Sharpe 1.260 / ΔSharpe +0.0444`**；
    3. `w07_c2`（`slot_breadth_scale`）把全样本 `corr_v2` 压低至 `0.531`、正年提升至 **`8/9`**（2018 `+0.6%`），但因
       `slot_fill * breadth_damp` 在 2024 震荡期叠加 `mkt_bear_cap=0.5` 造成三重衰减，导致 2024 仅赚 `+3.0%`（vs `w05_c3 +23.4%`）；
    4. 淘汰 `residual_ir + 7.2% + 双重广度衰减`（`w07_c3`, `+6.20% / Sharpe 0.906 / ΔSharpe -0.0229`）。
  v8 在严格无未来函数下检验四项进化假设：
    1. **`w07_c4`（`lw_ewma20 HRP`）`-20%` 严紧高原 + `2x` 成本复核（`w08_c1`）**；
    2. **`w07_c4`（`lw_ewma20 HRP`）`+20%` 宽松高原 + `2x` 成本复核（`w08_c2`）**：严守 `top_k=3`, `port_vol_cap <= 0.092`, `mkt_ma <= 140` 安全区；
    3. **单因子 `sqrt_slot_fill`（`breadth_mode='sqrt_slot'`, `w08_c3`）**：用温柔凹函数 `sqrt(min(1, |cands|/K))` 替代
       `slot_fill * breadth_damp` 双重乘子（1 个行业保留 `57.7%` 预算而非 `13.3%`！），叠加 `lw_ewma20 HRP`，目标兼得 `8/9` 正年与 `2024 +18%+`；
    4. **闲置避险资金国债趋势停泊（`shield_mode='treasury_blend'`, `w08_c4`）**：在风险缩放/无多头行业产生大量闲置权重时，
       若 `511260.XSHG`（10Y 国债）处于自身 `MA60` 多头趋势之上，则将闲置现金的 `50%` 停泊于 `511260`、`50%` 留存 `511360` 短融，
       捕捉 2018/2020/2023–24 股熊债牛避险收益（债熊跌破 `MA60` 自动全数退回 `511360`）。

严格防未来函数设计：
  - 所有行业、沪深 300 与 `511260` 收盘价均严格通过 `attribute_history(..., df=True)` 取 T-1 截断数据。
"""
import builtins as _builtins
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

from models.allocation import hierarchical_risk_parity_hrp, ledoit_wolf_cov


__QUANT_META__ = {
    'name': 'Track C: 行业 ETF 风险控制轮动 v8',
    'category': 'factory_track_c',
    'description': '行业ETF轮动 v8：LW+EWMA20 HRP双翼高原2x、sqrt_slot单因子修复2024阻尼、MA60国债趋势避风港',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

SECTOR_POOL = [
    '512800.XSHG',  # 银行
    '159928.XSHE',  # 消费
    '512480.XSHG',  # 半导体
    '159995.XSHE',  # 芯片
    '515880.XSHG',  # 通信
    '159992.XSHE',  # 创新药
    '512010.XSHG',  # 医药
    '512170.XSHG',  # 医疗
    '512660.XSHG',  # 军工
    '515790.XSHG',  # 光伏
    '515030.XSHG',  # 新能车
    '512400.XSHG',  # 有色金属
    '515220.XSHG',  # 煤炭
    '159611.XSHE',  # 电力
    '512880.XSHG',  # 证券
    '512980.XSHG',  # 传媒
    '512690.XSHG',  # 酒
    '512200.XSHG',  # 房地产
    '510880.XSHG',  # 红利
]

SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
TREASURY_CODE = '511260.XSHG'


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.rot_mode = 'decorr_excess_sharpe'
    g.alloc_mode = 'hrp'
    g.hrp_cov_mode = 'lw_ewma20'         # 'lw' | 'lw_ewma20'
    g.mkt_shield_mode = 'binary'
    g.breadth_mode = 'none'              # 'none' | 'sqrt_slot' | 'double'
    g.shield_park_mode = 'short_only'    # 'short_only' | 'treasury_blend'
    g.lookback_win = 60
    g.lookback_win2 = 120
    g.top_k = 3
    g.rebalance_weeks = 2
    g.abs_ma_window = 72
    g.vol_scale_target = 0.16
    g.port_vol_cap = 0.08
    g.cov_mode = 'ewma20'
    g.decorr_penalty = 0.20
    g.mkt_ma_window = 120
    g.mkt_bear_cap = 0.50
    g.cost_stress_mult = 1.0
    g._week_tick = 0

    g.asset_groups = {
        '行业轮动': list(SECTOR_POOL),
        '短债国债避风港': [TREASURY_CODE] + SHIELD_CANDIDATES,
    }

    _apply_cost_settings()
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


def _ewma_cov_ann(mat, halflife=20.0):
    t, _ = mat.shape
    alpha = 1.0 - np.exp(-np.log(2.0) / max(1.0, float(halflife)))
    w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
    w /= w.sum()
    mu = np.sum(mat * w[:, None], axis=0, keepdims=True)
    xc = mat - mu
    cov = (xc * w[:, None]).T @ xc
    return cov * 244.0


def _solve_sector_hrp_weights(rets_df, hrp_cov_mode='lw_ewma20'):
    """True covariance-based HRP allocation across selected sector ETFs (LW or LW+EWMA20)."""
    cols = list(rets_df.columns)
    if not cols:
        return {}
    if len(cols) == 1:
        return {cols[0]: 1.0}
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    if str(hrp_cov_mode).lower() == 'lw_ewma20' and len(rets_df) >= 12:
        cov_ew = _ewma_cov_ann(rets_df.values, halflife=20.0)
        cov_mat = 0.5 * cov_lw + 0.5 * cov_ew
    else:
        cov_mat = cov_lw
    w_arr = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    return {c: float(w) for c, w in zip(cols, w_arr)}


def _calc_breadth_mult(n_cands, n_pool, n_total, top_k, breadth_mode='none'):
    bmode = str(breadth_mode).lower()
    if bmode == 'sqrt_slot':
        return float(np.sqrt(min(1.0, max(0, n_cands) / max(1.0, float(top_k)))))
    if bmode == 'double':
        slot_fill = min(1.0, max(0, n_cands) / max(1.0, float(top_k)))
        mkt_breadth = max(0, n_pool) / max(1.0, float(n_total))
        breadth_damp = min(1.0, max(0.40, mkt_breadth / 0.25)) if mkt_breadth < 0.25 else 1.0
        return float(slot_fill * breadth_damp)
    return 1.0


def on_weekly(context):
    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
    if (g._week_tick - 1) % every_n != 0:
        return

    mode = str(getattr(g, 'rot_mode', 'decorr_excess_sharpe')).lower()
    alloc_mode = str(getattr(g, 'alloc_mode', 'hrp')).lower()
    hrp_cov_mode = str(getattr(g, 'hrp_cov_mode', 'lw_ewma20')).lower()
    breadth_mode = str(getattr(g, 'breadth_mode', 'none')).lower()
    park_mode = str(getattr(g, 'shield_park_mode', 'short_only')).lower()
    lb1 = max(20, int(getattr(g, 'lookback_win', 60)))
    lb2 = int(getattr(g, 'lookback_win2', 120) or 0)
    ma_win = max(20, int(getattr(g, 'abs_ma_window', 72)))
    top_k = max(1, int(getattr(g, 'top_k', 3)))
    mkt_ma = int(getattr(g, 'mkt_ma_window', 120))
    need_bars = max(lb1 + 10, lb2 + 10, ma_win + 10, 75)
    cur = get_current_data()

    mkt_ret_lb1 = 0.0
    mkt_ret_lb2 = 0.0
    regime_cap = 1.0
    bear_floor = float(getattr(g, 'mkt_bear_cap', 0.50))
    mdf = attribute_history('000300.XSHG', max(mkt_ma + 5, lb1 + 10, lb2 + 10), '1d', ['close'], skip_paused=True, df=True)
    if mdf is not None and not mdf.empty:
        mc = mdf['close'].dropna().astype(float)
        if len(mc) > lb1 and mc.iloc[-1 - lb1] > 0:
            mkt_ret_lb1 = float(mc.iloc[-1] / mc.iloc[-1 - lb1] - 1.0)
        if lb2 > 0 and len(mc) > lb2 and mc.iloc[-1 - lb2] > 0:
            mkt_ret_lb2 = float(mc.iloc[-1] / mc.iloc[-1 - lb2] - 1.0)
        if mkt_ma > 0 and len(mc) >= mkt_ma and float(mc.iloc[-1]) < float(mc.iloc[-mkt_ma:].mean()):
            regime_cap = bear_floor

    rows = []
    rets_40_map = {}
    rets_60_map = {}
    for c in SECTOR_POOL:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, need_bars, '1d', ['close'], skip_paused=True, df=True)
        if df is None or len(df) < max(lb1 + 2, ma_win + 2):
            continue
        closes = df['close'].dropna().astype(float)
        if len(closes) < max(lb1 + 2, ma_win + 2) or closes.iloc[-1] <= 0:
            continue
        rets = closes.pct_change().dropna()
        vol_lb1 = max(float(rets.iloc[-lb1:].std() * np.sqrt(252.0)), 0.05)
        vol_20 = max(float(rets.iloc[-20:].std() * np.sqrt(252.0)), 0.05)
        ret_lb1 = float(closes.iloc[-1] / closes.iloc[-1 - lb1] - 1.0)
        ex_sh1 = (ret_lb1 - 0.5 * mkt_ret_lb1) / vol_lb1
        if lb2 > 0 and len(closes) > lb2 and closes.iloc[-1 - lb2] > 0:
            vol_lb2 = max(float(rets.iloc[-lb2:].std() * np.sqrt(252.0)), 0.05)
            ret_lb2 = float(closes.iloc[-1] / closes.iloc[-1 - lb2] - 1.0)
            ex_sh2 = (ret_lb2 - 0.5 * mkt_ret_lb2) / vol_lb2
            ex_sh = 0.5 * (ex_sh1 + ex_sh2)
        else:
            ex_sh = ex_sh1

        ma_val = float(closes.iloc[-ma_win:].mean())
        above_ma = bool(closes.iloc[-1] > ma_val)

        rets_40_map[c] = rets.iloc[-40:]
        rets_60_map[c] = rets.iloc[-60:]
        rows.append({'code': c, 'score': ex_sh, 'vol_20': vol_20, 'above_ma': above_ma})

    if not rows:
        return
    fdf = pd.DataFrame(rows).set_index('code')
    pool = fdf[(fdf['above_ma']) & (fdf['score'] > 0.0)].sort_values('score', ascending=False)

    if mode == 'decorr_excess_sharpe' and len(pool) > 1:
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
    breadth_mult = _calc_breadth_mult(len(cands), len(pool), len(rows), top_k, breadth_mode=breadth_mode)

    if not cands.empty:
        if alloc_mode == 'hrp' and len(cands) >= 2:
            r60_sub = pd.DataFrame({c: rets_60_map[c] for c in cands.index if c in rets_60_map}).dropna()
            if len(r60_sub) >= 20:
                base_w = pd.Series(_solve_sector_hrp_weights(r60_sub, hrp_cov_mode=hrp_cov_mode))
            else:
                iv = 1.0 / cands['vol_20'].clip(lower=0.08)
                base_w = iv / iv.sum()
        else:
            iv = 1.0 / cands['vol_20'].clip(lower=0.08)
            base_w = iv / iv.sum()

        for c, bw in base_w.items():
            v20 = float(cands.loc[c, 'vol_20'])
            scale = min(1.0, vol_cap / v20) if vol_cap > 0 else 1.0
            target_w[c] = float(bw) * scale * regime_cap * breadth_mult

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
        t_share = 0.0
        if park_mode == 'treasury_blend' and _is_tradable(cur, TREASURY_CODE) and rem > 0.10:
            t_df = attribute_history(TREASURY_CODE, 65, '1d', ['close'], skip_paused=True, df=True)
            if t_df is not None and len(t_df) >= 60:
                tc = t_df['close'].dropna().astype(float)
                if len(tc) >= 60 and float(tc.iloc[-1]) > float(tc.iloc[-60:].mean()):
                    t_px = float(cur[TREASURY_CODE].last_price)
                    if total_val * (rem * 0.50) >= t_px * 102.0:
                        t_share = rem * 0.50
                        target_w[TREASURY_CODE] = target_w.get(TREASURY_CODE, 0.0) + t_share
        if shield and (rem - t_share) > 0.01:
            target_w[shield] = target_w.get(shield, 0.0) + (rem - t_share)

    for c, pos in list(context.portfolio.positions.items()):
        if pos.total_amount <= 0:
            continue
        tw = float(target_w.get(c, 0.0))
        cw = float(pos.value) / total_val
        if tw == 0.0 or (cw - tw) > 0.03:
            if _is_tradable(cur, c):
                order_target_value(c, tw * total_val)

    for c, tw in sorted(target_w.items(), key=lambda kv: kv[1]):
        if not _is_tradable(cur, c):
            continue
        cw = float(context.portfolio.positions[c].value) / total_val if c in context.portfolio.positions else 0.0
        if (tw - cw) > 0.03:
            avail = float(context.portfolio.available_cash)
            cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
            want = tw * total_val * 0.995 - cur_v
            if want > 1000.0 and avail > 1000.0:
                order_target_value(c, cur_v + min(want, avail * 0.99))

    record(equity_wt=round(invested * 100.0, 2), regime_cap=round(regime_cap * 100.0, 1), picks=len(cands))
