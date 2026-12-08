# -*- coding: utf-8 -*-
"""Run in JoinQuant research. Publish complete, validated factor overlays atomically.

Any failed block raises (nonzero CLI exit); no partial annual file is published.
Adjacent requests overlap across the year boundary to detect changed normalization.
"""
import hashlib
import json
import os
import tempfile
import datetime as dt

import numpy as np
import pandas as pd

OUT = 'jq_factor_export'
START_LONG = '2019-12-02'
START = '2022-01-01'
END = '2026-08-14'
ETFS = ['512100.XSHG','159915.XSHE','512480.XSHG','159995.XSHE',
        '515880.XSHG','562500.XSHG','159992.XSHE','512660.XSHG',
        '511380.XSHG','515080.XSHG','510300.XSHG']


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def validate_factors(frame):
    if frame.empty:
        raise ValueError('Empty factor export')
    if frame.duplicated(['time','code']).any():
        raise ValueError('Duplicate factor keys')
    if not (np.isfinite(frame['factor']) & (frame['factor'] > 0)).all():
        raise ValueError('Factor must be finite and positive')


def check_overlap(previous, current, tolerance=1e-5):
    common = previous.merge(current, on=['time','code'], suffixes=('_old','_new'))
    if common.empty:
        raise ValueError('No overlapping factor keys at year boundary')
    error = float((common['factor_new'] / common['factor_old'] - 1).abs().max())
    if not np.isfinite(error) or error > tolerance:
        raise ValueError(f'Factor normalization changed at year boundary: {error}')
    return {'rows':len(common), 'max_relative_error':error}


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


def export_blocks(codes, start, end, get_price, lifetimes=None, trade_days=None):
    if lifetimes:
        codes = [c for c in codes if lifetimes[c][0] <= end and lifetimes[c][1] >= start]
        starts = {c: lifetimes[c][0] for c in codes}
        ends = {c: lifetimes[c][1] for c in codes}
    parts = []
    for i in range(0, len(codes), 200):
        batch = codes[i:i+200]
        # Intentionally do not catch: a failed block must not publish an annual file.
        frame = get_price(batch, start_date=start, end_date=end, frequency='daily',
                          fields=['factor'], skip_paused=False, fq='pre', panel=False)
        if 'code' not in frame:
            if len(batch) != 1:
                raise ValueError('Missing code column in multi-security factor response')
            frame = frame.assign(code=batch[0])
        if 'time' not in frame:
            frame = frame.reset_index().rename(columns={'index':'time'})
        frame = frame[['time','code','factor']].copy()
        frame['time'] = pd.to_datetime(frame['time']).dt.strftime('%Y-%m-%d')
        if lifetimes and len(frame):
            # Before listing/after delisting NaNs are not missing active observations.
            mask = (frame['time'] >= frame['code'].map(starts)) & (frame['time'] <= frame['code'].map(ends))
            frame = frame[mask]
        if trade_days is not None and lifetimes:
            expected = {(day, code) for code in batch for day in trade_days
                        if start <= day <= end and lifetimes[code][0] <= day <= lifetimes[code][1]}
            actual = set(zip(frame['time'],frame['code']))
            if actual != expected:
                raise ValueError(f'Incomplete factor block {i}: missing={len(expected-actual)}, extra={len(actual-expected)}')
        if len(frame):
            validate_factors(frame)
            parts.append(frame)
    if not parts:
        raise ValueError('No active securities in requested factor interval')
    result = pd.concat(parts, ignore_index=True)
    validate_factors(result)
    return result


def publish(frame, directory, name):
    validate_factors(frame)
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
    return {'sha256':sha256_file(path),'rows':len(frame),'codes':int(frame['code'].nunique()),
            'start_date':frame['time'].min(),'end_date':frame['time'].max()}


def main():
    get_price = _resolve_jq_api('get_price')
    get_all_securities = _resolve_jq_api('get_all_securities')
    get_security_info = _resolve_jq_api('get_security_info')
    get_trade_days = _resolve_jq_api('get_trade_days')
    stocks = get_all_securities(['stock'])
    lifetimes = {code:(str(row.start_date)[:10],str(row.end_date)[:10]) for code,row in stocks.iterrows()}
    for code in ETFS:
        info = get_security_info(code)
        if info is None:
            raise ValueError(f'Unknown ETF {code}')
        lifetimes[code] = (str(info.start_date)[:10],str(info.end_date)[:10])
    calendar = [str(d)[:10] for d in get_trade_days(start_date=START_LONG,end_date=END)]
    manifest = {'version':1,'files':{},'overlap_checks':[]}
    frame = export_blocks(ETFS,START_LONG,END,get_price,lifetimes,calendar)
    etf_meta = publish(frame,OUT,'px_index_etf_factor.csv.gz')
    manifest['files']['px_index_etf_factor.csv.gz'] = etf_meta
    print(f"[OK] px_index_etf_factor.csv.gz rows={etf_meta['rows']} codes={etf_meta['codes']}")
    previous = None
    for year in range(2022,2027):
        start = f'{year}-01-01'
        request_start = start if previous is None else (dt.date(year,1,1)-dt.timedelta(days=14)).isoformat()
        end = min(f'{year}-12-31',END)
        frame = export_blocks(list(stocks.index),request_start,end,get_price,lifetimes,calendar)
        if previous is not None:
            manifest['overlap_checks'].append({'year':year, **check_overlap(previous,frame)})
        annual = frame[frame['time'] >= start].copy()
        name = f'px_factor_{year}.csv.gz'
        meta = publish(annual,OUT,name)
        manifest['files'][name] = meta
        print(f"[OK] {name} rows={meta['rows']} codes={meta['codes']}")
        previous = annual[annual['time'] >= (dt.date(year,12,31)-dt.timedelta(days=14)).isoformat()]
    path = os.path.join(OUT,'factor_manifest.json')
    with open(path+'.tmp','w',encoding='utf-8') as handle:
        json.dump(manifest,handle,ensure_ascii=False,indent=2)
    os.replace(path+'.tmp',path)
    print('All factor files validated and published:',path)


if __name__ == '__main__':
    main()
