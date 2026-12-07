# -*- coding: utf-8 -*-
import json
import pandas as pd
from pathlib import Path

from engine.backtester import _apply_corporate_action, run_backtest
from engine.jq_compat import Portfolio, Position

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_pos(code: str, shares: int, avg_cost: float, price: float) -> Position:
    p = Position(code)
    p.total_amount = shares
    p.closeable_amount = shares
    p.avg_cost = avg_cost
    p.price = price
    return p


def test_515080_real_jq_cash_dividends_match_to_exact_cent():
    """
    验证聚宽官方 v2.19_position.csv 与 check_pre_adjusted.csv 中 515080.XSHG 的全部真实除息日：
    现金分红必须：
    1) 持仓股数保持整手不变（绝不拆成非 100 整数倍零股）；
    2) 现金分红金额精确入账 available_cash（误差 == 0.00 元）；
    3) 开仓均价下调 div_per_share（与聚宽 v2.19_position.csv 一致）。
    """
    chk = pd.read_csv(REPO_ROOT / 'data' / 'jq' / 'check_pre_adjusted.csv')
    px = pd.read_csv(REPO_ROOT / 'data' / 'jq' / 'px_index_etf.csv')
    c515 = chk[chk['code'] == '515080.XSHG'].sort_values('time').reset_index(drop=True)
    p515 = px[px['code'] == '515080.XSHG'][['time', 'close']].rename(columns={'close': 'raw_close'})
    m = c515.merge(p515, on='time').set_index('time')

    # (date, prev_date, held_shares_in_jq, expected_jq_cash_div, prev_avg_cost, expected_new_avg_cost)
    jq_ground_truth = [
        ('2023-12-01', '2023-11-30', 26200, 917.00, 1.456, 1.421),
        ('2024-03-28', '2024-03-27', 11600, 174.00, 1.465, 1.450),
        ('2024-07-01', '2024-06-28', 24000, 480.00, 1.494, 1.474),
        ('2024-09-20', '2024-09-19', 34300, 514.50, 1.460, 1.445),
        ('2025-03-19', '2025-03-18', 13900, 208.50, 1.498, 1.483),
        ('2025-06-17', '2025-06-16', 14400, 216.00, 1.485, 1.470),
        ('2025-12-18', '2025-12-17', 17500, 350.00, 1.580, 1.560),
        ('2026-03-18', '2026-03-17', 17700, 265.50, 1.638, 1.623),
    ]

    for d_str, prev_str, shares, exp_cash, prev_cost, exp_cost in jq_ground_truth:
        # 模拟 DataStore float32 面板存储下的真实精度
        import numpy as np
        f_cur_32 = float(np.float32(m.loc[d_str, 'factor']))
        f_prev_32 = float(np.float32(m.loc[prev_str, 'factor']))
        ratio = f_cur_32 / f_prev_32
        prev_close = float(np.float32(m.loc[prev_str, 'raw_close']))

        pf = Portfolio(starting_cash=10000.0)
        pos = _make_pos('515080.XSHG', shares, prev_cost, prev_close)
        pf.positions['515080.XSHG'] = pos

        res = _apply_corporate_action(
            code='515080.XSHG',
            pos=pos,
            portfolio=pf,
            ratio=ratio,
            prev_close=prev_close,
            asset_type='fund',
        )
        assert pos.total_amount == shares, f'{d_str}: ETF cash dividend must not alter share count'
        assert pos.total_amount % 100 == 0
        assert round(pf.available_cash - 10000.0, 2) == exp_cash, f'{d_str}: expected +{exp_cash}, got {pf.available_cash - 10000.0}'
        assert round(pos.avg_cost, 3) == exp_cost, f'{d_str}: expected avg_cost {exp_cost}, got {pos.avg_cost:.4f}'
        assert res['share_mult'] == 1.0


