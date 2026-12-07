# -*- coding: utf-8 -*-
"""Phase 1 platform decoupling & Allocation-First generalization tests."""
import json
from pathlib import Path

import pandas as pd
import pytest

from engine.artifacts import build_artifacts, _build_positions
from engine.backtester import _compute_metrics, run_backtest
from engine.data_store import FUND_FIELDS


CALENDAR_DAYS = [
    # 2025-W01 (2 trading days)
    '2025-01-02',
    '2025-01-03',
    # 2025-W02 (5 trading days)
    '2025-01-06',
    '2025-01-07',
    '2025-01-08',
    '2025-01-09',
    '2025-01-10',
    # 2025-02 first week after holiday (3 trading days)
    '2025-02-05',
    '2025-02-06',
    '2025-02-07',
]


@pytest.fixture
def multi_asset_data(tmp_path: Path) -> Path:
    data_dir = tmp_path / 'data'
    data_dir.mkdir()
    pd.DataFrame({'date': CALENDAR_DAYS}).to_csv(data_dir / 'trade_days.csv', index=False)

    secs = [
        ('000300.XSHG', 'index', '沪深300', 'hs300'),
        ('510300.XSHG', 'etf', '沪深300ETF', 'hs300etf'),
        ('511380.XSHG', 'etf', '可转债ETF', 'kzzetf'),
        ('518880.XSHG', 'etf', '黄金ETF', 'hjetf'),
    ]
    pd.DataFrame(
        [
            dict(
                code=c,
                type=t,
                display_name=dn,
                name=nm,
                start_date='2015-01-01',
                end_date='2200-01-01',
            )
            for c, t, dn, nm in secs
        ]
    ).to_csv(data_dir / 'securities.csv', index=False)

    rows = []
    for i, day in enumerate(CALENDAR_DAYS):
        for c, t, _, _ in secs:
            base = 100.0 if t == 'index' else (4.0 if c == '510300.XSHG' else 10.0)
            px = round(base * (1.0 + 0.005 * i), 4)
            rows.append(
                dict(
                    time=day,
                    code=c,
                    open=px,
                    close=px,
                    volume=1e7,
                    money=1e8,
                    high_limit=round(px * 1.1, 4),
                    low_limit=round(px * 0.9, 4),
                    paused=0,
                    factor=1.0,
                )
            )
    pd.DataFrame(rows).to_csv(data_dir / 'px_index_etf.csv', index=False)
    pd.DataFrame(
        [dict(day=day, code='510300.XSHG', **{f: i + 1 for f in FUND_FIELDS}) for i, day in enumerate(CALENDAR_DAYS)]
    ).to_csv(data_dir / 'fund_2025.csv', index=False)
    return data_dir


