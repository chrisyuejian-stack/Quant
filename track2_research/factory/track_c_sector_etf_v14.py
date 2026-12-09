# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track C: 行业 ETF 风险控制轮动 v14（w12_c4响应右翼2x / 7%紧组合波动封顶 / 非对称下行波动突刺急刹 / 全景风格扩展池512890·588000·513530·562500）
=========================================================================================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 13 在 Track C 得到三项关键结构性实证：
    1. `w13_c1`（`w12_c4` `-15% + 2x` 左翼 `lb=50/100, abs_ma=60, port_vol=0.072, mkt_ma=100`）即使在 `2x` 成本下仍把 MaxDD 压低至 **`-7.85%`**（`Calmar 1.355 > w12_c4 1.293`），`2024 +22.2%`；
    2. `w13_c2`（`lb=68/136, abs_ma=72, mkt_ma=120 + 2x`）因慢视窗与 `120` 均线在 2024 踏空至 `+2.0%`，进一步锚定安全响应上沿必须保持 `lookback <= 60, abs_ma <= 68, mkt_ma <= 112`；
    3. 证伪 `w13_c4`（非对称 Sortino 打分 `+12.80% / -10.61%` 劣于 `excess_sharpe`）并定位 `w13_c3`（对称 `v20/v120 > 1.35` 与 `w12_c4` 相关 `1.000`）无效原因在于对称波动无法区分 2024-10 上行暴涨脉冲与 2018/2020/2022 下行崩盘脉冲。
  v14 在严守响应边界与严格无未来函数的前提下验证四项精准进化：
    1. **`w12_c4` 安全响应区内 `+10%` 右翼 + `2x` 成本复核（`w14_c1`）**：配对 `w13_c1` 完整闭环 `w12_c4` 双翼高原；
    2. **更紧组合方差封顶 `port_vol_cap=0.070 + 55/110` 净费实验（`w14_c2`）**：在 `1x` 净费下单变量检验 `7.0%` 组合波动硬顶能否将 `w12_c4` `-10.15%` 回撤压至 `-8.0%` 内、冲击 `Calmar >= 1.45` 且不损 2024–25 进攻力；
    3. **非对称下行波动突刺刹车（`vol_shock_mode='downside_vol_ratio'`, `thresh=1.20`, `w14_c3`）**：
       仅以最近 20 日负收益半波 `dv20` 比 120 日长波 `v120` 检测危机，彻底屏蔽 2024-10 上行脉冲误触发，仅在 2018-02 / 2020-03 / 2022 熊市下跌爆发期提前缩仓转入 `allweather_dyn_bond`；
    4. **全景补充池扩容（`pool_mode='panoramic23'`, `w14_c4`）**：
       引入仓库已有且未纳入原 19 行业池的四只正交风格/产业代表 ETF（`512890` 红利低波、`588000` 科创50、`513530` 港股通红利、`562500` 机器人，外加可选 Phase 3 AI/自由现金流/REITs 自动探测），检验防守+硬科技双边广度能否增厚 2022–2025 表现与拼装 `ΔSharpe`。

严格防未来函数设计：
  - 所有行业、沪深 300 下行波动比、`511260`、`511090` 与 `518880` 收盘价均严格通过 `attribute_history(..., df=True)` 取 T-1 截断数据。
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
    'name': 'Track C: 行业 ETF 风险控制轮动 v14',
    'category': 'factory_track_c',
    'description': '行业ETF轮动 v14：w12_c4安全右翼2x、7%紧组合波动封顶、非对称下行波动突刺刹车、全景风格产业池扩容',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