def test_etf_splits_and_reverse_splits_and_stock_combo():
    # 1. 515880.XSHG 2026-02-03 1-for-3 split (7800 -> 23400, avg_cost 2.701 -> 0.900, cash unchanged)
    pf = Portfolio(starting_cash=9178.64)
    pos = _make_pos('515880.XSHG', 7800, 2.701, 3.160)
    pf.positions['515880.XSHG'] = pos
    _apply_corporate_action('515880.XSHG', pos, pf, ratio=3.0, prev_close=3.160, asset_type='fund')
    assert pos.total_amount == 23400
    assert pos.closeable_amount == 23400
    assert round(pf.available_cash, 2) == 9178.64
    assert round(pos.avg_cost, 3) == 0.900

    # 2. 159995.XSHE 2026-07-07 1-for-2 split (9200 -> 18400, avg_cost (27425.2+2.74)/9200 -> 1.491, cash unchanged)
    pf2 = Portfolio(starting_cash=10132.45)
    pos2 = _make_pos('159995.XSHE', 9200, (27425.2 + 2.74) / 9200, 3.009)
    pf2.positions['159995.XSHE'] = pos2
    _apply_corporate_action('159995.XSHE', pos2, pf2, ratio=2.0, prev_close=3.009, asset_type='fund')
    assert pos2.total_amount == 18400
    assert round(pf2.available_cash, 2) == 10132.45
    assert round(pos2.avg_cost, 3) == 1.491

    # 3. Stock combo: 10送转3派2元 on 20.00 close (S=1.30, D=0.20, ex_ref=19.80/1.30, ratio = 1.30 * 20 / 19.8 = 1.31313131)
    pf3 = Portfolio(starting_cash=5000.0)
    pos3 = _make_pos('002001.XSHE', 1000, 18.00, 20.00)
    pf3.positions['002001.XSHE'] = pos3
    ratio_combo = (1.30 * 20.00) / (20.00 - 0.20)
    ex_ref = 20.00 / ratio_combo
    _apply_corporate_action('002001.XSHE', pos3, pf3, ratio=ratio_combo, prev_close=20.00, asset_type='stock')
    assert pos3.total_amount == 1300
    assert round(pf3.available_cash - 5000.0, 2) == 200.00
    # Total value invariance at ex-reference price
    total_after = pos3.total_amount * ex_ref + (pf3.available_cash - 5000.0)
    assert abs(total_after - 1000 * 20.00) < 1e-4

    # 4. ETF 2-for-1 reverse split (ratio = 0.5)
    pf4 = Portfolio(starting_cash=1000.0)
    pos4 = _make_pos('510000.XSHG', 500, 0.600, 0.500)
    pf4.positions['510000.XSHG'] = pos4
    _apply_corporate_action('510000.XSHG', pos4, pf4, ratio=0.5, prev_close=0.500, asset_type='fund')
    assert pos4.total_amount == 250
    assert round(pos4.avg_cost, 3) == 1.200
    assert round(pf4.available_cash, 2) == 1000.00


