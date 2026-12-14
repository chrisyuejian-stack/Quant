# -*- coding: utf-8 -*-
"""Comprehensive tests for 100% JoinQuant-Independent Live Paper Trading
(including full closure of Grok PR #153 P0-1, P0-2, P1-1..P1-7 & P2-1..P2-7 findings).
"""
import datetime as dt
import json
import pandas as pd

from engine.backtester import run_backtest
from engine.cn_calendar import get_month_trade_days, get_week_trade_days, next_cn_trade_day
from engine.warehouse import WarehouseDB
from tools.data_sync.sync_daily import reconcile_etf_nav_symbol, run_daily_sync


def _make_minimal_warehouse(data_dir, days, extra_px=None, base_nav=None):
    data_dir.mkdir(exist_ok=True)
    pd.DataFrame({'date': days}).to_csv(data_dir / 'trade_days.csv', index=False)
    pd.DataFrame([
        {'code': '518880.XSHG', 'display_name': '黄金ETF', 'name': 'HJ', 'start_date': '2015-01-01', 'end_date': '2099-01-01', 'type': 'fund'},
        {'code': '513100.XSHG', 'display_name': '纳指ETF', 'name': 'NZ', 'start_date': '2015-01-01', 'end_date': '2099-01-01', 'type': 'fund'},
        {'code': '511010.XSHG', 'display_name': '国债ETF', 'name': 'GZ', 'start_date': '2015-01-01', 'end_date': '2099-01-01', 'type': 'fund'},
        {'code': '000300.XSHG', 'display_name': '沪深300', 'name': 'HS300', 'start_date': '2015-01-01', 'end_date': '2099-01-01', 'type': 'index'},
    ]).to_csv(data_dir / 'securities.csv', index=False)

    px_rows = []
    for i, d in enumerate(days):
        px_rows.append({'time': d, 'code': '518880.XSHG', 'open': 6.0 + 0.02 * i, 'high': 6.05 + 0.02 * i, 'low': 5.95 + 0.02 * i, 'close': 6.01 + 0.02 * i, 'volume': 1e7, 'money': 6e7, 'high_limit': 6.7, 'low_limit': 5.4, 'paused': 0, 'factor': 1.0})
        px_rows.append({'time': d, 'code': '513100.XSHG', 'open': 1.60 + 0.01 * i, 'high': 1.62 + 0.01 * i, 'low': 1.59 + 0.01 * i, 'close': 1.61 + 0.01 * i, 'volume': 2e7, 'money': 3e7, 'high_limit': 1.78, 'low_limit': 1.44, 'paused': 0, 'factor': 1.0})
        px_rows.append({'time': d, 'code': '511010.XSHG', 'open': 115.0, 'high': 115.2, 'low': 114.9, 'close': 115.1, 'volume': 1e6, 'money': 1e8, 'high_limit': 126.0, 'low_limit': 104.0, 'paused': 0, 'factor': 1.0})
        px_rows.append({'time': d, 'code': '000300.XSHG', 'open': 4000.0, 'high': 4020.0, 'low': 3990.0, 'close': 4010.0, 'volume': 1e8, 'money': 1e10, 'high_limit': 4400.0, 'low_limit': 3600.0, 'paused': 0, 'factor': 1.0})
    df_px = pd.DataFrame(px_rows)
    if extra_px is not None:
        df_px = pd.concat([df_px, extra_px], ignore_index=True).drop_duplicates(['time', 'code'], keep='last')
    df_px.to_csv(data_dir / 'px_index_etf.csv', index=False)
    if base_nav is not None:
        base_nav.to_csv(data_dir / 'etf_nav_daily.csv', index=False)


