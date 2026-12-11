# -*- coding: utf-8 -*-
"""Tests for 100% JoinQuant-Independent Live Paper Trading:
1. Gate-1.5 verified public ETF/QDII unit_nav sync & evening cumulative merge
2. Post-backtest zero-contamination next-trading-day 09:30 order ticket preview
"""
import os
import pandas as pd

from engine.backtester import run_backtest
from tools.data_sync.sync_daily import reconcile_etf_nav_symbol, run_daily_sync


def test_reconcile_etf_nav_gate15_and_premium_calculation():
    base_nav = pd.DataFrame([
        {'time': '2026-12-09', 'code': '513100.XSHG', 'unit_nav': 1.6000, 'acc_nav': 1.6000},
        {'time': '2026-12-10', 'code': '513100.XSHG', 'unit_nav': 1.6100, 'acc_nav': 1.6100},
    ])
    close_lookup = {
        '2026-12-09': 1.616,
        '2026-12-10': 1.642,
        '2026-12-11': 1.660,
    }

    # 1) Valid overlap + new date -> passes and computes exact premium_rate_pct
    ext_ok = pd.DataFrame([
        {'time': '2026-12-10', 'code': '513100.XSHG', 'unit_nav': 1.6102, 'acc_nav': 1.6102},
        {'time': '2026-12-11', 'code': '513100.XSHG', 'unit_nav': 1.6200, 'acc_nav': 1.6200},
    ])
    res = reconcile_etf_nav_symbol('513100.XSHG', ext_ok, base_nav, close_lookup)
    assert res['ok'] is True
    assert len(res['rows']) == 2
    row_11 = res['rows'][res['rows']['time'] == '2026-12-11'].iloc[0]
    assert abs(float(row_11['premium_rate_pct']) - ((1.660 / 1.6200 - 1.0) * 100.0)) < 1e-3

    # 2) Corrupted scale mismatch on overlap -> fail-closed quarantine
    ext_bad = pd.DataFrame([
        {'time': '2026-12-10', 'code': '513100.XSHG', 'unit_nav': 1.8000, 'acc_nav': 1.8000},
        {'time': '2026-12-11', 'code': '513100.XSHG', 'unit_nav': 1.8100, 'acc_nav': 1.8100},
    ])
    res_bad = reconcile_etf_nav_symbol('513100.XSHG', ext_bad, base_nav, close_lookup)
    assert res_bad['ok'] is False
    assert 'quarantined_nav_mismatch' in res_bad['reason']


def test_run_backtest_preview_next_open_zero_contamination(tmp_path):
    # Build minimal synthetic 2-ETF warehouse for deterministic backtest + next-day open preview
    data_dir = tmp_path / 'data'
    data_dir.mkdir()
    days = ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11']
    pd.DataFrame({'date': days}).to_csv(data_dir / 'trade_days.csv', index=False)
    pd.DataFrame([
        {'code': '518880.XSHG', 'display_name': '黄金ETF', 'name': 'HJ', 'start_date': '2015-01-01', 'end_date': '2099-01-01', 'type': 'fund'},
        {'code': '511010.XSHG', 'display_name': '国债ETF', 'name': 'GZ', 'start_date': '2015-01-01', 'end_date': '2099-01-01', 'type': 'fund'},
        {'code': '000300.XSHG', 'display_name': '沪深300', 'name': 'HS300', 'start_date': '2015-01-01', 'end_date': '2099-01-01', 'type': 'index'},
    ]).to_csv(data_dir / 'securities.csv', index=False)

    px_rows = []
    for i, d in enumerate(days):
        px_rows.append({'time': d, 'code': '518880.XSHG', 'open': 6.0 + 0.02 * i, 'high': 6.05 + 0.02 * i, 'low': 5.95 + 0.02 * i, 'close': 6.01 + 0.02 * i, 'volume': 1e7, 'money': 6e7, 'high_limit': 6.7, 'low_limit': 5.4, 'paused': 0, 'factor': 1.0})
        px_rows.append({'time': d, 'code': '511010.XSHG', 'open': 115.0, 'high': 115.2, 'low': 114.9, 'close': 115.1, 'volume': 1e6, 'money': 1e8, 'high_limit': 126.0, 'low_limit': 104.0, 'paused': 0, 'factor': 1.0})
        px_rows.append({'time': d, 'code': '000300.XSHG', 'open': 4000.0, 'high': 4020.0, 'low': 3990.0, 'close': 4010.0, 'volume': 1e8, 'money': 1e10, 'high_limit': 4400.0, 'low_limit': 3600.0, 'paused': 0, 'factor': 1.0})
    pd.DataFrame(px_rows).to_csv(data_dir / 'px_index_etf.csv', index=False)

    # Strategy: hold 511010 on days 1..5, then rotate 50% into 518880 on Monday 2026-12-14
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

    # Zero backtest contamination: metrics & CSV outputs are identical!
    assert s_base['total_return_pct'] == s_prev['total_return_pct']
    assert s_base['final_value'] == s_prev['final_value']
    assert (out_base / 'result.csv').read_text() == (out_prev / 'result.csv').read_text()
    assert (out_base / 'transaction.csv').read_text() == (out_prev / 'transaction.csv').read_text()
    assert (out_base / 'position.csv').read_text() == (out_prev / 'position.csv').read_text()

    # Next-open preview produces Monday 2026-12-14 exact Sell-First / Buy-Second order ticket!
    prev = s_prev['next_open_preview']
    assert prev['next_trade_date'] == '2026-12-14'
    assert prev['signal_based_on'] == '2026-12-11'
    assert prev['order_count'] == 2
    assert prev['orders'][0]['side'] == 'sell'
    assert prev['orders'][0]['code'] == '511010.XSHG'
    assert prev['orders'][1]['side'] == 'buy'
    assert prev['orders'][1]['code'] == '518880.XSHG'
    assert prev['orders'][1]['target_weight_pct'] == 40.0
    assert any('Monday rotation signal' in ln for ln in prev['signal_logs'])
