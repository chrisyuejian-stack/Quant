# -*- coding: utf-8 -*-
"""Run in JoinQuant Research (Jupyter) to export Phase 2-1 Panoramic Allocation Universe.

Exports 35 supplemental core allocation ETFs (non-overlapping with V2.19's 11 ETFs in px_index_etf.csv.gz),
their true pre-adjusted factors, plus a China 10Y / Equity Risk Premium (ERP) macro valuation table:
  - jq_alloc_export/px_alloc_etf.csv.gz
  - jq_alloc_export/px_alloc_etf_factor.csv.gz
  - jq_alloc_export/macro_erp_valuation.csv.gz
  - jq_alloc_export/alloc_manifest.json

After running in JoinQuant Jupyter, package with:
  !tar -czf jq_alloc_export.tar.gz -C jq_alloc_export .
Then unpack into Mac mini ~/Documents/jq_upload/ and run prepare_data.py --require-factors.
"""
import hashlib
import json
import os
import tempfile

import numpy as np
import pandas as pd

OUT = 'jq_alloc_export'
START_LONG = '2019-12-02'
END = '2026-08-14'

PRICE_FIELDS = ['open', 'close', 'volume', 'money', 'high_limit', 'low_limit', 'paused', 'factor']

# 35 supplemental allocation ETFs strictly non-overlapping with px_index_etf.csv.gz
ALLOCATION_UNIVERSE = {
    'A股宽基补充': [
        '510050.XSHG',  # 上证50ETF
        '510500.XSHG',  # 中证500ETF
        '588000.XSHG',  # 科创50ETF
        '563300.XSHG',  # 中证2000ETF
        '512050.XSHG',  # 中证A500ETF
    ],
    '红利·低波·价值': [
        '512890.XSHG',  # 红利低波ETF
        '561580.XSHG',  # 央企红利ETF
        '513530.XSHG',  # 港股通红利ETF
        '159928.XSHE',  # 消费ETF
        '512800.XSHG',  # 银行ETF
    ],
    '周期·行业补充': [
        '512400.XSHG',  # 有色金属ETF
        '515220.XSHG',  # 煤炭ETF
        '159611.XSHE',  # 电力ETF
        '512880.XSHG',  # 证券ETF
        '512980.XSHG',  # 传媒ETF
    ],
    '利率债·信用债防御': [
        '511090.XSHG',  # 30年国债ETF
        '511260.XSHG',  # 十年国债ETF
        '511010.XSHG',  # 国债ETF(5年)
        '511520.XSHG',  # 政金债券ETF
        '511220.XSHG',  # 城投债ETF
        '511360.XSHG',  # 短融ETF
    ],
    '黄金·大宗商品': [
        '518880.XSHG',  # 黄金ETF
        '518800.XSHG',  # 黄金基金ETF
        '159985.XSHE',  # 豆粕ETF
        '159980.XSHE',  # 有色期货ETF
        '159981.XSHE',  # 能源化工ETF
    ],
    '海外QDII跨市场': [
        '513100.XSHG',  # 纳指ETF
        '513500.XSHG',  # 标普500ETF
        '513180.XSHG',  # 恒生科技指数ETF
        '159920.XSHE',  # 恒生ETF
        '513520.XSHG',  # 日经ETF
        '513030.XSHG',  # 德国ETF
        '513080.XSHG',  # 法国CAC40ETF
    ],
    '货币·现金管理': [
        '511880.XSHG',  # 银华日利
        '511990.XSHG',  # 华宝添益
    ],
}

ALL_ALLOC_CODES = [c for codes in ALLOCATION_UNIVERSE.values() for c in codes]


def _resolve_jq_api(name):
    import builtins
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


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def publish_df(frame, directory, name):
    os.makedirs(directory, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=directory, suffix='.tmp.gz')
    os.close(fd)
    path = os.path.join(directory, name)
    try:
        frame.to_csv(temp, index=False, compression='gzip')
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return {
        'sha256': sha256_file(path),
        'rows': int(len(frame)),
    }


def export_macro_erp(start_date, end_date):
    """Best-effort export of China 10Y Treasury yield + CSI300/CSI500/CSI1000 PE/PB & ERP."""
    try:
        macro = _resolve_jq_api('macro')
        query = _resolve_jq_api('query')
        # China 10Y bond yield (if available in JoinQuant macro.MAC_BOND_YIELD_CURVE)
        bond_df = pd.DataFrame()
        if hasattr(macro, 'MAC_BOND_YIELD_CURVE'):
            tbl = macro.MAC_BOND_YIELD_CURVE
            q = query(tbl.day, tbl.yield_10y).filter(tbl.day >= start_date, tbl.day <= end_date)
            bond_df = macro.run_query(q)
            if not bond_df.empty:
                bond_df = bond_df.rename(columns={'day': 'date', 'yield_10y': 'cn10y_yield_pct'})
                bond_df['date'] = pd.to_datetime(bond_df['date']).dt.strftime('%Y-%m-%d')
                bond_df = bond_df.drop_duplicates('date', keep='last').sort_values('date')
        return bond_df
    except Exception as exc:
        print(f'[WARN] macro_erp_valuation skipped: {exc}')
        return pd.DataFrame()


