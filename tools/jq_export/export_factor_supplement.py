# -*- coding: utf-8 -*-
"""
聚宽研究环境补充导出脚本：只导出真实历史复权因子（fq='pre' 下的 factor 列）。
原因：原 export_research_data.py 使用 fq=None 导出的 factor 列全为 1.0，无法还原历史分红与除权。
用法：在聚宽研究环境（Jupyter）运行本脚本，将生成的 px_index_etf_factor.csv.gz 和
px_factor_*.csv.gz 放入 ~/Documents/jq_upload 后重跑 runner/prepare_data.py 即可。
"""
import os
import pandas as pd
from jqdata import *

OUT = 'jq_factor_export'
os.makedirs(OUT, exist_ok=True)
START_LONG = '2019-12-02'
START = '2022-01-01'
END = '2026-08-14'

ETFS = [
    '512100.XSHG', '159915.XSHE', '512480.XSHG', '159995.XSHE',
    '515880.XSHG', '562500.XSHG', '159992.XSHE', '512660.XSHG',
    '511380.XSHG', '515080.XSHG', '510300.XSHG',
]


def get_factor_df(codes, start, end):
    df = get_price(codes, start_date=start, end_date=end, frequency='daily',
                   fields=['factor'], skip_paused=False, fq='pre', panel=False)
    if 'code' not in df.columns:
        df['code'] = codes[0] if isinstance(codes, list) else codes
    if 'time' not in df.columns:
        df = df.reset_index().rename(columns={'index': 'time'})
    df['factor'] = df['factor'].astype('float32')
    return df[['time', 'code', 'factor']]


get_factor_df(ETFS, START_LONG, END).to_csv(
    os.path.join(OUT, 'px_index_etf_factor.csv.gz'), index=False, compression='gzip'
)
print('saved px_index_etf_factor.csv.gz')

stocks = get_all_securities(['stock']).index.tolist()
for year in range(2022, 2027):
    s, e = '%d-01-01' % year, min('%d-12-31' % year, END)
    if year == 2022:
        s = START
    parts = []
    for i in range(0, len(stocks), 200):
        try:
            parts.append(get_factor_df(stocks[i:i + 200], s, e))
        except Exception as ex:
            print('chunk failed', year, i, ex)
    df = pd.concat(parts, ignore_index=True)
    name = 'px_factor_%d.csv.gz' % year
    df.to_csv(os.path.join(OUT, name), index=False, compression='gzip')
    print('saved', name, df.shape)
