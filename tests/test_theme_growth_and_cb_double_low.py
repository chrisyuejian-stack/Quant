"""Acceptance, lookahead & engine E2E tests for Topic 009 (Theme/Growth ETF) & Topic 010 (Double-Low CB)."""
from __future__ import annotations

import csv
import datetime as dt
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine.backtester import run_backtest
from tools.factory_audit import prefix_truncation_audit, static_audit_file

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / 'data' / 'jq'
THEME_PATH = ROOT / 'track2_research' / 'ideas' / '009_theme_growth_etf_sleeve' / 'theme_growth_etf_v1.py'
CB_PATH = ROOT / 'track2_research' / 'ideas' / '010_conbond_double_low' / 'conbond_double_low_v1.py'


def test_topic009_and_topic010_static_lookahead_gate():
    for p in (THEME_PATH, CB_PATH):
        errs = static_audit_file(p)
        assert not errs, f'Static audit failed for {p.name}: {errs}'


def test_topic009_theme_growth_prefix_truncation_invariance(tmp_path):
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')
    # Verify both stagger_50_50 and weekly_hysteresis pass strict prefix-truncation invariance
    for sched in ('stagger_50_50', 'weekly_hysteresis'):
        errs = prefix_truncation_audit(THEME_PATH, {'rebal_schedule': sched})
        assert not errs, f'Topic 009 ({sched}) failed prefix-truncation: {errs}'


def _build_synthetic_cb_warehouse(root_dir: Path) -> Path:
    """Create a realistic 20-bond convertible bond warehouse for E2E engine + lookahead testing."""
    root_dir.mkdir(parents=True, exist_ok=True)
    dates = [d.strftime('%Y-%m-%d') for d in pd.bdate_range('2022-12-01', '2023-06-15')]
    pd.DataFrame({'date': dates}).to_csv(root_dir / 'trade_days.csv', index=False)

    # Minimal benchmark index + cash ETF
    etf_rows = []
    for i, d in enumerate(dates):
        etf_rows.append({'time': d, 'code': '000832.XSHG', 'open': 400.0 + i * 0.1, 'close': 400.0 + i * 0.1, 'high': 401.0 + i * 0.1, 'low': 399.0 + i * 0.1, 'volume': 1e7, 'money': 1e9, 'paused': 0, 'factor': 1.0})
        etf_rows.append({'time': d, 'code': '511880.XSHG', 'open': 100.0, 'close': 100.0, 'high': 100.05, 'low': 99.95, 'volume': 1e6, 'money': 1e8, 'paused': 0, 'factor': 1.0})
    pd.DataFrame(etf_rows).to_csv(root_dir / 'px_index_etf.csv', index=False)

    sec_rows = [
        {'code': '000832.XSHG', 'display_name': '中证转债', 'name': 'ZZZ', 'start_date': '2010-01-01', 'end_date': '2099-01-01', 'type': 'index'},
        {'code': '511880.XSHG', 'display_name': '银华日利', 'name': 'YHRL', 'start_date': '2013-01-01', 'end_date': '2099-01-01', 'type': 'etf'},
    ]
    pd.DataFrame(sec_rows).to_csv(root_dir / 'securities.csv', index=False)

    # 20 synthetic convertible bonds (SSE 110/113 + SZSE 123/128)
    rng = np.random.default_rng(2026)
    cb_codes = [f'{113500 + i}.XSHG' for i in range(10)] + [f'{128100 + i}.XSHE' for i in range(10)]
    basic_rows = []
    px_rows = []
    cv_rows = []
    for idx, code in enumerate(cb_codes):
        # Make bond #19 mature soon (filtered out by min_remain_days=180)
        mat_date = '2023-04-15' if idx == 19 else '2028-06-30'
        basic_rows.append({
            'code': code,
            'short_name': f'测试转{idx:02d}',
            'list_date': '2021-01-04',
            'maturity_date': mat_date,
            'issue_size': 3.0 + idx * 1.5,
        })
        base_px = 104.0 + idx * 1.8
        base_prem = 8.0 + idx * 2.5
        cur_px = base_px
        for d_i, d in enumerate(dates):
            cur_px = max(85.0, cur_px * (1.0 + float(rng.normal(0.0004, 0.008))))
            prem = max(-2.0, base_prem + float(rng.normal(0.0, 2.0)) - (cur_px - base_px) * 0.3)
            px_rows.append({'date': d, 'code': code, 'close': round(cur_px, 3)})
            cv_rows.append({'date': d, 'code': code, 'convert_premium_rate': round(prem, 3)})

    pd.DataFrame(basic_rows).to_csv(root_dir / 'conbond_basic_info.csv', index=False)
    pd.DataFrame(px_rows).to_csv(root_dir / 'conbond_daily_price.csv', index=False)
    pd.DataFrame(cv_rows).to_csv(root_dir / 'conbond_daily_convert.csv', index=False)
    return root_dir