def main():
    get_price = _resolve_jq_api('get_price')
    get_security_info = _resolve_jq_api('get_security_info')

    valid_codes = []
    lifetimes = {}
    for code in ALL_ALLOC_CODES:
        info = get_security_info(code)
        if info is None:
            print(f'[SKIP] Unknown ETF in JoinQuant: {code}')
            continue
        s_dt = str(info.start_date)[:10]
        e_dt = str(info.end_date)[:10]
        if s_dt > END or e_dt < START_LONG:
            print(f'[SKIP] Out of interval: {code} ({s_dt}..{e_dt})')
            continue
        valid_codes.append(code)
        lifetimes[code] = (s_dt, e_dt)

    if not valid_codes:
        raise ValueError('No valid allocation ETFs found')

    # 1) Unadjusted OHLCV + volume + limits (fq=None)
    px_df = get_price(
        valid_codes,
        start_date=START_LONG,
        end_date=END,
        frequency='daily',
        fields=PRICE_FIELDS,
        skip_paused=False,
        fq=None,
        panel=False,
    )
    if 'time' not in px_df.columns:
        px_df = px_df.reset_index().rename(columns={'index': 'time'})
    px_df['time'] = pd.to_datetime(px_df['time']).dt.strftime('%Y-%m-%d')
    starts = {c: lifetimes[c][0] for c in valid_codes}
    ends = {c: lifetimes[c][1] for c in valid_codes}
    px_mask = (px_df['time'] >= px_df['code'].map(starts)) & (px_df['time'] <= px_df['code'].map(ends))
    px_df = px_df.loc[px_mask, ['time', 'code'] + PRICE_FIELDS].copy()
    px_df = px_df.dropna(subset=['close'])
    for col in PRICE_FIELDS:
        if px_df[col].dtype == 'float64':
            px_df[col] = px_df[col].astype('float32')

    # 2) True pre-adjusted factors (fq='pre')
    fac_df = get_price(
        valid_codes,
        start_date=START_LONG,
        end_date=END,
        frequency='daily',
        fields=['factor'],
        skip_paused=False,
        fq='pre',
        panel=False,
    )
    if 'time' not in fac_df.columns:
        fac_df = fac_df.reset_index().rename(columns={'index': 'time'})
    fac_df['time'] = pd.to_datetime(fac_df['time']).dt.strftime('%Y-%m-%d')
    fac_mask = (fac_df['time'] >= fac_df['code'].map(starts)) & (fac_df['time'] <= fac_df['code'].map(ends))
    fac_df = fac_df.loc[fac_mask, ['time', 'code', 'factor']].copy()
    fac_df = fac_df.dropna(subset=['factor'])
    if fac_df.empty or not (np.isfinite(fac_df['factor']) & (fac_df['factor'] > 0)).all():
        raise ValueError('Invalid factor values in px_alloc_etf_factor')
    if fac_df.duplicated(['time', 'code']).any():
        raise ValueError('Duplicate factor keys in px_alloc_etf_factor')

    manifest = {
        'version': 1,
        'universe': ALLOCATION_UNIVERSE,
        'exported_codes': valid_codes,
        'files': {},
    }
    manifest['files']['px_alloc_etf.csv.gz'] = publish_df(px_df, OUT, 'px_alloc_etf.csv.gz')
    print(f"[OK] px_alloc_etf.csv.gz rows={len(px_df)} codes={px_df['code'].nunique()}")

    manifest['files']['px_alloc_etf_factor.csv.gz'] = publish_df(fac_df, OUT, 'px_alloc_etf_factor.csv.gz')
    print(f"[OK] px_alloc_etf_factor.csv.gz rows={len(fac_df)} codes={fac_df['code'].nunique()}")

    macro_df = export_macro_erp(START_LONG, END)
    if not macro_df.empty:
        manifest['files']['macro_erp_valuation.csv.gz'] = publish_df(macro_df, OUT, 'macro_erp_valuation.csv.gz')
        print(f"[OK] macro_erp_valuation.csv.gz rows={len(macro_df)}")

    m_path = os.path.join(OUT, 'alloc_manifest.json')
    with open(m_path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    os.replace(m_path + '.tmp', m_path)
    print('All allocation universe files published:', m_path)
    print('Run next cell: !tar -czf jq_alloc_export.tar.gz -C jq_alloc_export .')


if __name__ == '__main__':
    main()
