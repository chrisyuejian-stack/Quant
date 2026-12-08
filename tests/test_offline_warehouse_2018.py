# -*- coding: utf-8 -*-
"""Comprehensive tests for the 2018+ Offline Quant Warehouse, 4-Gate Auto-Sync, and Financial Engineering Lab."""
import datetime as dt
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from engine.backtester import run_backtest
from engine.data_store import DataStore
from engine.jq_compat import JQRuntime, TableProxy, query
from engine.vector_lab import (
    block_bootstrap_stress,
    simulate_weights_fast,
    sweep_2d_plateau,
    walk_forward_validate,
)
from engine.warehouse import WarehouseDB, build_research_return_matrix, resolve_tradable_sleeve
from models.allocation import (
    apply_no_trade_band,
    apply_qdii_premium_guard,
    apply_volatility_target,
    dual_momentum_weights,
    erp_regime_tilt,
    ewma_cov,
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
    risk_parity_erc,
)
from tools.data_sync.sync_daily import run_daily_sync
from tools.jq_export.export_warehouse_2018 import (
    export_batch_a_allocation,
    export_batch_b_stocks,
    export_batch_c_fundamentals,
    write_manifest_and_sums,
)


def _build_mock_jq_api(days: list[str]):
    sec_rows = [
        ('000300.XSHG', '沪深300', 'HS300', '2005-01-01', '2200-01-01', 'index'),
        ('000832.XSHG', '中证转债', 'CSICB', '2003-01-01', '2200-01-01', 'index'),
        ('510300.XSHG', '沪深300ETF', 'HS300ETF', '2012-05-28', '2200-01-01', 'etf'),
        ('511260.XSHG', '十年国债ETF', 'BOND10Y', '2017-08-24', '2200-01-01', 'etf'),
        ('518880.XSHG', '黄金ETF', 'GOLDETF', '2013-07-29', '2200-01-01', 'etf'),
        ('513100.XSHG', '纳指ETF', 'NDXETF', '2013-05-15', '2200-01-01', 'etf'),
        ('511380.XSHG', '可转债ETF', 'CBETF', days[6], '2200-01-01', 'etf'),  # Listed mid-sample!
        ('600519.XSHG', '贵州茅台', 'GZMT', '2001-08-27', '2200-01-01', 'stock'),
    ]
    sec_map = {
        c: SimpleNamespace(code=c, display_name=dn, name=nm, start_date=sd, end_date=ed, type=tp)
        for c, dn, nm, sd, ed, tp in sec_rows
    }

    def get_trade_days(start_date=None, end_date=None):
        s = str(start_date)[:10] if start_date else '1900-01-01'
        e = str(end_date)[:10] if end_date else '2999-12-31'
        return [pd.Timestamp(d) for d in days if s <= d <= e]

    def get_all_securities(types=None):
        tps = set(types or ['stock', 'etf', 'index', 'fund'])
        sub = [r for r in sec_rows if r[5] in tps]
        df = pd.DataFrame(
            sub,
            columns=['code', 'display_name', 'name', 'start_date', 'end_date', 'type'],
        ).set_index('code')
        return df[['display_name', 'name', 'start_date', 'end_date']]

    def get_security_info(code):
        return sec_map.get(code)

    def get_price(codes, start_date=None, end_date=None, frequency='daily', fields=None, skip_paused=False, fq=None, panel=False):
        c_list = [codes] if isinstance(codes, str) else list(codes)
        d_sub = [d for d in days if str(start_date)[:10] <= d <= str(end_date)[:10]]
        rows = []
        for di, d in enumerate(d_sub):
            for c in c_list:
                if c not in sec_map:
                    continue
                # Simulate a 2-for-1 split on 518880 at day index 5; keep 511260 zero-dividend factor == 1.0!
                true_fac = (2.0 if di >= 5 else 1.0) if c in ('518880.XSHG', '600519.XSHG') else 1.0
                base_unadj = (2.25 if di >= 5 else 4.50) if c == '518880.XSHG' else (100.0 + di)
                row = {'time': d, 'code': c}
                for f in (fields or []):
                    if f == 'open':
                        row[f] = base_unadj * 0.995
                    elif f == 'high':
                        row[f] = base_unadj * 1.02
                    elif f == 'low':
                        row[f] = base_unadj * 0.98
                    elif f == 'close':
                        row[f] = base_unadj
                    elif f == 'volume':
                        row[f] = 1_000_000.0
                    elif f == 'money':
                        row[f] = 20_000_000.0
                    elif f == 'high_limit':
                        row[f] = base_unadj * 1.10
                    elif f == 'low_limit':
                        row[f] = base_unadj * 0.90
                    elif f == 'paused':
                        row[f] = 0.0
                    elif f == 'factor':
                        row[f] = true_fac if fq == 'pre' else 1.0
                rows.append(row)
        return pd.DataFrame(rows)

    def get_extras(info, security_list, start_date=None, end_date=None, df=True):
        d_sub = [d for d in days if str(start_date)[:10] <= d <= str(end_date)[:10]]
        idx = pd.to_datetime(d_sub)
        if info == 'is_st':
            mat = pd.DataFrame(False, index=idx, columns=list(security_list))
            return mat
        # unit_net_value / acc_net_value: simulate 513100 trading at +4% premium over NAV
        mat = pd.DataFrame(index=idx, columns=list(security_list), dtype=float)
        for di, d in enumerate(d_sub):
            for c in security_list:
                px = (2.25 if di >= 5 else 4.50) if c == '518880.XSHG' else (100.0 + di)
                mat.loc[pd.Timestamp(d), c] = px / 1.04 if c == '513100.XSHG' else px
        return mat

    def get_index_stocks(index_code, date=None):
        return ['600519.XSHG'] if index_code == '000300.XSHG' else []

    def get_industry(security_list, date=None):
        return {c: {'sw_l1': {'industry_code': '801120', 'industry_name': '食品饮料I'}} for c in security_list}

    def get_fundamentals(q_obj, date=None):
        return pd.DataFrame([{
            'code': '600519.XSHG',
            'market_cap': 20000.0,
            'circulating_market_cap': 20000.0,
            'pe_ratio': 25.0,
            'pb_ratio': 8.0,
            'ps_ratio': 12.0,
            'pcf_ratio': 22.0,
            'turnover_ratio': 0.35,
            'capitalization': 125619.78,  # 万股
            'roe': 30.0,
            'roa': 22.0,
            'gross_profit_margin': 91.5,
            'net_profit_margin': 52.0,
            'inc_revenue_year_on_year': 15.2,
            'inc_net_profit_year_on_year': 16.8,
            'inc_net_profit_to_shareholders_year_on_year': 16.5,
            'ocf_to_revenue': 48.0,
            'total_liability': 500.0,
            'total_assets': 2500.0,
        }])

    class _DummyMacro:
        MAC_LEND_RATE = TableProxy('MAC_LEND_RATE')
        MAC_BOND_YIELD_CURVE = TableProxy('MAC_BOND_YIELD_CURVE')

        @staticmethod
        def run_query(q):
            if q.tables and q.tables[0] == 'MAC_BOND_YIELD_CURVE':
                return pd.DataFrame([{'day': d, 'yield_10y': 2.25} for d in days])
            return pd.DataFrame([{'day': d, 'interest_rate': 1.85} for d in days])

    class _DummyFinance:
        STK_MT_TOTAL = TableProxy('STK_MT_TOTAL')
        STK_XR_XD = TableProxy('STK_XR_XD')

        @staticmethod
        def run_query(q):
            if q.tables and q.tables[0] == 'STK_XR_XD':
                return pd.DataFrame([{'code': '600519.XSHG', 'a_xr_date': days[1], 'bonus_ratio_rmb': 300.0}])
            return pd.DataFrame([{'date': days[0], 'sec_value': 15000.0}])

    class _DummyBond:
        CONBOND_DAILY_CONVERT = TableProxy('CONBOND_DAILY_CONVERT')
        CONBOND_DAILY_PRICE = TableProxy('CONBOND_DAILY_PRICE')

        @staticmethod
        def run_query(q):
            if q.tables and q.tables[0] == 'CONBOND_DAILY_CONVERT':
                return pd.DataFrame([{'convert_premium_rate': 35.0}])
            return pd.DataFrame([{'close': 118.5}])

    return {
        'get_trade_days': get_trade_days,
        'get_all_securities': get_all_securities,
        'get_security_info': get_security_info,
        'get_price': get_price,
        'get_extras': get_extras,
        'get_index_stocks': get_index_stocks,
        'get_industry': get_industry,
        'get_fundamentals': get_fundamentals,
        'query': query,
        'valuation': TableProxy('valuation'),
        'indicator': TableProxy('indicator'),
        'balance': TableProxy('balance'),
        'macro': _DummyMacro(),
        'finance': _DummyFinance(),
        'bond': _DummyBond(),
    }