def test_run_weekly_monthly_record_and_custom_groups(multi_asset_data: Path, tmp_path: Path):
    strat_path = tmp_path / 'all_weather_v1.py'
    strat_path.write_text(
        """# -*- coding: utf-8 -*-
from jqdata import *

__QUANT_META__ = {
    'name': '全天候双腿配置测试',
    'category': 'asset_allocation',
    'params': [{'key': 'eq_weight', 'label': '权益权重', 'type': 'float', 'default': 0.6}],
}

def initialize(context):
    g.eq_weight = 0.6
    g.w_first = []
    g.w_last = []
    g.m_first = []
    g.m_last = []
    g.asset_groups = {
        '核心权益腿': ['510300.XSHG'],
        '固收防守腿': ['511380.XSHG'],
    }
    set_benchmark('000300.XSHG')
    set_slippage(FixedSlippage(0.0), type='all')
    set_order_cost(OrderCost(open_tax=0, close_tax=0, open_commission=0, close_commission=0, min_commission=0), type='fund')
    run_weekly(on_week_first, 1, time='09:30')
    run_weekly(on_week_last, -1, time='14:50')
    run_monthly(on_month_first, 1, time='09:35')
    run_monthly(on_month_last, -1, time='14:55')

def on_week_first(context):
    d = context.current_dt.strftime('%Y-%m-%d')
    g.w_first.append(d)
    tot = context.portfolio.total_value
    order_target_value('510300.XSHG', tot * g.eq_weight)
    order_target_value('511380.XSHG', tot * (0.9 - g.eq_weight))
    record(equity_w=0.50, bond_w=round(0.9 - g.eq_weight, 2))
    # 同一天重复 record 同一指标应以最后一次为准
    record(equity_w=g.eq_weight)

def on_week_last(context):
    g.w_last.append(context.current_dt.strftime('%Y-%m-%d'))
    record(week_end_flag=1)

def on_month_first(context):
    d = context.current_dt.strftime('%Y-%m-%d')
    g.m_first.append(d)
    log.info('[EVENT] 月初配置再平衡 ' + d)
    with open(g.audit_file, 'w', encoding='utf-8') as f:
        pass

def on_month_last(context):
    d = context.current_dt.strftime('%Y-%m-%d')
    g.m_last.append(d)
    import json as _json
    with open(g.audit_file, 'w', encoding='utf-8') as f:
        _json.dump({'w_first': g.w_first, 'w_last': g.w_last, 'm_first': g.m_first, 'm_last': g.m_last}, f)
""",
        encoding='utf-8',
    )

    audit_path = tmp_path / 'schedule_audit.json'
    out_dir = tmp_path / 'run_out'
    # 从 2025-01-03（1月第2个交易日）起跑，验证 run_monthly(..., 1) 不会在 1月第2个交易日误触发
    summary = run_backtest(
        strategy_path=str(strat_path),
        start_date='2025-01-03',
        end_date='2025-02-07',
        initial_cash=100000.0,
        data_dir=str(multi_asset_data),
        out_dir=str(out_dir),
        params_override={'audit_file': str(audit_path), 'eq_weight': 0.55},
    )

    sched = json.loads(audit_path.read_text(encoding='utf-8'))
    assert sched['w_first'] == ['2025-01-06', '2025-02-05']
    assert sched['w_last'] == ['2025-01-03', '2025-01-10', '2025-02-07']
    assert sched['m_first'] == ['2025-02-05']
    assert sched['m_last'] == ['2025-01-10', '2025-02-07']

    assert summary['asset_groups'] == {
        '核心权益腿': ['510300.XSHG'],
        '固收防守腿': ['511380.XSHG'],
    }
    assert summary['strategy_meta']['name'] == '全天候双腿配置测试'

    rec_json = json.loads((out_dir / 'records.json').read_text(encoding='utf-8'))
    assert rec_json['dates'] == ['2025-01-03', '2025-01-06', '2025-01-10', '2025-02-05', '2025-02-07']
    # 2025-01-06 当天二次覆盖后应为 0.55
    idx_0106 = rec_json['dates'].index('2025-01-06')
    assert rec_json['series']['equity_w'][idx_0106] == pytest.approx(0.55)
    assert rec_json['series']['bond_w'][idx_0106] == pytest.approx(0.35)

    built = build_artifacts(str(out_dir), job_id='test_aw_01', initial_cash=100000.0)
    assert set(built) == {'curve.json', 'positions.json', 'signals.json', 'transactions.json'}

    pos_art = json.loads((out_dir / 'positions.json').read_text(encoding='utf-8'))
    assert pos_art['grouping_mode'] == 'custom_groups'
    assert pos_art['categories'] == ['核心权益腿', '固收防守腿', '现金']

    sig_art = json.loads((out_dir / 'signals.json').read_text(encoding='utf-8'))
    assert sig_art['mode'] == 'record'
    assert 'equity_w' in sig_art['custom_series']
    assert sig_art['custom_series']['equity_w']['values'][idx_0106] == pytest.approx(0.55)
    assert any(ev['date'] == '2025-02-05' for ev in sig_art['breaker_events'])


