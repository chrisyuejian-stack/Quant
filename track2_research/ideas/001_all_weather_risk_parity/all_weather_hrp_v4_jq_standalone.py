# -*- coding: utf-8 -*-
"""
Track 2 核心压舱石（聚宽云端零依赖自包含实盘/模拟盘直贴版）：
五象限正交全天候分层风险平价 HRP v4 (all_weather_hrp_v4_jq_standalone.py)

========================================================================
核心特性（可直接全文粘贴至聚宽 JoinQuant 云端回测 / 模拟盘 / 实盘运行）：
1. 零外部模块依赖：完整内联 Ledoit-Wolf (2004) 收缩协方差 + López de Prado (2016)
   层次风险平价 HRP + 偏离带低换手缓冲 + QDII/黄金高溢价熔断保护，仅依赖 numpy/pandas/jqdata；
2. 12 年全周期 + 12 格参数高原验证（2015-01-05 ~ 2026-12-07，直面 2015 股灾与 2016-2017 债熊）：
   - 默认参数 `w60 / b05`：12 年累计 +150.52%（年化 8.04%）、最大回撤 -4.41%、Calmar 1.822；
     与 Track 1 V2.24 UltraSat 组成 78/22 母组合实现 9 年 +120.75%（年化 9.26%）、回撤 -5.93%、9/9 全正年；
   - 可选纯核心极稳档 `w90 / b03`（修改下方 2 行即可）：12 年累计 +134.82%（年化 7.45%）、最大回撤 -4.33%、12/12 全正年；
3. 严格无未来函数（双环境自动适配）：
   - 跨时区美股 QDII（513500/513100）溢价率严格锚定 T-2 交易日（规避 T-1 净值滞后公布）；
   - 优先调用本地扩展 `premium_rate`，在聚宽云端自动回退为 `get_extras('unit_net_value')` + 未复权收盘价实时精算；
4. 每月第 1 个交易日开盘调仓，打印清晰的目标权重与买卖清单，支持全自动模拟盘或个人券商 10 分钟手动跟单。
========================================================================
"""
try:
    from jqdata import *  # noqa: F401, F403
except ImportError:
    pass

# 聚宽云端环境会用 numpy.sum 等覆盖内置 sum，导致 sum(dict.values()) 报错，显式恢复 Python 内置函数
import builtins as _builtins
sum = _builtins.sum
min = _builtins.min
max = _builtins.max
abs = _builtins.abs
round = _builtins.round

import numpy as np
import pandas as pd


__QUANT_META__ = {
    'name': '全天候五象限 HRP v4 聚宽云端自包含部署版 (w60/b05)',
    'category': 'asset_allocation',
    'description': '零外部依赖单文件，可直接粘贴至聚宽运行模拟盘/实盘；内联 Ledoit-Wolf + HRP + 双环境兼容 T-2 QDII 溢价保护',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}


# 五象限正交标的池（2018 前老牌高流动性 ETF 优先，缺位自动顺延兜底）
QUADRANT_CONFIG = [
    ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
    ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
    ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
    ('黄金商品', 1, ['518880.XSHG', '159934.XSHE', '159985.XSHE']),
    ('海外QDII', 2, ['513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG']),
]

ASSET_GROUPS = {name: list(codes) for name, _, codes in QUADRANT_CONFIG}
ASSET_GROUPS['现金管理'] = ['511880.XSHG', '511360.XSHG']

CASH_PROXY_CANDIDATES = ['511880.XSHG', '511360.XSHG']
PREMIUM_GUARD_CODES = {
    '513500.XSHG', '513100.XSHG', '159920.XSHE', '513030.XSHG', '513520.XSHG',
    '518880.XSHG', '159934.XSHE', '159985.XSHE',
}
CROSS_TZ_QDII_PREFIXES = ('513', '159920', '159941', '159605', '159632', '159509', '159501')


# ============================================================
# 内联金融工程算子库（纯 NumPy，与 models/allocation/optimizers.py 逐比特一致）
# ============================================================