def test_engine_conbond_10_lot_t0_and_prefix_invariance(tmp_path):
    wh = _build_synthetic_cb_warehouse(tmp_path / 'cb_wh')

    out_short = tmp_path / 'cb_short'
    out_long = tmp_path / 'cb_long'
    params = {'hold_num': 10, 'rebalance_weeks': 2}

    res_short = run_backtest(
        strategy_path=str(CB_PATH),
        start_date='2023-01-03',
        end_date='2023-03-31',
        initial_cash=250000.0,
        data_dir=str(wh),
        out_dir=str(out_short),
        params_override=params,
    )
    res_long = run_backtest(
        strategy_path=str(CB_PATH),
        start_date='2023-01-03',
        end_date='2023-05-31',
        initial_cash=250000.0,
        data_dir=str(wh),
        out_dir=str(out_long),
        params_override=params,
    )

    assert res_short['trades']['error_count'] == 0
    assert res_long['trades']['error_count'] == 0
    assert res_long['trades']['count'] >= 10

    # Verify 10-bond lot execution & bond classification & 0 stamp tax
    tx_path = out_long / 'transactions.csv'
    if not tx_path.exists():
        tx_path = out_long / 'transaction.csv'
    tx_df = pd.read_csv(tx_path)
    cb_tx = tx_df[tx_df['code'].astype(str).str.startswith(('113', '128'))]
    assert len(cb_tx) >= 10
    assert (cb_tx['成交数量'].abs() % 10 == 0).all()
    assert (cb_tx['品种'] == '债券').all()
    # Bond #19 (128109.XSHE) matures in Apr 2023 (<180d) -> must NEVER be bought
    assert '128109.XSHE' not in set(cb_tx['code'].astype(str))
    # Verify non-100 multiples are actually used (proving lot=10 rather than lot=100)
    assert any(int(abs(x)) % 100 != 0 for x in cb_tx['成交数量'])

    # Verify strict bit-for-bit prefix-truncation invariance on [2023-01-03 .. 2023-03-31]
    nav_s = pd.read_csv(out_short / 'result.csv')
    nav_l = pd.read_csv(out_long / 'result.csv')
    d_col = 'date' if 'date' in nav_s.columns else '时间'
    v_col = 'total_value' if 'total_value' in nav_s.columns else ('策略收益' if '策略收益' in nav_s.columns else '总资产')
    nav_l_cut = nav_l[nav_l[d_col].astype(str).str.slice(0, 10) <= '2023-03-31'].reset_index(drop=True)
    assert len(nav_s) == len(nav_l_cut) and len(nav_s) > 40
    assert np.allclose(nav_s[v_col].astype(float), nav_l_cut[v_col].astype(float), atol=1e-4)


def test_topic010_double_low_decimal_premium_normalization():
    spec = importlib.util.spec_from_file_location('cb_v1_mod', str(CB_PATH))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    px = pd.DataFrame({'code': ['113001.XSHG', '128002.XSHE'], 'close': [110.0, 108.0]})
    cv_dec = pd.DataFrame({'code': ['113001.XSHG', '128002.XSHE'], 'convert_premium_rate': [0.12, 0.25]})
    ranked, med = mod._score_double_low_frame(px, cv_dec, dt.date(2023, 1, 9), {}, {})
    assert len(ranked) == 2
    assert ranked.iloc[0]['code'] == '113001.XSHG'
    assert ranked.iloc[0]['dl_score'] == pytest.approx(122.0, abs=1e-6)
    assert med == pytest.approx(127.5, abs=1e-6)


