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
        'factor_overlay': 'full',
        'next_open_preview': {'error': 'calendar unavailable'},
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
    assert by_code['511010.XSHG']['exempt'] is False
    assert by_code['511010.XSHG']['over_cap'] is True
    assert by_code['510880.XSHG']['over_cap'] is False
    assert snap['max_single_wt_pct'] == 31.41

    # Trades are newest-first
    assert len(snap['recent_trades']) == 2
    assert snap['recent_trades'][0]['date'] == '2026-01-07'
    assert snap['recent_trades'][0]['side'] == 'sell'
    assert snap['recent_trades'][1]['side'] == 'buy'
    assert snap['meta']['refresh_requested'] is False
    assert snap['meta']['hard_cap_pct'] == 28.0
    assert snap['meta']['health']['status'] == 'yellow'
    assert snap['meta']['health']['label'] == '警戒'
    assert 55 <= snap['meta']['health']['score'] <= 79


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

    # Market crowding and passive drift must never change the operational light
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
    assert h_warn['status'] == 'green'
    assert h_warn['score'] == 100
    assert h_warn['ops_reasons'] == []
    assert h_warn['advisory_notes']
    assert h_warn['regime_notes']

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




# Two-layer acceptance tests. All returns and provider frames are synthetic.
import itertools
import math
import numpy as np
import pytest
from runner import paper_runner as paper