# ----------------------------------------------------------------------
# 1. Grok P0-1 & P1-1: China A-share Holiday Calendar & Periodic Buckets
# ----------------------------------------------------------------------
def test_cn_calendar_holidays_and_periodic_buckets():
    # Grok P0-1 Repro 1: 2026-09-30 (Wed before National Day 10/1..10/7) -> MUST jump to 2026-10-08 (Thu)
    nd, ok, src = next_cn_trade_day(dt.date(2026, 9, 30))
    assert nd == dt.date(2026, 10, 8)
    assert ok is True
    assert src == 'builtin_sse_2025_2027'
    assert dt.date(2026, 9, 30).isocalendar()[:2] != nd.isocalendar()[:2]  # flips ISO week!
    assert dt.date(2026, 9, 30).month != nd.month  # flips 09 -> 10!

    # 2027 Spring Festival: 2027-02-04 (Thu) -> 2027-02-05..2027-02-14 closed -> 2027-02-15 (Mon)
    nd2, ok2, _ = next_cn_trade_day(dt.date(2027, 2, 4))
    assert nd2 == dt.date(2027, 2, 15)
    assert ok2 is True

    # Beyond 2027 without synced calendar -> explicitly unverified
    _, ok_future, src_future = next_cn_trade_day(dt.date(2028, 6, 1))
    assert ok_future is False
    assert src_future == 'unverified_weekday_fallback'

    # Full week/month buckets for 2026-10-08 (Oct has 10/08..10/30, NOT singleton [2026-10-08]!)
    w_days, w_ok = get_week_trade_days(dt.date(2026, 10, 8))
    m_days, m_ok = get_month_trade_days(dt.date(2026, 10, 8))
    assert w_ok is True and m_ok is True
    assert w_days == [dt.date(2026, 10, 8), dt.date(2026, 10, 9)]
    assert m_days[0] == dt.date(2026, 10, 8)
    assert m_days[-1] == dt.date(2026, 10, 30)
    assert len(m_days) > 15


def test_preview_respects_national_day_holiday_and_does_not_falsely_fire_periodic_end(tmp_path):
    # Ends on Wed 2026-09-30 (day before 2026 National Day holiday)
    data_dir = tmp_path / 'data'
    days = ['2026-09-24', '2026-09-28', '2026-09-29', '2026-09-30']
    _make_minimal_warehouse(data_dir, days)

    strat_file = tmp_path / 'holiday_periodic_strat.py'
    strat_file.write_text(
        """
from jqdata import *
def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    run_daily(on_open, time='09:30')
    run_monthly(on_month_end, -1, time='09:30')
    run_weekly(on_week_end, -1, time='09:30')
    g.last_month = None

def on_open(context):
    cur_m = context.current_dt.strftime('%Y-%m')
    if g.last_month is None:
        g.last_month = cur_m
        order_target_value('511010.XSHG', context.portfolio.total_value * 0.90)
    elif cur_m != g.last_month:
        g.last_month = cur_m
        log.info('[NEW_MONTH] National Day crossed into ' + cur_m)
        order_target_value('511010.XSHG', context.portfolio.total_value * 0.50)
        order_target_value('518880.XSHG', context.portfolio.total_value * 0.40)

def on_month_end(context):
    log.info('[FALSE_MONTH_END_SHOULD_NOT_FIRE_ON_OCT_8]')

def on_week_end(context):
    log.info('[FALSE_WEEK_END_SHOULD_NOT_FIRE_ON_OCT_8]')
""",
        encoding='utf-8',
    )

    s = run_backtest(
        strategy_path=str(strat_file),
        start_date='2026-09-24',
        end_date='2026-09-30',
        initial_cash=100000.0,
        data_dir=str(data_dir),
        preview_next_open=True,
    )
    prev = s['next_open_preview']
    assert prev['next_trade_date'] == '2026-10-08'
    assert prev['calendar_verified'] is True
    assert prev['order_count'] == 2  # crossed into October -> triggered monthly rotation!
    assert any('[NEW_MONTH] National Day crossed into 2026-10' in ln for ln in prev['signal_logs'])
    # Grok P1-1: Oct 8 is Thu (1st day of Oct, NOT last day of month or week!)
    assert not any('FALSE_MONTH_END' in ln for ln in prev['signal_logs'])
    assert not any('FALSE_WEEK_END' in ln for ln in prev['signal_logs'])


