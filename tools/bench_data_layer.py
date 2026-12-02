# 数据层实测：python3 -I tools/bench_data_layer.py <放有 px_stock_2025.csv.gz / px_stock_2026.csv.gz 的目录>  （在仓库根目录运行）
import sys, time, resource, numpy as np, pandas as pd
D = sys.argv[1]
def rss(): return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
t=time.time(); df = pd.concat([pd.read_csv(f'{D}/px_stock_{y}.csv.gz', parse_dates=['time']) for y in (2025,2026)])
print('read_csv 两个文件: %.1fs  rows=%d  codes=%d  days=%d  峰值内存 %.0fMB'%(time.time()-t,len(df),df.code.nunique(),df.time.nunique(),rss()))
print('文件 csv 行宽估计: 列', list(df.columns))
# 面板化：每个字段一个 (日期 x 代码) float32 矩阵
t=time.time()
codes=np.array(sorted(df.code.unique())); days=np.array(sorted(df.time.unique()))
ci=pd.Index(codes).get_indexer(df.code); di=pd.Index(days).get_indexer(df.time)
panels={}
for f in ['open','close','volume','money','high_limit','low_limit','paused','factor']:
    a=np.full((len(days),len(codes)),np.nan,dtype=np.float32); a[di,ci]=df[f].to_numpy(dtype=np.float32); panels[f]=a
print('面板化: %.1fs  每个字段 %.0fMB  8个字段合计 %.0fMB (%d天 x %d只)'%(time.time()-t,panels['close'].nbytes/1e6,sum(p.nbytes for p in panels.values())/1e6,len(days),len(codes)))
# 落盘 + mmap 载入
t=time.time(); 
for f,a in panels.items(): np.save(f'{D}/{f}.npy',a)
print('np.save 8 个面板: %.2fs'%(time.time()-t))
t=time.time(); m={f:np.load(f'{D}/{f}.npy',mmap_mode='r') for f in panels}; x=float(np.nansum(m['close'][-80:, :430]))
print('mmap 载入 + 取最近80天x430只: %.4fs'%(time.time()-t))
# 模拟策略每个调仓日的取数：80天 x 430只 close+money
t=time.time()
for _ in range(1000):
    s=np.asarray(m['close'][100:180, :430]); u=np.asarray(m['money'][100:180,:430]); r=s[-1]/s[-21]-1; v=np.nanstd(np.diff(s,axis=0)/s[:-1],axis=0)
print('1000 次(80天x430只 取数+算收益/波动): %.2fs  -> 每次 %.2fms'%(time.time()-t,(time.time()-t)))
# 策略里最慢的 python 循环形态：对 5500 只证券逐个 .loc + 逐个访问对象属性
sec=pd.read_csv('data/jq/securities.csv'); sec=sec[sec.type=='stock'].set_index('code'); sec['start_date']=pd.to_datetime(sec['start_date'])
t=time.time()
n=0
for s_ in sec.index:
    sd=sec.loc[s_,'start_date']; n+= (sd<pd.Timestamp('2025-06-01'))
print('get_base_stock_pool 同款循环 (%d 只逐个 .loc): %.2fs'%(len(sec),time.time()-t))
class CD:
    __slots__=('paused','last_price','high_limit','low_limit','name')
    def __init__(s,i): s.paused=bool(m['paused'][-1,i]); s.last_price=float(m['open'][-1,i]); s.high_limit=float(m['high_limit'][-1,i]); s.low_limit=float(m['low_limit'][-1,i]); s.name='x'
t=time.time(); k=0
for i in range(len(codes)):
    c=CD(i); k+= (not c.paused) and c.last_price<c.high_limit and c.last_price>c.low_limit
print('filter_trade_status 同款循环 (%d 只轻量对象): %.2fs'%(len(codes),time.time()-t))
print('最终峰值内存 %.0fMB'%rss())
