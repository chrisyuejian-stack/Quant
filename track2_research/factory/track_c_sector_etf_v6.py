# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track C: 行业 ETF 风险控制轮动 v6（HRP行业树±20%高原2x / 非对称连续盾牌 / 真Beta残差信息比率）
==================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 5 迎来 Track C 历史新高：
    - `w05_c3_dual_ewma20_hrp_alloc`（`decorr_excess_sharpe`, `decorr=0.20`, `HRP(is_cov=True)`, `60+120d`, `EWMA20 8%`封顶）
      实现 **`+11.34% / -11.89% / Calmar 0.954 / Sharpe 1.271`**，**`20% ΔSharpe` 跃升至 `+0.0470`**（Track C 新纪录）；
    - `w05_c2` 确认 `9.5%` 封顶在 `2x` 成本下仍保持 `+12.59% / Sharpe 1.197 / ΔSharpe +0.0172`，划清与 `84d/12%` 失控区的界限；
    - `w05_c4` 揭示对称线性盾牌在 `ratio ∈ [1.00, 1.03]` 区间误压仓位，导致 2024 少赚 `7.2pp`。
  v6 在严格无未来函数下检验四项进化假设：
    1. `w05_c3` -20% 严紧高原复核（`50+100d`, `decorr=0.15`, `7.0%` 封顶, `HRP`）；
    2. `w05_c3` +20% 甜区高原 + `2x` 成本压力（`72+144d`, `top_k=4`, `decorr=0.25`, `9.5%` 封顶, `HRP`, `2x cost`）；
    3. 非对称连续大盘盾牌（`mkt_shield_mode='asym_continuous'`）耦合 `w05_c3 HRP`：
       在 `ratio >= 1.0` 时完全不打折（`1.00` 满额进攻），仅在 `ratio ∈ [0.90, 1.00]` 平滑过渡至 `[0.40, 1.00]`；
    4. 真滚动 Beta 剥离的残差信息比率（`score_mode='residual_ir'`）+ `HRP`：
       用每个行业 ETF 对沪深 300 的滚动 `beta_i` 计算真正剥离市场贝塔后的主动信息比率 `(r_s - beta_i * r_mkt) / tracking_error`，
       从制度上消除高贝塔科技板块在普涨期搭便车虚高的偏差。

严格防未来函数设计：
  - 所有行业与沪深 300 序列均通过 `attribute_history(..., df=True)` 严格取 T-1 截断数据。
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
    'name': 'Track C: 行业 ETF 风险控制轮动 v6',
    'category': 'factory_track_c',
    'description': '行业ETF轮动 v6：w05_c3 HRP ±20%高原与2x成本、非对称连续盾牌、真Beta残差信息比率',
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


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.rot_mode = 'decorr_excess_sharpe'  # 'excess_sharpe' | 'decorr_excess_sharpe'
    g.score_mode = 'excess_sharpe'       # 'excess_sharpe' | 'residual_ir'
    g.alloc_mode = 'hrp'                 # 'inv_vol' | 'hrp'
    g.mkt_shield_mode = 'binary'         # 'binary' | 'continuous' | 'asym_continuous'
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
        '短债现金': SHIELD_CANDIDATES,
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


def _solve_sector_hrp_weights(rets_df):
    """True covariance-based HRP allocation across selected sector ETFs."""
    cols = list(rets_df.columns)
    if not cols:
        return {}
    if len(cols) == 1:
        return {cols[0]: 1.0}
    cov_mat = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_arr = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    return {c: float(w) for c, w in zip(cols, w_arr)}