# ----------------------------------------------------------------------
# 2. Grok P0-2 & P1-7: Limit-Up T-Day Recalculation & Paused Rejection Tracking
# ----------------------------------------------------------------------
def test_preview_t_day_limit_up_unblocked_and_paused_rejection_recorded(tmp_path):
    data_dir = tmp_path / 'data'
    days = ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11']
    # On T=2026-12-11: 518880 closes AT high_limit (6.700), while 513100 is paused=1
    overrides = pd.DataFrame([
        {'time': '2026-12-11', 'code': '518880.XSHG', 'open': 6.50, 'high': 6.70, 'low': 6.45, 'close': 6.70, 'volume': 1e7, 'money': 6e7, 'high_limit': 6.70, 'low_limit': 5.48, 'paused': 0, 'factor': 1.0},
        {'time': '2026-12-11', 'code': '513100.XSHG', 'open': 1.65, 'high': 1.65, 'low': 1.65, 'close': 1.65, 'volume': 0.0, 'money': 0.0, 'high_limit': 1.81, 'low_limit': 1.48, 'paused': 1, 'factor': 1.0},
    ])
    _make_minimal_warehouse(data_dir, days, extra_px=overrides)

    strat_file = tmp_path / 'limit_and_pause_strat.py'
    strat_file.write_text(
        """
from jqdata import *
def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    run_daily(on_open, time='09:30')

def on_open(context):
    if context.current_dt.strftime('%Y-%m-%d') > '2026-12-11':
        order_target_value('518880.XSHG', 30000.0)  # closed at T-day limit-up -> MUST be buyable on T+1!
        order_target_value('513100.XSHG', 20000.0)  # paused on T-day -> rejected & tracked!
""",
        encoding='utf-8',
    )

    s = run_backtest(
        strategy_path=str(strat_file),
        start_date='2026-12-07',
        end_date='2026-12-11',
        initial_cash=100000.0,
        data_dir=str(data_dir),
        preview_next_open=True,
    )
    prev = s['next_open_preview']
    # 518880 succeeded (T+1 theoretical high_limit = 6.70 * 1.1 = 7.37) AND carries t_day_limit_up flag!
    assert prev['order_count'] == 1
    assert prev['orders'][0]['code'] == '518880.XSHG'
    assert prev['orders'][0]['side'] == 'buy'
    assert 't_day_limit_up' in prev['orders'][0]['risk_flags']
    # 513100 was paused -> recorded in rejected_orders!
    assert prev['rejected_order_count'] == 1
    assert prev['rejected_orders'][0]['code'] == '513100.XSHG'
    assert prev['rejected_orders'][0]['reason'] == 'paused_or_no_price'
    assert any('被拦截' in w for w in prev['warnings'])


# ----------------------------------------------------------------------
# 3. Full Zero-Contamination Artifact Verification
# ----------------------------------------------------------------------
def test_run_backtest_preview_next_open_zero_contamination(tmp_path):
    data_dir = tmp_path / 'data'
    days = ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11']
    _make_minimal_warehouse(data_dir, days)

    strat_file = tmp_path / 'test_preview_strat.py'
    strat_file.write_text(
        """
from jqdata import *
def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    run_daily(on_open, time='09:30')

def on_open(context):
    d = context.current_dt.strftime('%Y-%m-%d')
    record(nav_ratio=context.portfolio.total_value / 100000.0)
    if d <= '2026-12-11':
        g.last_target_combined = {'511010.XSHG': 0.90}
        order_target_value('511010.XSHG', context.portfolio.total_value * 0.90)
    else:
        log.info('[PREVIEW] Monday rotation signal: shift 40% to 518880.XSHG')
        g.last_target_combined = {'511010.XSHG': 0.50, '518880.XSHG': 0.40}
        order_target_value('511010.XSHG', context.portfolio.total_value * 0.50)
        order_target_value('518880.XSHG', context.portfolio.total_value * 0.40)
""",
        encoding='utf-8',
    )

    out_base = tmp_path / 'out_base'
    out_prev = tmp_path / 'out_prev'
    s_base = run_backtest(
        strategy_path=str(strat_file),
        start_date='2026-12-07',
        end_date='2026-12-11',
        initial_cash=100000.0,
        data_dir=str(data_dir),
        out_dir=str(out_base),
        preview_next_open=False,
    )
    s_prev = run_backtest(
        strategy_path=str(strat_file),
        start_date='2026-12-07',
        end_date='2026-12-11',
        initial_cash=100000.0,
        data_dir=str(data_dir),
        out_dir=str(out_prev),
        preview_next_open=True,
    )

    # Zero backtest contamination across ALL artifacts (CSV, log.txt, records.json, summary metrics)
    for fname in ('result.csv', 'transaction.csv', 'position.csv', 'log.txt', 'records.json'):
        assert (out_base / fname).read_text() == (out_prev / fname).read_text()
    s_base_clean = {k: v for k, v in s_base.items() if k != 'elapsed_seconds'}
    s_prev_clean = {k: v for k, v in s_prev.items() if k not in ('next_open_preview', 'elapsed_seconds')}
    assert s_base_clean == s_prev_clean

    prev = s_prev['next_open_preview']
    assert prev['next_trade_date'] == '2026-12-14'
    assert prev['calendar_verified'] is True
    assert prev['order_count'] == 2
    assert prev['orders'][0]['side'] == 'sell'
    assert prev['orders'][1]['side'] == 'buy'
    assert prev['orders'][1]['code'] == '518880.XSHG'
    assert prev['orders'][1]['strategy_target_weight_pct'] == 40.0
    assert abs(prev['orders'][1]['post_trade_weight_pct'] - 40.0) < 2.0


