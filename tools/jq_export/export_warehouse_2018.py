# -*- coding: utf-8 -*-
"""Unified JoinQuant Research Exporter for the 2018+ Offline Quant Warehouse.

Run inside JoinQuant Research (Jupyter Notebook) to build/update the complete
authoritative historical base for Mac mini (`~/jqsim/data`):

- **Batch A (3~5 min, ~80MB)** — Panoramic Allocation & Macro Base (`2014-01-01` ~ Latest):
    1. `trade_days.csv.gz` & `securities.csv.gz`
    2. `px_index_etf.csv.gz`: ~70+ panoramic 7-quadrant allocation ETFs (including
       pre-2018 veterans like 510300/510880/518880/513100/513500/511010/513050) +
       12 core & total-return proxy indices, with **all 10 columns**
       (`open, high, low, close, volume, money, high_limit, low_limit, paused, factor`)
       and **real pre-adjusted `factor` merged directly in-place**.
    3. `etf_nav_daily.csv.gz`: ETF daily `unit_nav`, `acc_nav`, and secondary-market
       `premium_rate_pct` (`(close / unit_nav - 1) * 100`) to detect QDII/Gold premium traps.
    4. `index_members_intervals.csv.gz` (`000300 / 000905 / 000852 / 000922 / 399006`),
       `industry_sw_l1.csv.gz` (Shenwan L1 historical intervals), and `is_st.csv.gz` (`2017` ~ Latest).
    5. `shibor_1w.csv.gz`, `margin_total.csv.gz`, `conbond_daily_median.csv.gz`,
       and `macro_erp_valuation.csv.gz` (`2014-01-01` ~ Latest).

- **Batch B (Resumable per year `2017..Latest`)** — Full A-Share Daily Bars + `high/low` + Real `factor`:
    `px_stock_2017.csv.gz` .. `px_stock_<latest_year>.csv.gz` (includes 2017 warm-up year for 2018+ backtests).

- **Batch C (Resumable per year `2017..Latest`)** — Full A-Share PIT Fundamentals + Dividend/Cashflow/Growth:
    `fund_2017.csv.gz` .. `fund_<latest_year>.csv.gz` (16 PIT columns including trailing-12m `dividend_ratio`,
    `ps_ratio`, `pcf_ratio`, revenue/profit YoY growth, `ocf_to_revenue`, and `debt_to_assets`).

Usage in JoinQuant Jupyter:
    import export_warehouse_2018 as ew
    ew.export_batch_a_allocation()          # Fast allocation base (~5 min)
    ew.export_batch_b_stocks()              # Resumable by year (2017..latest)
    ew.export_batch_c_fundamentals()        # Resumable by year (2017..latest)
    ew.write_manifest_and_sums()            # Writes warehouse_manifest.json + SHA256SUMS.txt
"""
import builtins
import datetime as dt
import glob
import hashlib
import json
import os
import tempfile
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

DEFAULT_OUT_DIR = 'jq_warehouse_2018'
START_ALLOC_LONG = '2014-01-01'   # 4-year warm-up before 2018-01-02 for ERP / Conbond 3y quantiles
START_STOCK_WARMUP = '2017-01-01' # 1-year (244-day) warm-up before 2018-01-02 for 250d momentum/cov/turnover

FULL_PRICE_FIELDS = [
    'open', 'high', 'low', 'close', 'volume', 'money',
    'high_limit', 'low_limit', 'paused', 'factor',
]
RAW_FETCH_FIELDS = [
    'open', 'high', 'low', 'close', 'volume', 'money',
    'high_limit', 'low_limit', 'paused',
]

CORE_INDEXES = [
    '000300.XSHG',  # 沪深300
    '000905.XSHG',  # 中证500
    '000852.XSHG',  # 中证1000
    '000016.XSHG',  # 上证50
    '000001.XSHG',  # 上证综指
    '000906.XSHG',  # 中证800
    '000985.XSHG',  # 中证全指 (ERP 全市场口径)
    '000922.XSHG',  # 中证红利指数 (2018年前红利基准)
    '000832.XSHG',  # 中证转债指数 (2020年前转债ETF未上市时的权威代理基准)
    '399006.XSHE',  # 创业板指
    '399673.XSHE',  # 创业板50
    '000688.XSHG',  # 科创50
]

MEMBER_TRACKED_INDEXES = [
    '000300.XSHG',
    '000905.XSHG',
    '000852.XSHG',
    '000922.XSHG',
    '399006.XSHE',
]

