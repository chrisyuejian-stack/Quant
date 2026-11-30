# -*- coding: utf-8 -*-
"""
回测复盘脚本（本地 Python3 运行，不在聚宽上跑）。
用法:  python3 review_backtest.py ../backtests/v2.19
读取 <前缀>_result.csv / _transaction.csv / _position.csv / _log.txt，打印核心数字。

数据格式备注（聚宽导出）:
- 原始导出为 GBK；本仓库已转成 UTF-8。
- position.csv 的表头比数据少一列（缺“总资产”，位于“盈亏占比”和“仓位占比”之间），这里手动补列名。
- position.csv 中有 标的=='Cash' 的现金行，列错位：市值在“市值/价值”列，其余为空。
- transaction.csv 中卖出的“成交额”为负数。
"""
import re
import sys
import collections
import numpy as np
import pandas as pd

prefix = sys.argv[1] if len(sys.argv) > 1 else '../backtests/v2.19'

# ---------- 1. 收益曲线 ----------
r = pd.read_csv(prefix + '_result.csv', parse_dates=['时间']).set_index('时间')
eq = 1 + r['策略收益'] / 100
bm = 1 + r['基准收益'] / 100
dd = eq / eq.cummax() - 1
dr = eq.pct_change().dropna()
yrs = len(eq) / 244
print('== 收益 ==')
print('总收益 %.2f%% | 基准 %.2f%% | 年化 %.2f%% | 最大回撤 %.2f%% (谷底 %s) | 夏普(rf=0) %.2f'
      % ((eq.iloc[-1] - 1) * 100, (bm.iloc[-1] - 1) * 100, (eq.iloc[-1] ** (1 / yrs) - 1) * 100,
         dd.min() * 100, dd.idxmin().date(), dr.mean() / dr.std() * np.sqrt(244)))
for y, g in eq.groupby(eq.index.year):
    prev = eq[eq.index < g.index[0]].iloc[-1] if (eq.index < g.index[0]).any() else 1.0
    bprev = bm[bm.index < g.index[0]].iloc[-1] if (bm.index < g.index[0]).any() else 1.0
    s = g.iloc[-1] / prev - 1
    b = bm[g.index].iloc[-1] / bprev - 1
    print('  %d 策略 %6.1f%% 基准 %6.1f%% 超额 %6.1f%% 年内最大回撤 %.1f%%'
          % (y, s * 100, b * 100, (s - b) * 100, (g / g.cummax() - 1).min() * 100))
for a, b_ in [('2023-01-03', '2024-09-12'), ('2024-09-13', '2026-08-14')]:
    x, y_ = eq[a:b_], bm[a:b_]
    print('  区间 %s ~ %s 策略 %.1f%% 基准 %.1f%%' % (a, b_, (x.iloc[-1] / x.iloc[0] - 1) * 100,
                                                  (y_.iloc[-1] / y_.iloc[0] - 1) * 100))

# ---------- 2. 成交 ----------
t = pd.read_csv(prefix + '_transaction.csv')
t['name'] = t['标的'].str.replace(r'\(.*\)', '', regex=True)
t['pnl'] = t['平仓盈亏'].astype(float)
t['amt'] = t['成交额'].astype(float).abs()
print('\n== 成交 ==')
print('笔数 %d | 手续费合计 %.0f | 平仓盈亏合计 %.0f' % (len(t), t['手续费'].sum(), t['pnl'].sum()))
print(t.groupby('品种').agg(笔数=('amt', 'size'), 成交额=('amt', 'sum'), 手续费=('手续费', 'sum'), 平仓盈亏=('pnl', 'sum')).round(0))
sell = t[t['交易类型'] == '卖']
byname = sell.groupby(['品种', 'name']).agg(卖出笔数=('pnl', 'size'), 平仓盈亏=('pnl', 'sum'),
                                        胜率=('pnl', lambda x: (x > 0).mean())).round(2)
print(byname.loc['基金'].sort_values('平仓盈亏', ascending=False))
stk = sell[sell['品种'] == '股票']['pnl']
print('主动股卖出 %d 笔 胜率 %.0f%% 平均盈 %.0f 平均亏 %.0f' % (len(stk), (stk > 0).mean() * 100, stk[stk > 0].mean(), stk[stk < 0].mean()))

# ---------- 3. 持仓结构 ----------
cols = ['日期', '品种', '标的', '多空', '数量', '可用数量', '收盘价', '市值', '浮盈', '开仓均价',
        '持仓均价期货', '保证金', '当日盈亏', '今手数', '盈亏占比', '总资产', '仓位占比']
p = pd.read_csv(prefix + '_position.csv', names=cols, header=0, index_col=False)
p['日期'] = pd.to_datetime(p['日期'])
p['mv'] = p['市值'].astype(float)
p['name'] = p['标的'].str.replace(r'\(.*\)', '', regex=True)


def cat(row):
    if row['name'] == 'Cash':
        return '现金'
    if row['品种'] == '股票':
        return '主动小盘股'
    n = row['name']
    if '1000' in n:
        return '1000ETF'
    if '红利' in n:
        return '红利'
    if '转债' in n:
        return '转债ETF'
    return '成长ETF'


p['cat'] = p.apply(cat, axis=1)
tot = p.groupby('日期')['总资产'].first().astype(float)
w = p.pivot_table(index='日期', columns='cat', values='mv', aggfunc='sum').reindex(tot.index).fillna(0).div(tot, axis=0)
print('\n== 平均仓位占比 ==')
print(w.mean().round(3).to_string())
print(w.resample('YE').mean().round(2).to_string())
print('现金>30%%的天数占比 %.0f%%' % ((w['现金'] > 0.3).mean() * 100))
d = p.groupby(['日期', 'cat'])['当日盈亏'].sum().unstack().fillna(0)
print('按类别累计“当日盈亏”(元，不含卖出当日): ', d.sum().round(0).to_dict(), '合计 %.0f' % d.sum().sum())

# ---------- 4. 日志 ----------
L = open(prefix + '_log.txt', encoding='utf-8').read().split('\n')
pat = re.compile(r'Layer1总仓位 \| liquidity (\S+) \| margin (\S+) \| conbond (\S+) \| trend\(hs300\) (\S+) \| 失败数 (\d+)'
                 r' \| total_score (\S+) \| raw_position ([\d.]+)% \| confirmed ([\d.]+)%')
rows = [m.groups() for m in map(pat.search, L) if m]
print('\n== 日志 ==\n调仓日 %d' % len(rows))
for i, n in enumerate(['liquidity', 'margin', 'conbond', 'trend']):
    print('  %-9s %s' % (n, dict(collections.Counter(x[i] for x in rows))))
print('  confirmed仓位', dict(collections.Counter(x[7] for x in rows)))
p3 = re.compile(r'confirmed_active ([\d.]+)%')
act = [m.group(1) for m in map(p3.search, L) if m]
print('  主动股配置比例', dict(collections.Counter(act)))
print('  熔断触发 %d | 反弹确认跳过 %d | 成长预算重定向红利 %d' % (
    sum('熔断触发' in l for l in L), sum('跳过本次熔断' in l for l in L), sum('重定向至大盘红利' in l for l in L)))
errs = [l for l in L if ' - ERROR - ' in l]
print('  ERROR %d 条 (订单委托失败，原因: 资金有限/开仓数量<100): 股票OrderTargetAmount %d, ETF OrderTargetValue %d' % (
    len(errs), sum('OrderTargetAmount' in l for l in errs), sum('OrderTargetValue' in l for l in errs)))
for l in L:
    if '状态大小' in l:
        print('  !!', l)
