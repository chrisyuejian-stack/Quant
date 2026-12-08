# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track C: 行业 ETF 风险控制轮动 v3（c4高原/低拥挤盾牌/超额夏普组合控波）
========================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 2 取得重大突破：`w02_c4`（行业 60d 夏普动量 + 14% 单腿控波 + 沪深300 MA120 熊市半仓切短融）
  将最大回撤从 -27.52% 腰斩至 -13.19%，Calmar 跃升至 0.831、Sharpe 升至 0.991、与 `BENCHMARK_V2`
  相关性压低至 0.546（全场最低！），5%~10% 拼装即可同时抬升收益与夏普并压低回撤；而 `w02_c2`（72d）
  录得全场最高独立年化 +19.64%（Sharpe 0.952）。
  v3 在严格无未来函数下检验四项进化假设：
    1. `w02_c4` -20% 严紧高原（48d 动量/48d 均线/96d 大盘盾牌/11% 控波/40% 熊市上限）；
    2. `w02_c4` +20% 窗口（72d 强效窗口）+ 2x 滑点佣金压力（144d 大盘盾牌/17% 控波/60% 熊市上限）；
    3. `w01_c3`（低拥挤动量 `lowcrowd_mom`）叠加 `c4` 14% 控波与 MA120 熊市盾牌；
    4. 相对沪深300 超额夏普（`excess_sharpe`）+ Top3 行业分散 + 组合事前 10% 协方差波动率封顶
       （`port_vol_cap=0.10`）：直接对齐 `BENCHMARK_V2` 风险带宽，力争独立 Sharpe ≥ 1.15 且 20% 拼装 ΔSharpe > +0.015。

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
    'name': 'Track C: 行业 ETF 风险控制轮动 v3',
    'category': 'factory_track_c',
    'description': '行业ETF轮动 v3：c4±20%高原与2x成本复核、lowcrowd+c4盾牌、相对300超额夏普Top3+组合10%协方差控波',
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

    g.rot_mode = 'sharpe_mom'    # 'sharpe_mom' | 'lowcrowd_mom' | 'excess_sharpe'
    g.lookback_win = 60
    g.top_k = 2
    g.rebalance_weeks = 2
    g.abs_ma_window = 60
    g.vol_scale_target = 0.14
    g.port_vol_cap = 0.0         # >0 (如 0.10) 对入选组合按 20d 协方差二次封顶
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


def on_weekly(context):
    g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
    every_n = max(1, int(getattr(g, 'rebalance_weeks', 2)))
    if (g._week_tick - 1) % every_n != 0:
        return

    mode = str(getattr(g, 'rot_mode', 'sharpe_mom')).lower()
    lb = max(20, int(getattr(g, 'lookback_win', 60)))
    ma_win = max(20, int(getattr(g, 'abs_ma_window', 60)))
    top_k = max(1, int(getattr(g, 'top_k', 2)))
    mkt_ma = int(getattr(g, 'mkt_ma_window', 120))
    need_bars = max(lb + 10, ma_win + 10, 75)
    cur = get_current_data()

    # Fetch CSI300 series for regime cap & excess-return benchmark
    mkt_closes = None
    mkt_ret_lb = 0.0
    regime_cap = 1.0
    mdf = attribute_history('000300.XSHG', max(mkt_ma + 5, lb + 10), '1d', ['close'], skip_paused=True, df=True)
    if mdf is not None and not mdf.empty:
        mc = mdf['close'].dropna().astype(float)
        mkt_closes = mc
        if len(mc) > lb and mc.iloc[-1 - lb] > 0:
            mkt_ret_lb = float(mc.iloc[-1] / mc.iloc[-1 - lb] - 1.0)
        if mkt_ma > 0 and len(mc) >= mkt_ma:
            if float(mc.iloc[-1]) < float(mc.iloc[-mkt_ma:].mean()):
                regime_cap = float(getattr(g, 'mkt_bear_cap', 0.50))

    rows = []
    rets_map = {}
    for c in SECTOR_POOL:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, need_bars, '1d', ['close', 'volume'], skip_paused=True, df=True)
        if df is None or len(df) < max(lb + 2, ma_win + 2):
            continue
        closes = df['close'].dropna().astype(float)
        vols = df['volume'].dropna().astype(float)
        if len(closes) < max(lb + 2, ma_win + 2) or closes.iloc[-1] <= 0:
            continue
        rets = closes.pct_change().dropna()
        vol_lb = max(float(rets.iloc[-lb:].std() * np.sqrt(252.0)), 0.05)
        vol_20 = max(float(rets.iloc[-20:].std() * np.sqrt(252.0)), 0.05)
        ret_lb = float(closes.iloc[-1] / closes.iloc[-1 - lb] - 1.0)
        ma_val = float(closes.iloc[-ma_win:].mean())
        above_ma = bool(closes.iloc[-1] > ma_val)

        v20 = float(vols.iloc[-20:].mean()) if len(vols) >= 20 else 1.0
        v_lb = float(vols.iloc[-lb:].mean()) if len(vols) >= lb else 1.0
        vol_surge = (v20 / v_lb) if v_lb > 0 else 1.0

        rets_map[c] = rets.iloc[-20:]
        rows.append({
            'code': c,
            'sharpe_lb': ret_lb / vol_lb,
            'excess_sharpe': (ret_lb - 0.5 * mkt_ret_lb) / vol_lb,
            'vol_20': vol_20,
            'vol_surge': vol_surge,
            'above_ma': above_ma,
        })

    if not rows:
        return
    fdf = pd.DataFrame(rows).set_index('code')

    if mode == 'lowcrowd_mom':
        s1 = (fdf['sharpe_lb'] - fdf['sharpe_lb'].mean()) / max(fdf['sharpe_lb'].std(), 1e-9)
        s2 = (fdf['vol_surge'] - fdf['vol_surge'].mean()) / max(fdf['vol_surge'].std(), 1e-9)
        fdf['score'] = s1 - 0.5 * s2
    elif mode == 'excess_sharpe':
        fdf['score'] = fdf['excess_sharpe']
    else:
        fdf['score'] = fdf['sharpe_lb']

    cands = fdf[(fdf['above_ma']) & (fdf['score'] > 0.0)].sort_values('score', ascending=False).head(top_k)

    target_w = {}
    vol_cap = float(getattr(g, 'vol_scale_target', 0.14))
    if not cands.empty:
        iv = 1.0 / cands['vol_20'].clip(lower=0.08)
        base_w = iv / iv.sum()
        for c, bw in base_w.items():
            v20 = float(cands.loc[c, 'vol_20'])
            scale = min(1.0, vol_cap / v20) if vol_cap > 0 else 1.0
            target_w[c] = float(bw) * scale * regime_cap

    port_vol_cap = float(getattr(g, 'port_vol_cap', 0.0) or 0.0)
    if port_vol_cap > 0.0 and target_w:
        pick_codes = [c for c in target_w if c in rets_map]
        if pick_codes:
            rmat = pd.DataFrame({c: rets_map[c] for c in pick_codes}).dropna()
            if len(rmat) >= 12:
                w_vec = np.array([target_w[c] for c in pick_codes], dtype=float)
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