SECTOR_POOL_BASE = [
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

SECTOR_POOL_PANORAMIC_EXTRA = [
    '512890.XSHG',  # 红利低波ETF (仓库已有，2018-12上市)
    '588000.XSHG',  # 科创50ETF (仓库已有，2020-11上市)
    '513530.XSHG',  # 港股通红利ETF (仓库已有)
    '562500.XSHG',  # 机器人ETF (仓库已有)
    '159819.XSHE',  # 人工智能ETF (Phase 3 可选自动探测)
    '159201.XSHE',  # 自由现金流ETF (Phase 3 可选自动探测)
]

SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
TREASURY_CODE = '511260.XSHG'
LONG30_CODE = '511090.XSHG'
GOLD_CODE = '518880.XSHG'


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.pool_mode = 'base19'                     # 'base19' | 'panoramic23'
    g.rot_mode = 'decorr_excess_sharpe'
    g.alloc_mode = 'hrp'
    g.hrp_cov_mode = 'lw_downside20'
    g.mkt_shield_mode = 'binary'
    g.vol_shock_mode = 'none'                  # 'none' | 'downside_vol_ratio'
    g.vol_shock_thresh = 1.20
    g.vol_shock_floor = 0.45
    g.breadth_mode = 'none'
    g.shield_park_mode = 'allweather_dyn_bond'
    g.lookback_win = 60
    g.lookback_win2 = 120
    g.top_k = 3
    g.rebalance_weeks = 2
    g.abs_ma_window = 72
    g.fast_exit_ma = 30
    g.vol_scale_target = 0.16
    g.port_vol_cap = 0.08
    g.cov_mode = 'ewma20'
    g.decorr_penalty = 0.20
    g.mkt_ma_window = 120
    g.mkt_bear_cap = 0.50
    g.rebal_band = 0.04
    g.cost_stress_mult = 1.0
    g._week_tick = 0

    g.asset_groups = {
        '行业轮动': list(SECTOR_POOL_BASE) + list(SECTOR_POOL_PANORAMIC_EXTRA),
        '短债国债金避风港': [TREASURY_CODE, LONG30_CODE, GOLD_CODE] + SHIELD_CANDIDATES,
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


def _calc_sector_excess_score(closes, rets, mkt_ret_lb1, mkt_ret_lb2, lb1, lb2):
    vol1 = max(float(rets.iloc[-lb1:].std() * np.sqrt(252.0)), 0.05)
    ret1 = float(closes.iloc[-1] / closes.iloc[-1 - lb1] - 1.0)
    ex1 = (ret1 - 0.5 * mkt_ret_lb1) / vol1
    if lb2 > 0 and len(closes) > lb2 and closes.iloc[-1 - lb2] > 0:
        vol2 = max(float(rets.iloc[-lb2:].std() * np.sqrt(252.0)), 0.05)
        ret2 = float(closes.iloc[-1] / closes.iloc[-1 - lb2] - 1.0)
        ex2 = (ret2 - 0.5 * mkt_ret_lb2) / vol2
        return 0.5 * (ex1 + ex2)
    return ex1


def _calc_breadth_mult(n_cands, top_k, breadth_mode='none'):
    if str(breadth_mode).lower() == 'sqrt_slot':
        return float(np.sqrt(min(1.0, max(0, n_cands) / max(1.0, float(top_k)))))
    return 1.0


def _calc_fast_exit_mult(closes, fast_ma_win=0):
    fw = int(fast_ma_win or 0)
    if fw <= 0 or closes is None or len(closes) < fw:
        return 1.0
    ma_f = float(closes.iloc[-fw:].mean())
    return 0.50 if float(closes.iloc[-1]) < ma_f else 1.0


def _resolve_park_allocation(rem, park_mode, treasury_ok, gold_ok, treasury_min_lot_ok, gold_min_lot_ok):
    pmode = str(park_mode).lower()
    t_share = 0.0
    g_share = 0.0
    if rem <= 0.10:
        return 0.0, 0.0, rem
    if pmode == 'treasury_blend':
        if treasury_ok and treasury_min_lot_ok:
            t_share = rem * 0.50
    elif pmode in ('allweather_blend', 'allweather_dyn_bond'):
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
    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
    if (g._week_tick - 1) % every_n != 0:
        return

    pool_mode = str(getattr(g, 'pool_mode', 'base19')).lower()
    pool_codes = list(SECTOR_POOL_BASE)
    if pool_mode == 'panoramic23':
        pool_codes = pool_codes + list(SECTOR_POOL_PANORAMIC_EXTRA)

    mode = str(getattr(g, 'rot_mode', 'decorr_excess_sharpe')).lower()
    alloc_mode = str(getattr(g, 'alloc_mode', 'hrp')).lower()
    hrp_cov_mode = str(getattr(g, 'hrp_cov_mode', 'lw_downside20')).lower()
    vol_shock_mode = str(getattr(g, 'vol_shock_mode', 'none')).lower()
    vol_shock_thresh = float(getattr(g, 'vol_shock_thresh', 1.20))
    vol_shock_floor = float(getattr(g, 'vol_shock_floor', 0.45))
    breadth_mode = str(getattr(g, 'breadth_mode', 'none')).lower()
    park_mode = str(getattr(g, 'shield_park_mode', 'allweather_dyn_bond')).lower()
    lb1 = max(20, int(getattr(g, 'lookback_win', 60)))
    lb2 = int(getattr(g, 'lookback_win2', 120) or 0)
    ma_win = max(20, int(getattr(g, 'abs_ma_window', 72)))
    fast_exit_ma = int(getattr(g, 'fast_exit_ma', 30) or 0)
    top_k = max(1, int(getattr(g, 'top_k', 3)))
    mkt_ma = int(getattr(g, 'mkt_ma_window', 120))
    need_bars = max(lb1 + 10, lb2 + 10, ma_win + 10, fast_exit_ma + 10, 75)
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
    for c in pool_codes:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, need_bars, '1d', ['close'], skip_paused=True, df=True)
        if df is None or len(df) < max(lb1 + 2, ma_win + 2):
            continue
        closes = df['close'].dropna().astype(float)
        if len(closes) < max(lb1 + 2, ma_win + 2) or closes.iloc[-1] <= 0:
            continue
        rets = closes.pct_change().dropna()
        vol_20 = max(float(rets.iloc[-20:].std() * np.sqrt(252.0)), 0.05)
        ex_sh = _calc_sector_excess_score(closes, rets, mkt_ret_lb1, mkt_ret_lb2, lb1, lb2)

        ma_val = float(closes.iloc[-ma_win:].mean())
        above_ma = bool(closes.iloc[-1] > ma_val)
        fast_mult = _calc_fast_exit_mult(closes, fast_ma_win=fast_exit_ma)

        rets_40_map[c] = rets.iloc[-40:]
        rets_60_map[c] = rets.iloc[-60:]
        rows.append({'code': c, 'score': ex_sh, 'vol_20': vol_20, 'above_ma': above_ma, 'fast_mult': fast_mult})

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
    breadth_mult = _calc_breadth_mult(len(cands), top_k, breadth_mode=breadth_mode)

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
            fmult = float(cands.loc[c, 'fast_mult'])
            scale = min(1.0, vol_cap / v20) if vol_cap > 0 else 1.0
            target_w[c] = float(bw) * scale * regime_cap * breadth_mult * fmult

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

        g_trad = _is_tradable(cur, GOLD_CODE)
        g_ok = g_trad and _is_above_ma60(GOLD_CODE) if park_mode in ('allweather_blend', 'allweather_dyn_bond') else False
        t_share_frac = 0.40 if park_mode in ('allweather_blend', 'allweather_dyn_bond') else 0.50
        t_lot_ok = _is_tradable(cur, bond_park_code) and (total_val * rem * t_share_frac >= float(cur[bond_park_code].last_price) * 102.0)
        g_lot_ok = g_trad and (total_val * rem * 0.20 >= float(cur[GOLD_CODE].last_price) * 102.0)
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

    record(equity_wt=round(invested * 100.0, 2), regime_cap=round(regime_cap * 100.0, 1), picks=len(cands))
