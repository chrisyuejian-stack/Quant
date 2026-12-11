# -*- coding: utf-8 -*-
"""
本地回测引擎主入口：加载聚宽策略 .py 原样运行，输出标准化回测结果与 summary.json。
用法:
  python3 -m engine.backtester \
    --strategy track1_live/strategy/adaptive_satellite_v2.19.py \
    --start 2023-01-03 --end 2026-08-14 --cash 100000 \
    --out runs/local_v219
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import types
import warnings
import math
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from .data_store import DataStore, _to_date, _to_str
from .jq_compat import (
    FixedSlippage,
    JQRuntime,
    OrderCost,
    PriceRelatedSlippage,
    or_,
    query,
)


def _build_jqdata_module(rt: JQRuntime) -> types.ModuleType:
    mod = types.ModuleType('jqdata')
    mod.g = rt.g
    mod.log = rt.log
    mod.OrderCost = OrderCost
    mod.PriceRelatedSlippage = PriceRelatedSlippage
    mod.FixedSlippage = FixedSlippage
    mod.query = query
    mod.or_ = or_
    mod.valuation = rt.valuation
    mod.indicator = rt.indicator
    mod.balance = rt.balance
    mod.macro = rt.macro
    mod.finance = rt.finance
    mod.bond = rt.bond

    mod.set_benchmark = rt.set_benchmark
    mod.set_option = rt.set_option
    mod.set_slippage = rt.set_slippage
    mod.set_order_cost = rt.set_order_cost
    mod.unschedule_all = rt.unschedule_all
    mod.run_daily = rt.run_daily
    mod.run_weekly = rt.run_weekly
    mod.run_monthly = rt.run_monthly
    mod.record = rt.record

    mod.get_trade_days = rt.get_trade_days
    mod.get_all_securities = rt.get_all_securities
    mod.get_security_info = rt.get_security_info
    mod.get_index_stocks = rt.get_index_stocks
    mod.get_industry = rt.get_industry
    mod.get_extras = rt.get_extras
    mod.get_current_data = rt.get_current_data
    mod.get_price = rt.get_price
    mod.attribute_history = rt.attribute_history
    mod.get_fundamentals = rt.get_fundamentals
    mod.get_valuation = rt.get_valuation
    mod.run_query = rt.run_query

    mod.order = rt.order
    mod.order_target = rt.order_target
    mod.order_value = rt.order_value
    mod.order_target_value = rt.order_target_value
    return mod


def _load_strategy_module(strategy_path: str, jq_mod: types.ModuleType):
    with open(strategy_path, 'r', encoding='utf-8') as f:
        src = f.read()

    prev_jq = sys.modules.get('jqdata')
    sys.modules['jqdata'] = jq_mod
    try:
        mod = types.ModuleType('jq_strategy')
        mod.__file__ = os.path.abspath(strategy_path)
        for k, v in jq_mod.__dict__.items():
            if not k.startswith('__'):
                mod.__dict__[k] = v
        code = compile(src, strategy_path, 'exec')
        exec(code, mod.__dict__)
        return mod
    finally:
        if prev_jq is not None:
            sys.modules['jqdata'] = prev_jq
        else:
            sys.modules.pop('jqdata', None)


def _compute_metrics(result_df: pd.DataFrame, tx_df: pd.DataFrame, starting_cash: float, rt: JQRuntime) -> dict:
    if result_df.empty:
        return {}

    eq = 1.0 + result_df['策略收益'] / 100.0
    bm = 1.0 + result_df['基准收益'] / 100.0
    peaks = eq.cummax().clip(lower=1.0)
    dd = eq / peaks - 1.0
    dr = eq / eq.shift(1, fill_value=1.0) - 1.0
    yrs = max(len(eq) / 244.0, 1e-6)

    total_ret = float((eq.iloc[-1] - 1.0) * 100.0)
    bm_ret = float((bm.iloc[-1] - 1.0) * 100.0)
    excess_ret = float(((eq.iloc[-1] / bm.iloc[-1]) - 1.0) * 100.0) if bm.iloc[-1] > 0 else 0.0
    ann_ret = float(((eq.iloc[-1] ** (1.0 / yrs)) - 1.0) * 100.0) if eq.iloc[-1] > 0 else -100.0
    max_dd = float(dd.min() * 100.0)
    max_dd_date = str(dd.idxmin().date()) if hasattr(dd.idxmin(), 'date') else str(dd.idxmin())[:10]
    calmar_ratio = round(ann_ret / abs(max_dd), 3) if max_dd < -1e-6 else None

    max_uw = 0
    cur_uw = 0
    for is_under in (dd < -1e-9).tolist():
        if is_under:
            cur_uw += 1
            if cur_uw > max_uw:
                max_uw = cur_uw
        else:
            cur_uw = 0

    std = float(dr.std()) if len(dr) > 1 else 0.0
    sharpe_rf0 = float(dr.mean() / std * np.sqrt(244)) if std > 0 else 0.0
    rf_daily = 0.04 / 244.0
    sharpe_rf04 = float((dr.mean() - rf_daily) / std * np.sqrt(244)) if std > 0 else 0.0

    annual = {}
    for y, grp in eq.groupby(eq.index.year):
        prev_e = float(eq[eq.index < grp.index[0]].iloc[-1]) if (eq.index < grp.index[0]).any() else 1.0
        prev_b = float(bm[bm.index < grp.index[0]].iloc[-1]) if (bm.index < grp.index[0]).any() else 1.0
        s_ret = float((grp.iloc[-1] / prev_e - 1.0) * 100.0)
        b_ret = float((bm[grp.index].iloc[-1] / prev_b - 1.0) * 100.0)
        y_dd = float((grp / grp.cummax().clip(lower=prev_e) - 1.0).min() * 100.0)
        annual[str(y)] = {
            'strategy_pct': round(s_ret, 2),
            'benchmark_pct': round(b_ret, 2),
            'excess_pct': round(s_ret - b_ret, 2),
            'max_dd_pct': round(y_dd, 2),
        }

    segments = {}
    for label, a, b in [('bear_2023_2024', '2023-01-03', '2024-09-12'), ('bull_2024_2026', '2024-09-13', '2026-08-14')]:
        sub_e = eq[a:b]
        sub_b = bm[a:b]
        if len(sub_e) >= 1:
            prior_e = eq[eq.index < sub_e.index[0]]
            prior_b = bm[bm.index < sub_b.index[0]]
            base_e = float(prior_e.iloc[-1]) if len(prior_e) else 1.0
            base_b = float(prior_b.iloc[-1]) if len(prior_b) else 1.0
            segments[label] = {
                'start': str(sub_e.index[0].date()),
                'end': str(sub_e.index[-1].date()),
                'strategy_pct': round(float((sub_e.iloc[-1] / base_e - 1.0) * 100.0), 2),
                'benchmark_pct': round(float((sub_b.iloc[-1] / base_b - 1.0) * 100.0), 2),
                'max_dd_pct': round(float(((sub_e / sub_e.cummax().clip(lower=base_e)) - 1.0).min() * 100.0), 2),
            }

    trade_stats = {
        'count': int(len(tx_df)),
        'total_fee': round(float(tx_df['手续费'].sum()), 2) if not tx_df.empty else 0.0,
        'realized_pnl': round(float(tx_df['平仓盈亏'].sum()), 2) if not tx_df.empty else 0.0,
        'buy_count': int((tx_df['交易类型'] == '买').sum()) if not tx_df.empty else 0,
        'sell_count': int((tx_df['交易类型'] == '卖').sum()) if not tx_df.empty else 0,
        'error_count': int(rt.log.error_count),
        'warn_count': int(rt.log.warn_count),
    }

    return {
        'total_return_pct': round(total_ret, 2),
        'benchmark_return_pct': round(bm_ret, 2),
        'excess_return_pct': round(excess_ret, 2),
        'annualized_return_pct': round(ann_ret, 2),
        'max_drawdown_pct': round(max_dd, 2),
        'max_drawdown_date': max_dd_date,
        'calmar_ratio': calmar_ratio,
        'max_underwater_days': int(max_uw),
        'sharpe_rf0': round(sharpe_rf0, 3),
        'sharpe_rf04': round(sharpe_rf04, 3),
        'final_value': round(float(starting_cash * eq.iloc[-1]), 2),
        'trading_days': int(len(eq)),
        'annual': annual,
        'segments': segments,
        'trades': trade_stats,
    }


def run_backtest(
    strategy_path: str,
    start_date: str,
    end_date: str,
    initial_cash: float = 100000.0,
    data_dir: Optional[str] = None,
    out_dir: Optional[str] = None,
    params_override: Optional[Dict[str, Any]] = None,
    price_mode: str = 'open',
    benchmark_override: Optional[str] = None,
    progress_cb=None,
    progress_every: int = 5,
    should_cancel=None,
    require_real_factors: bool = False,
    preview_next_open: bool = False,
) -> Dict[str, Any]:
    t0 = time.time()
    ds = DataStore(data_dir=data_dir)
    try:
        if require_real_factors or os.environ.get('JQSIM_REQUIRE_FACTORS') == '1':
            ds.require_factors()
        rt = JQRuntime(ds, starting_cash=initial_cash, price_mode=price_mode)
        if ds.factor_overlay != 'full':
            rt.log.warn(f'[engine] factor_overlay={ds.factor_overlay}; formal reconciliation requires real factors')
        jq_mod = _build_jqdata_module(rt)

        strat = _load_strategy_module(strategy_path, jq_mod)

        # 设置初始日期以便 initialize 中如有需要可读取
        all_days = ds.get_trade_days(start_date=start_date, end_date=end_date)
        if len(all_days) == 0:
            raise ValueError(f'No trading days in [{start_date}, {end_date}]')

        first_idx = ds.day_to_idx[all_days[0]]
        prev_day = ds.trade_days[first_idx - 1] if first_idx > 0 else all_days[0]
        rt.context.previous_date = prev_day
        rt.context.current_dt = dt.datetime.combine(all_days[0], dt.time(9, 0, 0))
        rt.log.current_dt = rt.context.current_dt

        if hasattr(strat, 'initialize'):
            strat.initialize(rt.context)

        if benchmark_override:
            rt.set_benchmark(benchmark_override)

        if params_override:
            for k, v in params_override.items():
                setattr(rt.g, k, v)
            rt.log.info(f'[engine] params_override applied: {params_override}')

        if hasattr(strat, 'process_initialize'):
            strat.process_initialize(rt.context)

        # 基准首日基准值：取回测前一日收盘（与聚宽一致，首日基准收益反映首日涨跌）
        bm_code = rt.benchmark
        bm_base_day = _to_str(prev_day)
        bm_base = ds.get_px_scalar(bm_code, bm_base_day, 'close')
        if not np.isfinite(bm_base) or bm_base <= 0:
            bm_base_day = _to_str(all_days[0])
            bm_base = ds.get_px_scalar(bm_code, bm_base_day, 'open')
        bm_base_factor = ds.get_px_scalar(bm_code, bm_base_day, 'factor')
        if not np.isfinite(bm_base_factor) or bm_base_factor <= 0:
            bm_base_factor = 1.0

        week_days_map: Dict[tuple, List[Any]] = {}
        month_days_map: Dict[tuple, List[Any]] = {}
        for td in ds.trade_days:
            iso = td.isocalendar()
            week_days_map.setdefault((int(iso[0]), int(iso[1])), []).append(td)
            month_days_map.setdefault((int(td.year), int(td.month)), []).append(td)

        result_rows: List[dict] = []
        position_rows: List[dict] = []
        prev_total = float(initial_cash)
        prev_day_iter = prev_day

        total_days = len(all_days)
        peak_total = float(initial_cash)
        max_dd_pct = 0.0
        last_log_idx = 0
        cancelled = False
        step_every = max(1, int(progress_every))

        for day_idx, d in enumerate(all_days):
            if should_cancel is not None:
                try:
                    if should_cancel():
                        cancelled = True
                        rt.log.warn(f'[engine] 收到取消指令，在 {d} 安全中止回测')
                        break
                except Exception:
                    pass

            d_str = _to_str(d)
            prev_str = _to_str(prev_day_iter)
            rt.context.previous_date = prev_day_iter
            rt.context.current_dt = dt.datetime.combine(d, dt.time(9))
            rt.log.current_dt = rt.context.current_dt
            rt._current_data_cache = None
            rt.day_buy_amount = 0.0
            rt.day_sell_amount = 0.0

            # T+1 解锁：昨日买入今日可用；若有复权因子变化，精确区分“份额拆分/送转股”与“现金分红派息”
            for code, pos in list(rt.context.portfolio.positions.items()):
                pos.closeable_amount = pos.total_amount
                pos.today_amount = 0
                f_prev = ds.get_px_scalar(code, prev_str, 'factor')
                f_cur = ds.get_px_scalar(code, d_str, 'factor')
                if np.isfinite(f_prev) and np.isfinite(f_cur) and f_prev > 0 and f_cur > 0 and abs(f_cur / f_prev - 1.0) > 1e-6:
                    ratio = float(f_cur / f_prev)
                    prev_close = ds.get_px_scalar(code, prev_str, 'close')
                    if not np.isfinite(prev_close) or prev_close <= 0:
                        history = ds.get_price(code, end_date=prev_str, fields=['close'], fq=None)
                        valid = history.loc[np.isfinite(history['close']) & (history['close'] > 0), 'close']
                        prev_close = float(valid.iloc[-1]) if len(valid) else float('nan')
                    _apply_corporate_action(
                        code=code,
                        pos=pos,
                        portfolio=rt.context.portfolio,
                        ratio=ratio,
                        prev_close=prev_close,
                        asset_type=rt._asset_type(code),
                    )

            # 更新开盘参考价以便盘中计算 total_value
            cd_proxy = CurrentDataProxy_helper(rt, d_str)
            for code, pos in rt.context.portfolio.positions.items():
                px = cd_proxy(code)
                if np.isfinite(px) and px > 0:
                    pos.price = px

            # 汇总当日应触发的定时任务（run_daily + run_weekly + run_monthly）
            due_tasks: List[tuple] = list(rt.scheduled_daily)
            if rt.scheduled_periodic:
                iso = d.isocalendar()
                w_bucket = week_days_map.get((int(iso[0]), int(iso[1])), [])
                m_bucket = month_days_map.get((int(d.year), int(d.month)), [])
                for freq, func, idx, t_str in rt.scheduled_periodic:
                    bucket = w_bucket if freq == 'weekly' else m_bucket
                    pos_i = (idx - 1) if idx > 0 else (len(bucket) + idx)
                    if 0 <= pos_i < len(bucket) and bucket[pos_i] == d:
                        due_tasks.append((func, t_str))

            for func, t_str in sorted(due_tasks, key=lambda task: _parse_time_str(task[1])):
                hh, mm = _parse_time_str(t_str)
                rt.context.current_dt = dt.datetime.combine(d, dt.time(hh, mm, 0))
                rt.log.current_dt = rt.context.current_dt
                rt._current_data_cache = None
                for code, pos in rt.context.portfolio.positions.items():
                    px = rt.get_current_data()[code].last_price
                    if np.isfinite(px) and px > 0:
                        pos.price = px
                func(rt.context)

            # 收盘估值（15:00/16:00）
            rt.context.current_dt = dt.datetime.combine(d, dt.time(15, 0, 0))
            rt.log.current_dt = rt.context.current_dt

            for code, pos in rt.context.portfolio.positions.items():
                cl = ds.get_px_scalar(code, d_str, 'close')
                if np.isfinite(cl) and cl > 0:
                    pos.price = cl

            tot_val = rt.context.portfolio.total_value
            day_pnl = tot_val - prev_total
            strat_ret_pct = (tot_val / initial_cash - 1.0) * 100.0
            if tot_val > peak_total:
                peak_total = tot_val
            cur_dd_pct = ((tot_val / peak_total) - 1.0) * 100.0 if peak_total > 0 else 0.0
            if cur_dd_pct < max_dd_pct:
                max_dd_pct = cur_dd_pct

            bm_close = ds.get_px_scalar(bm_code, d_str, 'close')
            bm_cur_f = ds.get_px_scalar(bm_code, d_str, 'factor')
            bm_adj = (bm_cur_f / bm_base_f_val) if (np.isfinite(bm_cur_f) and bm_cur_f > 0 and (bm_base_f_val := bm_base_factor) > 0) else 1.0
            if np.isfinite(bm_close) and np.isfinite(bm_base) and bm_base > 0:
                bm_ret_pct = ((bm_close * bm_adj) / bm_base - 1.0) * 100.0
                excess_pct = ((tot_val / initial_cash) / ((bm_close * bm_adj) / bm_base) - 1.0) * 100.0
            else:
                bm_ret_pct = 0.0
                excess_pct = strat_ret_pct

            result_rows.append({
                '时间': f'{d_str} 16:00:00',
                '基准收益': round(bm_ret_pct, 4),
                '策略收益': round(strat_ret_pct, 4),
                '当日盈利': round(max(0.0, day_pnl), 2),
                '当日亏损': round(min(0.0, day_pnl), 2),
                '当日买入': round(rt.day_buy_amount, 2),
                '当日卖出': round(-rt.day_sell_amount, 2) if rt.day_sell_amount > 0 else 0.0,
                '超额收益(%)': round(excess_pct, 4),
            })

            for code, pos in rt.context.portfolio.positions.items():
                info = ds.sec_info.get(code, {})
                disp = info.get('display_name', code)
                atype = '基金' if rt._asset_type(code) in ('fund', 'bond') else '股票'
                mv = pos.value
                float_pnl = (pos.price - pos.avg_cost) * pos.total_amount
                position_rows.append({
                    '日期': d_str,
                    '品种': atype,
                    '标的': f'{disp}({code})',
                    '多空': '多',
                    '数量': f'{pos.total_amount}股',
                    '可用数量': f'{pos.closeable_amount}股',
                    '收盘价/结算价': round(pos.price, 3),
                    '市值/价值': round(mv, 2),
                    '盈亏/逐笔浮盈': round(float_pnl, 2),
                    '开仓均价': round(pos.avg_cost, 3),
                    '总资产': round(tot_val, 2),
                    '仓位占比': f'{(mv / tot_val * 100.0) if tot_val > 0 else 0.0:.2f}%',
                })

            if progress_cb is not None and (day_idx == 0 or (day_idx + 1) % step_every == 0 or day_idx == total_days - 1):
                new_logs = [ln[:4000] for ln in rt.log.lines[last_log_idx:] if ln.strip()][-50:]
                last_log_idx = len(rt.log.lines)
                days_done = day_idx + 1
                pct = round(days_done / total_days * 100.0, 2)
                payload = {
                    'current_date': d_str,
                    'days_done': days_done,
                    'total_days': total_days,
                    'progress_pct': pct,
                    'strategy_ret_pct': round(float(strat_ret_pct), 2),
                    'benchmark_ret_pct': round(float(bm_ret_pct), 2),
                    'max_dd_pct': round(float(max_dd_pct), 2),
                    'trade_count': int(len(rt.transactions)),
                    'error_count': int(rt.log.error_count),
                    'curve_point': [d_str, round(float(strat_ret_pct), 2), round(float(bm_ret_pct), 2), round(float(cur_dd_pct), 2)],
                    'log_lines': new_logs,
                    'is_final': day_idx == total_days - 1,
                }
                try:
                    progress_cb(payload)
                except Exception:
                    pass

            prev_total = tot_val
            prev_day_iter = d

        result_df = pd.DataFrame(result_rows)
        if not result_df.empty:
            result_df['时间_dt'] = pd.to_datetime(result_df['时间'])
            metrics_df = result_df.set_index('时间_dt')
        else:
            metrics_df = pd.DataFrame()
        tx_df = pd.DataFrame(rt.transactions, columns=['日期','委托时间','品种','标的','code','交易类型','下单类型','成交数量','成交价','成交额','平仓盈亏','手续费','状态'])
        pos_df = pd.DataFrame(position_rows)

        strat_meta = getattr(strat, '__QUANT_META__', None)
        if not isinstance(strat_meta, dict):
            sidecar_path = os.path.splitext(strategy_path)[0] + '.meta.json'
            if os.path.isfile(sidecar_path):
                try:
                    with open(sidecar_path, 'r', encoding='utf-8') as mf:
                        loaded_meta = json.load(mf)
                    if isinstance(loaded_meta, dict):
                        strat_meta = loaded_meta
                except Exception:
                    strat_meta = None

        raw_groups = getattr(rt.g, 'asset_groups', None)
        if not isinstance(raw_groups, dict) and isinstance(strat_meta, dict):
            raw_groups = strat_meta.get('asset_groups')
        clean_asset_groups: Optional[Dict[str, List[str]]] = None
        if isinstance(raw_groups, dict) and raw_groups:
            clean_asset_groups = {
                str(g_name): [str(c) for c in codes]
                for g_name, codes in raw_groups.items()
                if isinstance(codes, (list, tuple, set))
            }

        summary = _compute_metrics(metrics_df, tx_df, initial_cash, rt)
        summary.update({
            'strategy': strategy_path,
            'start_date': _to_str(all_days[0]),
            'end_date': _to_str(all_days[-1]),
            'initial_cash': initial_cash,
            'benchmark': bm_code,
            'price_mode': price_mode,
            'params_override': params_override or {},
            'elapsed_seconds': round(time.time() - t0, 2),
            'data_dir': ds.data_dir,
            'cancelled': cancelled,
            'factor_overlay': ds.factor_overlay,
            'price_sources': sorted(rt.price_sources),
            'annualization_days': 244,
            'risk_free_rate': 0.04,
        })
        if clean_asset_groups:
            summary['asset_groups'] = clean_asset_groups
        if isinstance(strat_meta, dict):
            summary['strategy_meta'] = {
                k: v for k, v in strat_meta.items() if k in ('name', 'track', 'category', 'record_labels')
            }

        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            out_res = result_df.drop(columns=['时间_dt']) if '时间_dt' in result_df.columns else result_df
            out_res.to_csv(os.path.join(out_dir, 'result.csv'), index=False)
            tx_df.to_csv(os.path.join(out_dir, 'transaction.csv'), index=False)
            pos_df.to_csv(os.path.join(out_dir, 'position.csv'), index=False)
            with open(os.path.join(out_dir, 'log.txt'), 'w', encoding='utf-8') as f:
                f.write('\n'.join(rt.log.lines) + '\n')
            if rt.records_by_date:
                rec_dates = sorted(rt.records_by_date.keys())
                num_keys: List[str] = []
                rec_events: List[dict] = []
                for rd in rec_dates:
                    dmap = rt.records_by_date[rd]
                    for rk, rv in dmap.items():
                        if isinstance(rv, str) and rv.strip():
                            rec_events.append({'date': rd, 'code': rk, 'reason': rv.strip()[:120]})
                        elif (isinstance(rv, (int, float)) or rv is None) and rk not in num_keys:
                            num_keys.append(rk)
                rec_series = {
                    rk: [
                        rt.records_by_date[rd].get(rk)
                        if isinstance(rt.records_by_date[rd].get(rk), (int, float))
                        else None
                        for rd in rec_dates
                    ]
                    for rk in num_keys
                }
                rec_labels = (
                    strat_meta.get('record_labels')
                    if isinstance(strat_meta, dict) and isinstance(strat_meta.get('record_labels'), dict)
                    else {}
                )
                with open(os.path.join(out_dir, 'records.json'), 'w', encoding='utf-8') as rf:
                    json.dump(
                        {
                            'dates': rec_dates,
                            'series': rec_series,
                            'labels': rec_labels,
                            'events': rec_events,
                        },
                        rf,
                        ensure_ascii=False,
                        indent=2,
                    )

        # Optional post-backtest dry-run preview of NEXT trading day 09:30 open rebalance orders
        # Runs strictly AFTER all real backtest CSV/log artifacts are written -> zero impact on backtest results.
        if preview_next_open and not cancelled and len(all_days) > 0:
            try:
                from .cn_calendar import (
                    get_month_trade_days,
                    get_week_trade_days,
                    next_cn_trade_day,
                )

                last_day = all_days[-1]
                last_str = _to_str(last_day)
                cal_known = getattr(ds, 'calendar_trade_days', ds.trade_days)
                next_day, calendar_verified, calendar_source = next_cn_trade_day(
                    last_day, known_trade_days=cal_known
                )
                next_str = _to_str(next_day)
                preview_warnings: List[str] = []
                if not calendar_verified:
                    preview_warnings.append(
                        f'next_trade_date ({next_str}) 超出已核验节假日表，请人工核对交易所休市日历'
                    )

                # Inspect T-day raw status (paused / limit-up / limit-down) for held symbols
                def _inspect_t_day_flags(sym: str) -> List[str]:
                    flags: List[str] = []
                    p_raw = ds.get_px_scalar(sym, last_str, 'paused')
                    c_raw = ds.get_px_scalar(sym, last_str, 'close')
                    hi_raw = ds.get_px_scalar(sym, last_str, 'high_limit')
                    lo_raw = ds.get_px_scalar(sym, last_str, 'low_limit')
                    if np.isnan(p_raw) or p_raw >= 0.5 or not np.isfinite(c_raw) or c_raw <= 0:
                        flags.append('t_day_paused')
                    else:
                        if np.isfinite(hi_raw) and hi_raw > 0 and c_raw >= hi_raw - 1e-4:
                            flags.append('t_day_limit_up')
                        if np.isfinite(lo_raw) and lo_raw > 0 and c_raw <= lo_raw + 1e-4:
                            flags.append('t_day_limit_down')
                    return flags

                # Unlock T+1 shares & mark positions at last_day real close
                for c_k, p_obj in rt.context.portfolio.positions.items():
                    p_obj.closeable_amount = p_obj.total_amount
                    p_obj.today_amount = 0
                    cl_px = ds.get_px_scalar(c_k, last_str, 'close')
                    if np.isfinite(cl_px) and cl_px > 0:
                        p_obj.price = float(cl_px)

                pre_total = float(rt.context.portfolio.total_value)
                pre_weights = {
                    c_k: round((p_obj.value / pre_total * 100.0) if pre_total > 0 else 0.0, 2)
                    for c_k, p_obj in rt.context.portfolio.positions.items()
                    if p_obj.total_amount > 0
                }
                pre_tx_len = len(rt.transactions)
                pre_log_len = len(rt.log.lines)

                rt.context.previous_date = last_day
                rt._preview_price_date = last_str
                rt._preview_rejected_orders = []
                rt.price_mode = 'preview_close'
                rt.day_buy_amount = 0.0
                rt.day_sell_amount = 0.0

                due_preview: List[tuple] = [
                    (fn, ts) for fn, ts in rt.scheduled_daily if _parse_time_str(ts) <= (10, 30)
                ]
                if rt.scheduled_periodic:
                    w_bucket, w_verified = get_week_trade_days(next_day, known_trade_days=cal_known)
                    m_bucket, m_verified = get_month_trade_days(next_day, known_trade_days=cal_known)
                    for freq, fn, idx, ts in rt.scheduled_periodic:
                        if _parse_time_str(ts) > (10, 30):
                            continue
                        is_ok = w_verified if freq == 'weekly' else m_verified
                        bucket = w_bucket if freq == 'weekly' else m_bucket
                        if not is_ok or not bucket:
                            preview_warnings.append(
                                f'未核验完整{freq}交易日历，已安全跳过周期任务 idx={idx} 以防误触发'
                            )
                            continue
                        pos_i = (idx - 1) if idx > 0 else (len(bucket) + idx)
                        if 0 <= pos_i < len(bucket) and bucket[pos_i] == next_day:
                            due_preview.append((fn, ts))

                for fn, ts in sorted(due_preview, key=lambda task: _parse_time_str(task[1])):
                    hh, mm = _parse_time_str(ts)
                    rt.context.current_dt = dt.datetime.combine(next_day, dt.time(hh, mm, 0))
                    rt.log.current_dt = rt.context.current_dt
                    rt._current_data_cache = None
                    fn(rt.context)

                post_total = float(rt.context.portfolio.total_value)
                post_weights = {
                    c_k: round((p_obj.value / post_total * 100.0) if post_total > 0 else 0.0, 2)
                    for c_k, p_obj in rt.context.portfolio.positions.items()
                    if p_obj.total_amount > 0
                }
                raw_tgt = getattr(rt.g, 'last_target_combined', None)
                strategy_target_weights: Dict[str, float] = {}
                if isinstance(raw_tgt, dict) and raw_tgt:
                    strategy_target_weights = {
                        str(k): round(float(v) * 100.0, 2)
                        for k, v in raw_tgt.items()
                        if isinstance(v, (int, float)) and math.isfinite(float(v)) and float(v) > 1e-4
                    }

                preview_orders: List[Dict[str, Any]] = []
                for tx in rt.transactions[pre_tx_len:]:
                    tx_type = str(tx.get('交易类型') or '').strip()
                    tx_low = tx_type.lower()
                    if '卖' in tx_type or 'sell' in tx_low:
                        side = 'sell'
                    elif '买' in tx_type or 'buy' in tx_low:
                        side = 'buy'
                    else:
                        continue  # ignore non-trade entries (e.g. dividends / cashflows)
                    c_code = str(tx.get('code') or '')
                    info = ds.sec_info.get(c_code, {})
                    disp_name = info.get('display_name') or c_code
                    sh = abs(int(round(float(tx.get('成交数量') or 0))))
                    px = round(float(tx.get('成交价') or 0.0), 4)
                    amt = round(abs(float(tx.get('成交额') or (sh * px))), 2)
                    post_wt = post_weights.get(c_code, 0.0)
                    strat_wt = strategy_target_weights.get(c_code) if strategy_target_weights else None
                    o_flags = _inspect_t_day_flags(c_code)
                    if sh % 100 != 0:
                        o_flags.append('odd_lot_shares')
                    preview_orders.append({
                        'side': side,
                        'code': c_code,
                        'name': disp_name,
                        'shares': sh,
                        'ref_price': px,
                        'est_amount': amt,
                        'cur_weight_pct': pre_weights.get(c_code, 0.0),
                        'target_weight_pct': post_wt,
                        'post_trade_weight_pct': post_wt,
                        'strategy_target_weight_pct': strat_wt,
                        'risk_flags': o_flags,
                    })

                # Also detect T-day paused/limit anomalies on held positions (even if no order was filled)
                anomalous_held: List[str] = []
                for h_code in set(pre_weights.keys()) | set(post_weights.keys()):
                    hf = _inspect_t_day_flags(h_code)
                    if hf:
                        anomalous_held.append(f'{h_code}({",".join(hf)})')
                if anomalous_held:
                    preview_warnings.append(
                        f'以下标的在 {last_str} 存在停牌或涨跌停状态，次日 09:25 集合竞价请人工复核：{", ".join(sorted(anomalous_held))}'
                    )

                rejected_orders = list(getattr(rt, '_preview_rejected_orders', []) or [])
                if rejected_orders:
                    preview_warnings.append(
                        f'预演期间有 {len(rejected_orders)} 笔委托因停牌/涨跌停/资金或T+1被拦截，切勿误判为正常零交易'
                    )

                # Broker-grade execution order: SELLS FIRST, then BUYS (sorted by amount descending)
                preview_orders.sort(key=lambda o: (0 if o['side'] == 'sell' else 1, -float(o['est_amount'])))
                preview_logs = [ln.strip() for ln in rt.log.lines[pre_log_len:] if ln.strip()][-25:]

                summary['next_open_preview'] = {
                    'next_trade_date': next_str,
                    'signal_based_on': last_str,
                    'calendar_verified': bool(calendar_verified),
                    'calendar_source': calendar_source,
                    'reference_price_mode': 'last_close',
                    'execution_disclaimer': (
                        '参考价为 T 日收盘价；若次日 09:30 开盘跳空，请以「目标金额 ÷ 实际开盘价」向下取整 100 股下单；'
                        '开盘前请复核次日停复牌、涨跌停及分红除权/拆合公告。'
                    ),
                    'order_count': len(preview_orders),
                    'rejected_order_count': len(rejected_orders),
                    'rejected_orders': rejected_orders,
                    'est_buy_amount': round(sum(o['est_amount'] for o in preview_orders if o['side'] == 'buy'), 2),
                    'est_sell_amount': round(sum(o['est_amount'] for o in preview_orders if o['side'] == 'sell'), 2),
                    'orders': preview_orders,
                    'target_weights': post_weights,
                    'strategy_target_weights': strategy_target_weights,
                    'warnings': preview_warnings,
                    'signal_logs': preview_logs,
                }
            except Exception as prev_exc:
                summary['next_open_preview'] = {
                    'error': str(prev_exc)[:300],
                    'orders': [],
                    'calendar_verified': False,
                    'warnings': [f'preview_exception: {str(prev_exc)[:200]}'],
                }

        if out_dir:
            with open(os.path.join(out_dir, 'summary.json'), 'w', encoding='utf-8') as f:
                json.dump(summary, f, ensure_ascii=False, indent=2)

        return summary
    finally:
        ds.close()


_ETF_SPLIT_STEPS = (1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 10.0)
_STOCK_SPLIT_STEPS = (1.1, 1.2, 1.3, 1.4, 1.5, 1.8, 2.0)


def _infer_share_multiplier(ratio: float, asset_type: str) -> float:
    """
    根据单日复权因子跳变比 ratio = f_cur / f_prev 推断份额乘数 S：
    - S = 1.0 表示纯现金分红（股数不变，差额以现金派发至 available_cash）；
    - S > 1.0 表示份额拆分 / 送转股（若 ratio > S，超出部分为“送转+派现”组合中的现金分红）；
    - S < 1.0 表示缩股 / 份额折算合并。
    """
    if ratio < 1.0:
        return ratio
    if asset_type in ('fund', 'bond'):
        if ratio < 1.22:
            return 1.0
        for step in _ETF_SPLIT_STEPS:
            # Keep 1.23 out of the 1.25 neighborhood; standard splits stay exact.
            if abs(ratio - step) / step <= 0.015:
                return step
        warnings.warn(f'Nonstandard ETF factor ratio {ratio}; treating as cash dividend', RuntimeWarning)
        return 1.0

    # Factor-only inference is underdetermined. Conservative conventions preserve
    # standard steps, the documented rounded 10-for-1 boundary, and existing combos.
    # In particular do not absorb 9%-20% cash yields into 1.15/1.25 share steps.
    if 1.097 <= ratio < 1.098:
        return 1.1
    for step in _STOCK_SPLIT_STEPS:
        if abs(ratio - step) / step <= 0.0005:
            return step
        # Preserve the existing 10-for-3 plus small cash-dividend acceptance case.
        if step >= 1.3 and step < ratio <= step / (1 - 0.035):
            return step
    return 1.0


def _apply_corporate_action(
    code: str,
    pos,
    portfolio,
    ratio: float,
    prev_close: float,
    asset_type: str,
) -> Dict[str, float]:
    """
    按聚宽 use_real_price=True 真实规则执行除权除息：
    1. 纯现金分红 (S = 1.0)：持仓股数保持整手不变，每股分红 D = prev_close * (1 - 1/ratio)
       直接计入 portfolio.available_cash，开仓均价下调 D；
    2. 份额拆分 / 送转股 / 送转+派现 (S > 1.0)：股数乘 S，若有组合派现 D = prev_close * (1 - S/ratio)
       同步计入 available_cash，开仓均价更新为 max(0, (avg_cost - D) / S)；
    3. 份额合并 / 缩股 (S < 1.0)：股数按 S 折算，不足 1 股碎股按除权参考价折现入账。
    """
    old_shares = int(pos.total_amount)
    if old_shares <= 0 or ratio <= 0:
        return {'share_mult': 1.0, 'cash_dividend': 0.0}

    if not np.isfinite(prev_close) or prev_close <= 0:
        warnings.warn(f'{code}: missing valid historical close; corporate action left unapplied', RuntimeWarning)
        return {'share_mult': 1.0, 'cash_dividend': 0.0}

    share_mult = _infer_share_multiplier(ratio, asset_type)
    if share_mult < 1.0:
        new_shares = int(math.floor(old_shares * share_mult + 1e-9))
        ex_ref_px = prev_close / ratio
        cash_delta = old_shares * prev_close - new_shares * ex_ref_px
        portfolio.available_cash += cash_delta
        if new_shares > 0:
            pos.total_amount = new_shares
            pos.closeable_amount = new_shares
            pos.avg_cost /= share_mult
        else:
            portfolio.positions.pop(code, None)
        return {'share_mult': share_mult, 'cash_dividend': cash_delta}

    new_shares = int(round(old_shares * share_mult))
    div_per_share = prev_close * (1.0 - share_mult / ratio)
    # 消除 float32 / 6位小数 factor 量化误差（A股与ETF每股分红通常精确到小数点后3~4位）
    if abs(div_per_share - round(div_per_share, 4)) < 2e-5:
        div_per_share = round(div_per_share, 4)
    cash_div = round(old_shares * div_per_share, 2)
    portfolio.available_cash += cash_div

    pos.total_amount = new_shares
    pos.closeable_amount = new_shares
    pos.avg_cost = max(0.0, (pos.avg_cost - div_per_share) / share_mult)
    return {'share_mult': share_mult, 'cash_dividend': cash_div}


def CurrentDataProxy_helper(rt: JQRuntime, d_str: str):
    cd = rt.get_current_data()

    def _px(code: str) -> float:
        u = cd[code]
        return u.last_price

    return _px


def _parse_time_str(t_str: str):
    parts = str(t_str).strip().split(':')
    if len(parts) >= 2:
        return int(parts[0]), int(parts[1])
    if t_str == 'open':
        return 9, 30
    return 10, 30


def main():
    ap = argparse.ArgumentParser(description='Run JoinQuant strategy locally')
    ap.add_argument('--strategy', required=True)
    ap.add_argument('--start', required=True)
    ap.add_argument('--end', required=True)
    ap.add_argument('--cash', type=float, default=100000.0)
    ap.add_argument('--data-dir', default=None)
    ap.add_argument('--out', required=True)
    ap.add_argument('--require-real-factors', action='store_true')
    ap.add_argument('--price-mode', default='open', choices=['open', 'mid', '10:30', 'px_1030'])
    ap.add_argument('--params', default='{}', help='JSON dict of g.* overrides')
    args = ap.parse_args()

    params_override = json.loads(args.params)
    summary = run_backtest(
        strategy_path=args.strategy,
        start_date=args.start,
        end_date=args.end,
        initial_cash=args.cash,
        data_dir=args.data_dir,
        out_dir=args.out,
        params_override=params_override,
        price_mode=args.price_mode,
        require_real_factors=args.require_real_factors,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