# 7-Quadrant Panoramic Allocation ETF Universe (covers V2.19 base + Phase 2-1 + pre-2018 veterans)
PANORAMIC_ETF_UNIVERSE: Dict[str, List[str]] = {
    'A股宽基核心': [
        '510300.XSHG',  # 沪深300ETF华泰柏瑞 (2012上市)
        '159919.XSHE',  # 沪深300ETF嘉实 (2012上市)
        '510050.XSHG',  # 上证50ETF (2005上市)
        '510500.XSHG',  # 中证500ETF (2013上市)
        '512100.XSHG',  # 中证1000ETF (2016上市)
        '159915.XSHE',  # 创业板ETF (2011上市)
        '159949.XSHE',  # 创业板50ETF (2016上市)
        '588000.XSHG',  # 科创50ETF (2020上市)
        '563300.XSHG',  # 中证2000ETF (2023上市)
        '512050.XSHG',  # 中证A500ETF
    ],
    '红利·价值·低波': [
        '510880.XSHG',  # 红利ETF华泰柏瑞 (2006上市，2018回测核心老牌红利!)
        '515080.XSHG',  # 中证红利ETF招商 (2019-12上市)
        '512890.XSHG',  # 红利低波ETF (2018-12上市)
        '561580.XSHG',  # 央企红利ETF
        '513530.XSHG',  # 港股通红利ETF
        '512800.XSHG',  # 银行ETF (2017上市)
        '159928.XSHE',  # 消费ETF (2013上市)
    ],
    '科技·成长·行业卫星': [
        '512480.XSHG',  # 半导体ETF (2019上市)
        '159995.XSHE',  # 芯片ETF (2020上市)
        '515880.XSHG',  # 通信ETF (2019上市)
        '562500.XSHG',  # 机器人ETF
        '159992.XSHE',  # 创新药ETF (2020上市)
        '512010.XSHG',  # 医药ETF (2013上市，2018回测医药老牌代表)
        '512170.XSHG',  # 医疗ETF (2019上市)
        '512660.XSHG',  # 军工ETF (2016上市)
        '515790.XSHG',  # 光伏ETF
        '515030.XSHG',  # 新能源车ETF
        '512400.XSHG',  # 有色金属ETF (2017上市)
        '515220.XSHG',  # 煤炭ETF (2020上市)
        '159611.XSHE',  # 电力ETF
        '512880.XSHG',  # 证券ETF (2016上市)
        '512980.XSHG',  # 传媒ETF (2018-01上市)
        '512690.XSHG',  # 酒ETF (2019上市)
        '512200.XSHG',  # 房地产ETF (2017上市)
    ],
    '国债·政金债·信用·转债': [
        '511010.XSHG',  # 国债ETF 5年期 (2013上市，2018利率债核心!)
        '511260.XSHG',  # 十年国债ETF (2017-08上市，2018长久期利率债核心!)
        '511090.XSHG',  # 30年国债ETF (2023上市)
        '511520.XSHG',  # 政金债券ETF
        '511220.XSHG',  # 城投债ETF (2014上市，2018信用债核心!)
        '511360.XSHG',  # 短融ETF (2020上市)
        '511380.XSHG',  # 可转债ETF博时 (2020-04上市)
        '511180.XSHG',  # 上证转债ETF海富通 (2020-08上市)
    ],
    '黄金·抗通胀商品': [
        '518880.XSHG',  # 黄金ETF华安 (2013上市，2018黄金核心!)
        '159934.XSHE',  # 黄金ETF易方达 (2013上市)
        '518800.XSHG',  # 黄金基金ETF国泰 (2013上市)
        '159985.XSHE',  # 豆粕ETF (2019-12上市)
        '159980.XSHE',  # 有色期货ETF (2019-12上市)
        '159981.XSHE',  # 能源化工ETF (2020-01上市)
    ],
    '海外与港股QDII': [
        '513100.XSHG',  # 纳指ETF国泰 (2013上市，2018美股科技核心!)
        '159941.XSHE',  # 纳指ETF广发 (2015上市)
        '513500.XSHG',  # 标普500ETF博时 (2014上市，2018美股宽基核心!)
        '159920.XSHE',  # 恒生ETF华夏 (2012上市，2018港股核心!)
        '513050.XSHG',  # 中概互联ETF易方达 (2017-01上市，2018港美科技核心!)
        '513180.XSHG',  # 恒生科技指数ETF (2021上市)
        '513520.XSHG',  # 日经225ETF (2019-06上市)
        '513030.XSHG',  # 德国DAX ETF (2014上市，2018欧股核心!)
        '513080.XSHG',  # 法国CAC40 ETF (2020上市)
    ],
    '货币·现金管理': [
        '511880.XSHG',  # 银华日利 (2013上市)
        '511990.XSHG',  # 华宝添益 (2013上市)
    ],
}

ALL_PANORAMIC_ETFS: List[str] = list(
    dict.fromkeys(c for codes in PANORAMIC_ETF_UNIVERSE.values() for c in codes)
)


def _resolve_jq_api(name: str, api_overrides: Optional[Dict[str, Any]] = None):
    if api_overrides and name in api_overrides:
        return api_overrides[name]
    if name in globals():
        return globals()[name]
    if hasattr(builtins, name):
        return getattr(builtins, name)
    for mod_name in ('jqdata', 'jqresearch.api', 'kuanke.user_space_api', 'jqdatasdk'):
        try:
            mod = __import__(mod_name, fromlist=[name])
            if hasattr(mod, name):
                return getattr(mod, name)
        except Exception:
            pass
    raise ImportError(f'Cannot resolve JoinQuant API: {name}')


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def atomic_save_csv_gz(df: pd.DataFrame, out_dir: str, filename: str) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(dir=out_dir, suffix='.tmp.gz')
    os.close(fd)
    target = os.path.join(out_dir, filename)
    try:
        df.to_csv(temp_path, index=False, compression='gzip')
        os.replace(temp_path, target)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    return {
        'rows': int(len(df)),
        'sha256': sha256_file(target),
        'size_bytes': int(os.stat(target).st_size),
    }


