# -*- coding: utf-8 -*-
"""
在【聚宽研究环境】(Jupyter) 里运行，导出全市场可转债【个券】数据，供本地引擎做「双低轮动」等个券级研究。

与 export_research_data.py 的 STEP 8 不同：那份只导出【中位数】（聚合信号），这份导出【个券】三张表：
  1. conbond_basic_info.csv.gz    —— 全部转债基础信息（评级/余额/到期日/转股价/正股代码等）
  2. conbond_daily_convert.csv.gz —— 每日每券 转股溢价率（含转股价/转股价值等，视聚宽返回而定）
  3. conbond_daily_price.csv.gz   —— 每日每券 收盘价

这三张表放入 Mac mini 的 `~/jqsim/data` 后，引擎 `engine/data_store.py` 会通过
`_find_file('conbond_basic_info' / 'conbond_daily_convert' / 'conbond_daily_price')` 自动加载，
`jq_compat` 的 `bond.CONBOND_*` 查询即可返回真实个券数据（替代现在的合成中位数）。

用法：把整个文件粘贴到研究环境 Notebook 里整体运行（支持断点续跑：已导出的文件会跳过）。
⚠️ 首次运行会逐日查询（约 2017~今 2000+ 个交易日 × 2 张日表），较慢；建议放后台分段跑。
"""
import os
import datetime as dt
import numpy as np
import pandas as pd
from jqdata import *
from jqdata import bond

OUT = 'jq_export_cb'
START = '2017-01-01'
END = str(dt.date.today())          # 导出到最新交易日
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


def _norm_date(df):
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'], errors='coerce').dt.strftime('%Y-%m-%d')
    elif 'day' in df.columns:
        df = df.rename(columns={'day': 'date'})
        df['date'] = pd.to_datetime(df['date'], errors='coerce').dt.strftime('%Y-%m-%d')
    return df


# ===== STEP 1: 全部转债基础信息（静态表，一次查询） =====
if not done('conbond_basic_info.csv.gz'):
    try:
        b = bond.run_query(query(bond.CONBOND_BASIC_INFO))
        if b is not None and not b.empty:
            if 'code' not in b.columns:
                b = b.reset_index()
            b = b.copy()
            save(b, 'conbond_basic_info.csv.gz')
            print('basic_info 列:', list(b.columns))
        else:
            print('[WARN] CONBOND_BASIC_INFO 返回空，跳过（可能是权限或表名差异）')
    except Exception as e:
        print('[ERR] CONBOND_BASIC_INFO 失败:', e)


# ===== STEP 2: 每日每券 转股溢价率 =====
if not done('conbond_daily_convert.csv.gz'):
    days = get_trade_days(start_date=START, end_date=END)
    parts = []
    for i, d in enumerate(days):
        try:
            c = bond.run_query(query(bond.CONBOND_DAILY_CONVERT).filter(bond.CONBOND_DAILY_CONVERT.date == d))
            if c is not None and not c.empty:
                c = c.copy()
                # 统一溢价率列名（引擎偏好 convert_premium_rate）
                if 'convert_premium_rate' not in c.columns and 'premium_rate' in c.columns:
                    c = c.rename(columns={'premium_rate': 'convert_premium_rate'})
                if 'code' not in c.columns:
                    c = c.reset_index()
                parts.append(c)
        except Exception as e:
            print('convert failed', d, e)
        if (i + 1) % 250 == 0:
            print('convert 进度', i + 1, '/', len(days))
    if parts:
        df = _norm_date(pd.concat(parts, ignore_index=True))
        save(df, 'conbond_daily_convert.csv.gz')
    else:
        print('[ERR] CONBOND_DAILY_CONVERT 全部失败，无数据')


# ===== STEP 3: 每日每券 收盘价 =====
if not done('conbond_daily_price.csv.gz'):
    days = get_trade_days(start_date=START, end_date=END)
    parts = []
    for i, d in enumerate(days):
        try:
            p = bond.run_query(query(bond.CONBOND_DAILY_PRICE).filter(bond.CONBOND_DAILY_PRICE.date == d))
            if p is not None and not p.empty:
                p = p.copy()
                # 统一价格列名（引擎偏好 close）
                if 'close' not in p.columns:
                    for alt in ('price', 'last_price'):
                        if alt in p.columns:
                            p = p.rename(columns={alt: 'close'})
                            break
                if 'code' not in p.columns:
                    p = p.reset_index()
                parts.append(p)
        except Exception as e:
            print('price failed', d, e)
        if (i + 1) % 250 == 0:
            print('price 进度', i + 1, '/', len(days))
    if parts:
        df = _norm_date(pd.concat(parts, ignore_index=True))
        save(df, 'conbond_daily_price.csv.gz')
    else:
        print('[ERR] CONBOND_DAILY_PRICE 全部失败，无数据')


# ===== STEP 4: 打包（≤20MB 分卷，便于上传） =====
print('\n完成。把 jq_export_cb/ 下三个 csv.gz 上传到 Mac mini 的 ~/jqsim/data 即可。')
print('若单文件 >20MB 需分卷：')
print('  split -b 20m conbond_daily_price.csv.gz conbond_daily_price.csv.gz.part_')
