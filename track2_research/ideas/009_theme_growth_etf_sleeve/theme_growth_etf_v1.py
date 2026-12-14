# -*- coding: utf-8 -*-
"""
Track 2 课题 009：高弹性主题/成长 ETF 独立进攻桶 v1（方案二：搭配 V1.2.1 80/20 分账）
====================================================================================
经济学假设（Economic Hypothesis）：
  `TriLeg ETF V1.2.1 Safe/Agg` 作为 70%~80% 压舱主仓，以 4%~6% 极低回撤实现 8%~10% 跨周期复利，
  但在 2019/2020/2024/2025 等强势主题或全面上行市中，受限于全天候低波动预算（3.9%~5.6%），
  必然阶段性踏空高景气主线。本课题不修改冻结的 `V1.2.1`，而是构建一条定位清晰的「纯权益高弹性
  主题/成长 ETF 独立进攻桶」（拟占总资金 20%，独立预算允许单桶波动 18%~25%、回撤 -18%~-25%）：
    1. 标的池纯净无事后偏见：仅用 100% 流动性充沛的 A 股主流行业/成长主题 ETF（零个股、零 REITs、
       零展期损耗 LOF），不预判未来主题，谁走出强风险调整趋势就自动轮入谁；
    2. 去相关精选 + 拥挤度排序防接盘：以 `60d/120d` 复合夏普动量为主轴，叠加贪心两两去相关惩罚
       （防止同时满仓半导体 `512480` 与芯片 `159995`）及可选 `rank_only` 换手拥挤度温和排序扣减；
    3. 消除双周日历相位运气：默认采用 `stagger_50_50` 零参交错半仓（与 `V1.2.1` 同源）或
       `weekly_hysteresis` 周频排名缓冲，彻底剔除奇偶周运气差；
    4. 严格不抢主仓贝塔：未达绝对趋势门槛（`close > MA` 且 `ret_60 > 0`）的闲置资金**只停泊短融
       `511360` / 银华日利 `511880`**，绝不配置长债或黄金，保证与 `V1.2.1` 拼装时风险预算完全清晰。

严格防未来函数设计：
  - 所有价格与成交额均通过 `attribute_history(..., df=True)` 严格取 T-1 截断数据；
  - 仅在上市满 `max(lookback2, 122)` 个交易日且当日未停牌的 ETF 中评分与调仓。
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
    'name': '高弹性主题/成长 ETF 进攻桶 v1 (课题009 方案二)',
    'category': 'theme_growth_sleeve',
    'description': '面向 80/20 分账的纯 A 股主题成长 ETF 高弹性动量轮动（零个股/零REITs/stagger无相位运气/闲置仅停短融）',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

# 100% 液态主流 A 股行业/成长主题 ETF 池（零 REITs、零海外 QDII、零商品 LOF）
THEME_POOL_FULL = [
    '512480.XSHG',  # 半导体
    '159995.XSHE',  # 芯片
    '515880.XSHG',  # 通信
    '562500.XSHG',  # 机器人
    '159992.XSHE',  # 创新药
    '512010.XSHG',  # 医药
    '512170.XSHG',  # 医疗
    '512660.XSHG',  # 军工
    '515790.XSHG',  # 光伏
    '515030.XSHG',  # 新能源车
    '512400.XSHG',  # 有色金属
    '515220.XSHG',  # 煤炭
    '159611.XSHE',  # 电力
    '512880.XSHG',  # 证券
    '512980.XSHG',  # 传媒
    '159928.XSHE',  # 消费
    '512690.XSHG',  # 酒
    '512800.XSHG',  # 银行
    '510880.XSHG',  # 红利
]

# 叠加主流宽基成长 ETF，确保 2017-2019 早期（半导体/通信/芯片尚未上市前）也有充分成长暴露
GROWTH_BROAD_EXT = [
    '159915.XSHE',  # 创业板ETF (2011上市)
    '588000.XSHG',  # 科创50ETF (2020上市)
    '510500.XSHG',  # 中证500ETF (2013上市)
]

SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']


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

    # 核心参数（简洁透明 <= 8 项，全支持 params_override）
    g.include_broad_growth = True       # True: 含创业板/科创50/中证500; False: 纯19行业
    g.top_k = 3                         # 同时持有主题数量 (2 或 3)
    g.lookback_short = 60               # 中期动量窗
    g.lookback_long = 120               # 中长期动量窗
    g.abs_ma_window = 60                # 个券绝对趋势刹车均线
    g.port_vol_cap = 0.22               # 组合目标年化波动率上限 (0.18 / 0.22 / 0.0=不封顶)
    g.mkt_bear_cap = 0.50               # 沪深300<MA120 熊市仓位上限 (0.50 / 0.65 / 1.0=不限)
    g.rebal_schedule = 'stagger_50_50'  # 'stagger_50_50' | 'weekly_hysteresis'
    g.crowding_penalty = 0.20           # 换手/放量过热排序温和扣减 (0.0=关, 0.20=开)
    g.decorr_penalty = 0.20             # 贪心去相关惩罚，防半导体+芯片同持
    g.rebal_band = 0.04                 # 免交易死区
    g.cost_stress_mult = 1.0            # 1.0=默认, 2.0/3.0=成本压测

    g._stagger_sub_even = {}
    g._stagger_sub_odd = {}
    g._prev_picks = []

    g.asset_groups = {
        '主题成长轮动': list(set(THEME_POOL_FULL) | set(GROWTH_BROAD_EXT)),
        '短债现金': SHIELD_CANDIDATES,
    }

    run_weekly(on_weekly_rebalance, weekday=1, time='open')


def _apply_cost_stress_if_needed():
    if getattr(g, '_cost_applied', False):
        return
    mult = float(getattr(g, 'cost_stress_mult', 1.0))
    if mult != 1.0:
        set_slippage(PriceRelatedSlippage(0.001 * mult), type='fund')
        set_order_cost(
            OrderCost(
                open_tax=0,
                close_tax=0,
                open_commission=0.0001 * mult,
                close_commission=0.0001 * mult,
                min_commission=0.1,
            ),
            type='fund',
        )
    g._cost_applied = True


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def _compute_target_weights(context, cur, prev_picks):
    lb1 = int(getattr(g, 'lookback_short', 60))
    lb2 = int(getattr(g, 'lookback_long', 120))
    ma_win = int(getattr(g, 'abs_ma_window', 60))
    min_bars = max(lb2 + 2, ma_win + 2, 122)
    fetch_bars = min_bars + 5

    pool = list(THEME_POOL_FULL)
    if bool(getattr(g, 'include_broad_growth', True)):
        pool = pool + [c for c in GROWTH_BROAD_EXT if c not in pool]

    # 沪深300 基准用于计算超额夏普与大盘熊市刹车
    mkt_df = attribute_history('000300.XSHG', fetch_bars, '1d', ['close'], skip_paused=True, df=True)
    mkt_bear = False
    mkt_ret_60 = 0.0
    mkt_ret_120 = 0.0
    if mkt_df is not None and len(mkt_df) >= 121:
        mc = mkt_df['close'].dropna().astype(float)
        if len(mc) >= 121 and mc.iloc[-1] > 0:
            mkt_bear = bool(mc.iloc[-1] < float(mc.iloc[-120:].mean()))
            mkt_ret_60 = float(mc.iloc[-1] / mc.iloc[-1 - lb1] - 1.0)
            mkt_ret_120 = float(mc.iloc[-1] / mc.iloc[-1 - lb2] - 1.0)

    rows = []
    rets_map = {}
    for c in pool:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, fetch_bars, '1d', ['close', 'volume'], skip_paused=True, df=True)
        if df is None or len(df) < min_bars:
            continue
        closes = df['close'].dropna().astype(float)
        vols = df['volume'].dropna().astype(float)
        if len(closes) < min_bars or closes.iloc[-1] <= 0:
            continue
        rets = closes.pct_change().dropna()
        if len(rets) < lb2:
            continue

        vol_60 = max(float(rets.iloc[-lb1:].std() * np.sqrt(252.0)), 0.08)
        vol_120 = max(float(rets.iloc[-lb2:].std() * np.sqrt(252.0)), 0.08)
        vol_20 = max(float(rets.iloc[-20:].std() * np.sqrt(252.0)), 0.08)

        ret_60 = float(closes.iloc[-1] / closes.iloc[-1 - lb1] - 1.0)
        ret_120 = float(closes.iloc[-1] / closes.iloc[-1 - lb2] - 1.0)
        above_ma = bool(closes.iloc[-1] > float(closes.iloc[-ma_win:].mean()))

        # 绝对 + 相对风险调整复合得分（兼顾纯主升浪与相对大盘领涨板块）
        abs_sh = 0.55 * (ret_60 / vol_60) + 0.45 * (ret_120 / vol_120)
        rel_sh = 0.55 * ((ret_60 - mkt_ret_60) / vol_60) + 0.45 * ((ret_120 - mkt_ret_120) / vol_120)
        raw_score = 0.60 * abs_sh + 0.40 * rel_sh

        # 20日/60日成交量过热比（防高位爆量接盘）
        v20 = float(vols.iloc[-20:].mean()) if len(vols) >= 20 else 1.0
        v60 = float(vols.iloc[-60:].mean()) if len(vols) >= 60 else 1.0
        vol_surge = (v20 / v60) if v60 > 0 else 1.0

        rets_map[c] = rets.iloc[-60:].values
        rows.append({
            'code': c,
            'raw_score': raw_score,
            'ret_60': ret_60,
            'vol_20': vol_20,
            'vol_60': vol_60,
            'vol_surge': vol_surge,
            'above_ma': above_ma,
        })

    if not rows:
        return {}, [], mkt_bear

    fdf = pd.DataFrame(rows).set_index('code')

    # 标准化 + 温和拥挤度排序扣减（rank_only，不硬砍仓位）
    s_std = max(float(fdf['raw_score'].std()), 1e-9)
    fdf['z_mom'] = (fdf['raw_score'] - float(fdf['raw_score'].mean())) / s_std
    crowd_pen = float(getattr(g, 'crowding_penalty', 0.20))
    if crowd_pen > 0.0 and len(fdf) >= 5:
        v_std = max(float(fdf['vol_surge'].std()), 1e-9)
        z_surge = ((fdf['vol_surge'] - float(fdf['vol_surge'].mean())) / v_std).clip(-2.0, 3.0)
        fdf['score'] = fdf['z_mom'] - crowd_pen * z_surge.clip(lower=0.0)
    else:
        fdf['score'] = fdf['z_mom']

    # 周频滞回模式给予老持仓适度排名保护以控换手
    if str(getattr(g, 'rebal_schedule', 'stagger_50_50')).lower() == 'weekly_hysteresis' and prev_picks:
        for c in prev_picks:
            if c in fdf.index:
                fdf.loc[c, 'score'] += 0.30

    # 绝对趋势门禁：必须站上均线且 60 日收益为正且综合得分 > 0
    eligible = fdf[(fdf['above_ma']) & (fdf['ret_60'] > 0.0) & (fdf['raw_score'] > 0.0)].copy()

    top_k = int(getattr(g, 'top_k', 3))
    decorr = float(getattr(g, 'decorr_penalty', 0.20))
    picks = []
    if not eligible.empty:
        remaining = eligible.sort_values('score', ascending=False).index.tolist()
        while remaining and len(picks) < top_k:
            if not picks or decorr <= 0.0:
                best = remaining.pop(0)
                picks.append(best)
                continue
            best_c = None
            best_adj = -1e9
            for cand in remaining:
                max_corr = 0.0
                r_c = rets_map[cand]
                for p in picks:
                    r_p = rets_map[p]
                    if len(r_c) == len(r_p) and len(r_c) >= 20:
                        cm = float(np.corrcoef(r_c, r_p)[0, 1])
                        if np.isfinite(cm):
                            max_corr = max(max_corr, cm)
                adj = float(eligible.loc[cand, 'score']) - decorr * max(0.0, max_corr)
                if adj > best_adj:
                    best_adj = adj
                    best_c = cand
            if best_c is None:
                break
            picks.append(best_c)
            remaining.remove(best_c)

    # 逆波动率定仓 + 可选组合波动率封顶 + 大盘熊市上限
    target_w = {}
    if picks:
        iv = np.array([1.0 / float(fdf.loc[c, 'vol_60']) for c in picks], dtype=float)
        base_w = iv / iv.sum()
        # 单只最高 45%（top_k=2 时约 50%），防止过度集中
        single_cap = 0.52 if top_k <= 2 else 0.42
        base_w = np.minimum(base_w, single_cap)
        if base_w.sum() > 0:
            base_w = base_w / base_w.sum()

        # 组合事前年化波动率缩放（仅当 port_vol_cap > 0）
        port_cap = float(getattr(g, 'port_vol_cap', 0.22))
        scale = 1.0
        if port_cap > 0.0:
            mat = np.column_stack([rets_map[c] for c in picks])
            cov_ann = np.cov(mat, rowvar=False) * 252.0
            p_var = float(base_w @ cov_ann @ base_w) if cov_ann.ndim == 2 else float(cov_ann) * float(base_w[0] ** 2)
            p_vol = float(np.sqrt(max(p_var, 1e-10)))
            if p_vol > port_cap:
                scale = port_cap / p_vol

        # 若满足条件的主题数少于 top_k，保留对应空槽位给现金，不强行满仓单只
        slot_scale = min(1.0, len(picks) / float(top_k))
        scale = min(scale, slot_scale)

        if mkt_bear:
            bear_cap = float(getattr(g, 'mkt_bear_cap', 0.50))
            scale = min(scale, bear_cap)

        for c, bw in zip(picks, base_w):
            w = float(bw) * scale
            if w > 0.01:
                target_w[c] = w

    # 闲置资金严格仅停泊短融 511360 / 银华日利 511880
    invested = sum(target_w.values())
    rem = max(0.0, 1.0 - invested)
    shield = None
    for sc in SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            shield = sc
            break
    if shield and rem > 0.01:
        target_w[shield] = target_w.get(shield, 0.0) + rem

    return target_w, picks, mkt_bear


def on_weekly_rebalance(context):
    _apply_cost_stress_if_needed()
    cur = get_current_data()
    sched = str(getattr(g, 'rebal_schedule', 'stagger_50_50')).lower()

    if sched == 'stagger_50_50':
        iso_week = int(context.current_dt.isocalendar()[1])
        is_even = (iso_week % 2 == 0)
        new_w, picks, mkt_bear = _compute_target_weights(context, cur, [])
        if not new_w:
            return
        if is_even:
            g._stagger_sub_even = dict(new_w)
            if not g._stagger_sub_odd:
                g._stagger_sub_odd = dict(new_w)
        else:
            g._stagger_sub_odd = dict(new_w)
            if not g._stagger_sub_even:
                g._stagger_sub_even = dict(new_w)
        all_keys = set(g._stagger_sub_even.keys()) | set(g._stagger_sub_odd.keys())
        target_w = {
            k: 0.5 * float(g._stagger_sub_even.get(k, 0.0)) + 0.5 * float(g._stagger_sub_odd.get(k, 0.0))
            for k in all_keys
        }
    else:
        target_w, picks, mkt_bear = _compute_target_weights(context, cur, getattr(g, '_prev_picks', []))
        if not target_w:
            return
        g._prev_picks = list(picks)

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    band = float(getattr(g, 'rebal_band', 0.04))

    # Sell phase first (never leave stale risk exposure)
    for c, pos in list(context.portfolio.positions.items()):
        if pos.total_amount <= 0:
            continue
        tw = float(target_w.get(c, 0.0))
        cw = float(pos.value) / total_val
        if tw < 0.005 or (cw - tw) >= band:
            if _is_tradable(cur, c):
                order_target_value(c, 0.0 if tw < 0.005 else tw * total_val)

    # Buy phase with 99.5% cash safety
    for c, tw in sorted(target_w.items(), key=lambda kv: kv[1]):
        if tw < 0.005 or not _is_tradable(cur, c):
            continue
        cur_v = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        cw = cur_v / total_val
        if (tw - cw) >= band:
            avail = float(context.portfolio.available_cash)
            need = tw * total_val * 0.995 - cur_v
            if need > 1000.0 and avail > 1000.0:
                order_target_value(c, cur_v + min(need, avail * 0.99))

    eq_wt = sum(v for k, v in target_w.items() if k not in SHIELD_CANDIDATES)
    record(
        equity_wt=round(eq_wt * 100.0, 2),
        picks_n=len(picks),
        mkt_bear=1 if mkt_bear else 0,
    )