def test_engine_bare_int_cb_code_with_exchange_code_v11(tmp_path):
    """Exact JoinQuant CONBOND_DAILY_PRICE schema: bare integer code=123035 + exchange_code='XSHE'."""
    wh = tmp_path / 'cb_bare_wh'
    wh.mkdir(parents=True, exist_ok=True)
    dates = [d.strftime('%Y-%m-%d') for d in pd.bdate_range('2023-01-03', '2023-03-31')]
    pd.DataFrame({'date': dates}).to_csv(wh / 'trade_days.csv', index=False)
    etf_rows = [
        {'time': d, 'code': '000832.XSHG', 'open': 400.0, 'close': 400.0, 'high': 401.0, 'low': 399.0, 'volume': 1e7, 'money': 1e9, 'paused': 0, 'factor': 1.0}
        for d in dates
    ] + [
        {'time': d, 'code': '511880.XSHG', 'open': 100.0, 'close': 100.0, 'high': 100.1, 'low': 99.9, 'volume': 1e6, 'money': 1e8, 'paused': 0, 'factor': 1.0}
        for d in dates
    ]
    pd.DataFrame(etf_rows).to_csv(wh / 'px_index_etf.csv', index=False)
    pd.DataFrame([
        {'code': '000832.XSHG', 'display_name': '中证转债', 'name': 'ZZZ', 'start_date': '2010-01-01', 'end_date': '2099-01-01', 'type': 'index'},
        {'code': '511880.XSHG', 'display_name': '银华日利', 'name': 'YHRL', 'start_date': '2013-01-01', 'end_date': '2099-01-01', 'type': 'etf'},
    ]).to_csv(wh / 'securities.csv', index=False)

    basic_rows, px_rows, cv_rows = [], [], []
    for i in range(12):
        code_int = (113500 + i) if i < 6 else (123030 + i)
        exch = 'XSHG' if i < 6 else 'XSHE'
        basic_rows.append({'code': code_int, 'exchange_code': exch, 'short_name': f'实测转{i:02d}', 'list_date': '2021-01-04', 'maturity_date': '2028-06-30'})
        for d_i, d in enumerate(dates):
            px_val = 105.0 + i * 1.5 + d_i * 0.05
            px_rows.append({'date': d, 'code': code_int, 'name': f'实测转{i:02d}', 'exchange_code': exch, 'open': px_val, 'high': px_val + 0.5, 'low': px_val - 0.5, 'close': px_val, 'volume': 10000, 'money': 1e6})
            cv_rows.append({'date': d, 'code': code_int, 'name': f'实测转{i:02d}', 'exchange_code': exch, 'convert_premium_rate': 10.0 + i * 2.0})

    pd.DataFrame(basic_rows).to_csv(wh / 'conbond_basic_info.csv', index=False)
    pd.DataFrame(px_rows).to_csv(wh / 'conbond_daily_price.csv', index=False)
    pd.DataFrame(cv_rows).to_csv(wh / 'conbond_daily_convert.csv', index=False)

    cb_v11 = ROOT / 'track2_research' / 'ideas' / '010_conbond_double_low' / 'conbond_double_low_v1.1.py'
    res = run_backtest(
        strategy_path=str(cb_v11),
        start_date='2023-01-03',
        end_date='2023-03-31',
        initial_cash=250000.0,
        data_dir=str(wh),
        out_dir=str(tmp_path / 'out_v11'),
        params_override={'hold_num': 8, 'rebalance_weeks': 2},
    )
    assert res['trades']['error_count'] == 0
    assert res['trades']['count'] >= 8
    tx_path = tmp_path / 'out_v11' / ('transactions.csv' if (tmp_path / 'out_v11' / 'transactions.csv').exists() else 'transaction.csv')
    tx_df = pd.read_csv(tx_path)
    cb_tx = tx_df[tx_df['品种'] == '债券']
    assert len(cb_tx) >= 8
    assert all(str(c).endswith(('.XSHG', '.XSHE')) for c in cb_tx['code'])


