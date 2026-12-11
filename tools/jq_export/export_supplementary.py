# -*- coding: utf-8 -*-
"""
在【聚宽研究环境】(Jupyter) 里运行，导出后续研究可能用到的补充数据（best-effort，可断点续跑）：

  1. sw_l1_index_daily.csv.gz   —— 申万一级行业指数日线（31 个 801xxx.SI，open/close/volume/money）
       用途：行业层面的因子/轮动研究（现有策略只有 19 只行业 ETF，行业指数覆盖更全、历史更长）。
  2. treasury_futures_daily.csv.gz —— 国债期货主力连续日线（T 10年 / TF 5年 / TS 2年）
       用途：久期择时 / 债熊对冲（注意：这是衍生品数据，仅研究用；是否上线期货策略需另议边界）。
  3. commodity_futures_daily.csv.gz —— 商品期货主力连续日线（best-effort，可选）
       用途：商品趋势研究（同样属衍生品，仅研究用）。

用法：粘贴到研究环境 Notebook 整体运行。每一步独立 try/except，缺权限/表名差异会打印 WARN 而不中断其它步骤。
"""
import os
import datetime as dt
import numpy as np
import pandas as pd
from jqdata import *

OUT = 'jq_export_supp'
START = '2015-01-01'
END = str(dt.date.today())
os.makedirs(OUT, exist_ok=True)


def path(name):
    return os.path.join(OUT, name)


def save(df, name):
    df.to_csv(path(name), index=False, compression='gzip')
    print('saved', name, df.shape)


def done(name):
    if os.path.exists(path(name)):
        print('skip (exists)', name)
        return True
    return False


def _get_px(codes, fields=('open', 'close', 'volume', 'money')):
    """长表：time, code, 字段...。指数/期货用 get_price。"""
    try:
        df = get_price(list(codes), start_date=START, end_date=END, frequency='daily',
                       fields=list(fields), skip_paused=False, fq=None, panel=False)
        if df is None or df.empty:
            return df
        if 'code' not in df.columns:
            df = df.reset_index()
        if 'time' not in df.columns:
            df = df.reset_index().rename(columns={'index': 'time'})
        return df
    except Exception as e:
        print('[WARN] get_price 失败:', e)
        return None


# ===== STEP 1: 申万一级行业指数日线（31 个 801xxx.SI） =====
SW_L1_INDEXES = [
    '801010.SI', '801030.SI', '801040.SI', '801050.SI', '801080.SI',
    '801110.SI', '801120.SI', '801130.SI', '801140.SI', '801150.SI',
    '801160.SI', '801170.SI', '801180.SI', '801200.SI', '801210.SI',
    '801230.SI', '801710.SI', '801720.SI', '801730.SI', '801740.SI',
    '801750.SI', '801760.SI', '801770.SI', '801780.SI', '801790.SI',
    '801880.SI', '801890.SI', '801950.SI', '801960.SI', '801970.SI',
    '801980.SI',
]
if not done('sw_l1_index_daily.csv.gz'):
    df = _get_px(SW_L1_INDEXES)
    if df is not None and not df.empty:
        save(df, 'sw_l1_index_daily.csv.gz')
    else:
        print('[ERR] 申万行业指数导出失败（可能是 .SI 后缀或 get_price 不支持指数，改用 get_index_stocks 或手动核对代码）')


# ===== STEP 2: 国债期货主力连续（T / TF / TS） =====
if not done('treasury_futures_daily.csv.gz'):
    parts = []
    for sym in ('T', 'TF', 'TS'):
        try:
            dom = get_dominant_future(sym, start_date=START, end_date=END)
            if dom is not None and not dom.empty:
                dom = dom.copy()
                dom['symbol'] = sym
                parts.append(dom)
                print('futures', sym, 'rows', len(dom))
        except Exception as e:
            print(f'[WARN] get_dominant_future({sym}) 失败:', e)
    if parts:
        df = pd.concat(parts, ignore_index=True)
        if 'date' not in df.columns and 'day' in df.columns:
            df = df.rename(columns={'day': 'date'})
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'], errors='coerce').dt.strftime('%Y-%m-%d')
        save(df, 'treasury_futures_daily.csv.gz')
    else:
        print('[WARN] 国债期货主力连续全部失败（可能无期货权限或 API 名不同），跳过')


# ===== STEP 3: 商品期货主力连续（可选，best-effort） =====
if not done('commodity_futures_daily.csv.gz'):
    COMMODITY_SYMBOLS = ['AU', 'AG', 'CU', 'AL', 'ZN', 'RB', 'I', 'J', 'JM', 'M', 'Y', 'P', 'C', 'SC', 'TA', 'MA']
    parts = []
    for sym in COMMODITY_SYMBOLS:
        try:
            dom = get_dominant_future(sym, start_date=START, end_date=END)
            if dom is not None and not dom.empty:
                dom = dom.copy()
                dom['symbol'] = sym
                parts.append(dom)
        except Exception:
            pass
    if parts:
        df = pd.concat(parts, ignore_index=True)
        if 'date' not in df.columns and 'day' in df.columns:
            df = df.rename(columns={'day': 'date'})
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'], errors='coerce').dt.strftime('%Y-%m-%d')
        save(df, 'commodity_futures_daily.csv.gz')
    else:
        print('[WARN] 商品期货主力连续全部失败，跳过')


print('\n完成。把 jq_export_supp/ 下文件上传到 Mac mini ~/jqsim/data 即可。')