def resolve_latest_trade_day(end_date: Optional[str] = None, api: Optional[Dict[str, Any]] = None) -> str:
    """Resolve the latest completed trading day dynamically so exports never lag behind."""
    if end_date:
        return str(end_date)[:10]
    get_trade_days = _resolve_jq_api('get_trade_days', api)
    now_cst = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)
    # Before 16:00 CST on a trading day, daily close/NAV/fundamentals may still be settling; use yesterday
    cutoff = now_cst.date() if now_cst.hour >= 16 else (now_cst.date() - dt.timedelta(days=1))
    days = get_trade_days(start_date='2014-01-01', end_date=cutoff)
    if len(days) == 0:
        raise RuntimeError('No trading days returned by get_trade_days')
    return pd.Timestamp(days[-1]).strftime('%Y-%m-%d')


def _fetch_merged_ohlcv_with_true_factor(
    codes: Sequence[str],
    start_date: str,
    end_date: str,
    lifetimes: Dict[str, Tuple[str, str]],
    is_index_set: set,
    api: Optional[Dict[str, Any]] = None,
) -> pd.DataFrame:
    """Fetch unadjusted OHLCV (with high & low) and merge true fq='pre' factor in one clean pass."""
    get_price = _resolve_jq_api('get_price', api)
    raw = get_price(
        list(codes),
        start_date=start_date,
        end_date=end_date,
        frequency='daily',
        fields=RAW_FETCH_FIELDS,
        skip_paused=False,
        fq=None,
        panel=False,
    )
    if raw is None or raw.empty:
        return pd.DataFrame(columns=['time', 'code'] + FULL_PRICE_FIELDS)
    if 'code' not in raw.columns:
        raw['code'] = codes[0]
    if 'time' not in raw.columns:
        raw = raw.reset_index().rename(columns={'index': 'time'})
    raw['time'] = pd.to_datetime(raw['time']).dt.strftime('%Y-%m-%d')

    starts = {c: lifetimes[c][0] for c in codes if c in lifetimes}
    ends = {c: lifetimes[c][1] for c in codes if c in lifetimes}
    if starts:
        mask = (raw['time'] >= raw['code'].map(starts).fillna('1990-01-01')) & (
            raw['time'] <= raw['code'].map(ends).fillna('2200-01-01')
        )
        raw = raw.loc[mask].copy()
    raw = raw.dropna(subset=['close', 'open'], how='all')
    if raw.empty:
        return pd.DataFrame(columns=['time', 'code'] + FULL_PRICE_FIELDS)

    non_index_codes = [c for c in codes if c not in is_index_set]
    raw['factor'] = np.float32(1.0)
    if non_index_codes:
        fac = get_price(
            non_index_codes,
            start_date=start_date,
            end_date=end_date,
            frequency='daily',
            fields=['factor'],
            skip_paused=False,
            fq='pre',
            panel=False,
        )
        if fac is not None and not fac.empty:
            if 'code' not in fac.columns:
                fac['code'] = non_index_codes[0]
            if 'time' not in fac.columns:
                fac = fac.reset_index().rename(columns={'index': 'time'})
            fac['time'] = pd.to_datetime(fac['time']).dt.strftime('%Y-%m-%d')
            fac = fac[['time', 'code', 'factor']].dropna(subset=['factor'])
            fac = fac.drop_duplicates(['time', 'code'], keep='last')
            bad = ~(np.isfinite(fac['factor']) & (fac['factor'] > 0))
            if bad.any():
                raise ValueError(f'Non-positive or non-finite factor detected in { int(bad.sum()) } rows')
            raw = raw.drop(columns=['factor']).merge(fac, on=['time', 'code'], how='left')
            # Indices legitimately have factor=1.0; non-index rows require positive finite factor
            is_idx_mask = raw['code'].isin(is_index_set)
            raw.loc[is_idx_mask, 'factor'] = raw.loc[is_idx_mask, 'factor'].fillna(1.0)
            missing_non_idx = (~is_idx_mask) & (~np.isfinite(raw['factor']) | (raw['factor'] <= 0))
            if missing_non_idx.any():
                raise ValueError(f'Missing real factor for {int(missing_non_idx.sum())} non-index rows')

    out = raw[['time', 'code'] + FULL_PRICE_FIELDS].copy()
    for col in FULL_PRICE_FIELDS:
        out[col] = out[col].astype('float32')
    if not (np.isfinite(out['factor']) & (out['factor'] > 0)).all():
        raise ValueError('float32 factor precision check failed')
    return out.sort_values(['time', 'code']).reset_index(drop=True)


def compress_membership_snapshots_to_intervals(
    snapshots: Iterable[Tuple[str, Sequence[str]]],
    index_code: str,
) -> pd.DataFrame:
    """Compress ordered (date_str, member_codes) snapshots into (index_code, code, in_date, out_date) intervals."""
    open_since: Dict[str, str] = {}
    last_seen: Dict[str, str] = {}
    intervals: List[Tuple[str, str, str, str]] = []
    prev_set: set = set()

    for d_str, codes in snapshots:
        cur_set = set(str(c) for c in codes)
        # Newly entered
        for c in cur_set - prev_set:
            open_since[c] = d_str
        # Exited before d_str -> close at last_seen[c]
        for c in prev_set - cur_set:
            intervals.append((index_code, c, open_since.pop(c), last_seen[c]))
        for c in cur_set:
            last_seen[c] = d_str
        prev_set = cur_set

    # Still active at final snapshot -> open-ended ('2200-01-01') so future daily queries hold latest members
    for c in sorted(open_since):
        intervals.append((index_code, c, open_since[c], '2200-01-01'))

    return pd.DataFrame(intervals, columns=['index_code', 'code', 'in_date', 'out_date'])