# ----------------------------------------------------------------------
# 4. Grok P1-2, P1-3, P1-4, P1-5, P2-7: Gate-1.5 NAV Guards & Dual-Pass Sync
# ----------------------------------------------------------------------
def test_reconcile_etf_nav_gate15_all_edge_cases():
    base_nav = pd.DataFrame([
        {'time': '2026-12-07', 'code': '513100.XSHG', 'unit_nav': 1.5800, 'acc_nav': 1.5800},
        {'time': '2026-12-08', 'code': '513100.XSHG', 'unit_nav': 1.5920, 'acc_nav': 1.5920},
        {'time': '2026-12-09', 'code': '513100.XSHG', 'unit_nav': 1.6000, 'acc_nav': 1.6000},
        {'time': '2026-12-10', 'code': '513100.XSHG', 'unit_nav': 1.6100, 'acc_nav': 1.6100},
    ])
    close_lookup = {'2026-12-10': 1.642, '2026-12-11': 1.660}

    # 1) Valid overlap + new date -> verified=True and exact premium_rate_pct
    ext_ok = pd.DataFrame([
        {'time': '2026-12-10', 'code': '513100.XSHG', 'unit_nav': 1.6102, 'acc_nav': 1.6102},
        {'time': '2026-12-11', 'code': '513100.XSHG', 'unit_nav': 1.6200, 'acc_nav': 1.6200},
    ])
    res = reconcile_etf_nav_symbol('513100.XSHG', ext_ok, base_nav, close_lookup, end_date='2026-12-11')
    assert res['ok'] is True and res['verified'] is True
    row_11 = res['rows'][res['rows']['time'] == '2026-12-11'].iloc[0]
    assert abs(float(row_11['premium_rate_pct']) - ((1.660 / 1.6200 - 1.0) * 100.0)) < 1e-3

    # 2) Corrupted scale mismatch -> fail-closed quarantine
    ext_bad = pd.DataFrame([
        {'time': '2026-12-10', 'code': '513100.XSHG', 'unit_nav': 1.8000},
        {'time': '2026-12-11', 'code': '513100.XSHG', 'unit_nav': 1.8100},
    ])
    res_bad = reconcile_etf_nav_symbol('513100.XSHG', ext_bad, base_nav, close_lookup, end_date='2026-12-11')
    assert res_bad['ok'] is False and 'quarantined_nav_mismatch' in res_bad['reason']

    # 3) Grok P1-4: Zero overlap -> NOT verified (unverified_no_overlap)
    ext_no_ov = pd.DataFrame([{'time': '2026-12-11', 'code': '513100.XSHG', 'unit_nav': 1.6200}])
    res_no_ov = reconcile_etf_nav_symbol('513100.XSHG', ext_no_ov, base_nav, close_lookup, end_date='2026-12-11')
    assert res_no_ov['ok'] is True and res_no_ov['verified'] is False
    assert res_no_ov['reason'] == 'unverified_no_overlap'

    # 4) Grok P1-4: Future date (> end_date) -> quarantined
    ext_fut = pd.DataFrame([{'time': '2026-12-12', 'code': '513100.XSHG', 'unit_nav': 1.6200}])
    res_fut = reconcile_etf_nav_symbol('513100.XSHG', ext_fut, base_nav, close_lookup, end_date='2026-12-11')
    assert res_fut['ok'] is False and 'quarantined_nav_future_date' in res_fut['reason']

    # 5) Grok P1-4: Stale regression (< base max) -> quarantined
    ext_stale = pd.DataFrame([{'time': '2026-12-09', 'code': '513100.XSHG', 'unit_nav': 1.6000}])
    res_stale = reconcile_etf_nav_symbol('513100.XSHG', ext_stale, base_nav, close_lookup, end_date='2026-12-11')
    assert res_stale['ok'] is False and 'quarantined_nav_stale_regression' in res_stale['reason']

    # 6) Grok P1-4: 1-day date shift (each value equals base[t-1] within 0.5% tolerance!) -> caught!
    base_shift = pd.DataFrame([
        {'time': '2026-12-07', 'code': '513100.XSHG', 'unit_nav': 1.0000},
        {'time': '2026-12-08', 'code': '513100.XSHG', 'unit_nav': 1.0030},
        {'time': '2026-12-09', 'code': '513100.XSHG', 'unit_nav': 1.0060},
        {'time': '2026-12-10', 'code': '513100.XSHG', 'unit_nav': 1.0090},
    ])
    ext_shifted = pd.DataFrame([
        {'time': '2026-12-08', 'code': '513100.XSHG', 'unit_nav': 1.0000},
        {'time': '2026-12-09', 'code': '513100.XSHG', 'unit_nav': 1.0030},
        {'time': '2026-12-10', 'code': '513100.XSHG', 'unit_nav': 1.0060},
    ])
    res_shift = reconcile_etf_nav_symbol('513100.XSHG', ext_shifted, base_shift, {}, end_date='2026-12-11')
    assert res_shift['ok'] is False and 'quarantined_nav_date_shift_suspected' in res_shift['reason']


