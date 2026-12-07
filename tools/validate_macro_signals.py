# -*- coding: utf-8 -*-
"""
用导出的数据复算 Layer1 三个宏观信号（liquidity / margin / conbond），和聚宽回测日志逐个调仓日对比。
用法: python3 tools/validate_macro_signals.py   （在仓库根目录运行）
结果(2026-11-30): 三个信号在 176 个调仓日上均 176/176 一致。
"""
import re, datetime as dt, numpy as np, pandas as pd
D = 'data/jq/'
log = open('track1_live/backtests/v2.19_log.txt', encoding='utf-8').read().split('\n')
sig, cur = [], None
for l in log:
    m = re.search(r'信号日 (\d{4}-\d\d-\d\d)', l)
    if m:
        cur = m.group(1)
    m = re.search(r'Layer1总仓位 \| liquidity (\S+) \| margin (\S+) \| conbond (\S+) \| trend', l)
    if m and cur:
        sig.append((cur,) + tuple(int(x) for x in m.groups()))
sig = pd.DataFrame(sig, columns=['sd', 'liq', 'mar', 'cb']).drop_duplicates('sd')

sh = pd.read_csv(D + 'shibor_1w.csv', parse_dates=['day']).set_index('day')['interest_rate'].sort_index()
CHG = [(dt.date(2022, 8, 15), 2.00), (dt.date(2023, 6, 13), 1.90), (dt.date(2023, 8, 15), 1.80),
       (dt.date(2024, 7, 22), 1.70), (dt.date(2024, 9, 27), 1.50), (dt.date(2025, 5, 8), 1.40)]


def policy(d):
    r = 2.0
    for a, b in CHG:
        if d >= a:
            r = b
    return r


def liq(sd):
    d = pd.Timestamp(sd)
    s = sh[(sh.index >= d - pd.Timedelta(days=100)) & (sh.index <= d)]
    v = (s - policy(d.date())).rolling(20).mean().iloc[-1]
    return np.nan if pd.isna(v) else (1 if v <= 0 else (-1 if v > 0.20 else 0))


mg = pd.read_csv(D + 'margin_total.csv', parse_dates=['date'])


def mar(sd):
    d = pd.Timestamp(sd)
    x = mg[(mg.date >= d - pd.Timedelta(days=160)) & (mg.date <= d)]
    c = x.groupby('date')['fin_sec_value'].sum().sort_index().diff(10)
    z = ((c - c.rolling(60).mean()) / c.rolling(60).std()).iloc[-1]
    return np.nan if pd.isna(z) else (1 if z >= 0.5 else (-1 if z <= -0.5 else 0))


cbd = pd.read_csv(D + 'conbond_daily_median.csv', parse_dates=['date']).set_index('date')
days = list(cbd.index)   # 交易日历：转债序列覆盖每个交易日


def cbs(sd):
    d = pd.Timestamp(sd)
    td = [x for x in days if x <= d][-760:]
    samp = td[::5]
    if td[-1] not in samp:
        samp.append(td[-1])
    r = cbd.loc[samp].dropna(subset=['premium_median', 'price_median'])
    if len(r) < 30:
        return np.nan
    a = (r.premium_median <= r.premium_median.iloc[-1]).mean()
    b = (r.price_median <= r.price_median.iloc[-1]).mean()
    return -1 if (a >= .7 and b >= .7) else (1 if (a <= .3 and b <= .3) else 0)


for name, f, col in [('liquidity', liq, 'liq'), ('margin', mar, 'mar'), ('conbond', cbs, 'cb')]:
    ok = sig.sd.map(f) == sig[col]
    print('%-9s 一致 %d/%d  不一致: %s' % (name, ok.sum(), len(sig), list(sig.sd[~ok])[:6]))