def on_weekly(context):
    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
    if (g._week_tick - 1) % every_n != 0:
        return

    mode = str(getattr(g, 'rot_mode', 'decorr_excess_sharpe')).lower()
    score_mode = str(getattr(g, 'score_mode', 'excess_sharpe')).lower()
    alloc_mode = str(getattr(g, 'alloc_mode', 'hrp')).lower()
    shield_mode = str(getattr(g, 'mkt_shield_mode', 'binary')).lower()
    lb1 = max(20, int(getattr(g, 'lookback_win', 60)))
    lb2 = int(getattr(g, 'lookback_win2', 120) or 0)
    ma_win = max(20, int(getattr(g, 'abs_ma_window', 72)))
    top_k = max(1, int(getattr(g, 'top_k', 3)))
    mkt_ma = int(getattr(g, 'mkt_ma_window', 120))
    need_bars = max(lb1 + 10, lb2 + 10, ma_win + 10, 75)
    cur = get_current_data()

    mkt_ret_lb1 = 0.0
    mkt_ret_lb2 = 0.0
    mkt_rets = pd.Series(dtype=float)
    regime_cap = 1.0
    bear_floor = float(getattr(g, 'mkt_bear_cap', 0.50))
    mdf = attribute_history('000300.XSHG', max(mkt_ma + 5, lb1 + 10, lb2 + 10), '1d', ['close'], skip_paused=True, df=True)
    if mdf is not None and not mdf.empty:
        mc = mdf['close'].dropna().astype(float)
        mkt_rets = mc.pct_change().dropna()
        if len(mc) > lb1 and mc.iloc[-1 - lb1] > 0:
            mkt_ret_lb1 = float(mc.iloc[-1] / mc.iloc[-1 - lb1] - 1.0)
        if lb2 > 0 and len(mc) > lb2 and mc.iloc[-1 - lb2] > 0:
            mkt_ret_lb2 = float(mc.iloc[-1] / mc.iloc[-1 - lb2] - 1.0)
        if mkt_ma > 0 and len(mc) >= mkt_ma:
            ma_m = float(mc.iloc[-mkt_ma:].mean())
            if ma_m > 0:
                ratio = float(mc.iloc[-1]) / ma_m
                if shield_mode == 'asym_continuous':
                    if ratio < 1.0:
                        t = float(np.clip((ratio - 0.90) / 0.10, 0.0, 1.0))
                        regime_cap = bear_floor + t * (1.0 - bear_floor)
                elif shield_mode == 'continuous':
                    t = float(np.clip((ratio - 0.92) / 0.11, 0.0, 1.0))
                    regime_cap = bear_floor + t * (1.0 - bear_floor)
                elif ratio < 1.0:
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

        if score_mode == 'residual_ir' and len(mkt_rets) >= lb1 and len(rets) >= lb1:
            aligned = pd.concat([rets.iloc[-lb1:], mkt_rets.iloc[-lb1:]], axis=1).dropna()
            if len(aligned) >= 20:
                rs = aligned.iloc[:, 0].values
                rm = aligned.iloc[:, 1].values
                vm = float(np.var(rm))
                beta = float(np.clip(np.cov(rs, rm, ddof=0)[0, 1] / vm, 0.3, 1.6)) if vm > 1e-10 else 1.0
                te1 = max(float(np.std(rs - beta * rm) * np.sqrt(252.0)), 0.04)
            else:
                beta, te1 = 0.8, vol_lb1
            ex_sh1 = (ret_lb1 - beta * mkt_ret_lb1) / te1
            if lb2 > 0 and len(closes) > lb2 and closes.iloc[-1 - lb2] > 0:
                ret_lb2 = float(closes.iloc[-1] / closes.iloc[-1 - lb2] - 1.0)
                aligned2 = pd.concat([rets.iloc[-lb2:], mkt_rets.iloc[-lb2:]], axis=1).dropna()
                if len(aligned2) >= 30:
                    rs2 = aligned2.iloc[:, 0].values
                    rm2 = aligned2.iloc[:, 1].values
                    vm2 = float(np.var(rm2))
                    beta2 = float(np.clip(np.cov(rs2, rm2, ddof=0)[0, 1] / vm2, 0.3, 1.6)) if vm2 > 1e-10 else beta
                    te2 = max(float(np.std(rs2 - beta2 * rm2) * np.sqrt(252.0)), 0.04)
                else:
                    beta2, te2 = beta, vol_lb1
                ex_sh2 = (ret_lb2 - beta2 * mkt_ret_lb2) / te2
                ex_sh = 0.5 * (ex_sh1 + ex_sh2)
            else:
                ex_sh = ex_sh1
        else:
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
        rows.append({
            'code': c,
            'score': ex_sh,
            'vol_20': vol_20,
            'above_ma': above_ma,
        })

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
    if not cands.empty:
        if alloc_mode == 'hrp' and len(cands) >= 2:
            r60_sub = pd.DataFrame({c: rets_60_map[c] for c in cands.index if c in rets_60_map}).dropna()
            if len(r60_sub) >= 20:
                base_w = pd.Series(_solve_sector_hrp_weights(r60_sub))
            else:
                iv = 1.0 / cands['vol_20'].clip(lower=0.08)
                base_w = iv / iv.sum()
        else:
            iv = 1.0 / cands['vol_20'].clip(lower=0.08)
            base_w = iv / iv.sum()

        for c, bw in base_w.items():
            v20 = float(cands.loc[c, 'vol_20'])
            scale = min(1.0, vol_cap / v20) if vol_cap > 0 else 1.0
            target_w[c] = float(bw) * scale * regime_cap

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

    invested = sum(target_w.values())
    rem = max(0.0, 0.985 - invested)
    shield = None
    for sc in SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            shield = sc
            break
    if shield and rem > 0.01:
        target_w[shield] = target_w.get(shield, 0.0) + rem

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return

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
            need = tw * total_val * 0.995 - cur_v
            if need > 1000.0 and avail > 1000.0:
                order_target_value(c, cur_v + min(need, avail * 0.99))

    record(equity_wt=round(invested * 100.0, 2), regime_cap=round(regime_cap * 100.0, 1), picks=len(cands))