def test_dual_sync_1645_to_2130_empty_nav_degrades_and_soft_factor_warning(tmp_path):
    data_dir = tmp_path / 'data'
    days = ['2026-12-04', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10']
    base_nav = pd.DataFrame([
        {'time': '2026-12-09', 'code': '518880.XSHG', 'unit_nav': 6.06, 'acc_nav': 6.06},
        {'time': '2026-12-10', 'code': '518880.XSHG', 'unit_nav': 6.08, 'acc_nav': 6.08},
        {'time': '2026-12-09', 'code': '513100.XSHG', 'unit_nav': 1.63, 'acc_nav': 1.63},
        {'time': '2026-12-10', 'code': '513100.XSHG', 'unit_nav': 1.64, 'acc_nav': 1.64},
    ])
    _make_minimal_warehouse(data_dir, days, base_nav=base_nav)

    class _FakeProvider:
        def __init__(self, phase: str):
            self.phase = phase

        def fetch_daily_bars(self, code, is_index, start_date, end_date):
            all_d = days + ['2026-12-11']
            rows = []
            for i, d in enumerate(all_d):
                if code == '518880.XSHG':
                    # Introduce a 0.08% (0.0008) soft-zone factor diff on 2026-12-09 (like 510050 3-dec rounding)
                    fac = 1.0008 if d == '2026-12-09' else 1.0
                    c_val = 6.01 + 0.02 * min(i, 4) if i < 5 else 6.12
                    rows.append({'time': d, 'open': 6.0 + 0.02 * min(i, 4) if i < 5 else 6.10, 'high': 6.05 + 0.02 * min(i, 4) if i < 5 else 6.15, 'low': 5.95 + 0.02 * min(i, 4) if i < 5 else 6.08, 'close': c_val, 'volume': 1e7, 'money': 6e7, 'ext_factor': fac})
                elif code == '513100.XSHG':
                    c_val = 1.61 + 0.01 * min(i, 4) if i < 5 else 1.66
                    rows.append({'time': d, 'open': 1.60 + 0.01 * min(i, 4) if i < 5 else 1.65, 'high': 1.62 + 0.01 * min(i, 4) if i < 5 else 1.67, 'low': 1.59 + 0.01 * min(i, 4) if i < 5 else 1.64, 'close': c_val, 'volume': 2e7, 'money': 3e7, 'ext_factor': 1.0})
            return pd.DataFrame(rows)

        def fetch_etf_nav(self, code, start_date, end_date):
            if self.phase == 'empty_nav':
                return pd.DataFrame(columns=['time', 'code', 'unit_nav', 'acc_nav'])
            if code == '518880.XSHG':
                # 16:45 only has T-1 (2026-12-10); 21:30 publishes T (2026-12-11)!
                if self.phase == '1645':
                    return pd.DataFrame([{'time': '2026-12-10', 'code': code, 'unit_nav': 6.08}])
                return pd.DataFrame([
                    {'time': '2026-12-10', 'code': code, 'unit_nav': 6.08},
                    {'time': '2026-12-11', 'code': code, 'unit_nav': 6.11},
                ])
            if code == '513100.XSHG':
                # QDII naturally lags at T-1 (2026-12-10) even at 21:30
                return pd.DataFrame([
                    {'time': '2026-12-09', 'code': code, 'unit_nav': 1.63},
                    {'time': '2026-12-10', 'code': code, 'unit_nav': 1.64},
                ])
            return pd.DataFrame()

        def fetch_macro_rates(self, start_date, end_date):
            return pd.DataFrame()

        def fetch_cn_macro_pit(self, start_date, end_date):
            return pd.DataFrame()

    # Pass 1: 16:45 preliminary draft (T-1 domestic NAV) + soft factor tolerance audit warning (Grok P1-5)
    h1 = run_daily_sync(
        data_dir=str(data_dir),
        provider=_FakeProvider('1645'),
        codes=['518880.XSHG', '513100.XSHG'],
        end_date='2026-12-11',
    )
    assert h1['status'] == 'healthy'
    assert h1['nav_draft_stage'] == 'preliminary_t1_nav'
    assert h1['latest_domestic_nav_date'] == '2026-12-10'
    assert h1['latest_qdii_nav_date'] == '2026-12-10'
    assert any('factor_soft_tol(518880.XSHG' in w for w in h1['macro_warnings'])

    # Pass 2: 21:30 final draft (domestic NAV hits T=2026-12-11, QDII honestly stays 2026-12-10!)
    h2 = run_daily_sync(
        data_dir=str(data_dir),
        provider=_FakeProvider('2130'),
        codes=['518880.XSHG', '513100.XSHG'],
        end_date='2026-12-11',
    )
    assert h2['status'] == 'healthy'
    assert h2['nav_draft_stage'] == 'final_t_nav'
    assert h2['oldest_domestic_nav_date'] == '2026-12-11'
    assert h2['oldest_qdii_nav_date'] == '2026-12-10'
    assert h2['oldest_nav_date'] == '2026-12-10'
    assert 'etf_nav_auto_daily' in WarehouseDB.SINGLE_TABLES

    # Pass 3: Empty NAV fetch -> MUST NOT silently stay healthy (Grok P1-2)!
    h3 = run_daily_sync(
        data_dir=str(data_dir),
        provider=_FakeProvider('empty_nav'),
        codes=['518880.XSHG', '513100.XSHG'],
        end_date='2026-12-11',
    )
    assert h3['status'] == 'degraded_partial_quarantine'
    assert h3['nav_quarantined'].get('518880.XSHG') == 'empty_nav_fetch'
    assert h3['nav_quarantined'].get('513100.XSHG') == 'empty_nav_fetch'


def test_sync_daily_intraday_cutoff_and_self_heal_poisoned_auto_daily(tmp_path):
    """Regression: 15:10 CST cutoff blocks unclosed intraday bars; immutable JQ base anchor self-heals poisoned auto_daily."""
    from tools.data_sync.sync_daily import _resolve_default_sync_end_date

    # 2026-12-14 04:49 UTC = 12:49 CST (mid-day trading session) -> MUST exclude 2026-12-14
    assert _resolve_default_sync_end_date(dt.datetime(2026, 12, 14, 4, 49, tzinfo=dt.timezone.utc)) == '2026-12-13'
    # 2026-12-14 07:15 UTC = 15:15 CST (post-close) -> includes 2026-12-14
    assert _resolve_default_sync_end_date(dt.datetime(2026, 12, 14, 7, 15, tzinfo=dt.timezone.utc)) == '2026-12-14'

    data_dir = tmp_path / 'wh_self_heal'
    data_dir.mkdir(parents=True, exist_ok=True)
    jq_days = ['2026-12-04', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10']
    pd.DataFrame({'date': jq_days}).to_csv(data_dir / 'trade_days.csv', index=False)
    pd.DataFrame([
        {'code': '159981.XSHE', 'display_name': '能源化工ETF', 'name': 'NYHG', 'start_date': '2019-01-01', 'end_date': '2099-01-01', 'type': 'etf'},
        {'code': '000922.XSHG', 'display_name': '中证红利', 'name': 'ZZHL', 'start_date': '2010-01-01', 'end_date': '2099-01-01', 'type': 'index'},
    ]).to_csv(data_dir / 'securities.csv', index=False)

    # Immutable JoinQuant base ends on 2026-12-10 for 159981.XSHE, and 2020-04-22 for legacy proxy 000922.XSHG
    base_rows = [
        {'time': d, 'code': '159981.XSHE', 'open': 1.80, 'high': 1.82, 'low': 1.79, 'close': 1.81, 'volume': 1e6, 'money': 1.81e6, 'paused': 0, 'factor': 1.0}
        for d in jq_days
    ] + [
        {'time': '2020-04-22', 'code': '000922.XSHG', 'open': 4000.0, 'high': 4010.0, 'low': 3990.0, 'close': 4005.0, 'volume': 1e7, 'money': 1e9, 'paused': 0, 'factor': 1.0}
    ]
    pd.DataFrame(base_rows).to_csv(data_dir / 'px_index_etf.csv', index=False)

    # Poison px_auto_daily with stale intraday 2026-12-11 (1.844 instead of real close 1.828) AND leaked 2026-12-14 bar!
    poisoned_auto = pd.DataFrame([
        {'time': '2026-12-11', 'code': '159981.XSHE', 'open': 1.83, 'high': 1.85, 'low': 1.82, 'close': 1.844, 'volume': 5e5, 'money': 9e5, 'high_limit': 1.99, 'low_limit': 1.63, 'paused': 0.0, 'factor': 1.0, 'factor_verified': 1},
        {'time': '2026-12-14', 'code': '159981.XSHE', 'open': 1.83, 'high': 1.84, 'low': 1.82, 'close': 1.835, 'volume': 2e5, 'money': 3.6e5, 'high_limit': 2.01, 'low_limit': 1.65, 'paused': 0.0, 'factor': 1.0, 'factor_verified': 1},
    ])
    poisoned_auto.to_csv(data_dir / 'px_auto_daily.csv.gz', index=False, compression='gzip')

    class _CleanProvider:
        def fetch_daily_bars(self, code, is_index, start_date, end_date):
            rows = [
                {'time': d, 'open': 1.80, 'high': 1.82, 'low': 1.79, 'close': 1.81, 'volume': 1e6, 'money': 1.81e6, 'ext_factor': 1.0}
                for d in jq_days
            ]
            # Real final Friday 2026-12-11 close (1.828) + unclosed Monday 2026-12-14 intraday (should be stripped by end_date!)
            rows.append({'time': '2026-12-11', 'open': 1.83, 'high': 1.85, 'low': 1.82, 'close': 1.828, 'volume': 1.2e6, 'money': 2.2e6, 'ext_factor': 1.0})
            rows.append({'time': '2026-12-14', 'open': 1.83, 'high': 1.84, 'low': 1.82, 'close': 1.839, 'volume': 3e5, 'money': 5.5e5, 'ext_factor': 1.0})
            return pd.DataFrame(rows)

        def fetch_macro_rates(self, start_date, end_date):
            return pd.DataFrame()

        def fetch_cn_macro_pit(self, start_date, end_date):
            return pd.DataFrame()

    # Run sync with end_date='2026-12-13' (simulating Monday 12:49 CST cutoff) and codes=None (tests legacy proxy skip too!)
    health = run_daily_sync(
        data_dir=str(data_dir),
        provider=_CleanProvider(),
        codes=None,
        end_date='2026-12-13',
        min_overlap_days=5,
    )
    assert health['status'] == 'healthy', f"Expected self-healed healthy status, got {health}"
    assert health['quarantined_symbol_count'] == 0
    assert '000922.XSHG' in health.get('skipped_legacy_symbols', {})
    assert health['latest_verified_date'] == '2026-12-11'

    from engine.data_store import DataStore
    rebuilt = DataStore(data_dir=str(data_dir))
    try:
        assert '2026-12-14' not in rebuilt.px_day_idx
        assert abs(rebuilt.get_px_scalar('159981.XSHE', '2026-12-11', 'close') - 1.828) < 1e-4
    finally:
        rebuilt.close()


def test_live_provider_qq501_failover_to_sina_and_factor_math(monkeypatch):
    """Verify Tencent HTTP 501 trips per-host breaker and seamlessly fails over to Sina Finance with exact multiplicative factors."""
    import urllib.error
    from tools.data_sync.sync_daily import LiveMarketProvider

    df_div = pd.DataFrame([
        {'time': '2026-09-15', 'close': 1.572},
        {'time': '2026-09-16', 'close': 1.550},
        {'time': '2026-09-17', 'close': 1.560},
    ])
    qfq_js = (
        'var sh515080qfq={"total":2,"data":['
        '{"d":"2026-09-16", "f":"1", "s":"1.0000000000000000", "u":"0.0000000000000000"},'
        '{"d":"2026-06-18", "f":"1", "s":"1.0000000000000000", "u":"0.0150000000000000"}'
        ']};'
    )
    fac = LiveMarketProvider._build_sina_multiplicative_factors(df_div, qfq_js)
    assert abs(fac[0] - 1.0) < 1e-9
    expected_jump = 1.572 / (1.572 - 0.015)
    assert abs(fac[1] - expected_jump) < 1e-6
    assert abs(fac[2] - expected_jump) < 1e-6

    prov = LiveMarketProvider(em_delay_sec=0.0, qq_delay_sec=0.0, sina_delay_sec=0.0)
    qq_calls = []

    def _boom_qq(qq_code, start_date, end_date, adjust='', base_url=''):
        qq_calls.append(base_url)
        raise urllib.error.HTTPError(base_url, 501, 'Not Implemented', {}, None)

    sina_df = pd.DataFrame([
        {'time': '2026-12-11', 'open': 1.86, 'high': 1.869, 'low': 1.822, 'close': 1.828, 'volume': 1e6, 'money': 1.828e6, 'ext_factor': 1.0}
    ])
    monkeypatch.setattr(prov, '_fetch_tencent_kline', _boom_qq)
    monkeypatch.setattr(prov, '_fetch_sina_kline', lambda qq, idx, s, e: sina_df.copy())

    out1 = prov.fetch_daily_bars('159981.XSHE', False, '2026-10-01', '2026-12-13')
    assert len(out1) == 1 and abs(out1.iloc[0]['close'] - 1.828) < 1e-6
    assert prov._qq_throttled_hosts == {'qq_proxy', 'gtimg'}
    assert len(qq_calls) == 2

    # Second symbol skips both throttled QQ hosts immediately without hitting them again
    out2 = prov.fetch_daily_bars('511360.XSHG', False, '2026-10-01', '2026-12-13')
    assert len(out2) == 1
    assert len(qq_calls) == 2


