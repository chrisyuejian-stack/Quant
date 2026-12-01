# -*- coding: utf-8 -*-
"""
模拟盘复盘 + 确认延迟“卡档”检测（本地 Python3）。
用法: python3 review_sim.py <sim_position.csv> <sim_log.txt> [backtest_log.txt]

数据格式备注（聚宽模拟盘导出的持仓列表）:
- 没有总资产列；用 市值 / 仓位占比 反推每日总资产（同一天取中位数）。
- 导出的最后一天可能重复出现两遍（第二遍的“当日盈亏”是0），按 (日期, 标的) 去重时保留第一条。
- “当日盈亏”不包含卖出当天的盈亏，所以按标的加总与总盈亏之间会有差额。
"""
import re
import sys
import pandas as pd

pos_path, log_path = sys.argv[1], sys.argv[2]
bt_log = sys.argv[3] if len(sys.argv) > 3 else None

p = pd.read_csv(pos_path)
p.columns = ['日期', '品种', '标的', '多空', '数量', '可用', '现价', '市值', '浮盈', '开仓均价', '期货均价',
             '保证金', '当日盈亏', '今手数', '仓位占比', '盈亏占比']
p = p.drop_duplicates(['日期', '标的'], keep='first')
p['mv'] = p['市值'].astype(float)
p['w'] = p['仓位占比'].str.rstrip('%').astype(float) / 100
p['tot'] = p['mv'] / p['w']
p['name'] = p['标的'].str.replace(r'\(.*\)', '', regex=True)

eq = p.groupby('日期')['tot'].median()
expo = p.groupby('日期')['w'].sum()
init = 100000.0
e = eq / init
print('== 模拟盘净值 ==')
print('期末总资产 %.0f | 收益 %.2f%% | 最大回撤 %.2f%% | 平均仓位 %.0f%% (最低 %.0f%% 最高 %.0f%%)' % (
    eq.iloc[-1], (e.iloc[-1] - 1) * 100, ((e / e.cummax()) - 1).min() * 100,
    expo.mean() * 100, expo.min() * 100, expo.max() * 100))
att = p.groupby('name')['当日盈亏'].sum().sort_values()
print('按标的累计“当日盈亏”(不含卖出当日):')
print(att.round(0).to_string())
print('合计 %.0f vs 净值变化 %.0f' % (att.sum(), eq.iloc[-1] - init))

wt = p.pivot_table(index='日期', columns='name', values='w', aggfunc='sum').fillna(0)
print('\n各标的平均仓位占比:')
print(wt.mean().sort_values(ascending=False).round(3).to_string())


def confirm_series(path):
    out = {'总仓位': [], '小盘权重': [], '主动比例': []}
    pats = {'总仓位': r'raw_position ([\d.]+)% \| confirmed ([\d.]+)%',
            '小盘权重': r'raw_smallcap ([\d.]+)% \| confirmed_smallcap ([\d.]+)%',
            '主动比例': r'raw_active ([\d.]+)% \| confirmed_active ([\d.]+)%'}
    for line in open(path, encoding='utf-8'):
        for k, pat in pats.items():
            m = re.search(pat, line)
            if m:
                out[k].append((line[:10], float(m.group(1)), float(m.group(2))))
    return out


def stuck_spells(v, min_len=4):
    """raw 连续 >= min_len 期低于 confirmed 却没有降档（defend_periods=3，正常应在第3期降档）"""
    spells, run = [], []
    for d, r, c in v:
        if r < c:
            run.append(d)
        else:
            if len(run) >= min_len:
                spells.append((run[0], run[-1], len(run)))
            run = []
    if len(run) >= min_len:
        spells.append((run[0], run[-1], len(run)))
    return spells


print('\n== 确认延迟卡档检测 ==')
for path in [x for x in [bt_log, log_path] if x]:
    s = confirm_series(path)
    print(path)
    for k, v in s.items():
        print('  %s: 调仓 %d 次, raw<confirmed %d 次, 连续>=4期未降档: %s' % (
            k, len(v), sum(1 for _, r, c in v if r < c), stuck_spells(v)))
