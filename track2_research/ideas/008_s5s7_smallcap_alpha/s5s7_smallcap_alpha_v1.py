# -*- coding: utf-8 -*-
"""
S5/S7 小盘反转+低换手 独立单文件策略 v1（零外部依赖 · 聚宽/本地双端直贴）

从主线一 `adaptive_satellite_v2.24` 的「主动小盘 Alpha 腿」中**独立化**而来：
仅保留 Track 1 Round 4 实证的两大正交冠军因子，剥离成长/防御/转债等其它腿，用于独立研究。

经济学假设（Economic Hypothesis）：
  S5 20日超跌反转（-z(ret_20)）：A 股小盘存在过度反应，短期暴跌后均值回复；
  S7 低换手（-z(turnover_ratio)）：低换手=筹码稳定=较少博弈抛压，冷门小盘提供拥挤度反转溢价。
  二者与跨资产配置核心（HRP/TSMOM/行业轮动）低相关，可作为正交进攻腿独立研究。

防未来函数：所有行情/基本面严格 `context.previous_date`（T-1）截断；`from jqdata import *` 内置函数显式恢复。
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

__QUANT_META__ = {
    'name': 'S5/S7 小盘反转+低换手 独立策略 v1',
    'category': 's5s7_smallcap_alpha',
    'description': '中证500+1000 小盘池，S5 20日反转 + S7 低换手 双因子选股，月度调仓，沪深300 MA120 熊市盾牌',
    'benchmark': '000852.XSHG',
    'price_mode': 'open',
}

CSI500 = '000905.XSHG'
CSI1000 = '000852.XSHG'
HS300 = '000300.XSHG'
SHIELD = '511360.XSHG'   # 短融盾牌
CASH = '511880.XSHG'     # 银华日利


def _zscore_winsorize(s):
    s = pd.to_numeric(s, errors='coerce')
    if s.notna().sum() < 5:
        return pd.Series(0.0, index=s.index)
    lo, hi = s.quantile(0.02), s.quantile(0.98)
    sc = s.clip(lo, hi)
    sd = sc.std()
    return (sc - sc.mean()) / sd if (sd and np.isfinite(sd) and sd > 0) else pd.Series(0.0, index=s.index)


def _ensure_state_defaults():
    defaults = {
        'version': 'S5S7-v1',
        # 宇宙与过滤
        'universe_mode': 'csi500_1000',   # 'csi500' | 'csi1000' | 'csi500_1000'
        'min_avg_money_20': 3000.0,        # 20日均成交额(万元)下限，流动性过滤
        'exclude_st': True,
        # 因子
        'w_reversal': 0.50,                # S5 反转权重
        'w_turnover': 0.50,                # S7 低换手权重
        'reversal_lookback': 20,           # S5 回看窗口（交易日）
        # 组合
        'top_k': 20,                       # 持仓数量
        'weight_mode': 'equal',            # 'equal' | 'inverse_vol'
        'max_single_weight': 0.10,         # 单票硬上限
        # 熊市盾牌
        'shield_mode': 'ma120_cash',       # 'none' | 'ma120_cash' | 'ma120_shortbond'
        'mkt_ma_window': 120,
        # 成本
        'cost_stress_mult': 1.0,
        # 运行态
        '_universe_cache': None,
        '_universe_cache_month': None,
        '_last_month_key': None,
        '_inited': False,
    }
    for k, v in defaults.items():
        if not hasattr(g, k):
            setattr(g, k, v.copy() if isinstance(v, (dict, list)) else v)


def _apply_cost_settings():
    mult = max(0.1, float(getattr(g, 'cost_stress_mult', 1.0)))
    set_slippage(PriceRelatedSlippage(0.001 * mult), type='stock')
    set_order_cost(OrderCost(open_tax=0, close_tax=0.001 * mult,
                             open_commission=0.0003 * mult, close_commission=0.0003 * mult,
                             min_commission=5.0 * mult), type='stock')


def initialize(context):
    set_benchmark(CSI1000)
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')
    _ensure_state_defaults()
    _apply_cost_settings()
    run_monthly(on_monthly, monthday=1, time='open')
    run_daily(on_daily, time='14:55')


def after_code_changed(context):
    _ensure_state_defaults()
    _apply_cost_settings()


def _get_universe(context):
    month_key = (context.current_dt.year, context.current_dt.month)
    if getattr(g, '_universe_cache', None) is not None and getattr(g, '_universe_cache_month', None) == month_key:
        return g._universe_cache
    mode = str(getattr(g, 'universe_mode', 'csi500_1000'))
    codes = []
    try:
        if mode in ('csi500', 'csi500_1000'):
            codes += list(get_index_stocks(CSI500, date=context.previous_date))
    except Exception:
        pass
    try:
        if mode in ('csi1000', 'csi500_1000'):
            codes += list(get_index_stocks(CSI1000, date=context.previous_date))
    except Exception:
        pass
    uniq = list(dict.fromkeys(codes))
    g._universe_cache = uniq
    g._universe_cache_month = month_key
    return uniq


def _is_st(codes, context):
    if not getattr(g, 'exclude_st', True) or not codes:
        return set()
    try:
        df = get_extras('is_st', codes, end_date=context.previous_date, count=1, df=True)
        if df is not None and not df.empty:
            row = df.iloc[-1]  # 最新一个交易日的 is_st 状态（Series, index=code）
            return set(row.index[row.astype(bool)])
    except Exception:
        pass
    return set()


def _fetch_price_panel(codes, context, count):
    """批处理拉取价格面板（close/money），返回 {'close': panel, 'money': panel}。"""
    all_raw = []
    for i in range(0, len(codes), 200):
        batch = codes[i:i + 200]
        try:
            raw = get_price(batch, end_date=context.previous_date, count=count,
                            fields=['close', 'money'], skip_paused=True, panel=False)
            if raw is not None and not raw.empty:
                all_raw.append(raw)
        except Exception:
            continue
    if not all_raw:
        return None
    raw = pd.concat(all_raw, ignore_index=True)
    if 'time' not in raw.columns or 'code' not in raw.columns:
        raw = raw.reset_index()
    if 'time' not in raw.columns or 'code' not in raw.columns:
        return None
    close = raw.pivot(index='time', columns='code', values='close')
    money = raw.pivot(index='time', columns='code', values='money') if 'money' in raw.columns else pd.DataFrame()
    return {'close': close, 'money': money}


def _compute_signals(context):
    universe = _get_universe(context)
    if not universe:
        return pd.DataFrame()
    st_set = _is_st(universe, context)
    candidates = [c for c in universe if c not in st_set]
    if not candidates:
        return pd.DataFrame()

    lookback = int(getattr(g, 'reversal_lookback', 20))
    panel = _fetch_price_panel(candidates, context, count=lookback + 5)
    if panel is None or panel['close'].empty:
        return pd.DataFrame()
    close_panel = panel['close']
    money_panel = panel['money']

    rows = []
    for c in candidates:
        if c not in close_panel.columns:
            continue
        close = close_panel[c].dropna()
        if len(close) < lookback + 1:
            continue
        ret = float(close.iloc[-1] / close.iloc[-lookback - 1] - 1.0)
        avg_money = np.nan
        if not money_panel.empty and c in money_panel.columns:
            m = money_panel[c].dropna()
            if len(m) >= 20:
                avg_money = float(m.tail(20).mean() / 10000.0)
        if not np.isfinite(avg_money) or avg_money < float(getattr(g, 'min_avg_money_20', 3000.0)):
            continue
        rows.append({'code': c, 'ret': ret, 'avg_money_20': avg_money})
    if not rows:
        return pd.DataFrame()

    fdf = pd.DataFrame(rows).set_index('code')

    # S7 低换手：per-stock turnover_ratio（T-1 valuation）
    fdf['turnover_ratio'] = np.nan
    try:
        val = get_valuation(list(fdf.index), end_date=context.previous_date, count=1,
                            fields=['turnover_ratio'])
        if val is not None and not val.empty and 'turnover_ratio' in val.columns:
            val = val.drop_duplicates('code').set_index('code')
            fdf['turnover_ratio'] = val['turnover_ratio']
    except Exception:
        pass
    # 缺失换手率填中位数（中性），不整只剔除，避免数据缺口把股票池清空
    med = fdf['turnover_ratio'].median()
    if pd.notna(med):
        fdf['turnover_ratio'] = fdf['turnover_ratio'].fillna(med)
    else:
        fdf['turnover_ratio'] = fdf['turnover_ratio'].fillna(0.0)

    fdf['score_reversal'] = _zscore_winsorize(fdf['ret']) * -1.0          # S5：超跌反转
    fdf['score_turnover'] = _zscore_winsorize(fdf['turnover_ratio']) * -1.0  # S7：低换手
    w_rev = float(getattr(g, 'w_reversal', 0.50))
    w_turn = float(getattr(g, 'w_turnover', 0.50))
    fdf['score'] = w_rev * fdf['score_reversal'] + w_turn * fdf['score_turnover']
    fdf = fdf[fdf['score'].notna()].sort_values('score', ascending=False)
    return fdf


def _is_bear_market(context):
    mode = str(getattr(g, 'shield_mode', 'none'))
    if mode == 'none':
        return False
    win = int(getattr(g, 'mkt_ma_window', 120))
    try:
        df = attribute_history(HS300, win + 5, '1d', ['close'], skip_paused=True, df=True)
        if df is None or len(df) < win:
            return False
        c = df['close'].dropna().astype(float)
        return bool(c.iloc[-1] < c.tail(win).mean())
    except Exception:
        return False


def on_monthly(context):
    cur = get_current_data()
    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return

    bear = _is_bear_market(context)
    if bear:
        for pos in list(context.portfolio.positions.values()):
            if pos.total_amount > 0 and not pos.security.startswith(('511', '518', '159')):
                try:
                    order_target_value(pos.security, 0)
                except Exception:
                    pass
        shield = SHIELD if getattr(g, 'shield_mode', '') == 'ma120_shortbond' else CASH
        order_target_value(shield, total_val * 0.98)
        g._inited = True
        g._last_month_key = (context.current_dt.year, context.current_dt.month)
        return

    fdf = _compute_signals(context)
    if fdf.empty:
        return

    top_k = int(getattr(g, 'top_k', 20))
    sel = fdf.head(top_k)
    max_single = float(getattr(g, 'max_single_weight', 0.10))

    n = max(1, len(sel))
    w = min(1.0 / n, max_single)
    targets = {c: w for c in sel.index}

    tot = sum(targets.values())
    if tot > 0.98:
        sc = 0.98 / tot
        targets = {c: v * sc for c, v in targets.items()}

    cur_vals = {pos.security: float(pos.value) for pos in context.portfolio.positions.values() if pos.total_amount > 0}

    # 1) 卖出不再持有的（先卖，释放现金）；遍历副本，避免引擎 pop 时改变字典大小
    for c, pos in list(context.portfolio.positions.items()):
        if pos.total_amount > 0 and c not in targets and not c.startswith(('511', '518')):
            try:
                order_target_value(c, 0)
            except Exception:
                pass

    # 2) 卖出超配的目标股（先卖，释放现金）
    for c, tw in targets.items():
        tv = total_val * tw
        if cur_vals.get(c, 0.0) > tv * 1.05:  # 超配 5% 才动，避免来回摩擦
            try:
                order_target_value(c, tv)
            except Exception:
                pass

    # 3) 买入低配的目标股（后买，用实际可用现金做预算缩放）
    avail = float(context.portfolio.available_cash)
    under = [(c, tw) for c, tw in targets.items() if cur_vals.get(c, 0.0) < total_val * tw * 0.95]
    buy_total = sum(total_val * tw - cur_vals.get(c, 0.0) for c, tw in under)
    if under and buy_total > 0 and avail > 1000.0:
        budget = avail * 0.98
        scale = min(1.0, budget / buy_total)
        for c, tw in under:
            cv = cur_vals.get(c, 0.0)
            target_val = cv + (total_val * tw - cv) * scale
            if target_val - cv < 500.0:  # 最小交易额守卫，避免碎单
                continue
            try:
                order_target_value(c, target_val)
            except Exception:
                pass

    # 4) 余量现金停泊
    rem = float(context.portfolio.available_cash)
    if rem > 2000.0:
        try:
            order_target_value(CASH, rem)
        except Exception:
            pass

    g._inited = True
    g._last_month_key = (context.current_dt.year, context.current_dt.month)


def on_daily(context):
    tv = float(context.portfolio.total_value)
    if tv <= 0:
        return
    max_w = 0.0
    for pos in context.portfolio.positions.values():
        if pos.total_amount > 0 and not pos.security.startswith(('511', '518')):
            max_w = max(max_w, float(pos.value) / tv)
    record(actual_max_single_stock_wt=round(max_w * 100.0, 2))