def test_warehouse_exporter_datastore_and_4gate_daily_sync(tmp_path: Path):
    base_days = pd.bdate_range('2025-01-02', periods=10).strftime('%Y-%m-%d').tolist()
    extra_days = pd.bdate_range('2025-01-16', periods=3).strftime('%Y-%m-%d').tolist()
    out_dir = tmp_path / 'warehouse_data'
    mock_api = _build_mock_jq_api(base_days)

    export_batch_a_allocation(
        out_dir=str(out_dir),
        start_alloc=base_days[0],
        start_stock_meta=base_days[0],
        end_date=base_days[-1],
        api=mock_api,
    )
    export_batch_b_stocks(out_dir=str(out_dir), years=[2025], end_date=base_days[-1], api=mock_api)
    export_batch_c_fundamentals(out_dir=str(out_dir), years=[2025], end_date=base_days[-1], api=mock_api)
    manifest = write_manifest_and_sums(out_dir=str(out_dir), split_over_mb=20)
    assert manifest['schema_version'] == 2

    # 1) Load into DataStore & verify full factor certification (even with zero-dividend 511260 factor=1.0!),
    #    high/low pre-adjustment, ETF NAV premium, multi-index intervals, SW_L1 industry, and T+0 settlement
    ds = DataStore(data_dir=str(out_dir), fallback_dir=str(tmp_path / 'empty_fb'))
    try:
        assert ds.factor_overlay == 'full'
        px_gold = ds.get_price('518880.XSHG', start_date=base_days[3], end_date=base_days[6], fields=['open', 'high', 'low', 'close'], fq='pre')
        # Across the 2-for-1 split at index 5 (4.50 -> 2.25 unadjusted, factor 1.0 -> 2.0), pre-adjusted close is smooth at 2.25!
        assert np.allclose(px_gold['close'].to_numpy(), 2.25, atol=1e-4)
        assert np.allclose(px_gold['high'].to_numpy(), 2.25 * 1.02, atol=1e-4)
        assert np.allclose(px_gold['low'].to_numpy(), 2.25 * 0.98, atol=1e-4)

        nav_ndx = ds.get_etf_nav('513100.XSHG', base_days[-1])
        assert nav_ndx is not None and nav_ndx['premium_rate_pct'] == pytest.approx(4.0, abs=0.05)

        assert ds.get_index_stocks('000300.XSHG', base_days[5]) == ['600519.XSHG']
        ind = ds.get_industry(['600519.XSHG'], base_days[5])
        assert ind['600519.XSHG']['sw_l1']['industry_name'] == '食品饮料I'

        f_day = ds.get_fundamentals_day(base_days[5], codes=['600519.XSHG'])
        assert f_day['debt_to_assets'].iloc[0] == pytest.approx(20.0, abs=0.01)
        assert f_day['dividend_ratio'].iloc[0] > 1.5

        rt = JQRuntime(ds)
        assert rt._is_t0('518880.XSHG') is True   # Gold ETF -> T+0
        assert rt._is_t0('513100.XSHG') is True   # Nasdaq QDII -> T+0
        assert rt._is_t0('511260.XSHG') is True   # 10Y Treasury -> T+0
        assert rt._is_t0('510300.XSHG') is False  # CSI300 A-share ETF -> T+1
        assert rt._is_t0('600519.XSHG') is False  # A-share stock -> T+1

        # Research return matrix stitches [INDEX_PROXY:000832.XSHG] before 511380's listing at base_days[6]
        ret_m, src_m = build_research_return_matrix(
            ['可转债增强', '黄金抗通胀'], base_days[1], base_days[-1], ds, allow_index_proxy=True
        )
        assert src_m.loc[pd.Timestamp(base_days[2]), '可转债增强'] == '[INDEX_PROXY:000832.XSHG]'
        assert src_m.loc[pd.Timestamp(base_days[8]), '可转债增强'] == '511380.XSHG'
        # Strict tradable resolver refuses 511380 before listing day
        assert resolve_tradable_sleeve('可转债增强', base_days[2], ds) is None
        assert resolve_tradable_sleeve('可转债增强', base_days[8], ds) == '511380.XSHG'
    finally:
        ds.close()

    # 2) Test WarehouseDB zero-ops SQL query
    wh = WarehouseDB(data_dir=str(out_dir), fallback_dir=str(tmp_path / 'empty_fb'))
    try:
        q_res = wh.sql("SELECT type, COUNT(*) AS cnt FROM securities GROUP BY type ORDER BY type")
        assert dict(zip(q_res['type'], q_res['cnt'])) == {'etf': 5, 'index': 2, 'stock': 1}
    finally:
        wh.close()

    # 3) Test 4-Gate Daily Auto-Sync (valid chain-anchored factor vs Gate 1 bad price vs Gate 2 bad factor + Gate 3 timezone/PIT guards)
    all_sync_days = base_days + extra_days

    class _MockSyncProvider:
        def fetch_daily_bars(self, code: str, is_index: bool, start_date: str, end_date: str) -> pd.DataFrame:
            rows = []
            for di, d in enumerate(all_sync_days):
                # External source uses a 3.5x constant base offset on cumulative factor (common across EastMoney/Sina)
                ext_f = 3.5 * ((2.0 if di >= 5 else 1.0) if code == '518880.XSHG' else 1.0)
                px = (2.25 if di >= 5 else 4.50) if code == '518880.XSHG' else (100.0 + di)
                if d in extra_days and code == '518880.XSHG':
                    px = 2.30 + 0.01 * extra_days.index(d)
                # Inject Gate 1 raw price corruption on 513100 during overlap
                if code == '513100.XSHG' and di == 8:
                    px += 0.25
                # Inject Gate 2 broken factor jump on 511260 during overlap
                if code == '511260.XSHG' and di == 7:
                    ext_f *= 1.12
                rows.append({
                    'time': d,
                    'open': px * 0.995,
                    'high': px * 1.02,
                    'low': px * 0.98,
                    'close': px,
                    'volume': 1_000_000.0,
                    'money': 20_000_000.0,
                    'ext_factor': ext_f,
                    'unit_nav': px / 1.01,
                })
            return pd.DataFrame(rows)

        def fetch_macro_rates(self, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame([
                {'date': extra_days[0], 'indicator': 'CN10Y', 'value': 2.10},
                {'date': extra_days[0], 'indicator': 'US10Y', 'value': 4.25},
                {'date': extra_days[0], 'indicator': 'US10Y_TIPS', 'value': 1.95},
            ])

        def fetch_cn_macro_pit(self, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame([
                # Valid PIT: Jan TSF published on Feb 14
                {'indicator': 'TSF_YOY', 'period_date': '2025-01-31', 'release_date': '2025-02-14', 'value': 8.2},
                # Invalid lookahead: release_date < period_date -> must be quarantined!
                {'indicator': 'BAD_MACRO', 'period_date': '2025-01-31', 'release_date': '2025-01-15', 'value': 99.9},
            ])

    health = run_daily_sync(
        data_dir=str(out_dir),
        provider=_MockSyncProvider(),
        codes=['518880.XSHG', '513100.XSHG', '511260.XSHG', '000300.XSHG'],
        end_date=extra_days[-1],
        min_overlap_days=5,
    )
    assert health['factor_overlay'] == 'full'
    assert health['latest_verified_date'] == extra_days[-1]
    assert '513100.XSHG' in health['quarantined_symbols']
    assert 'quarantined_raw_price_mismatch' in health['quarantined_symbols']['513100.XSHG']
    assert '511260.XSHG' in health['quarantined_symbols']
    assert 'quarantined_factor_mismatch' in health['quarantined_symbols']['511260.XSHG']
    assert any('BAD_MACRO' in w for w in health['macro_warnings'])

    ds2 = DataStore(data_dir=str(out_dir), fallback_dir=str(tmp_path / 'empty_fb'))
    try:
        assert ds2.factor_overlay == 'full'
        # Verified 518880 has seamless post-JQ bars with aligned factor = 2.0
        assert ds2.get_px_scalar('518880.XSHG', extra_days[-1], 'factor') == pytest.approx(2.0, abs=1e-4)
        # Quarantined 513100 has NO post-JQ bars polluted into DataStore
        assert np.isnan(ds2.get_px_scalar('513100.XSHG', extra_days[-1], 'close'))

        # Gate 3A: On A-share morning of extra_days[0] (10:30 CST), US10Y for extra_days[0] is NOT visible yet!
        d0 = dt.datetime.strptime(extra_days[0], '%Y-%m-%d')
        morning_rates = ds2.get_macro_rates(d0.replace(hour=10, minute=30))
        assert 'US10Y' not in morning_rates
        next_morning_rates = ds2.get_macro_rates((d0 + dt.timedelta(days=1)).replace(hour=9, minute=30))
        assert next_morning_rates['US10Y'] == pytest.approx(4.25)

        # Gate 3B: On 2025-01-31, Jan TSF (released 2025-02-14) is NOT visible; on 2025-02-15 it IS visible
        assert 'TSF_YOY' not in ds2.get_macro_pit('2025-01-31')
        assert ds2.get_macro_pit('2025-02-15')['TSF_YOY']['value'] == pytest.approx(8.2)
    finally:
        ds2.close()


def test_financial_engineering_optimizers_and_vector_lab():
    rng = np.random.default_rng(2026)
    n_days = 750
    dates = pd.bdate_range('2018-01-02', periods=n_days)

    # 4 sleeves: Equity A, Collinear Equity B, Long Bond, Gold
    f_eq = rng.normal(0.0004, 0.014, n_days)
    r_eq_a = f_eq + rng.normal(0.0, 0.003, n_days)
    r_eq_b = 0.95 * f_eq + rng.normal(0.0, 0.003, n_days)
    r_bond = -0.20 * f_eq + rng.normal(0.00018, 0.0025, n_days)
    r_gold = rng.normal(0.0003, 0.008, n_days)
    rets_df = pd.DataFrame(
        {'EQ_A': r_eq_a, 'EQ_B': r_eq_b, 'BOND_10Y': r_bond, 'GOLD': r_gold},
        index=dates,
    )

    cov = ledoit_wolf_cov(rets_df)
    assert cov.shape == (4, 4)
    assert np.all(np.linalg.eigvalsh(cov) > 0)
    assert ewma_cov(rets_df, halflife=30).shape == (4, 4)

    # 1) Exact Risk Budgeting / ERC check
    target_budget = np.array([0.20, 0.15, 0.40, 0.25])
    w_erc = risk_parity_erc(cov, risk_budget=target_budget)
    assert np.isclose(np.sum(w_erc), 1.0) and np.all(w_erc > 0)
    port_var = float(w_erc @ cov @ w_erc)
    rc_share = (w_erc * (cov @ w_erc)) / port_var
    assert np.allclose(rc_share, target_budget, atol=1e-5)

    # 2) HRP stability with collinear EQ_A & EQ_B
    w_hrp = hierarchical_risk_parity_hrp(rets_df)
    assert np.isclose(np.sum(w_hrp), 1.0) and np.all(w_hrp > 0)
    assert w_hrp[2] > w_hrp[0]  # Low-vol bond receives larger weight than volatile collinear equity

    # 3) Vol-Targeting, ERP tilt, Dual Momentum, No-Trade Band & QDII Premium Guard
    cov_df = pd.DataFrame(cov, index=rets_df.columns, columns=rets_df.columns)
    scaled_w, ex_vol = apply_volatility_target({'EQ_A': 0.8, 'GOLD': 0.2}, cov_df, target_vol=0.06, max_leverage=1.0)
    assert ex_vol == pytest.approx(0.06, abs=1e-4)
    assert scaled_w['CASH'] > 0.2

    cheap = erp_regime_tilt(equity_pe=11.0, bond_10y_yield_pct=2.0)
    expensive = erp_regime_tilt(equity_pe=35.0, bond_10y_yield_pct=3.0)
    assert cheap['target_equity_weight'] > expensive['target_equity_weight']

    prices_df = (1.0 + rets_df).cumprod()
    dm_w = dual_momentum_weights(prices_df, lookback_days=60, top_k=2, abs_return_hurdle=0.0)
    assert pytest.approx(sum(dm_w.values()), abs=1e-4) == 1.0

    # Minor drift inside 4% band stays untouched; positive cash inflow tops up underweighted sleeve without selling
    kept = apply_no_trade_band({'EQ_A': 0.42, 'BOND_10Y': 0.58}, {'EQ_A': 0.40, 'BOND_10Y': 0.60}, abs_band=0.04)
    assert kept['EQ_A'] == pytest.approx(0.42)
    topped = apply_no_trade_band({'EQ_A': 0.38, 'BOND_10Y': 0.62}, {'EQ_A': 0.40, 'BOND_10Y': 0.60}, abs_band=0.05, cash_inflow_ratio=0.10)
    assert topped['EQ_A'] > 0.38  # Cash inflow pushed EQ_A closer to 0.40 without crossing trade trigger

    guarded = apply_qdii_premium_guard(
        {'513100.XSHG': 0.30, '518880.XSHG': 0.30, '511260.XSHG': 0.40},
        premium_rates_pct={'513100.XSHG': 7.5, '518880.XSHG': 4.5, '511260.XSHG': 0.1},
        soft_cap_pct=3.0,
        hard_halt_pct=6.0,
    )
    assert '513100.XSHG' not in guarded  # 7.5% >= 6.0% -> halted to 0
    assert guarded['518880.XSHG'] == pytest.approx(0.15)  # 4.5% midpoint -> tapered by 50%
    assert guarded['CASH'] == pytest.approx(0.45)

    # 4) Vector Lab: 2D Plateau Sweep + Walk-Forward + Block Bootstrap
    def _builder(sub_rets: pd.DataFrame, params: dict) -> pd.DataFrame:
        win = int(params['win'])
        reb = int(params['reb'])
        sched = {}
        for i in range(win, len(sub_rets), reb):
            w = hierarchical_risk_parity_hrp(sub_rets.iloc[i - win:i])
            sched[sub_rets.index[i]] = dict(zip(sub_rets.columns, w))
        return pd.DataFrame.from_dict(sched, orient='index')

    sweep = sweep_2d_plateau(
        rets_df,
        x_name='win',
        x_values=[40, 60, 90],
        y_name='reb',
        y_values=[10, 20],
        weight_builder_fn=_builder,
    )
    assert 'robust_plateau_center' in sweep and len(sweep['cells']) == 6

    wf = walk_forward_validate(
        rets_df,
        param_candidates=[{'win': 40, 'reb': 20}, {'win': 80, 'reb': 20}],
        weight_builder_fn=_builder,
        train_days=300,
        test_days=150,
    )
    assert len(wf['folds']) >= 3
    assert len(wf['oos_daily_returns']) == n_days - 300

    stress = block_bootstrap_stress(wf['oos_daily_returns'], block_size=20, n_paths=200, horizon_days=244)
    assert stress['max_dd_p99_worst_pct'] <= stress['max_dd_median_pct'] <= 0.0