def test_topic010_v12_credit_shield_ast_and_trap_blocking(tmp_path):
    """Verify v1.2 passes AST + prefix-truncation future-data gates and blocks ST/penny/knife/illiquid credit traps."""
    cb_v12 = ROOT / 'track2_research' / 'ideas' / '010_conbond_double_low' / 'conbond_double_low_v1.2.py'
    ast_errs = static_audit_file(cb_v12)
    assert not ast_errs, f'AST gate failed on v1.2: {ast_errs}'

    wh = tmp_path / 'cb_v12_wh'
    wh.mkdir(parents=True, exist_ok=True)
    dates = [d.strftime('%Y-%m-%d') for d in pd.bdate_range('2023-01-03', '2023-04-28')]
    pd.DataFrame({'date': dates}).to_csv(wh / 'trade_days.csv', index=False)

    etf_rows = [
        {'time': d, 'code': '000300.XSHG', 'open': 4000.0, 'close': 4000.0, 'high': 4010.0, 'low': 3990.0, 'volume': 1e7, 'money': 1e9, 'paused': 0, 'factor': 1.0}
        for d in dates
    ] + [
        {'time': d, 'code': '511360.XSHG', 'open': 100.0, 'close': 100.0, 'high': 100.1, 'low': 99.9, 'volume': 1e6, 'money': 1e8, 'paused': 0, 'factor': 1.0}
        for d in dates
    ]
    pd.DataFrame(etf_rows).to_csv(wh / 'px_index_etf.csv', index=False)

    # Underlying stocks in px_stock_2023.csv + is_st.csv
    stock_defs = [
        ('002503.XSHE', 5.0, True),   # ST trap (搜特)
        ('002717.XSHE', 1.80, False), # Penny-stock face-value delisting trap (岭南)
        ('300630.XSHE', 12.0, False), # Falling-knife bond underlying
        ('603001.XSHG', 10.0, False), # Illiquid bond underlying
    ] + [(f'6005{i:02d}.XSHG', 15.0, False) for i in range(8)]

    stk_rows, st_rows, sec_rows = [], [], [
        {'code': '000300.XSHG', 'display_name': '沪深300', 'name': 'HS300', 'start_date': '2010-01-01', 'end_date': '2099-01-01', 'type': 'index'},
        {'code': '511360.XSHG', 'display_name': '短融ETF', 'name': 'DR', 'start_date': '2020-01-01', 'end_date': '2099-01-01', 'type': 'etf'},
    ]
    for sc, base_px, is_st_flag in stock_defs:
        sec_rows.append({'code': sc, 'display_name': sc, 'name': sc, 'start_date': '2015-01-01', 'end_date': '2099-01-01', 'type': 'stock'})
        for d in dates:
            stk_rows.append({'time': d, 'code': sc, 'open': base_px, 'high': base_px * 1.01, 'low': base_px * 0.99, 'close': base_px, 'volume': 1e6, 'money': 1e7, 'paused': 0, 'factor': 1.0})
            if is_st_flag:
                st_rows.append({'day': d, 'code': sc, 'is_st': 1})
    pd.DataFrame(sec_rows).to_csv(wh / 'securities.csv', index=False)
    pd.DataFrame(stk_rows).to_csv(wh / 'px_stock_2023.csv', index=False)
    pd.DataFrame(st_rows).to_csv(wh / 'is_st.csv', index=False)

    # 4 tempting traps (lowest price+premium!) + 8 healthy CBs
    traps = [
        (128100, 'XSHE', '2503', 'TRAP_ST', 99.5, 5.0, 1e7, 0.0),          # bare int stock 2503 -> 002503.XSHE (ST!)
        (128044, 'XSHE', '002717', 'TRAP_PENNY', 99.5, 5.0, 1e7, 0.0),     # penny stock 1.80 < 2.50!
        (123099, 'XSHE', '300630', 'TRAP_KNIFE', 115.0, 4.0, 1e7, -0.008), # crashes > -12% in 20d!
        (113501, 'XSHG', '603001', 'TRAP_ILLIQ', 99.5, 5.0, 8e5, 0.0),     # money 80万 < 300万!
    ]
    basic_rows, px_rows, cv_rows = [], [], []
    for code_int, exch, stk_raw, nm, start_px, prem, mny, drift in traps:
        basic_rows.append({'code': code_int, 'exchange_code': exch, 'company_code': stk_raw, 'short_name': nm, 'list_date': '2021-01-04', 'maturity_date': '2028-06-30'})
        for d_i, d in enumerate(dates):
            px_val = max(99.0, start_px * ((1.0 + drift) ** d_i)) if drift < 0 else start_px
            px_rows.append({'date': d, 'code': code_int, 'name': nm, 'exchange_code': exch, 'open': px_val, 'high': px_val + 0.3, 'low': px_val - 0.3, 'close': px_val, 'volume': 5000, 'money': mny})
            cv_rows.append({'date': d, 'code': code_int, 'name': nm, 'exchange_code': exch, 'convert_premium_rate': prem})

    for i in range(8):
        code_int = 113510 + i
        basic_rows.append({'code': code_int, 'exchange_code': 'XSHG', 'company_code': f'6005{i:02d}.XSHG', 'short_name': f'健康转{i}', 'list_date': '2021-01-04', 'maturity_date': '2028-06-30'})
        for d_i, d in enumerate(dates):
            px_val = 108.0 + i * 1.2 + d_i * 0.03
            px_rows.append({'date': d, 'code': code_int, 'name': f'健康转{i}', 'exchange_code': 'XSHG', 'open': px_val, 'high': px_val + 0.3, 'low': px_val - 0.3, 'close': px_val, 'volume': 50000, 'money': 1.2e7})
            cv_rows.append({'date': d, 'code': code_int, 'name': f'健康转{i}', 'exchange_code': 'XSHG', 'convert_premium_rate': 15.0 + i * 1.5})

    pd.DataFrame(basic_rows).to_csv(wh / 'conbond_basic_info.csv', index=False)
    pd.DataFrame(px_rows).to_csv(wh / 'conbond_daily_price.csv', index=False)
    pd.DataFrame(cv_rows).to_csv(wh / 'conbond_daily_convert.csv', index=False)

    res = run_backtest(
        strategy_path=str(cb_v12),
        start_date='2023-02-06',
        end_date='2023-04-28',
        initial_cash=250000.0,
        data_dir=str(wh),
        out_dir=str(tmp_path / 'out_v12'),
        params_override={'hold_num': 6, 'rebalance_weeks': 1, 'min_price': 98.0, 'min_stock_price': 2.5, 'min_cb_ret20': -0.08, 'min_daily_money_wan': 300.0},
    )
    assert res['trades']['error_count'] == 0
    tx_path = tmp_path / 'out_v12' / ('transactions.csv' if (tmp_path / 'out_v12' / 'transactions.csv').exists() else 'transaction.csv')
    tx_df = pd.read_csv(tx_path)
    traded_bonds = set(tx_df[tx_df['品种'] == '债券']['code'].astype(str))
    assert len(traded_bonds) >= 6
    # NONE of the 4 credit traps may ever be bought!
    assert '128100.XSHE' not in traded_bonds, 'ST underlying trap was NOT blocked!'
    assert '128044.XSHE' not in traded_bonds, 'Penny-stock face-value delisting trap was NOT blocked!'
    assert '123099.XSHE' not in traded_bonds, 'Falling-knife CB trap was NOT blocked!'
    assert '113501.XSHG' not in traded_bonds, 'Illiquid CB trap was NOT blocked!'

    # Strict bit-for-bit prefix-truncation invariance on synthetic CB + stock + ST warehouse
    out_short = tmp_path / 'out_v12_short'
    res_short = run_backtest(
        strategy_path=str(cb_v12),
        start_date='2023-02-06',
        end_date='2023-03-31',
        initial_cash=250000.0,
        data_dir=str(wh),
        out_dir=str(out_short),
        params_override={'hold_num': 6, 'rebalance_weeks': 1, 'min_price': 98.0, 'min_stock_price': 2.5, 'min_cb_ret20': -0.08, 'min_daily_money_wan': 300.0},
    )
    assert res_short['trades']['error_count'] == 0
    nav_s = pd.read_csv(out_short / 'result.csv')
    nav_l = pd.read_csv(tmp_path / 'out_v12' / 'result.csv')
    d_col = 'date' if 'date' in nav_s.columns else '时间'
    v_col = 'total_value' if 'total_value' in nav_s.columns else ('策略收益' if '策略收益' in nav_s.columns else '总资产')
    nav_l_cut = nav_l[nav_l[d_col].astype(str).str.slice(0, 10) <= '2023-03-31'].reset_index(drop=True)
    assert len(nav_s) == len(nav_l_cut) and len(nav_s) >= 35
    assert np.allclose(nav_s[v_col].astype(float), nav_l_cut[v_col].astype(float), atol=1e-4)


