# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track C: 行业 ETF 风险控制轮动 v4（ExcessSharpe高原/去相关选基/双视窗EWMA20控波）
=================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 3 跑出 Track C 全场最佳候选 `w03_c4_excess_sharpe_vol10`（相对沪深300超额夏普 Top3 + 10% 组合协方差控波 +
  MA120 熊市半仓盾牌）：9 年年化 **`+11.08%`**、MaxDD 压至 **`-12.22%`**、Calmar **`0.906`**、Sharpe 突破 **`1.092`**，
  与 `BENCHMARK_V2` 相关性仅 `0.605`（5%~10% 拼装即可同时提升 V2 年化、Calmar 与 Sharpe）。
  v4 在严格无未来函数下检验四项进化假设：
    1. `w03_c4` 偏紧高原复核（`60d`, `top_k=3`, `vol_scale=0.13`, `port_vol_cap=0.08`, `mkt_ma=100`, `bear_cap=0.40`），
       避开 Wave 3 已证伪的 `48d` 过度阻尼区，并检验 `8%` 组合封顶能否令 20% 拼装 `ΔSharpe` 转正；
    2. `w03_c4` +20% 窗口 + 2x 摩擦压力复核（`84d`, `top_k=4`, `vol_scale=0.19`, `port_vol_cap=0.12`, `mkt_ma=144`, `2x cost`）；
    3. 序列去相关行业精选（`decorr_excess_sharpe`）：现有 Top-3 容易同时选中高相关同题材 ETF（如半导体 `512480` + 芯片 `159995`
       + 通信 `515880`，两两相关 >0.85 导致有效分散度仅 ~1.2）。顺序贪心惩罚 `score_i - 0.5 * max_corr(i, picked)`，
       强迫 3 个席位跨产业集群分散，力争压低 MaxDD 至 `-10%` 以内并冲击 Sharpe `>= 1.15`；
    4. 双视窗超额夏普（`60d+120d`）+ `EWMA20` 组合协方差 8% 控波（`cov_mode='ewma20'`, `port_vol_cap=0.08`）：
       更快捕捉成长板块拥挤见顶后的波动率骤升，对齐 `BENCHMARK_V2` 风险带宽。

严格防未来函数设计：
  - 所有行业与沪深300 序列均通过 `attribute_history(..., df=True)` 严格取 T-1 截断数据。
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


__QUANT_META__ = {
    'name': 'Track C: 行业 ETF 风险控制轮动 v4',
    'category': 'factory_track_c',
    'description': '行业ETF轮动 v4：ExcessSharpe±20%高原与2x成本复核、贪心去相关Top3、双视窗+EWMA20组合8%控波',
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

    g.rot_mode = 'excess_sharpe'       # 'excess_sharpe' | 'decorr_excess_sharpe'
    g.lookback_win = 72
    g.lookback_win2 = 0                # >0 时启用双视窗均值(如 120)
    g.top_k = 3
    g.rebalance_weeks = 2
    g.abs_ma_window = 72
    g.vol_scale_target = 0.16
    g.port_vol_cap = 0.10
    g.cov_mode = 'sma20'               # 'sma20' | 'ewma20'
    g.decorr_penalty = 0.50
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
    t, n = mat.shape
    alpha = 1.0 - np.exp(-np.log(2.0) / max(1.0, float(halflife)))
    w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
    w /= w.sum()
    mu = np.sum(mat * w[:, None], axis=0, keepdims=True)
    xc = mat - mu
    cov = (xc * w[:, None]).T @ xc
    return cov * 244.0


def on_weekly(context):
    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
    if (g._week_tick - 1) % every_n != 0:
        return

    mode = str(getattr(g, 'rot_mode', 'excess_sharpe')).lower()
    lb1 = max(20, int(getattr(g, 'lookback_win', 72)))
    lb2 = int(getattr(g, 'lookback_win2', 0) or 0)
    ma_win = max(20, int(getattr(g, 'abs_ma_window', 72)))
    top_k = max(1, int(getattr(g, 'top_k', 3)))
    mkt_ma = int(getattr(g, 'mkt_ma_window', 120))
    need_bars = max(lb1 + 10, lb2 + 10, ma_win + 10, 75)
    cur = get_current_data()

    mkt_ret_lb1 = 0.0
    mkt_ret_lb2 = 0.0
    regime_cap = 1.0
    mdf = attribute_history('000300.XSHG', max(mkt_ma + 5, lb1 + 10, lb2 + 10), '1d', ['close'], skip_paused=True, df=True)
    if mdf is not None and not mdf.empty:
        mc = mdf['close'].dropna().astype(float)
        if len(mc) > lb1 and mc.iloc[-1 - lb1] > 0:
            mkt_ret_lb1 = float(mc.iloc[-1] / mc.iloc[-1 - lb1] - 1.0)
        if lb2 > 0 and len(mc) > lb2 and mc.iloc[-1 - lb2] > 0:
            mkt_ret_lb2 = float(mc.iloc[-1] / mc.iloc[-1 - lb2] - 1.0)
        if mkt_ma > 0 and len(mc) >= mkt_ma:
            if float(mc.iloc[-1]) < float(mc.iloc[-mkt_ma:].mean()):
                regime_cap = float(getattr(g, 'mkt_bear_cap', 0.50))

    rows = []
    rets_20_map = {}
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

        rets_20_map[c] = rets.iloc[-40:]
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
        pen = float(getattr(g, 'decorr_penalty', 0.50))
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
        iv = 1.0 / cands['vol_20'].clip(lower=0.08)
        base_w = iv / iv.sum()
        for c, bw in base_w.items():
            v20 = float(cands.loc[c, 'vol_20'])
            scale = min(1.0, vol_cap / v20) if vol_cap > 0 else 1.0
            target_w[c] = float(bw) * scale * regime_cap

    port_vol_cap = float(getattr(g, 'port_vol_cap', 0.10) or 0.0)
    cov_mode = str(getattr(g, 'cov_mode', 'sma20')).lower()
    if port_vol_cap > 0.0 and target_w:
        pick_codes = [c for c in target_w if c in rets_20_map]
        if pick_codes:
            rmat = pd.DataFrame({c: rets_20_map[c] for c in pick_codes}).dropna()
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