def test_end_to_end_backtest_with_cash_dividend_and_split(tmp_path):
    """
    构造迷你数据集端到端跑通 run_backtest：
    - Day 1 (2025-01-02): 买入 515080.XSHG (红利ETF) 与 515880.XSHG (通信ETF)
    - Day 2 (2025-01-03): 515080 派现 0.05 元/股（昨收 1.500 -> 除息收 1.450，真实总收益 0%）
    - Day 3 (2025-01-06): 515880 实施 1 拆 3（昨收 3.000 -> 拆后收 1.000，真实总收益 0%）
    验收：无价格真实涨跌（仅除息+拆股）且扣完首日滑点/佣金后，Day 2 与 Day 3 组合总资产必须严格守恒（误差 < 0.05 元）！
    """
    data_dir = tmp_path / 'jq_mini'
    data_dir.mkdir()

    pd.DataFrame({'date': ['2024-12-31', '2025-01-02', '2025-01-03', '2025-01-06']}).to_csv(
        data_dir / 'trade_days.csv', index=False
    )
    pd.DataFrame([
        {'code': '000852.XSHG', 'display_name': '中证1000', 'name': 'ZZ1000', 'start_date': '2015-01-01', 'end_date': '2200-01-01', 'type': 'index'},
        {'code': '515080.XSHG', 'display_name': '中证红利', 'name': 'ZZHL', 'start_date': '2019-01-01', 'end_date': '2200-01-01', 'type': 'etf'},
        {'code': '515880.XSHG', 'display_name': '通信ETF', 'name': 'TXETF', 'start_date': '2019-01-01', 'end_date': '2200-01-01', 'type': 'etf'},
    ]).to_csv(data_dir / 'securities.csv', index=False)

    # 515080: Day1 close=1.500 (f=0.9666667), Day2 ex-div 0.05 -> close=1.450 (f=1.0, ratio=1.50/1.45=1.0344828)
    # 515880: Day1..2 close=3.000 (f=0.3333333), Day3 1-for-3 split -> close=1.000 (f=1.0, ratio=3.0)
    f_515_pre = 1.45 / 1.50
    f_588_pre = 1.0 / 3.0
    rows = [
        # Benchmark
        {'time': '2024-12-31', 'code': '000852.XSHG', 'open': 6000, 'close': 6000, 'volume': 1e8, 'money': 1e9, 'high_limit': 99999, 'low_limit': 0, 'paused': 0, 'factor': 1.0},
        {'time': '2025-01-02', 'code': '000852.XSHG', 'open': 6000, 'close': 6000, 'volume': 1e8, 'money': 1e9, 'high_limit': 99999, 'low_limit': 0, 'paused': 0, 'factor': 1.0},
        {'time': '2025-01-03', 'code': '000852.XSHG', 'open': 6000, 'close': 6000, 'volume': 1e8, 'money': 1e9, 'high_limit': 99999, 'low_limit': 0, 'paused': 0, 'factor': 1.0},
        {'time': '2025-01-06', 'code': '000852.XSHG', 'open': 6000, 'close': 6000, 'volume': 1e8, 'money': 1e9, 'high_limit': 99999, 'low_limit': 0, 'paused': 0, 'factor': 1.0},
        # 515080
        {'time': '2024-12-31', 'code': '515080.XSHG', 'open': 1.500, 'close': 1.500, 'volume': 1e7, 'money': 1.5e7, 'high_limit': 1.650, 'low_limit': 1.350, 'paused': 0, 'factor': f_515_pre},
        {'time': '2025-01-02', 'code': '515080.XSHG', 'open': 1.500, 'close': 1.500, 'volume': 1e7, 'money': 1.5e7, 'high_limit': 1.650, 'low_limit': 1.350, 'paused': 0, 'factor': f_515_pre},
        {'time': '2025-01-03', 'code': '515080.XSHG', 'open': 1.450, 'close': 1.450, 'volume': 1e7, 'money': 1.45e7, 'high_limit': 1.595, 'low_limit': 1.305, 'paused': 0, 'factor': 1.0},
        {'time': '2025-01-06', 'code': '515080.XSHG', 'open': 1.450, 'close': 1.450, 'volume': 1e7, 'money': 1.45e7, 'high_limit': 1.595, 'low_limit': 1.305, 'paused': 0, 'factor': 1.0},
        # 515880
        {'time': '2024-12-31', 'code': '515880.XSHG', 'open': 3.000, 'close': 3.000, 'volume': 1e7, 'money': 3e7, 'high_limit': 3.300, 'low_limit': 2.700, 'paused': 0, 'factor': f_588_pre},
        {'time': '2025-01-02', 'code': '515880.XSHG', 'open': 3.000, 'close': 3.000, 'volume': 1e7, 'money': 3e7, 'high_limit': 3.300, 'low_limit': 2.700, 'paused': 0, 'factor': f_588_pre},
        {'time': '2025-01-03', 'code': '515880.XSHG', 'open': 3.000, 'close': 3.000, 'volume': 1e7, 'money': 3e7, 'high_limit': 3.300, 'low_limit': 2.700, 'paused': 0, 'factor': f_588_pre},
        {'time': '2025-01-06', 'code': '515880.XSHG', 'open': 1.000, 'close': 1.000, 'volume': 3e7, 'money': 3e7, 'high_limit': 1.100, 'low_limit': 0.900, 'paused': 0, 'factor': 1.0},
    ]
    pd.DataFrame(rows).to_csv(data_dir / 'px_index_etf.csv', index=False)

    strat_file = tmp_path / 'mini_strat.py'
    strat_file.write_text(
        """# -*- coding: utf-8 -*-
from jqdata import *

def initialize(context):
    set_benchmark('000852.XSHG')
    set_option('use_real_price', True)
    set_slippage(FixedSlippage(0.0), type='all')
    set_order_cost(OrderCost(open_tax=0, close_tax=0, open_commission=0, close_commission=0, min_commission=0), type='fund')
    g.bought = False
    run_daily(trade, time='10:30')

def trade(context):
    if not g.bought:
        order('515080.XSHG', 20000)  # 30,000 RMB
        order('515880.XSHG', 10000)  # 30,000 RMB
        g.bought = True
    # 同时验证动态前复权 get_price 在拆股/除息后不产生假暴跌
    df_588 = get_price('515880.XSHG', count=2, fields=['close'], fq='pre')
    if len(df_588) == 2:
        ret = df_588['close'].iloc[-1] / df_588['close'].iloc[0] - 1.0
        assert abs(ret) < 1e-4, f'pre-adjusted 515880 return should be 0, got {ret}'
""",
        encoding='utf-8',
    )

    out_dir = tmp_path / 'out'
    summary = run_backtest(
        strategy_path=str(strat_file),
        start_date='2025-01-02',
        end_date='2025-01-06',
        initial_cash=100000.0,
        data_dir=str(data_dir),
        out_dir=str(out_dir),
    )
    assert abs(summary['final_value'] - 100000.0) < 0.05
    assert summary['trades']['error_count'] == 0

    pos_df = pd.read_csv(out_dir / 'position.csv')
    day3 = pos_df[pos_df['日期'] == '2025-01-06']
    p515 = day3[day3['标的'].str.contains('515080')].iloc[0]
    p588 = day3[day3['标的'].str.contains('515880')].iloc[0]
    assert p515['数量'] == '20000股'  # 现金分红不改整手股数
    assert p588['数量'] == '30000股'  # 1拆3 份额翻三倍
