# -*- coding: utf-8 -*-
"""
在【聚宽研究环境】(Jupyter) 里运行，把本地回测引擎需要的数据导出到研究根目录 jq_export/，最后打包成 ≤20MB 的分卷。
⚠️ 这份脚本没有在聚宽上实际运行过。第一次运行如果某一步报错，把报错贴回来即可；每一步都可以单独重跑，
   已经导出的文件会被跳过（支持断点续跑）。

用法：把整个文件粘贴到研究环境的一个 Notebook 里分段执行（每个 `# ===== STEP` 一段），或整体运行。
"""
import os, io, time, tarfile, datetime as dt
import numpy as np
import pandas as pd
from jqdata import *                       # get_price / get_all_securities / get_fundamentals / query / valuation / indicator ...
from jqdata import finance, macro, bond

OUT = 'jq_export'
END = '2026-08-14'
START = '2022-01-04'          # 个股/估值/成分股：拥挤度信号需要约 255 个交易日回看，首个调仓信号在 2022-12-30
START_LONG = '2019-12-01'     # 转债估值信号需要约 760 个交易日回看
START_MACRO = '2022-06-01'    # SHIBOR / 两融需要约 100~160 个自然日回看
os.makedirs(OUT, exist_ok=True)

INDEXES = ['000852.XSHG', '000016.XSHG', '000300.XSHG']
ETFS = ['512100.XSHG', '159915.XSHE', '511380.XSHG', '515080.XSHG', '512480.XSHG', '159995.XSHE',
        '515880.XSHG', '562500.XSHG', '159992.XSHE', '512660.XSHG']
PRICE_FIELDS = ['open', 'close', 'volume', 'money', 'high_limit', 'low_limit', 'paused', 'factor']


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


def tidy(df):
    for c in df.columns:
        if df[c].dtype == 'float64':
            df[c] = df[c].astype('float32')
    return df


def get_px(codes, start, end, fq=None):
    """长表: time, code, 字段...。fq=None 为不复权真实价格，复权用 factor 在引擎里重建。"""
    df = get_price(codes, start_date=start, end_date=end, frequency='daily', fields=PRICE_FIELDS,
                   skip_paused=False, fq=fq, panel=False)
    if 'code' not in df.columns:
        df['code'] = codes[0] if isinstance(codes, list) else codes
    if 'time' not in df.columns:
        df = df.reset_index().rename(columns={'index': 'time'})
    return df


# ===== STEP 1: 交易日历 + 证券列表
if not done('trade_days.csv.gz'):
    days = get_trade_days(start_date=START_LONG, end_date=END)
    save(pd.DataFrame({'date': pd.to_datetime(days)}), 'trade_days.csv.gz')

if not done('securities.csv.gz'):
    parts = []
    for t in ['stock', 'etf', 'index', 'fund']:
        d = get_all_securities([t])
        d['type'] = t
        parts.append(d.reset_index().rename(columns={'index': 'code'}))
    save(pd.concat(parts), 'securities.csv.gz')

sec = pd.read_csv(path('securities.csv.gz'))
stocks = sec[sec['type'] == 'stock']['code'].tolist()
print('stocks', len(stocks))

# ===== STEP 2: 指数 / ETF 日线（不复权 + factor）
if not done('px_index_etf.csv.gz'):
    save(tidy(get_px(INDEXES + ETFS, START_LONG, END)), 'px_index_etf.csv.gz')

# ===== STEP 3: 全部 A 股日线（按年份 x 100 只分块，避免单次返回过大）
for year in range(2022, 2027):
    name = 'px_stock_%d.csv.gz' % year
    if done(name):
        continue
    s, e = '%d-01-01' % year, min('%d-12-31' % year, END)
    if year == 2022:
        s = START
    parts = []
    for i in range(0, len(stocks), 100):
        try:
            parts.append(get_px(stocks[i:i + 100], s, e))
        except Exception as ex:
            print('chunk failed', year, i, ex)
    save(tidy(pd.concat(parts)), name)

# ===== STEP 4: 每日估值+财务快照（get_fundamentals 的 date 语义是“当日收盘后可见的数据”，无未来函数）
FQ = lambda: query(valuation.code, valuation.market_cap, valuation.circulating_market_cap,
                   valuation.pe_ratio, valuation.pb_ratio, valuation.turnover_ratio,
                   indicator.roe, indicator.roa, indicator.gross_profit_margin, indicator.net_profit_margin)