def export_batch_a_allocation(
    out_dir: str = DEFAULT_OUT_DIR,
    start_alloc: str = START_ALLOC_LONG,
    start_stock_meta: str = START_STOCK_WARMUP,
    end_date: Optional[str] = None,
    force: bool = False,
    api: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Export Batch A (~5 min): Calendar, Securities, Panoramic ETFs+Indices (10 cols + NAV), Constituents, SW_L1, ST, Macro."""
    os.makedirs(out_dir, exist_ok=True)
    end_dt = resolve_latest_trade_day(end_date, api)
    get_trade_days = _resolve_jq_api('get_trade_days', api)
    get_all_securities = _resolve_jq_api('get_all_securities', api)
    get_security_info = _resolve_jq_api('get_security_info', api)
    get_extras = _resolve_jq_api('get_extras', api)
    get_index_stocks = _resolve_jq_api('get_index_stocks', api)

    summary: Dict[str, Any] = {'end_date': end_dt, 'files': {}}

    # 1. trade_days.csv.gz
    td_name = 'trade_days.csv.gz'
    days_all = [pd.Timestamp(d).strftime('%Y-%m-%d') for d in get_trade_days(start_date=start_alloc, end_date=end_dt)]
    summary['files'][td_name] = atomic_save_csv_gz(pd.DataFrame({'date': days_all}), out_dir, td_name)
    print(f'[Batch A] {td_name}: {len(days_all)} days ({days_all[0]} -> {days_all[-1]})')

    # 2. securities.csv.gz
    sec_name = 'securities.csv.gz'
    sec_parts = []
    for stype in ('stock', 'etf', 'index', 'fund'):
        sdf = get_all_securities([stype])
        sdf = sdf.copy()
        sdf['type'] = stype
        sec_parts.append(sdf.reset_index().rename(columns={'index': 'code'}))
    sec_df = pd.concat(sec_parts, ignore_index=True)
    summary['files'][sec_name] = atomic_save_csv_gz(sec_df, out_dir, sec_name)
    print(f'[Batch A] {sec_name}: {len(sec_df)} rows')

    # 3. Panoramic ETFs + Core Indices (with high/low + merged real factor)
    px_etf_name = 'px_index_etf.csv.gz'
    if force or not os.path.isfile(os.path.join(out_dir, px_etf_name)):
        target_codes = list(dict.fromkeys(CORE_INDEXES + ALL_PANORAMIC_ETFS))
        valid_codes = []
        lifetimes: Dict[str, Tuple[str, str]] = {}
        is_index_set = set(CORE_INDEXES)
        for code in target_codes:
            info = get_security_info(code)
            if info is None:
                print(f'  [SKIP] Unknown code in JoinQuant: {code}')
                continue
            s_d, e_d = str(info.start_date)[:10], str(info.end_date)[:10]
            if s_d > end_dt or e_d < start_alloc:
                continue
            valid_codes.append(code)
            lifetimes[code] = (s_d, e_d)
            if getattr(info, 'type', '') == 'index':
                is_index_set.add(code)

        px_etf_df = _fetch_merged_ohlcv_with_true_factor(
            valid_codes, start_alloc, end_dt, lifetimes, is_index_set, api=api
        )
        summary['files'][px_etf_name] = atomic_save_csv_gz(px_etf_df, out_dir, px_etf_name)
        print(f'[Batch A] {px_etf_name}: {len(px_etf_df)} rows across {px_etf_df["code"].nunique()} instruments')

        # 4. ETF unit_nav / acc_nav / secondary-market premium_rate_pct
        nav_name = 'etf_nav_daily.csv.gz'
        etf_only = [c for c in valid_codes if c not in is_index_set]
        if etf_only:
            try:
                unav = get_extras('unit_net_value', etf_only, start_date=start_alloc, end_date=end_dt, df=True)
                anav = get_extras('acc_net_value', etf_only, start_date=start_alloc, end_date=end_dt, df=True)
                u_s = unav.stack().rename('unit_nav')
                a_s = anav.stack().rename('acc_nav')
                nav_df = pd.concat([u_s, a_s], axis=1).reset_index()
                nav_df.columns = ['time', 'code', 'unit_nav', 'acc_nav']
                nav_df['time'] = pd.to_datetime(nav_df['time']).dt.strftime('%Y-%m-%d')
                close_lookup = px_etf_df[['time', 'code', 'close']]
                nav_df = nav_df.merge(close_lookup, on=['time', 'code'], how='inner')
                valid_u = np.isfinite(nav_df['unit_nav']) & (nav_df['unit_nav'] > 0)
                nav_df['premium_rate_pct'] = np.where(
                    valid_u, (nav_df['close'] / nav_df['unit_nav'] - 1.0) * 100.0, np.nan
                ).astype('float32')
                nav_df['unit_nav'] = nav_df['unit_nav'].astype('float32')
                nav_df['acc_nav'] = nav_df['acc_nav'].astype('float32')
                nav_df = nav_df[['time', 'code', 'unit_nav', 'acc_nav', 'premium_rate_pct']].sort_values(['time', 'code'])
                summary['files'][nav_name] = atomic_save_csv_gz(nav_df, out_dir, nav_name)
                print(f'[Batch A] {nav_name}: {len(nav_df)} rows')
            except Exception as exc:
                print(f'[WARN] etf_nav_daily skipped: {exc}')

    # 5. Multi-Index Historical Constituents (monthly + end_dt interval compression)
    idx_int_name = 'index_members_intervals.csv.gz'
    if force or not os.path.isfile(os.path.join(out_dir, idx_int_name)):
        days_17 = [d for d in days_all if d >= start_stock_meta]
        # Sample first trading day of every month + final trading day (captures semi-annual & ad-hoc index rebalances)
        sample_days = []
        seen_ym = set()
        for d in days_17:
            ym = d[:7]
            if ym not in seen_ym:
                seen_ym.add(ym)
                sample_days.append(d)
        if days_17 and sample_days[-1] != days_17[-1]:
            sample_days.append(days_17[-1])

        int_frames = []
        for idx_code in MEMBER_TRACKED_INDEXES:
            snaps = []
            for d in sample_days:
                try:
                    members = get_index_stocks(idx_code, date=d)
                    if members:
                        snaps.append((d, members))
                except Exception:
                    pass
            if snaps:
                int_frames.append(compress_membership_snapshots_to_intervals(snaps, idx_code))
        if int_frames:
            all_int_df = pd.concat(int_frames, ignore_index=True)
            summary['files'][idx_int_name] = atomic_save_csv_gz(all_int_df, out_dir, idx_int_name)
            print(f'[Batch A] {idx_int_name}: {len(all_int_df)} compressed intervals across {len(int_frames)} indices')

    # 6. Historical Shenwan L1 Industry Mapping (quarterly snapshots compressed to intervals)
    ind_name = 'industry_sw_l1.csv.gz'
    stocks_list = sec_df[sec_df['type'] == 'stock']['code'].unique().tolist()
    if (force or not os.path.isfile(os.path.join(out_dir, ind_name))) and stocks_list:
        try:
            get_industry = _resolve_jq_api('get_industry', api)
            days_17 = [d for d in days_all if d >= start_stock_meta]
            q_days = []
            seen_yq = set()
            for d in days_17:
                yq = (d[:4], (int(d[5:7]) - 1) // 3)
                if yq not in seen_yq:
                    seen_yq.add(yq)
                    q_days.append(d)
            if days_17 and q_days[-1] != days_17[-1]:
                q_days.append(days_17[-1])

            open_ind: Dict[str, Tuple[str, str, str]] = {}  # code -> (ind_code, ind_name, in_date)
            last_seen_d: Dict[str, str] = {}
            ind_rows: List[Tuple[str, str, str, str, str]] = []
            for d in q_days:
                res = get_industry(stocks_list, date=d)
                for c, mapping in res.items():
                    sw = mapping.get('sw_l1') if isinstance(mapping, dict) else None
                    if not sw:
                        continue
                    ic = str(sw.get('industry_code', ''))
                    inm = str(sw.get('industry_name', ''))
                    if not ic:
                        continue
                    prev = open_ind.get(c)
                    if prev is None:
                        open_ind[c] = (ic, inm, d)
                    elif prev[0] != ic:
                        ind_rows.append((c, prev[0], prev[1], prev[2], last_seen_d.get(c, d)))
                        open_ind[c] = (ic, inm, d)
                    last_seen_d[c] = d
            for c, (ic, inm, s_d) in sorted(open_ind.items()):
                ind_rows.append((c, ic, inm, s_d, '2200-01-01'))
            ind_df = pd.DataFrame(ind_rows, columns=['code', 'industry_code', 'industry_name', 'in_date', 'out_date'])
            summary['files'][ind_name] = atomic_save_csv_gz(ind_df, out_dir, ind_name)
            print(f'[Batch A] {ind_name}: {len(ind_df)} intervals')
        except Exception as exc:
            print(f'[WARN] industry_sw_l1 skipped: {exc}')

    # 7. Historical ST flag (2017 ~ Latest)
    st_name = 'is_st.csv.gz'
    if (force or not os.path.isfile(os.path.join(out_dir, st_name))) and stocks_list:
        st_parts = []
        for i in range(0, len(stocks_list), 500):
            w = get_extras('is_st', stocks_list[i:i + 500], start_date=start_stock_meta, end_date=end_dt, df=True)
            s = w.stack()
            s = s[s == True]  # noqa: E712
            if not s.empty:
                st_parts.append(
                    pd.DataFrame({
                        'day': pd.to_datetime(s.index.get_level_values(0)).strftime('%Y-%m-%d'),
                        'code': s.index.get_level_values(1),
                    })
                )
        st_df = pd.concat(st_parts, ignore_index=True) if st_parts else pd.DataFrame(columns=['day', 'code'])
        summary['files'][st_name] = atomic_save_csv_gz(st_df, out_dir, st_name)
        print(f'[Batch A] {st_name}: {len(st_df)} sparse ST (day, code) pairs')

    # 8. Macro & Conbond Median (2014 ~ Latest)
    _export_macro_and_conbond(out_dir, start_alloc, end_dt, days_all, summary['files'], force=force, api=api)
    return summary


def _export_macro_and_conbond(
    out_dir: str,
    start_date: str,
    end_date: str,
    days_all: List[str],
    files_manifest: Dict[str, Any],
    force: bool = False,
    api: Optional[Dict[str, Any]] = None,
):
    query = _resolve_jq_api('query', api)

    # SHIBOR 1W
    shibor_name = 'shibor_1w.csv.gz'
    if force or not os.path.isfile(os.path.join(out_dir, shibor_name)):
        try:
            macro = _resolve_jq_api('macro', api)
            q = query(macro.MAC_LEND_RATE).filter(
                macro.MAC_LEND_RATE.day >= start_date,
                macro.MAC_LEND_RATE.day <= end_date,
                macro.MAC_LEND_RATE.market_id == 5,
                macro.MAC_LEND_RATE.term_id == 7,
            )
            sdf = macro.run_query(q)
            files_manifest[shibor_name] = atomic_save_csv_gz(sdf, out_dir, shibor_name)
            print(f'[Batch A] {shibor_name}: {len(sdf)} rows')
        except Exception as exc:
            print(f'[WARN] shibor_1w skipped: {exc}')

    # Margin Total
    margin_name = 'margin_total.csv.gz'
    if force or not os.path.isfile(os.path.join(out_dir, margin_name)):
        try:
            finance = _resolve_jq_api('finance', api)
            m_parts = []
            first_ms = pd.Timestamp(start_date).replace(day=1)
            for m0 in pd.date_range(first_ms, end_date, freq='MS'):
                d0 = max(m0, pd.Timestamp(start_date))
                d1 = min(m0 + pd.offsets.MonthEnd(0), pd.Timestamp(end_date))
                q = query(finance.STK_MT_TOTAL).filter(
                    finance.STK_MT_TOTAL.date >= d0.date(),
                    finance.STK_MT_TOTAL.date <= d1.date(),
                )
                part = finance.run_query(q)
                if part is not None and not part.empty:
                    m_parts.append(part)
            mdf = pd.concat(m_parts, ignore_index=True) if m_parts else pd.DataFrame(columns=['date', 'sec_value'])
            files_manifest[margin_name] = atomic_save_csv_gz(mdf, out_dir, margin_name)
            print(f'[Batch A] {margin_name}: {len(mdf)} rows')
        except Exception as exc:
            print(f'[WARN] margin_total skipped: {exc}')

    # Conbond Daily Median
    cb_name = 'conbond_daily_median.csv.gz'
    if force or not os.path.isfile(os.path.join(out_dir, cb_name)):
        try:
            bond = _resolve_jq_api('bond', api)
            cb_rows = []
            for d in days_all:
                prem = price = None
                n = 0
                c = bond.run_query(query(bond.CONBOND_DAILY_CONVERT).filter(bond.CONBOND_DAILY_CONVERT.date == d))
                if c is not None and len(c):
                    col = 'convert_premium_rate' if 'convert_premium_rate' in c.columns else 'premium_rate'
                    prem, n = float(c[col].median()), int(len(c))
                p = bond.run_query(query(bond.CONBOND_DAILY_PRICE).filter(bond.CONBOND_DAILY_PRICE.date == d))
                if p is not None and len(p):
                    col = [x for x in ('close', 'price', 'last_price') if x in p.columns][0]
                    price = float(p[col].median())
                cb_rows.append((d, prem, price, n))
            cb_df = pd.DataFrame(cb_rows, columns=['date', 'premium_median', 'price_median', 'n'])
            files_manifest[cb_name] = atomic_save_csv_gz(cb_df, out_dir, cb_name)
            print(f'[Batch A] {cb_name}: {len(cb_df)} rows')
        except Exception as exc:
            print(f'[WARN] conbond_daily_median skipped: {exc}')

    # China 10Y Bond Yield / Macro ERP Anchor (if present in JoinQuant macro)
    erp_name = 'macro_erp_valuation.csv.gz'
    if force or not os.path.isfile(os.path.join(out_dir, erp_name)):
        try:
            macro = _resolve_jq_api('macro', api)
            if hasattr(macro, 'MAC_BOND_YIELD_CURVE'):
                tbl = macro.MAC_BOND_YIELD_CURVE
                q = query(tbl.day, tbl.yield_10y).filter(tbl.day >= start_date, tbl.day <= end_date)
                bdf = macro.run_query(q)
                if bdf is not None and not bdf.empty:
                    bdf = bdf.rename(columns={'day': 'date', 'yield_10y': 'cn10y_yield_pct'})
                    bdf['date'] = pd.to_datetime(bdf['date']).dt.strftime('%Y-%m-%d')
                    bdf = bdf.drop_duplicates('date', keep='last').sort_values('date')
                    files_manifest[erp_name] = atomic_save_csv_gz(bdf, out_dir, erp_name)
                    print(f'[Batch A] {erp_name}: {len(bdf)} rows')
        except Exception as exc:
            print(f'[WARN] macro_erp_valuation skipped (can be synced locally via sync_daily.py): {exc}')


def export_batch_b_stocks(
    out_dir: str = DEFAULT_OUT_DIR,
    years: Optional[Sequence[int]] = None,
    end_date: Optional[str] = None,
    chunk_size: int = 200,
    force_current_year: bool = True,
    api: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Export Batch B: Full A-share daily OHLCV (with high & low) + merged true factor for 2017..Latest."""
    os.makedirs(out_dir, exist_ok=True)
    end_dt = resolve_latest_trade_day(end_date, api)
    end_year = int(end_dt[:4])
    target_years = list(years) if years is not None else list(range(2017, end_year + 1))

    sec_path = os.path.join(out_dir, 'securities.csv.gz')
    if os.path.isfile(sec_path):
        sec_df = pd.read_csv(sec_path)
        sec_stocks = sec_df[sec_df['type'] == 'stock'].copy()
    else:
        get_all_securities = _resolve_jq_api('get_all_securities', api)
        sec_stocks = get_all_securities(['stock']).reset_index().rename(columns={'index': 'code'})

    sec_stocks['start_str'] = sec_stocks['start_date'].astype(str).str.slice(0, 10)
    sec_stocks['end_str'] = sec_stocks['end_date'].astype(str).str.slice(0, 10)
    lifetimes = {
        str(r['code']): (str(r['start_str']), str(r['end_str']))
        for _, r in sec_stocks.iterrows()
    }

    written: Dict[str, Any] = {}
    for yr in target_years:
        fname = f'px_stock_{yr}.csv.gz'
        fpath = os.path.join(out_dir, fname)
        if os.path.isfile(fpath) and not (force_current_year and yr == end_year):
            print(f'[Batch B] skip existing {fname}')
            continue
        y_start = f'{yr}-01-01'
        y_end = min(f'{yr}-12-31', end_dt)
        if y_start > y_end:
            continue
        active_codes = [
            c for c, (s_d, e_d) in lifetimes.items() if s_d <= y_end and e_d >= y_start
        ]
        t0 = time.time()
        parts = []
        for i in range(0, len(active_codes), chunk_size):
            batch = active_codes[i:i + chunk_size]
            df_chunk = _fetch_merged_ohlcv_with_true_factor(
                batch, y_start, y_end, lifetimes, is_index_set=set(), api=api
            )
            if not df_chunk.empty:
                parts.append(df_chunk)
        year_df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=['time', 'code'] + FULL_PRICE_FIELDS)
        written[fname] = atomic_save_csv_gz(year_df, out_dir, fname)
        print(f'[Batch B] {fname}: {len(year_df)} rows ({len(active_codes)} active stocks) in {time.time() - t0:.1f}s')
    return written