def _health_curve(n=80, dd=-3.62, returns=None):
    if returns is None:
        returns = np.tile([0.002, -0.001], (n + 1) // 2)[:n]
    values = 100000 * np.cumprod(1 + np.asarray(returns))
    dates = pd.bdate_range('2026-01-05', periods=n)
    return [[str(d.date()), v, (v / 100000 - 1) * 100, 0, dd] for d, v in zip(dates, values)]


@pytest.fixture
def health_case(monkeypatch):
    monkeypatch.setattr(paper, '_extract_market_crowding_and_absorption', lambda *a, **k: {})
    def run(curve=None, **kwargs):
        curve = _health_curve() if curve is None else curve
        opts = dict(curve=curve, holdings=[], data_dir=None,
                    last_trade_date=str(curve[-1][0]),
                    strategy_rel='trileg_etf_v1.2.1_safe_jq_standalone.py')
        opts.update(kwargs)
        return paper.compute_paper_health_and_crowding(**opts)
    return run


def test_two_layer_safe_normal_profit_with_negative_sharpe(health_case):
    # Safe +4.27% / DD -3.62%, with a last-60d Sharpe of -0.6.
    z = np.tile([-1., 1.], 30)
    tail = z * .002 - .6 * np.std(z * .002, ddof=1) / np.sqrt(244)
    early = np.full(20, (1.0427 / np.prod(1 + tail)) ** (1 / 20) - 1)
    curve = _health_curve(80, returns=np.r_[early, tail])
    h = health_case(curve)
    assert curve[-1][2] == pytest.approx(4.27)
    assert h['rolling_60d_sharpe'] == pytest.approx(-.6)
    assert h['dd_headroom_ratio'] == pytest.approx(.858, abs=.001)
    assert (h['status'], h['label'], h['score']) == ('green', '健康', 100)
    assert not h['ops_reasons']


def test_two_layer_runtime_error_is_red(health_case):
    h = health_case(error_count=1)
    assert h['status'] == 'red' and h['score'] < 55 and h['ops_reasons']


def test_two_layer_preview_failure_is_yellow(health_case):
    h = health_case(next_open_preview={'error': 'calendar unavailable'})
    assert h['status'] == 'yellow' and h['label'] == '警戒'
    assert 55 <= h['score'] <= 79
    assert any('预演' in r for r in h['ops_reasons'])


def test_two_layer_hot_market_does_not_deduct_ops(monkeypatch, health_case):
    monkeypatch.setattr(paper, '_extract_market_crowding_and_absorption', lambda *a: {
        'portfolio_crowding_pct': 95., 'mean_pairwise_corr': .80,
        'absorption_ratio': .9, 'absorption_zscore': 3.,
        'max_premium_pct': 5.5, 'max_premium_code': '513100.XSHG',
        'diversification_ratio': 1.05, 'dr_percentile': 5.,
        'portfolio_vol_multiple': 3.,
    })
    z = np.tile([-1., 1.], 40)
    rets = z * (.046 * 2.2 / np.sqrt(244)) / np.std(z[-60:], ddof=1) + .0001
    h = health_case(_health_curve(80, returns=rets), next_open_preview={
        'orders': [{'code': '513100.XSHG', 'side': 'buy'}],
    })
    assert h['vol_ratio'] == pytest.approx(2.2)
    assert (h['status'], h['score']) == ('green', 100)
    assert h['regime_level'] == 'hot' and h['regime_label'] == '过热'
    assert any('仍买入' in r for r in h['regime_notes'])
    assert not h['ops_reasons']


@pytest.mark.parametrize('ratio,status', [(1.2, 'green'), (1.6, 'yellow'), (2.1, 'red')])
def test_two_layer_drawdown_steps(health_case, ratio, status):
    h = health_case(_health_curve(dd=-4.22 * ratio))
    assert h['status'] == status
    if status == 'green':
        assert any('正常观察' in x for x in h['advisory_notes'])
    else:
        assert h['ops_reasons']


@pytest.mark.parametrize('n,available,mode', [(30, False, 'insufficient_sample'), (60, True, 'prior'), (80, True, 'prior'), (488, True, 'self_calibrated')])
def test_two_layer_short_sample_availability(health_case, n, available, mode):
    h = health_case(_health_curve(n))
    assert (h['rolling_60d_sharpe'] is not None) == (n >= 60)
    assert h['cusum_available'] is available and h['cusum_mode'] == mode
    if not available:
        assert h['cusum_downward'] is None and not h['cusum_alert']


def test_two_layer_passive_drift_vs_active_target(health_case):
    holdings = [{'code': '518880.XSHG', 'weight_pct': 30., 'over_cap': True}]
    passive = health_case(holdings=holdings)
    assert passive['status'] == 'green' and passive['advisory_notes']
    active = health_case(holdings=holdings, next_open_preview={
        'strategy_target_weights': {'518880.XSHG': 30.},
    })
    assert active['status'] == 'yellow' and active['ops_reasons']
    # Intended strategy weights override drift in the post-fill weight map.
    assert health_case(holdings=holdings, next_open_preview={
        'strategy_target_weights': {'518880.XSHG': 28.},
        'target_weights': {'518880.XSHG': 30.},
    })['status'] == 'green'
    assert health_case(target_weights={'511360.XSHG': 90.})['status'] == 'green'
    assert health_case(target_weights={'511010.XSHG': 30.})['status'] == 'yellow'


@pytest.mark.parametrize('errors,ratio,preview,active', itertools.product([0, 1], [0.8, 1.2, 1.6, 2.1], [False, True], [False, True]))
def test_two_layer_light_score_invariant(health_case, errors, ratio, preview, active):
    h = health_case(_health_curve(dd=-4.22 * ratio), error_count=errors,
                    next_open_preview={'error': 'failed'} if preview else {},
                    target_weights={'518880.XSHG': 35.} if active else {})
    lo, hi = {'green': (80, 100), 'yellow': (55, 79), 'red': (0, 54)}[h['status']]
    assert lo <= h['score'] <= hi
    if h['status'] != 'green':
        assert h['ops_reasons'] and h['reasons']


@pytest.mark.parametrize('data,status', [
    ({'status': 'healthy', 'factor_overlay': 'partial'}, 'red'),
    ({'status': 'degraded', 'factor_overlay': 'full', 'quarantined_symbol_count': 1,
      'quarantined_symbols': {'518880.XSHG': 'mismatch'}}, 'red'),
    ({'status': 'degraded', 'factor_overlay': 'full', 'quarantined_symbol_count': 1,
      'quarantined_symbols': {'UNHELD': 'mismatch'}}, 'yellow'),
    ({'status': 'healthy', 'factor_overlay': 'full', 'latest_verified_date': '2026-12-31'}, 'yellow'),
    ({'status': 'healthy', 'factor_overlay': 'full'}, 'green'),
])
def test_two_layer_data_source_severity(health_case, data, status):
    assert health_case(data_independence=data, holdings=[{'code': '518880.XSHG'}])['status'] == status


def test_health_references_and_explicit_overrides():
    safe = paper._resolve_health_reference('trileg_etf_v1.2.1_safe_jq_standalone.py')
    agg = paper._resolve_health_reference('trileg_etf_v1.2.1_agg_jq_standalone.py')
    assert safe['ref_ann_vol_pct'] == 4.6 and safe['prior_daily_mean'] == .0854 / 244
    assert agg['ref_ann_vol_pct'] == 6.5 and agg['prior_daily_vol'] == .065 / math.sqrt(244)
    assert paper._resolve_health_reference('unknown.py')['ref_max_dd_pct'] == -10
    assert paper._resolve_health_reference('some_future_safe_version.py')['ref_ann_vol_pct'] == 10
    override = paper._resolve_health_reference('unknown.py', meta={'ref_max_dd_pct': -8}, params={'ref_ann_vol_pct': 12})
    assert override['ref_max_dd_pct'] == -8 and override['ref_ann_vol_pct'] == 12


def test_prior_cusum_detects_short_sample_drift_and_legacy_parity():
    from engine.crowding_monitor import compute_prior_cusum, _page_hinkley_downward
    h = compute_prior_cusum(np.full(80, -.003), .0854 / 244, .046 / np.sqrt(244))
    assert h['available'] and h['mode'] == 'prior' and h['cusum_alert']
    arr = np.r_[np.tile([-.001, .002], 244), np.full(40, -.01)]
    h = compute_prior_cusum(arr, 0, .01)
    assert (h['cusum_downward'], h['cusum_alert']) == _page_hinkley_downward(arr)


def test_new_market_metrics_math_and_point_in_time():
    from engine.crowding_monitor import compute_diversification_ratio, compute_volume_multiples, compute_premium_exposure
    rng = np.random.default_rng(77)
    rets = pd.DataFrame(rng.normal(0, .01, size=(320, 2)), columns=['A', 'B'])
    w = {'A': .3, 'B': .7}
    got = compute_diversification_ratio(rets, w)
    tail = rets.iloc[-60:]
    expected = (tail.std() * pd.Series(w)).sum() / (tail @ pd.Series(w)).std()
    assert got['diversification_ratio'] == pytest.approx(expected)
    assert 0 <= got['dr_percentile'] <= 100
    assert compute_diversification_ratio(rets.iloc[:59], w)['diversification_ratio'] is None
    money = pd.DataFrame({'A': np.r_[np.full(232, 10.), np.full(20, 30.)], 'B': np.ones(252)})
    assert compute_volume_multiples(money) == {'A': 3., 'B': 1.}
    assert compute_volume_multiples(money.iloc[:30])['A'] is None
    nav = pd.DataFrame([
        {'time': '2026-04-08', 'code': 'A', 'premium_rate_pct': 4.},
        {'time': '2026-04-11', 'code': 'A', 'premium_rate_pct': 100.},  # future
        {'time': '2026-03-01', 'code': 'B', 'premium_rate_pct': 10.},   # stale
    ])
    p = compute_premium_exposure(nav, w, '2026-04-10')
    assert p['max_premium_code'] == 'A' and p['max_premium_pct'] == p['weighted_premium_pct'] == 4.


def test_market_extraction_cuts_all_panels_and_nav_at_settlement(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from engine import data_store
    n = 340
    days = [str(d.date()) for d in pd.bdate_range('2024-01-02', periods=n)]
    rng = np.random.default_rng(8)
    closes = 100 * np.cumprod(1 + rng.normal(0, .01, size=(n, 2)), axis=0)
    ds = SimpleNamespace(px_days=days, px_code_idx={'A': 0, 'B': 1},
        px_panels={'close': closes, 'factor': np.ones((n, 2)), 'money': np.full((n, 2), 1e6)},
        etf_nav_df=pd.DataFrame([{'time': days[319], 'code': 'A', 'premium_rate_pct': 3.5}]),
        close=lambda: None)
    monkeypatch.setattr(data_store, 'DataStore', lambda **k: ds)
    holdings = [{'code': 'A', 'weight_pct': 30.}, {'code': 'B', 'weight_pct': 50.}]
    first = paper._extract_market_crowding_and_absorption(holdings, str(tmp_path), days[319])
    assert first['diversification_ratio'] is not None
    assert first['portfolio_vol_multiple'] == 1
    assert first['max_premium_pct'] == 3.5 and not first['corr_is_fallback']
    for field in ds.px_panels:
        ds.px_panels[field][320:] *= 1000
    ds.etf_nav_df = pd.concat([ds.etf_nav_df, pd.DataFrame([{'time': days[325], 'code': 'A', 'premium_rate_pct': 100.}])])
    assert paper._extract_market_crowding_and_absorption(holdings, str(tmp_path), days[319]) == first
    fallback = paper._extract_market_crowding_and_absorption(holdings[:1], str(tmp_path), days[319])
    assert fallback['corr_is_fallback'] is True