tdays = pd.read_csv(path('trade_days.csv.gz'), parse_dates=['date'])['date']
tdays = tdays[tdays >= START]
for year in range(2022, 2027):
    name = 'fund_%d.csv.gz' % year
    if done(name):
        continue
    parts = []
    t0 = time.time()
    for d in tdays[tdays.dt.year == year]:
        try:
            df = get_fundamentals(FQ(), date=d.date())
            df['day'] = d
            parts.append(df)
        except Exception as ex:
            print('fund failed', d.date(), ex)
    save(tidy(pd.concat(parts)), name)
    print('year', year, 'took %.0fs' % (time.time() - t0))

# ===== STEP 5: 中证1000 每日成分股
for year in range(2022, 2027):
    name = 'index_members_000852_%d.csv.gz' % year
    if done(name):
        continue
    rows = []
    for d in tdays[tdays.dt.year == year]:
        for c in get_index_stocks('000852.XSHG', date=d.date()):
            rows.append((d, c))
    save(pd.DataFrame(rows, columns=['day', 'code']), name)

# ===== STEP 6: ST 标记（只保存为 True 的 (day, code)）
if not done('is_st.csv.gz'):
    parts = []
    for i in range(0, len(stocks), 500):
        w = get_extras('is_st', stocks[i:i + 500], start_date=START, end_date=END, df=True)
        s = w.stack()
        s = s[s == True]
        parts.append(pd.DataFrame({'day': s.index.get_level_values(0), 'code': s.index.get_level_values(1)}))
    save(pd.concat(parts), 'is_st.csv.gz')

# ===== STEP 7: 宏观 / 两融（原样保存，策略里只用到下面几列）
if not done('shibor_1w.csv.gz'):
    q = query(macro.MAC_LEND_RATE).filter(macro.MAC_LEND_RATE.day >= START_MACRO,
                                          macro.MAC_LEND_RATE.day <= END,
                                          macro.MAC_LEND_RATE.market_id == 5,
                                          macro.MAC_LEND_RATE.term_id == 7)
    save(macro.run_query(q), 'shibor_1w.csv.gz')

if not done('margin_total.csv.gz'):
    parts = []
    for d0 in pd.date_range(START_MACRO, END, freq='MS'):
        d1 = min(d0 + pd.offsets.MonthEnd(0), pd.Timestamp(END))
        q = query(finance.STK_MT_TOTAL).filter(finance.STK_MT_TOTAL.date >= d0.date(),
                                               finance.STK_MT_TOTAL.date <= d1.date())
        parts.append(finance.run_query(q))
    save(pd.concat(parts), 'margin_total.csv.gz')

# ===== STEP 8: 可转债：每日 转股溢价率中位数 / 价格中位数（策略的估值信号只用到这两个）
if not done('conbond_daily_median.csv.gz'):
    all_days = pd.read_csv(path('trade_days.csv.gz'), parse_dates=['date'])['date']
    rows = []
    for d in all_days:
        prem = price = None
        n = 0
        try:
            c = bond.run_query(query(bond.CONBOND_DAILY_CONVERT).filter(bond.CONBOND_DAILY_CONVERT.date == d.date()))
            if c is not None and len(c):
                col = 'convert_premium_rate' if 'convert_premium_rate' in c.columns else 'premium_rate'
                prem, n = c[col].median(), len(c)
            p = bond.run_query(query(bond.CONBOND_DAILY_PRICE).filter(bond.CONBOND_DAILY_PRICE.date == d.date()))
            if p is not None and len(p):
                col = [x for x in ['close', 'price', 'last_price'] if x in p.columns][0]
                price = p[col].median()
        except Exception as ex:
            print('conbond failed', d.date(), ex)
        rows.append((d, prem, price, n))
    save(pd.DataFrame(rows, columns=['date', 'premium_median', 'price_median', 'n']), 'conbond_daily_median.csv.gz')

# ===== STEP 9: 复权核对样本（用来验证引擎对 factor 的复权公式；前复权以 END 为基准）
if not done('check_pre_adjusted.csv.gz'):
    chk = get_price(['000001.XSHE', '002899.XSHE', '515080.XSHG'], start_date=START, end_date=END,
                    fields=['close', 'factor'], fq='pre', panel=False)
    save(chk, 'check_pre_adjusted.csv.gz')

# ===== STEP 10: 打包成 ≤20MB 分卷（GitHub 网页上传单文件上限约 25MB）
if not os.path.exists('jq_export.tar'):
    with tarfile.open('jq_export.tar', 'w') as t:
        t.add(OUT)
PART = 20 * 1024 * 1024
with open('jq_export.tar', 'rb') as f:
    i = 0
    while True:
        b = f.read(PART)
        if not b:
            break
        with open('jq_export.part%03d' % i, 'wb') as g:
            g.write(b)
        i += 1
print('分卷数:', i, '（合并: cat jq_export.part* > jq_export.tar && tar xf jq_export.tar）')