def _write_position_csv(run_dir: Path, rows: list[tuple[str, str, str, float]]):
    header = [
        '日期', '标的', '品种', '数量', '开仓均价', '收盘价/结算价',
        '市值/价值', '盈亏/逐笔浮盈', '仓位占比',
    ]
    lines = [','.join(header)]
    for d, label, kind, w in rows:
        lines.append(f'{d},{label},{kind},1000,1.0,1.0,{w * 1000:.1f},0.0,{w:.2f}%')
    (run_dir / 'position.csv').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def test_three_tier_adaptive_position_grouping(tmp_path: Path):
    dates = ['2025-01-06', '2025-01-07']

    # Tier 3A: <= 8 unique assets -> direct per-asset sleeve names
    dir_3a = tmp_path / 'tier_3a'
    dir_3a.mkdir()
    _write_position_csv(
        dir_3a,
        [
            ('2025-01-06', '黄金ETF(518880.XSHG)', '基金', 25.0),
            ('2025-01-06', '纳指ETF(513100.XSHG)', '基金', 35.0),
            ('2025-01-06', '国债ETF(511010.XSHG)', '基金', 30.0),
            ('2025-01-07', '黄金ETF(518880.XSHG)', '基金', 25.0),
            ('2025-01-07', '纳指ETF(513100.XSHG)', '基金', 35.0),
            ('2025-01-07', '国债ETF(511010.XSHG)', '基金', 30.0),
        ],
    )
    p3a = _build_positions(str(dir_3a), 'job_3a', dates)
    assert p3a['grouping_mode'] == 'by_asset'
    assert p3a['categories'] == ['纳指ETF', '国债ETF', '黄金ETF', '现金']
    assert p3a['weights']['现金'] == [10.0, 10.0]

    # Tier 3B: > 8 unique mixed assets without custom_groups -> asset class buckets
    dir_3b = tmp_path / 'tier_3b'
    dir_3b.mkdir()
    many_assets = [
        ('2025-01-06', '纳指ETF(513100.XSHG)', '基金', 10.0),
        ('2025-01-06', '标普500ETF(513500.XSHG)', '基金', 10.0),
        ('2025-01-06', '黄金ETF(518880.XSHG)', '基金', 10.0),
        ('2025-01-06', '可转债ETF(511380.XSHG)', '基金', 10.0),
        ('2025-01-06', '红利低波ETF(512890.XSHG)', '基金', 10.0),
        ('2025-01-06', '沪深300ETF(510300.XSHG)', '基金', 10.0),
        ('2025-01-06', '贵州茅台(600519.XSHG)', '股票', 10.0),
        ('2025-01-06', '宁德时代(300750.XSHE)', '股票', 10.0),
        ('2025-01-06', '招商银行(600036.XSHG)', '股票', 10.0),
    ]
    _write_position_csv(dir_3b, many_assets)
    p3b = _build_positions(str(dir_3b), 'job_3b', ['2025-01-06'])
    assert p3b['grouping_mode'] == 'by_asset_class'
    assert set(p3b['categories']) == {
        'A股个股', '海外QDII', '黄金·商品', '债券·转债', '红利·价值', '宽基·行业ETF', '现金',
    }
    assert p3b['weights']['A股个股'] == [30.0]
    assert p3b['weights']['海外QDII'] == [20.0]

    # Tier 2: V2.19 backward compatibility
    dir_v219 = tmp_path / 'tier_v219'
    dir_v219.mkdir()
    (dir_v219 / 'summary.json').write_text(
        json.dumps({'strategy': 'track1_live/strategy/adaptive_satellite_v2.19.py'}),
        encoding='utf-8',
    )
    _write_position_csv(
        dir_v219,
        [('2025-01-06', '中证1000ETF(512100.XSHG)', '基金', 40.0)],
    )
    pv = _build_positions(str(dir_v219), 'job_v219', ['2025-01-06'])
    assert pv['grouping_mode'] == 'v219_sleeves'
    assert pv['categories'] == ['1000ETF', '主动小盘股', '成长ETF', '转债ETF', '红利', '现金']


def test_calmar_ratio_and_max_underwater_days():
    from types import SimpleNamespace

    # 5 days: day0 +10%, day1 +4.5%, day2 -1.0% (-10% off 1.10 peak), day3 +5.0% (still < +10%), day4 +15.0% (new peak)
    dates = pd.to_datetime(['2025-01-02', '2025-01-03', '2025-01-06', '2025-01-07', '2025-01-08'])
    result_df = pd.DataFrame(
        {
            '策略收益': [10.0, 4.5, -1.0, 5.0, 15.0],
            '基准收益': [0.0, 0.0, 0.0, 0.0, 0.0],
        },
        index=dates,
    )
    dummy_rt = SimpleNamespace(log=SimpleNamespace(error_count=0, warn_count=0))
    m = _compute_metrics(result_df, pd.DataFrame(), 100000.0, dummy_rt)
    # Peak after day 0 is +10%; days 1, 2, 3 are underwater; day 4 recovers (+15%)
    assert m['max_underwater_days'] == 3
    assert m['max_drawdown_pct'] == pytest.approx(-10.0, abs=0.01)
    assert m['calmar_ratio'] == pytest.approx(m['annualized_return_pct'] / abs(m['max_drawdown_pct']), rel=1e-2)