def _ledoit_wolf_cov(returns, annualize=244.0):
    """Ledoit & Wolf (2004) 解析线性收缩协方差矩阵。"""
    x = np.asarray(returns, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError('returns must be a 2D array')
    valid = np.all(np.isfinite(x), axis=1)
    x = x[valid]
    t, n = x.shape
    if n == 0:
        return np.zeros((0, 0), dtype=np.float64)
    if t <= 2:
        return np.eye(n, dtype=np.float64) * 0.04

    x = x - np.mean(x, axis=0, keepdims=True)
    sample_cov = (x.T @ x) / float(t)

    mu = np.trace(sample_cov) / float(n)
    f_target = mu * np.eye(n, dtype=np.float64)

    delta_mat = sample_cov - f_target
    dist_sq = float(np.sum(delta_mat ** 2))
    if dist_sq <= 1e-18:
        return sample_cov * float(annualize)

    x2 = x ** 2
    beta_num = float(np.sum((x2.T @ x2) / float(t) - sample_cov ** 2))
    beta = max(0.0, min(dist_sq, beta_num / float(t)))
    shrinkage = beta / dist_sq

    shrunk = (1.0 - shrinkage) * sample_cov + shrinkage * f_target
    ridge = max(1e-10, 1e-6 * mu)
    shrunk = shrunk + ridge * np.eye(n, dtype=np.float64)
    return shrunk * float(annualize)


def _single_linkage_order(dist):
    """纯 NumPy 单链接层次聚类与树状叶子排序。"""
    n = dist.shape[0]
    if n <= 2:
        return list(range(n))

    clusters = {i: [i] for i in range(n)}
    dmat = dist.astype(np.float64).copy()
    np.fill_diagonal(dmat, np.inf)
    active_ids = list(range(n))
    next_id = n

    while len(active_ids) > 1:
        sub = dmat[np.ix_(active_ids, active_ids)]
        flat_idx = int(np.argmin(sub))
        ia, ib = divmod(flat_idx, len(active_ids))
        if ia == ib:
            ib = (ia + 1) % len(active_ids)
        ca, cb = active_ids[min(ia, ib)], active_ids[max(ia, ib)]

        merged_leaves = clusters.pop(ca) + clusters.pop(cb)
        clusters[next_id] = merged_leaves

        new_d = np.minimum(dmat[ca, :], dmat[cb, :])
        padded = np.full((next_id + 1, next_id + 1), np.inf, dtype=np.float64)
        padded[:next_id, :next_id] = dmat
        padded[next_id, :next_id] = new_d
        padded[:next_id, next_id] = new_d
        dmat = padded

        active_ids = [cid for cid in active_ids if cid not in (ca, cb)] + [next_id]
        next_id += 1

    return clusters[active_ids[0]]


def _cluster_var(cov, indices):
    sub = cov[np.ix_(indices, indices)]
    inv_diag = 1.0 / np.clip(np.diag(sub), 1e-12, None)
    w = inv_diag / np.sum(inv_diag)
    return float(w @ sub @ w)


def _hierarchical_risk_parity_hrp(cov_mat):
    """López de Prado (2016) 分层风险平价 HRP（纯 NumPy 确定性求解）。"""
    cov = np.asarray(cov_mat, dtype=np.float64)
    n = cov.shape[0]
    if n == 0:
        return np.array([], dtype=np.float64)
    if n == 1:
        return np.array([1.0], dtype=np.float64)

    std = np.sqrt(np.clip(np.diag(cov), 1e-12, None))
    corr = np.clip(cov / np.outer(std, std), -1.0, 1.0)
    np.fill_diagonal(corr, 1.0)
    dist = np.sqrt(np.clip(0.5 * (1.0 - corr), 0.0, 1.0))
    pdist = np.sqrt(np.sum((dist[:, None, :] - dist[None, :, :]) ** 2, axis=-1))

    sort_ix = _single_linkage_order(pdist)
    weights = np.ones(n, dtype=np.float64)
    clusters = [sort_ix]

    while clusters:
        next_clusters = []
        for cl in clusters:
            if len(cl) <= 1:
                continue
            mid = len(cl) // 2
            left, right = cl[:mid], cl[mid:]
            v_left = _cluster_var(cov, left)
            v_right = _cluster_var(cov, right)
            denom = v_left + v_right
            alpha = 1.0 - v_left / denom if denom > 0 else 0.5
            weights[left] *= alpha
            weights[right] *= (1.0 - alpha)
            if len(left) > 1:
                next_clusters.append(left)
            if len(right) > 1:
                next_clusters.append(right)
        clusters = next_clusters

    s = float(np.sum(weights))
    return weights / s if s > 0 else np.full(n, 1.0 / n, dtype=np.float64)


def _apply_no_trade_band(current_weights, target_weights, abs_band=0.05, rel_band=0.15):
    """绝对 + 相对双偏离带低换手缓冲器。"""
    all_keys = sorted(set(current_weights.keys()) | set(target_weights.keys()))
    cur = {k: max(0.0, float(current_weights.get(k, 0.0))) for k in all_keys}
    tgt = {k: max(0.0, float(target_weights.get(k, 0.0))) for k in all_keys}

    cur_sum = sum(cur.values())
    cur = {k: (v / cur_sum if cur_sum > 0 else 0.0) for k, v in cur.items()}
    tgt_sum = sum(tgt.values())
    tgt = {k: (v / tgt_sum if tgt_sum > 0 else 0.0) for k, v in tgt.items()}

    breached = False
    for k in all_keys:
        if k == 'CASH':
            continue
        diff = abs(cur[k] - tgt[k])
        rel = diff / max(tgt[k], 0.05)
        if diff > float(abs_band) and rel > float(rel_band):
            breached = True
            break

    return {k: round(v, 6) for k, v in (tgt if breached else cur).items() if v > 1e-8}


def _apply_qdii_premium_guard(target_weights, premium_rates_pct,
                              soft_cap_pct=3.0, hard_halt_pct=6.0, fallback_key='CASH'):
    """QDII / 黄金场内高溢价线性降仓与 6% 硬熔断保护器。"""
    out = {}
    redirected = 0.0
    for code, w in target_weights.items():
        wf = float(w)
        if wf <= 0 or code == fallback_key:
            if wf > 0:
                out[code] = out.get(code, 0.0) + wf
            continue
        prem = premium_rates_pct.get(code)
        if prem is None or not np.isfinite(prem) or prem <= soft_cap_pct:
            out[code] = wf
        elif prem >= hard_halt_pct:
            redirected += wf
        else:
            keep_ratio = (hard_halt_pct - float(prem)) / (hard_halt_pct - soft_cap_pct)
            kept = wf * keep_ratio
            out[code] = round(kept, 6)
            redirected += (wf - kept)

    if redirected > 1e-8:
        out[fallback_key] = round(out.get(fallback_key, 0.0) + redirected, 6)
    return {k: round(v, 6) for k, v in out.items() if v > 1e-8}


# ============================================================
# 聚宽策略生命周期
# ============================================================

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

    _init_params()
    _reset_schedule()


def after_code_changed(context):
    _init_params()
    _reset_schedule()


def _init_params():
    # 默认采用 12 年参数高原最高卡玛档（w60/b05）：+150.52% / -4.41% / Calmar 1.822
    # 若偏好纯核心 12/12 全自然年正收益极稳档，将下面两行改为: cov_window = 90, abs_band = 0.03
    g.cov_window = 60
    g.abs_band = 0.05
    g.rel_band = 0.15
    g.qdii_soft_cap = 3.0       # QDII/黄金溢价率 > 3% 线性降仓
    g.qdii_hard_halt = 6.0      # QDII/黄金溢价率 >= 6% 清零转入 10Y 国债
    g.asset_groups = ASSET_GROUPS


def _reset_schedule():
    try:
        unschedule_all()
    except Exception:
        pass
    run_monthly(rebalance_hrp_core, monthday=1, time='open')


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and u.last_price > 0
    except Exception:
        return False


def _pick_quadrant_universe(min_bars, fetch_bars):
    cur = get_current_data()
    picked_by_quad = {}
    series_map = {}

    for qname, max_picks, candidates in QUADRANT_CONFIG:
        q_codes = []
        for c in candidates:
            if len(q_codes) >= max_picks:
                break
            if not _is_tradable(cur, c):
                continue
            df = attribute_history(c, fetch_bars, '1d', ['close'], skip_paused=True, fq='pre')
            if df is None or len(df) < min_bars:
                continue
            s = df['close'].dropna()
            if len(s) < min_bars:
                continue
            q_codes.append(c)
            series_map[c] = s
        if q_codes:
            picked_by_quad[qname] = q_codes
    return picked_by_quad, series_map


def _pick_cash_proxy():
    cur = get_current_data()
    for c in CASH_PROXY_CANDIDATES:
        if _is_tradable(cur, c):
            return c, float(cur[c].last_price)
    return None, 0.0


def _is_cross_tz_qdii(code):
    return str(code or '').startswith(CROSS_TZ_QDII_PREFIXES)


def _query_premium_pct_at(codes, end_date):
    """
    双环境无未来函数场内溢价率查询：
    1) 本地仓库引擎直接读取预计算 `premium_rate`；
    2) 聚宽云端自动回退为 `get_extras('unit_net_value')` + 未复权收盘价计算 (close/nav - 1)*100。
    """
    out = {}
    if not codes:
        return out

    # Path 1: local engine pre-calculated premium_rate
    try:
        prem_df = get_extras('premium_rate', codes, end_date=end_date, count=5)
        if prem_df is not None and not prem_df.empty:
            latest = prem_df.ffill().iloc[-1]
            for c in codes:
                val = latest.get(c, np.nan)
                if pd.notna(val) and np.isfinite(val):
                    out[c] = float(val)
            if out:
                return out
    except Exception:
        pass

    # Path 2: JoinQuant cloud native fallback via unit_net_value + raw close (fq=None)
    try:
        nav_df = get_extras('unit_net_value', codes, end_date=end_date, count=5, df=True)
        px_df = get_price(codes, end_date=end_date, count=5, fields=['close'], fq=None, panel=False)
        if nav_df is not None and not nav_df.empty and px_df is not None and not px_df.empty:
            latest_nav = nav_df.ffill().iloc[-1]
            if 'code' in px_df.columns:
                latest_px = px_df.dropna(subset=['close']).groupby('code')['close'].last()
            elif 'close' in px_df.columns and len(codes) == 1:
                latest_px = {codes[0]: px_df['close'].ffill().iloc[-1]}
            else:
                latest_px = {}
            for c in codes:
                nav_v = latest_nav.get(c, np.nan)
                px_v = latest_px.get(c, np.nan) if hasattr(latest_px, 'get') else np.nan
                if pd.notna(nav_v) and pd.notna(px_v) and float(nav_v) > 0 and float(px_v) > 0:
                    out[c] = (float(px_v) / float(nav_v) - 1.0) * 100.0
    except Exception:
        pass
    return out


def _fetch_latest_premium_map(context, codes):
    watch = [c for c in codes if c in PREMIUM_GUARD_CODES]
    if not watch:
        return {}
    out = {}
    domestic = [c for c in watch if not _is_cross_tz_qdii(c)]
    qdii = [c for c in watch if _is_cross_tz_qdii(c)]

    if domestic:
        out.update(_query_premium_pct_at(domestic, context.previous_date))

    if qdii:
        try:
            # 跨时区美股 QDII T-1 净值滞后至 T 日晚间公布，严格锚定 T-2 杜绝未来数据
            prev_days = list(get_trade_days(end_date=context.previous_date, count=2))
            if len(prev_days) >= 2:
                out.update(_query_premium_pct_at(qdii, prev_days[0]))
        except Exception:
            pass
    return out


def rebalance_hrp_core(context):
    cov_win = max(30, int(getattr(g, 'cov_window', 60)))
    fetch_bars = cov_win + 10
    min_bars = min(40, cov_win)

    picked_by_quad, series_map = _pick_quadrant_universe(min_bars=min_bars, fetch_bars=fetch_bars)
    valid_codes = [c for q_codes in picked_by_quad.values() for c in q_codes]
    if len(valid_codes) < 2:
        return

    px_df = pd.DataFrame({c: series_map[c] for c in valid_codes}).dropna()
    if len(px_df) < 25:
        return
    ret_df = px_df.pct_change().dropna().iloc[-cov_win:]
    if len(ret_df) < 20:
        return

    cov_mat = _ledoit_wolf_cov(ret_df, annualize=244.0)
    w_vec = _hierarchical_risk_parity_hrp(cov_mat)
    raw_weights = {c: float(w) for c, w in zip(valid_codes, w_vec)}

    safe_fallback = picked_by_quad['利率国债'][0] if '利率国债' in picked_by_quad else 'CASH'
    target_weights = {c: w * 0.98 for c, w in raw_weights.items() if w > 0}

    # QDII / 黄金高溢价熔断保护
    soft_cap = float(getattr(g, 'qdii_soft_cap', 3.0))
    hard_halt = float(getattr(g, 'qdii_hard_halt', 6.0))
    prem_map = {}
    if hard_halt > soft_cap > 0:
        prem_map = _fetch_latest_premium_map(context, list(target_weights.keys()))
        if prem_map:
            target_weights = _apply_qdii_premium_guard(
                target_weights,
                prem_map,
                soft_cap_pct=soft_cap,
                hard_halt_pct=hard_halt,
                fallback_key=safe_fallback,
            )
            target_weights.pop('CASH', None)

    # 闲置现金满 1 手自动切入银华日利（511880）
    total_val = context.portfolio.total_value
    cash_proxy, proxy_px = _pick_cash_proxy()
    invested_risk = sum(target_weights.values())
    residual_w = max(0.0, 0.98 - invested_risk)
    min_lot_val = proxy_px * 105.0 if proxy_px > 0 else 10500.0
    if cash_proxy and total_val * residual_w >= min_lot_val:
        target_weights[cash_proxy] = target_weights.get(cash_proxy, 0.0) + residual_w

    # 偏离带低换手缓冲
    current_weights = {}
    held_sum = 0.0
    for c in set(list(target_weights.keys()) + list(context.portfolio.positions.keys())):
        pos = context.portfolio.positions.get(c)
        cw = (pos.value / total_val) if (pos and total_val > 0) else 0.0
        current_weights[c] = cw
        held_sum += cw
    current_weights['CASH'] = max(0.0, 1.0 - held_sum)
    target_weights['CASH'] = max(0.0, 1.0 - sum(target_weights.values()))

    banded = _apply_no_trade_band(
        current_weights,
        target_weights,
        abs_band=float(getattr(g, 'abs_band', 0.05)),
        rel_band=float(getattr(g, 'rel_band', 0.15)),
    )
    final_weights = {k: v for k, v in banded.items() if k != 'CASH'}

    # 实盘跟单日志摘要
    prem_str = ', '.join('%s:%.2f%%' % (k, v) for k, v in sorted(prem_map.items())) if prem_map else '无'
    wt_str = ' | '.join('%s:%.1f%%' % (k, v * 100.0) for k, v in sorted(final_weights.items(), key=lambda x: -x[1]))
    log.info('[HRP v4 月度调仓] 总资产 %.0f | 溢价率(%s) | 目标: %s' % (total_val, prem_str, wt_str))

    # 严格先卖后买执行
    for held in list(context.portfolio.positions.keys()):
        if final_weights.get(held, 0.0) < 0.01:
            order_target_value(held, 0)

    for c, w in sorted(final_weights.items(), key=lambda kv: kv[1]):
        cur_w = current_weights.get(c, 0.0)
        if w < cur_w - 0.005:
            order_target_value(c, total_val * w)

    for c, w in sorted(final_weights.items(), key=lambda kv: kv[1], reverse=True):
        cur_w = current_weights.get(c, 0.0)
        if w > cur_w + 0.005:
            order_target_value(c, total_val * w)

    # 输出五象限遥测曲线
    w_arr = np.array([final_weights.get(c, 0.0) for c in valid_codes], dtype=float)
    pred_vol_pct = round(float(np.sqrt(max(0.0, float(w_arr @ cov_mat @ w_arr)))) * 100.0, 2)
    a_eq_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['A股宽基'] + ASSET_GROUPS['红利价值']) * 100.0, 2)
    bond_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['利率国债']) * 100.0, 2)
    gold_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['黄金商品']) * 100.0, 2)
    qdii_pct = round(sum(final_weights.get(c, 0.0) for c in ASSET_GROUPS['海外QDII']) * 100.0, 2)
    cash_pct = round(max(0.0, (1.0 - sum(final_weights.get(c, 0.0) for c in valid_codes)) * 100.0), 2)
    record(
        pred_vol=pred_vol_pct,
        a_share_wt=a_eq_pct,
        bond_wt=bond_pct,
        gold_wt=gold_pct,
        qdii_wt=qdii_pct,
        cash_wt=cash_pct,
    )
