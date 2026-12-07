"""Run from the repository root. Replay original functions without importing jqdata.

Mocks check Python control flow only; they do not simulate JoinQuant execution.
No strategy code, positions, or source datasets are modified.
"""
import ast,re,types,pathlib,numpy as np,pandas as pd
p=pathlib.Path('track1_live/strategy/adaptive_satellite_v2.19.py'); tree=ast.parse(p.read_text())
funcs={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
ns={'pd':pd,'np':np,'g':types.SimpleNamespace(confirm_states={})}
exec(compile(ast.Module(body=[funcs['apply_confirmation_delay_online']],type_ignores=[]),str(p),'exec'),ns)
for path in [pathlib.Path('track1_live/backtests/v2.19_log.txt'),pathlib.Path('track1_live/live_data/sim_2026-08-28_2026-11-30_log.txt')]:
 ns['g'].confirm_states={}
 for key,pat,a,d in [('total',r'raw_position ([\d.]+)% \| confirmed ([\d.]+)%',1,3),('small',r'raw_smallcap ([\d.]+)% \| confirmed_smallcap ([\d.]+)%',1,3),('active',r'raw_active ([\d.]+)% \| confirmed_active ([\d.]+)%',3,1)]:
  rows=[(l[:10],*map(float,m.groups())) for l in path.read_text().splitlines() if (m:=re.search(pat,l))]; bad=[]
  for date,r,c in rows:
   got=ns['apply_confirmation_delay_online'](key,r,a,d)
   if got!=c: bad.append((date,r,c,got))
  assert rows, (path, key, 'no records')
  assert not bad, (path, key, bad)
  print(path.name,key,len(rows),'mismatches',bad)
  if key=='small' and len(rows)==13: print(rows)
L=pathlib.Path('track1_live/backtests/v2.19_log.txt').read_text().splitlines(); errs=[l for l in L if ' - ERROR - ' in l]
print('errors',len(errs),'cash',sum('资金有限' in l for l in errs),'buy intentions',sum('买入/加仓:' in l for l in L))
print('versions',pd.__version__,np.__version__)
# Exercise exact breaker with a failed sell and simultaneous 1d/3d triggers.
exec(compile(ast.Module(body=[funcs['check_growth_circuit_breaker']],type_ignores=[]),str(p),'exec'),ns)
for prices,bounce,expected_orders,expected_holdings in [([100,100,100,90],90,[('ETF',0)],{}),([100,100,94,87],88,[],{'ETF':1})]:
 g=types.SimpleNamespace(growth_current_holdings={'ETF':1},growth_breaker_1d=-.06,growth_breaker_3d=-.12,growth_breaker_wait_bounce_confirm=True,growth_breaker_bounce_threshold=.01,growth_breaker_cooldown={},day_count=1,growth_force_rerank=False)
 orders=[]; ns.update(g=g,get_current_data=lambda:{'ETF':types.SimpleNamespace(last_price=bounce)},get_position_value=lambda *a:10000,get_price=lambda *a,**kw:pd.DataFrame({'close':prices}),order_target_value=lambda *a:orders.append(a),log=types.SimpleNamespace(info=lambda *a:None))
 ns['check_growth_circuit_breaker'](types.SimpleNamespace(previous_date=None))
 print('breaker',prices,bounce,'orders',orders,'tracked',g.growth_current_holdings)

 assert orders == expected_orders, orders
 assert g.growth_current_holdings == expected_holdings, g.growth_current_holdings