def _precompute_trailing_dividend_per_share(
    start_year: int,
    end_date: str,
    api: Optional[Dict[str, Any]] = None,
) -> pd.DataFrame:
    """Fetch STK_XR_XD cash dividend implementation events once so daily TTM dividend_ratio needs zero extra API calls."""
    try:
        finance = _resolve_jq_api('finance', api)
        query = _resolve_jq_api('query', api)
        tbl = finance.STK_XR_XD
        parts = []
        for yr in range(start_year - 1, int(end_date[:4]) + 1):
            q = query(
                tbl.code,
                tbl.a_xr_date,
                tbl.bonus_ratio_rmb,
            ).filter(
                tbl.a_xr_date >= f'{yr}-01-01',
                tbl.a_xr_date <= min(f'{yr}-12-31', end_date),
                tbl.bonus_ratio_rmb > 0,
            )
            df = finance.run_query(q)
            if df is not None and not df.empty:
                parts.append(df)
        if not parts:
            return pd.DataFrame(columns=['code', 'xr_date', 'div_per_share'])
        all_div = pd.concat(parts, ignore_index=True)
        all_div['xr_date'] = pd.to_datetime(all_div['a_xr_date']).dt.strftime('%Y-%m-%d')
        # JoinQuant bonus_ratio_rmb is cash dividend (RMB) per 10 shares -> divide by 10 for per-share dividend
        all_div['div_per_share'] = all_div['bonus_ratio_rmb'].astype(float) / 10.0
        return all_div[['code', 'xr_date', 'div_per_share']].dropna()
    except Exception as exc:
        print(f'[WARN] STK_XR_XD dividend precompute unavailable ({exc}); dividend_ratio will be NaN')
        return pd.DataFrame(columns=['code', 'xr_date', 'div_per_share'])


