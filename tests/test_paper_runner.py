# -*- coding: utf-8 -*-
"""Unit tests for Mac mini Shadow Paper-Trading Runner & CFClient paper endpoints."""
import json
import os
from unittest.mock import MagicMock

import pandas as pd

from runner.cf_client import CFClient
from runner.paper_runner import (
    DEFAULT_PAPER_PORTFOLIOS,
    build_paper_snapshot,
    extract_strategy_metadata,
    sync_paper_portfolios,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_extract_strategy_metadata_reads_v121_tier_config():
    agg_path = os.path.join(
        REPO_ROOT,
        'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
    )
    version, params, _ = extract_strategy_metadata(agg_path, {'custom_note_flag': True})
    assert 'TriLeg ETF V1.2.1 Agg' in version
    assert params.get('w_core') == 0.10
    assert params.get('w_tsmom') == 0.60
    assert params.get('w_sector') == 0.30
    assert params.get('portfolio_max_single_etf') == 0.28
    assert params.get('custom_note_flag') is True


def test_build_paper_snapshot_extracts_holdings_cap_trades_and_curve(tmp_path):
    # Synthetic result.csv
    pd.DataFrame([
        {'时间': '2026-01-05 16:00:00', '基准收益': 0.0, '策略收益': 0.0, '超额收益(%)': 0.0},
        {'时间': '2026-01-06 16:00:00', '基准收益': 0.8, '策略收益': 1.2, '超额收益(%)': 0.4},
        {'时间': '2026-01-07 16:00:00', '基准收益': 1.0, '策略收益': 2.5, '超额收益(%)': 1.48},
    ]).to_csv(tmp_path / 'result.csv', index=False)

    # Synthetic position.csv (2026-01-07 has 3 holdings: 1 over 28% cap, 1 normal, 1 cash-exempt)
    pd.DataFrame([
        {
            '日期': '2026-01-07',
            '品种': '基金',
            '标的': '黄金ETF(518880.XSHG)',
            '数量': '12500股',
            '可用数量': '12500股',
            '收盘价/结算价': 6.0,
            '市值/价值': 75000.0,
            '盈亏/逐笔浮盈': 2500.0,
            '开仓均价': 5.8,
            '总资产': 256250.0,
            '仓位占比': '29.27%',
        },
        {
            '日期': '2026-01-07',
            '品种': '基金',
            '标的': '国债ETF(511010.XSHG)',
            '数量': '700股',
            '可用数量': '700股',
            '收盘价/结算价': 115.0,
            '市值/价值': 80500.0,
            '盈亏/逐笔浮盈': 350.0,
            '开仓均价': 114.5,
            '总资产': 256250.0,
            '仓位占比': '31.41%',
        },
        {
            '日期': '2026-01-07',
            '品种': '基金',
            '标的': '红利ETF(510880.XSHG)',
            '数量': '20000股',
            '可用数量': '20000股',
            '收盘价/结算价': 3.2,
            '市值/价值': 64000.0,
            '盈亏/逐笔浮盈': 1000.0,
            '开仓均价': 3.15,
            '总资产': 256250.0,
            '仓位占比': '24.98%',
        },
    ]).to_csv(tmp_path / 'position.csv', index=False)

    # Synthetic transaction.csv
    pd.DataFrame([
        {
            '日期': '2026-01-05',
            '委托时间': '09:30:00',
            '标的': '黄金ETF(518880.XSHG)',
            'code': '518880.XSHG',
            '交易类型': '买',
            '成交数量': 12500,
            '成交价': 5.8,
            '成交额': 72500.0,
            '手续费': 7.25,
        },
        {
            '日期': '2026-01-07',
            '委托时间': '09:30:00',
            '标的': '红利ETF(510880.XSHG)',
            'code': '510880.XSHG',
            '交易类型': '卖',
            '成交数量': 1000,
            '成交价': 3.2,
            '成交额': 3200.0,
            '手续费': 1.0,
        },
    ]).to_csv(tmp_path / 'transaction.csv', index=False)

    (tmp_path / 'log.txt').write_text('2026-01-07 INFO Rebalanced OK\n', encoding='utf-8')

    agg_path = os.path.join(
        REPO_ROOT,
        'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
    )
    spec = {
        'portfolio_id': 'paper_v121_agg_250k',
        'name': 'Test Agg',
        'strategy': 'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
        'benchmark': '000300.XSHG',
        'start_date': '2026-01-05',
        'initial_cash': 250000.0,
        'params': {},
    }
    summary = {
        'end_date': '2026-01-07',
        'final_value': 256250.0,
        'total_return_pct': 2.5,
        'benchmark_return_pct': 1.0,
        'excess_return_pct': 1.48,
        'max_drawdown_pct': -0.3,
        'sharpe_rf0': 2.1,
        'sharpe_rf04': 1.5,
        'trading_days': 3,
        'trades': {'count': 2, 'error_count': 0, 'warn_count': 0},
    }

    snap = build_paper_snapshot(spec, summary, str(tmp_path), agg_path)
    assert snap['last_trade_date'] == '2026-01-07'
    assert snap['total_value'] == 256250.0
    assert snap['cash'] == round(256250.0 - (75000.0 + 80500.0 + 64000.0), 2)
    assert snap['daily_return_pct'] == round((1.025 / 1.012 - 1.0) * 100.0, 4)
    assert len(snap['curve']) == 3
    assert len(snap['holdings']) == 3

    by_code = {h['code']: h for h in snap['holdings']}
    assert by_code['518880.XSHG']['over_cap'] is True  # 29.27% > 28%
    assert by_code['511010.XSHG']['exempt'] is True
    assert by_code['511010.XSHG']['over_cap'] is False
    assert by_code['510880.XSHG']['over_cap'] is False
    assert snap['max_single_wt_pct'] == 29.27

    # Trades are newest-first
    assert len(snap['recent_trades']) == 2
    assert snap['recent_trades'][0]['date'] == '2026-01-07'
    assert snap['recent_trades'][0]['side'] == 'sell'
    assert snap['recent_trades'][1]['side'] == 'buy'
    assert snap['meta']['refresh_requested'] is False
    assert snap['meta']['hard_cap_pct'] == 28.0


def test_cf_client_parses_pending_paper_ids_and_uploads_snapshot():
    cf = CFClient(api_base='https://quant.test', runner_token='tok_123', runner_id='mac-1')
    cf._post_json = MagicMock(return_value={
        'ok': True,
        'commands': [],
        'pending_jobs': [],
        'pending_paper_ids': ['paper_v121_agg_250k'],
    })
    cf.heartbeat_ex(status='idle')
    assert cf.last_pending_paper_ids == ['paper_v121_agg_250k']

    cf.get_json = MagicMock(return_value={'ok': True, 'portfolios': [{'portfolio_id': 'p1'}]})
    assert cf.list_paper_portfolios() == [{'portfolio_id': 'p1'}]

    cf._post_json = MagicMock(return_value={'ok': True})
    assert cf.upload_paper_snapshot('p1', {'last_trade_date': '2026-12-09'}) is True
    assert cf._post_json.call_args[0][0] == '/api/runner/paper/portfolios/p1/snapshot'


def test_sync_paper_portfolios_seeds_defaults_when_empty(monkeypatch):
    cf = CFClient(api_base='https://quant.test', runner_token='tok_123', runner_id='mac-1')
    cf.list_paper_portfolios = MagicMock(return_value=[])
    cf.upload_paper_snapshot = MagicMock(return_value=True)

    fake_snap = {
        'last_trade_date': '2026-12-09',
        'total_value': 260000.0,
        'total_return_pct': 4.0,
        'max_drawdown_pct': -1.2,
        'holdings': [],
    }
    monkeypatch.setattr('runner.paper_runner.run_single_paper_portfolio', lambda *a, **kw: fake_snap)

    res = sync_paper_portfolios(
        data_dir='/tmp/unused',
        cf=cf,
        seed_defaults=True,
        latest_date='2026-12-09',
    )
    assert res['ok'] is True
    assert res['synced'] == [p['portfolio_id'] for p in DEFAULT_PAPER_PORTFOLIOS]
    assert all(p['initial_cash'] == 100000.0 for p in DEFAULT_PAPER_PORTFOLIOS)
    assert cf.upload_paper_snapshot.call_count == len(DEFAULT_PAPER_PORTFOLIOS)


def test_health_and_crowding_monitor_and_set_cash_override(monkeypatch):
    from runner.paper_runner import compute_paper_health_and_crowding

    # Build 65-day steady upward curve (green health)
    curve_ok = []
    val = 100000.0
    for i in range(65):
        val *= 1.001
        d = f'2026-01-{(i % 28) + 1:02d}'
        curve_ok.append([d, round(val, 2), round((val / 100000.0 - 1) * 100, 3), 0.5, 0.0])

    # Mock market crowding as calm (55%) -> GREEN
    monkeypatch.setattr(
        'runner.paper_runner._extract_market_crowding_and_absorption',
        lambda *a, **kw: {
            'portfolio_crowding_pct': 55.0,
            'crowding_level': 'cool',
            'holding_crowding': [{'code': '518880.XSHG', 'name': '黄金ETF', 'weight_pct': 25.0, 'crowding_pct': 55.0, 'level': 'cool'}],
            'mean_pairwise_corr': 0.18,
            'absorption_ratio': 0.42,
            'absorption_zscore': 0.35,
            'n_active_assets': 4,
        },
    )
    h_green = compute_paper_health_and_crowding(
        curve=curve_ok,
        holdings=[{'code': '518880.XSHG', 'name': '黄金ETF', 'weight_pct': 25.0, 'over_cap': False}],
        data_dir=None,
        last_trade_date='2026-04-10',
        strategy_rel='trileg_etf_v1.2.1_agg_jq_standalone.py',
    )
    assert h_green['status'] == 'green'
    assert h_green['score'] == 100
    assert h_green['portfolio_crowding_pct'] == 55.0
    assert h_green['absorption_ratio'] == 0.42

    # Mock hot crowding (93%) + high correlation (0.68) -> YELLOW/RED warning
    monkeypatch.setattr(
        'runner.paper_runner._extract_market_crowding_and_absorption',
        lambda *a, **kw: {
            'portfolio_crowding_pct': 93.0,
            'crowding_level': 'hot',
            'holding_crowding': [{'code': '518880.XSHG', 'name': '黄金ETF', 'weight_pct': 29.0, 'crowding_pct': 93.0, 'level': 'hot'}],
            'mean_pairwise_corr': 0.68,
            'absorption_ratio': 0.78,
            'absorption_zscore': 2.3,
            'n_active_assets': 4,
        },
    )
    h_warn = compute_paper_health_and_crowding(
        curve=curve_ok,
        holdings=[{'code': '518880.XSHG', 'name': '黄金ETF', 'weight_pct': 29.0, 'over_cap': True}],
        data_dir=None,
        last_trade_date='2026-04-10',
        strategy_rel='trileg_etf_v1.2.1_agg_jq_standalone.py',
    )
    assert h_warn['status'] in ('yellow', 'red')
    assert h_warn['score'] < 60
    assert any('拥挤度' in r for r in h_warn['reasons'])
    assert any('相关性' in r for r in h_warn['reasons'])

    # Test override_initial_cash=100000 in sync_paper_portfolios
    cf = CFClient(api_base='https://quant.test', runner_token='tok_123', runner_id='mac-1')
    cf.list_paper_portfolios = MagicMock(return_value=[
        {'portfolio_id': 'paper_v121_agg_250k', 'name': 'Agg', 'strategy': 's.py', 'start_date': '2026-01-05', 'initial_cash': 250000.0},
    ])
    cf.upload_paper_snapshot = MagicMock(return_value=True)
    seen_cash = []

    def fake_run(spec, **kw):
        seen_cash.append(spec['initial_cash'])
        return {'last_trade_date': '2026-12-10', 'total_value': 105000.0, 'total_return_pct': 5.0, 'max_drawdown_pct': -1.0, 'holdings': [], 'meta': {'health': h_green}}

    monkeypatch.setattr('runner.paper_runner.run_single_paper_portfolio', fake_run)
    res = sync_paper_portfolios(data_dir='/tmp', cf=cf, latest_date='2026-12-10', override_initial_cash=100000.0)
    assert res['ok'] is True
    assert seen_cash == [100000.0]


def test_resolve_data_dir_autocorrects_jq_subdir(tmp_path):
    from runner.paper_runner import resolve_data_dir

    real_dir = tmp_path / 'data'
    real_dir.mkdir()
    (real_dir / 'trade_days.csv').write_text('date\n2026-12-10\n', encoding='utf-8')
    wrong_subdir = real_dir / 'jq'
    assert resolve_data_dir(str(wrong_subdir)) == str(real_dir)
    assert resolve_data_dir(str(real_dir)) == str(real_dir)


