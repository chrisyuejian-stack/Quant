# -*- coding: utf-8 -*-
"""
在【聚宽研究环境】(Jupyter) 里运行，导出「丰富数据库」的补充数据（best-effort，可断点续跑）。
每类数据独立 try/except，缺权限/表名差异会打印 WARN 而不中断其它步骤。

  1. stk_margin_daily.csv.gz    —— 个股融资融券余额（情绪/杠杆因子）
  2. shareholder_num.csv.gz     —— 股东户数（筹码集中度因子）
  3. macro_monthly.csv.gz       —— 月度宏观 CPI/PPI/PMI/社融/M1M2（政体识别）
  4. style_index_daily.csv.gz   —— 巨潮/中证风格指数日线（大盘/小盘/成长/价值）

注意：这些数据当前方向（可转债双低）暂用不上，是为「截面因子/政体/风格」等后续研究提前备库。
     引擎侧的加载逻辑我会在真正用到时再补。
"""
import os
import datetime as dt
import numpy as np
import pandas as pd
from jqdata import *
from jqdata import finance, macro

OUT = 'jq_export_enrich'
START = '2017-01-01'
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


def _run_table(tbl, date_col='date', year_chunks=False):
    """通用：按年分段跑 finance/macro 表，避免单次查询过大。"""
    parts = []
    years = range(int(START[:4]), int(END[:4]) + 1)
    for y in years:
        try:
            q = query(tbl)
            if year_chunks and date_col == 'day':
                q = q.filter(tbl.day >= dt.date(y, 1, 1), tbl.day <= dt.date(y, 12, 31))
            elif year_chunks:
                q = q.filter(tbl.date >= dt.date(y, 1, 1), tbl.date <= dt.date(y, 12, 31))
            df = finance.run_query(q) if str(tbl).startswith('finance.') else macro.run_query(q)
            if df is not None and not df.empty:
                parts.append(df)
        except Exception as e:
            print('[WARN]', str(tbl), y, '失败:', e)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


# ===== STEP 1: 个股融资融券余额（情绪/杠杆） =====
if not done('stk_margin_daily.csv.gz'):
    try:
        df = _run_table(finance.STK_MT, year_chunks=True)
        if not df.empty:
            save(df, 'stk_margin_daily.csv.gz')
        else:
            print('[WARN] finance.STK_MT 无数据，跳过')
    except Exception as e:
        print('[WARN] 个股两融失败:', e)


# ===== STEP 2: 股东户数（筹码集中度） =====
if not done('shareholder_num.csv.gz'):
    try:
        # 股东户数是低频（季报/月报），用 get_extras 按最新拉一次全市场即可
        stocks = list(get_all_securities(['stock']).index)
        parts = []
        for i in range(0, len(stocks), 500):
            batch = stocks[i:i + 500]
            try:
                df = get_extras('shareholder_num', batch, end_date=END, count=10, df=True)
                if df is not None and not df.empty:
                    parts.append(df)
            except Exception as e:
                print('[WARN] shareholder_num batch 失败:', e)
        if parts:
            df = pd.concat(parts)
            save(df, 'shareholder_num.csv.gz')
        else:
            print('[WARN] shareholder_num 全部失败，跳过（可能聚宽已下架该字段）')
    except Exception as e:
        print('[WARN] 股东户数失败:', e)


# ===== STEP 3: 月度宏观 CPI/PPI/PMI/社融/M1M2 =====
if not done('macro_monthly.csv.gz'):
    parts = []
    for name, tbl, dc in [
        ('CPI', 'MAC_CPI', 'day'), ('PPI', 'MAC_PPI', 'day'), ('PMI', 'MAC_PMI', 'day'),
        ('社融', 'MAC_SOCIAL_FINANCING', 'day'), ('M1M2', 'MAC_MONEY_SUPPLY', 'day'),
    ]:
        try:
            t = getattr(macro, tbl, None)
            if t is None:
                print('[WARN] macro.' + tbl + ' 不存在，跳过')
                continue
            q = query(t)
            df = macro.run_query(q)
            if df is not None and not df.empty:
                df = df.copy()
                df['indicator'] = name
                parts.append(df)
                print('macro', name, 'rows', len(df))
        except Exception as e:
            print('[WARN] macro.' + tbl + ' 失败:', e)
    if parts:
        df = pd.concat(parts, ignore_index=True)
        for c in ('day', 'date'):
            if c in df.columns:
                df[c] = pd.to_datetime(df[c], errors='coerce').dt.strftime('%Y-%m-%d')
        save(df, 'macro_monthly.csv.gz')
    else:
        print('[WARN] 宏观月度全部失败，跳过')


# ===== STEP 4: 巨潮/中证风格指数日线（大盘/小盘/成长/价值） =====
if not done('style_index_daily.csv.gz'):
    STYLE_INDEXES = [
        '000001.XSHG',   # 上证指数（大盘基准）
        '399005.XSHE',   # 中小板指
        '399006.XSHE',   # 创业板指
        '399001.XSHE',   # 深证成指
        '000905.XSHG',   # 中证500
        '000852.XSHG',   # 中证1000
        '399905.XSHE',   # 中证500（深）
        '000688.XSHG',   # 科创50
        '000300.XSHG',   # 沪深300
        '000016.XSHG',   # 上证50
    ]
    try:
        df = get_price(STYLE_INDEXES, start_date=START, end_date=END, frequency='daily',
                       fields=['open', 'close', 'volume', 'money'], skip_paused=False, fq=None, panel=False)
        if df is not None and not df.empty:
            save(df, 'style_index_daily.csv.gz')
        else:
            print('[WARN] 风格指数返回空，跳过')
    except Exception as e:
        print('[WARN] 风格指数失败:', e)


print('\n完成。把 jq_export_enrich/ 下文件上传到 Mac mini ~/jqsim/data 即可。')