def export_batch_c_fundamentals(
    out_dir: str = DEFAULT_OUT_DIR,
    years: Optional[Sequence[int]] = None,
    end_date: Optional[str] = None,
    force_current_year: bool = True,
    api: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Export Batch C: PIT Daily Fundamentals (2017..Latest) with Dividend/Cashflow/Growth/Leverage columns."""
    os.makedirs(out_dir, exist_ok=True)
    end_dt = resolve_latest_trade_day(end_date, api)
    end_year = int(end_dt[:4])
    target_years = list(years) if years is not None else list(range(2017, end_year + 1))

    get_trade_days = _resolve_jq_api('get_trade_days', api)
    get_fundamentals = _resolve_jq_api('get_fundamentals', api)
    query = _resolve_jq_api('query', api)
    valuation = _resolve_jq_api('valuation', api)
    indicator = _resolve_jq_api('indicator', api)
    balance = _resolve_jq_api('balance', api)

    div_events = _precompute_trailing_dividend_per_share(min(target_years), end_dt, api=api)

    def _build_fund_query():
        cols = [
            valuation.code,
            valuation.market_cap,
            valuation.circulating_market_cap,
            valuation.pe_ratio,
            valuation.pb_ratio,
            valuation.ps_ratio,
            valuation.pcf_ratio,
            valuation.turnover_ratio,
            valuation.capitalization,  # Total shares (10k shares) for TTM dividend yield computation
            indicator.roe,
            indicator.roa,
            indicator.gross_profit_margin,
            indicator.net_profit_margin,
            indicator.inc_revenue_year_on_year,
            indicator.inc_net_profit_year_on_year,
            indicator.inc_net_profit_to_shareholders_year_on_year,
            indicator.ocf_to_revenue,
            balance.total_liability,
            balance.total_assets,
        ]
        return query(*cols)

    written: Dict[str, Any] = {}
    for yr in target_years:
        fname = f'fund_{yr}.csv.gz'
        fpath = os.path.join(out_dir, fname)
        if os.path.isfile(fpath) and not (force_current_year and yr == end_year):
            print(f'[Batch C] skip existing {fname}')
            continue
        y_start = f'{yr}-01-01'
        y_end = min(f'{yr}-12-31', end_dt)
        if y_start > y_end:
            continue
        tdays = [pd.Timestamp(d).strftime('%Y-%m-%d') for d in get_trade_days(start_date=y_start, end_date=y_end)]
        t0 = time.time()
        parts = []
        for d_str in tdays:
            df = get_fundamentals(_build_fund_query(), date=d_str)
            if df is None or df.empty:
                continue
            df = df.copy()
            df['day'] = d_str
            # Debt-to-assets ratio (%)
            if 'total_liability' in df.columns and 'total_assets' in df.columns:
                ta = df['total_assets'].astype(float)
                tl = df['total_liability'].astype(float)
                df['debt_to_assets'] = np.where(ta > 0, (tl / ta) * 100.0, np.nan)
                df = df.drop(columns=['total_liability', 'total_assets'])

            # Trailing 12-month cash dividend yield (%) = (TTM cash div per share * capitalization_10k / (market_cap_100m * 10000)) * 100
            if not div_events.empty and 'capitalization' in df.columns and 'market_cap' in df.columns:
                d_prev_yr = (pd.Timestamp(d_str) - pd.Timedelta(days=365)).strftime('%Y-%m-%d')
                sub_div = div_events[(div_events['xr_date'] > d_prev_yr) & (div_events['xr_date'] <= d_str)]
                if not sub_div.empty:
                    ttm_dps = sub_div.groupby('code')['div_per_share'].sum()
                    dps_s = df['code'].map(ttm_dps).fillna(0.0)
                    # capitalization is in 万股 (1e4 shares), market_cap is in 亿元 (1e8 RMB)
                    total_div_100m = dps_s * df['capitalization'].astype(float) / 10000.0
                    mc = df['market_cap'].astype(float)
                    df['dividend_ratio'] = np.where(mc > 0, (total_div_100m / mc) * 100.0, 0.0)
                else:
                    df['dividend_ratio'] = 0.0
            elif 'dividend_ratio' not in df.columns:
                df['dividend_ratio'] = np.nan

            if 'capitalization' in df.columns:
                df = df.drop(columns=['capitalization'])
            parts.append(df)

        year_df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        for col in year_df.columns:
            if col not in ('day', 'code') and year_df[col].dtype == 'float64':
                year_df[col] = year_df[col].astype('float32')
        written[fname] = atomic_save_csv_gz(year_df, out_dir, fname)
        print(f'[Batch C] {fname}: {len(year_df)} rows across {len(tdays)} days in {time.time() - t0:.1f}s')
    return written


def write_manifest_and_sums(out_dir: str = DEFAULT_OUT_DIR, split_over_mb: int = 20) -> Dict[str, Any]:
    """Generate SHA256SUMS.txt, warehouse_manifest.json, and split large .csv.gz files > split_over_mb for easy download."""
    files = sorted(
        p for p in glob.glob(os.path.join(out_dir, '*.csv.gz'))
        if '.part_' not in os.path.basename(p)
    )
    manifest: Dict[str, Any] = {
        'schema_version': 2,
        'generated_at': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'start_alloc': START_ALLOC_LONG,
        'start_stock_warmup': START_STOCK_WARMUP,
        'files': {},
    }
    sums_lines = []
    part_bytes = int(split_over_mb * 1024 * 1024)

    for path in files:
        name = os.path.basename(path)
        digest = sha256_file(path)
        size = int(os.stat(path).st_size)
        manifest['files'][name] = {'sha256': digest, 'size_bytes': size}
        sums_lines.append(f'{digest}  {name}')

        if split_over_mb > 0 and size > part_bytes:
            # Split into <name>.part_aa, .part_ab ... directly compatible with runner/prepare_data.py
            for old_p in glob.glob(path + '.part_*'):
                os.unlink(old_p)
            with open(path, 'rb') as src:
                idx = 0
                while True:
                    chunk = src.read(part_bytes)
                    if not chunk:
                        break
                    suffix = chr(ord('a') + idx // 26) + chr(ord('a') + idx % 26)
                    with open(f'{path}.part_{suffix}', 'wb') as dst:
                        dst.write(chunk)
                    idx += 1
            manifest['files'][name]['parts'] = idx

    with open(os.path.join(out_dir, 'SHA256SUMS.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(sums_lines) + '\n')
    m_path = os.path.join(out_dir, 'warehouse_manifest.json')
    with open(m_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f'[MANIFEST] Wrote {len(files)} entries to {m_path} and SHA256SUMS.txt')
    return manifest


if __name__ == '__main__':
    export_batch_a_allocation()
    export_batch_b_stocks()
    export_batch_c_fundamentals()
    write_manifest_and_sums()
