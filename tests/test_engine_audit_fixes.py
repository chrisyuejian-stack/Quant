"""Regression cases from the independent audits and plan_engine_fixes A--F."""
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from engine.data_store import DataStore, FUND_FIELDS
from engine.jq_compat import JQRuntime, OrderCost, FixedSlippage, Position, Portfolio, query, ColumnProxy
from engine.backtester import run_backtest, _apply_corporate_action, _infer_share_multiplier, _compute_metrics
from engine.artifacts import _read_position_df, _build_positions, _build_curve, _build_transactions
from engine.reconcile import reconcile
from runner.prepare_data import copy_single_files
from tools.jq_export.export_factor_supplement import export_blocks, validate_factors, publish, check_overlap

ROOT = Path(__file__).resolve().parents[1]
CODE = '515880.XSHG'
DAYS = ['2025-01-02','2025-01-03','2025-01-06','2025-01-07']


@pytest.fixture
def data(tmp_path):
    path = tmp_path/'data'; path.mkdir()
    pd.DataFrame({'date':DAYS}).to_csv(path/'trade_days.csv',index=False)
    pd.DataFrame([dict(code=c,type=t,display_name='ST OLD',name='old',start_date='2000-01-01',end_date='2200-01-01')
                  for c,t in [(CODE,'etf'),('000852.XSHG','index')]]).to_csv(path/'securities.csv',index=False)
    rows=[]
    for i,day in enumerate(DAYS):
        for code in [CODE,'000852.XSHG']:
            px=10+i if code==CODE else 100
            rows.append(dict(time=day,code=code,open=px,close=px,volume=1e7,money=1e8,
                             high_limit=px*1.1,low_limit=px*.9,paused=0,factor=1))
    pd.DataFrame(rows).to_csv(path/'px_index_etf.csv',index=False)
    pd.DataFrame([dict(day=day,code=CODE,**{f:i+1 for f in FUND_FIELDS}) for i,day in enumerate(DAYS)]).to_csv(path/'fund_2025.csv',index=False)
    return path


@pytest.fixture
def runtime(data,tmp_path):
    ds=DataStore(str(data),str(tmp_path/'empty'))
    rt=JQRuntime(ds)
    rt.context.current_dt=dt.datetime(2025,1,6,10,30)
    rt.context.previous_date=dt.date(2025,1,3)
    yield rt
    ds.close()


def change_prices(data,**columns):
    p=data/'px_index_etf.csv';frame=pd.read_csv(p);mask=frame.code==CODE
    for col,values in columns.items():
        if col in frame:
            frame[col]=frame[col].astype(float)
        frame.loc[mask,col]=values
    frame.to_csv(p,index=False)


def strategy(tmp_path,body):
    path=tmp_path/'strategy.py'
    path.write_text("""from jqdata import *
def initialize(c):
    set_benchmark('000852.XSHG')
    set_slippage(FixedSlippage(0),type='all')
    set_order_cost(OrderCost(open_tax=0,close_tax=0,open_commission=0,close_commission=0,min_commission=0),type='fund')
    run_daily(trade,time='10:30')
def trade(c):
"""+''.join('    '+line+'\n' for line in body.splitlines()),encoding='utf-8')
    return str(path)


def test_clock_prices_and_summary(data,tmp_path):
    out=tmp_path/'out'
    summary=run_backtest(strategy(tmp_path,f"order('{CODE}',100)"),DAYS[1],DAYS[-1],data_dir=str(data),out_dir=str(out))
    assert pd.read_csv(out/'transaction.csv')['成交价'].tolist()==[11,12,13]
    assert summary['price_sources']==['open']
    assert summary['factor_overlay']=='unity_placeholder'


def test_callbacks_sorted_and_1030_snapshot(data,tmp_path):
    change_prices(data,px_1030=[20,21,22,23],high_limit=[40]*4)
    path=tmp_path/'multi.py'
    path.write_text(f"""from jqdata import *
def initialize(c):
    g.times=[]
    run_daily(late,time='10:30')
    run_daily(early,time='09:30')
def early(c):
    g.times.append('early')
    assert get_current_data()['{CODE}'].last_price == 11
def late(c):
    g.times.append('late')
    assert g.times == ['early','late']
    assert get_current_data()['{CODE}'].last_price == 21
""")
    result=run_backtest(str(path),DAYS[1],DAYS[1],data_dir=str(data))
    assert result['price_sources']==['open','px_1030']


@pytest.mark.parametrize('end',[None,'2025-01-06','2025-01-07',dt.datetime(2025,1,6,10,30)])
def test_price_clamps_preserve_today_factor(data,tmp_path,end):
    change_prices(data,open=[30,30,10,10],close=[30,30,10,10],factor=[1,1,3,3])
    ds=DataStore(str(data),str(tmp_path/'empty'));rt=JQRuntime(ds)
    try:
        rt.context.current_dt=dt.datetime(2025,1,6,10,30);rt.context.previous_date=dt.date(2025,1,3)
        frame=rt.get_price(CODE,end_date=end,count=1,fields=['close'])
        assert frame.index[-1].date()==dt.date(2025,1,3)
        assert frame.iloc[-1,0]==pytest.approx(10)
        assert rt.get_current_data()[CODE].last_price==10
        assert rt.get_price(CODE,start_date='2025-01-06',fields=['close']).empty
        assert rt.get_price(CODE,start_date='2025-01-02',fields=['close']).index[-1].date()==dt.date(2025,1,3)
        rt.context.current_dt=dt.datetime(2025,1,6,15)
        assert rt.get_price(CODE,end_date='2030-01-01',fields=['close']).index[-1].date()==dt.date(2025,1,6)
    finally:ds.close()


def test_all_historical_apis_clamp(runtime):
    rt=runtime
    assert rt.get_fundamentals(query(rt.valuation.market_cap),date='2025-01-07').market_cap.tolist()==[2]
    assert rt.get_valuation([CODE],end_date='2025-01-07',count=1,fields=['market_cap']).market_cap.tolist()==[2]
    rt.ds.index_members={'idx':{DAYS[1]:['old'],DAYS[3]:['future']}}
    rt.ds.index_dates={'idx':[DAYS[1],DAYS[3]]}
    assert rt.get_index_stocks('idx',date=DAYS[3])==['old']
    rt.ds.margin_df=pd.DataFrame({'date':DAYS,'fin_sec_value':[1,2,3,4]})
    assert rt.run_query(query(rt.finance.STK_MT_TOTAL)).fin_sec_value.tolist()==[1,2]
    rt.ds.shibor_df=pd.DataFrame({'day':DAYS,'interest_rate':[1,2,3,4]})
    assert rt.run_query(query(rt.macro.MAC_LEND_RATE)).interest_rate.tolist()==[1,2]
    assert rt.get_valuation([CODE],start_date=DAYS[3],fields=['market_cap']).empty


def test_mid_and_minute_reject(runtime):
    runtime.price_mode='mid'
    with pytest.raises(ValueError,match='avoid_future_data=False'):runtime.get_current_data()
    runtime.set_option('avoid_future_data',False)
    assert runtime.get_current_data()[CODE].last_price==12
    for frequency in ['minute','1m']:
        with pytest.raises(NotImplementedError):runtime.get_price(CODE,frequency=frequency)


@pytest.mark.parametrize('yield_rate',[.09,.10,.15,.20])
def test_high_cash_yields_keep_shares(yield_rate):
    pf=Portfolio(1000);pos=Position('stock');pos.total_amount=1000;pos.avg_cost=10
    result=_apply_corporate_action('stock',pos,pf,1/(1-yield_rate),10,'stock')
    assert result['share_mult']==1
    assert pos.total_amount==1000
    assert pf.available_cash==pytest.approx(1000+10000*yield_rate)


def test_rounded_stock_step_and_nonstandard_etf():
    assert _infer_share_multiplier(1.0975,'stock')==1.1
    with pytest.warns(RuntimeWarning,match='Nonstandard'):
        assert _infer_share_multiplier(1.23,'fund')==1


@pytest.mark.parametrize('ratio,shares',[(.5,3),(.995,100),(.98,101),(.25,3)])
def test_reverse_split_conserves_value(ratio,shares):
    pf=Portfolio(0);pos=Position('x');pos.total_amount=shares;pos.avg_cost=10;pf.positions['x']=pos
    _apply_corporate_action('x',pos,pf,ratio,10,'fund')
    expected=int(np.floor(shares*ratio+1e-9))
    assert pos.total_amount==expected or expected==0 and 'x' not in pf.positions
    value=(pf.positions['x'].total_amount*10/ratio if 'x' in pf.positions else 0)+pf.available_cash
    assert value==pytest.approx(shares*10)
    assert pf.available_cash>=0


def test_missing_historical_close_never_creates_shares():
    pf=Portfolio(0);pos=Position('x');pos.total_amount=1000;pos.avg_cost=10
    with pytest.warns(RuntimeWarning,match='missing valid'):
        _apply_corporate_action('x',pos,pf,1.02,float('nan'),'fund')
    assert pos.total_amount==1000 and pf.available_cash==0


def test_paused_nan_close_searches_history(data,tmp_path):
    change_prices(data,open=[10,10,9.8,9.8],close=[10,np.nan,9.8,9.8],factor=[.98,.98,1,1])
    path=tmp_path/'hold.py'
    path.write_text(f"""from jqdata import *
def initialize(c):
    run_daily(trade,time='10:30')
def trade(c):
    if str(c.current_dt.date()) == '2025-01-02':
        order('{CODE}',1000)
    if str(c.current_dt.date()) == '2025-01-06':
        assert contextless(c)
def contextless(c):
    return c.portfolio.positions['{CODE}'].total_amount == 1000 and c.portfolio.available_cash > 90000
""")
    # Cash dividend, not synthetic extra shares, despite a missing immediately previous close.
    run_backtest(str(path),DAYS[0],DAYS[2],data_dir=str(data))


def test_overlay_states_cache_hash_and_close(data,tmp_path):
    empty=str(tmp_path/'none')
    ds=DataStore(str(data),empty);assert ds.factor_overlay=='unity_placeholder'
    with pytest.raises(ValueError):ds.require_factors()
    oldsig=ds._cache_signature([str(data/'px_index_etf.csv')]);handle=ds.px_panels['factor']._mmap
    ds.close();assert handle.closed
    f=pd.DataFrame({'time':DAYS,'code':[CODE]*4,'factor':[.5,.5,1,1]})
    f.iloc[:1].to_csv(data/'px_index_etf_factor.csv.gz',index=False,compression='gzip')
    ds=DataStore(str(data),empty);assert ds.factor_overlay=='partial';ds.close()
    f.to_csv(data/'px_index_etf_factor.csv.gz',index=False,compression='gzip')
    ds=DataStore(str(data),empty);assert ds.factor_overlay=='full';ds.require_factors();ds.close()
    # Same size and same mtime cannot defeat the cache fingerprint.
    path=data/'px_index_etf.csv';stat=path.stat();raw=path.read_bytes();path.write_bytes(raw.replace(b'100000000.0',b'200000000.0'))
    os.utime(path,ns=(stat.st_atime_ns,stat.st_mtime_ns))
    if raw==path.read_bytes():
        path.write_bytes(raw.replace(b'100000000',b'200000000'));os.utime(path,ns=(stat.st_atime_ns,stat.st_mtime_ns))
    ds=DataStore(str(data),empty);assert oldsig!=ds._cache_signature([str(path)]);ds.close()


def test_strict_flags_and_finally_close(data,tmp_path,monkeypatch):
    path=strategy(tmp_path,'pass')
    for kwargs in [{'require_real_factors':True},{}]:
        if not kwargs:monkeypatch.setenv('JQSIM_REQUIRE_FACTORS','1')
        with pytest.raises(ValueError,match='Real factors required'):run_backtest(path,DAYS[1],DAYS[2],data_dir=str(data),**kwargs)
    monkeypatch.delenv('JQSIM_REQUIRE_FACTORS')
    calls=[];original=DataStore.close
    def close(ds):
        handles=[x._mmap for x in getattr(ds,'px_panels',{}).values()]
        original(ds);calls.append(all(h.closed for h in handles))
    monkeypatch.setattr(DataStore,'close',close)
    with pytest.raises(RuntimeError):run_backtest(strategy(tmp_path,"raise RuntimeError('test')"),DAYS[1],DAYS[2],data_dir=str(data))
    assert calls==[True]


def test_prepare_hash_replaces_same_size_and_unshadows_gzip(tmp_path):
    src=tmp_path/'src';dst=tmp_path/'dst';src.mkdir();dst.mkdir()
    (src/'px_factor_2025.csv').write_text('new1');(dst/'px_factor_2025.csv').write_text('old1')
    (dst/'px_factor_2025.csv.gz').write_bytes(b'oldgzip')
    copy_single_files([str(src)],str(dst))
    assert (dst/'px_factor_2025.csv').read_text()=='new1'
    assert not (dst/'px_factor_2025.csv.gz').exists()
    stamp=(dst/'px_factor_2025.csv').stat().st_mtime_ns
    copy_single_files([str(src)],str(dst));assert (dst/'px_factor_2025.csv').stat().st_mtime_ns==stamp


def test_prepare_require_factors_cli(data,tmp_path):
    result=subprocess.run([sys.executable,'runner/prepare_data.py','--src',str(data),'--dst',str(tmp_path/'prepared'),'--repo-data',str(tmp_path/'empty'),'--require-factors'],cwd=ROOT,capture_output=True,text=True)
    assert result.returncode!=0 and 'factor_overlay' in result.stderr


def test_export_block_failure_and_validation(tmp_path):
    calls=[]
    def fetch(codes,**kwargs):
        calls.append(codes)
        if len(calls)==2:raise RuntimeError('block failure')
        return pd.DataFrame({'time':['2025-01-02']*len(codes),'code':codes,'factor':[1]*len(codes)})
    with pytest.raises(RuntimeError):
        frame=export_blocks([str(i) for i in range(201)],DAYS[0],DAYS[-1],fetch)
        publish(frame,str(tmp_path),'px_factor_2025.csv.gz')
    assert not list(tmp_path.glob('*'))
    good=pd.DataFrame({'time':[DAYS[0]],'code':[CODE],'factor':[1.]})
    for invalid in [pd.concat([good,good]),good.assign(factor=0),good.assign(factor=np.nan),good.assign(factor=np.inf)]:
        with pytest.raises(ValueError):validate_factors(invalid)
    meta=publish(good,str(tmp_path),'px_factor_2025.csv.gz')
    assert meta['rows']==1 and len(meta['sha256'])==64
    assert not list(tmp_path.glob('*.tmp.gz'))
    assert check_overlap(good,good)['max_relative_error']==0
    with pytest.raises(ValueError):check_overlap(good,good.assign(factor=2))
    with pytest.raises(ValueError):check_overlap(good,good.assign(time='2026-01-02'))


def test_query_st_target_and_gross_pnl(runtime):
    rt=runtime;rt.ds.has_is_st=True;rt.ds.st_by_day={DAYS[2]:set()}
    assert not rt.get_current_data()[CODE].is_st
    assert 'ST' not in rt.get_current_data()[CODE].name
    rt.ds.st_by_day[DAYS[2]]={CODE};rt._current_data_cache=None
    assert rt.get_current_data()[CODE].is_st
    assert rt.get_fundamentals(query(rt.valuation.code).filter(False)).empty
    with pytest.raises(TypeError):query(rt.valuation.code).filter('ignored?')
    expr=ColumnProxy('valuation','x')!=0
    assert expr.evaluate(pd.DataFrame({'x':[np.nan,0,1]})).tolist()==[False,False,True]
    rt.slippages['fund']=FixedSlippage(0);rt.order_costs['fund']=OrderCost(open_tax=0,close_tax=0,open_commission=0,close_commission=.01,min_commission=0)
    pos=Position(CODE);pos.total_amount=100;pos.closeable_amount=100;pos.avg_cost=10;rt.context.portfolio.positions[CODE]=pos
    cash=rt.context.portfolio.available_cash
    order=rt.order(CODE,-100);assert order.status=='held'
    assert rt.transactions[-1]['平仓盈亏']==200
    assert rt.context.portfolio.available_cash==cash+1200-12


def test_target_uses_last_price_then_cash_limits(runtime):
    rt=runtime;rt.ds.px_panels={k:np.array(v) for k,v in rt.ds.px_panels.items()}
    i=rt.ds.px_day_idx[DAYS[2]];j=rt.ds.px_code_idx[CODE]
    rt.ds.px_panels['open'][i,j]=3.33
    rt.ds.px_panels['high_limit'][i,j]=4
    rt.ds.px_panels['low_limit'][i,j]=0
    rt.context.portfolio.available_cash=100000
    order=rt.order_target_value(CODE,10000)
    assert order.amount==3000 and order.filled==3000 and order.status=='held'
    rt.context.portfolio.available_cash=500
    order=rt.order(CODE,1000)
    assert order.filled==100 and order.status=='filled'
    rt.context.portfolio.available_cash=1
    assert rt.order(CODE,100) is None


def test_synthetic_conbond_never_becomes_candidate(runtime):
    rt=runtime;rt.ds.conbond_median_df=pd.DataFrame({'date':[DAYS[1]],'premium_median':[20.],'price_median':[110.]})
    rt.ds.conbond_convert_df=pd.DataFrame();rt.ds.conbond_price_df=pd.DataFrame()
    frame=rt.run_query(query(rt.bond.CONBOND_DAILY_PRICE).filter(rt.bond.CONBOND_DAILY_PRICE.date==dt.date(2025,1,3)))
    assert frame['close'].median()==110 and 'code' not in frame
    assert rt.run_query(query(rt.bond.CONBOND_DAILY_PRICE)).empty
    assert rt.order('MEDIAN.CB',100) is None
    assert any('跳过双低清单' in line for line in rt.log.lines)


def test_metrics_first_day_and_segment(runtime,tmp_path):
    result=pd.DataFrame({'策略收益':[-10,-20],'基准收益':[0,0]},index=pd.to_datetime(['2023-01-03','2023-01-04']))
    summary=_compute_metrics(result,pd.DataFrame(),100000,runtime)
    assert summary['max_drawdown_pct']==-20
    assert summary['annual']['2023']['max_dd_pct']==-20
    assert summary['segments']['bear_2023_2024']['strategy_pct']==-20
    daily=np.array([-.1,.8/.9-1])
    assert summary['sharpe_rf0']==pytest.approx(round(daily.mean()/daily.std(ddof=1)*np.sqrt(244),3))
    result.assign(时间=['2023-01-03','2023-01-04'],**{'超额收益(%)':[0,0]}).to_csv(tmp_path/'result.csv',index=False)
    assert _build_curve(str(tmp_path),'id',None,100000)['drawdown']==[-10,-20]


def truth_run(tmp_path):
    path=tmp_path/'truth';path.mkdir();prefix=ROOT/'track1_live/backtests/v2.19'
    for suffix in ['result','transaction','position','log']:
        ext='txt' if suffix=='log' else 'csv'
        shutil.copy(str(prefix)+f'_{suffix}.{ext}',path/f'{suffix}.{ext}')
    return path,str(prefix)


def test_reconcile_quantity_amount_fee_calendar_and_signal_gates(tmp_path):
    path,ref=truth_run(tmp_path)
    assert reconcile(str(path),ref)['passed'] is True
    tx=pd.read_csv(path/'transaction.csv');tx['成交数量']='100股';tx.to_csv(path/'transaction.csv',index=False)
    report=reconcile(str(path),ref)
    assert report['transactions']['recall_pct']==100 and report['transactions']['max_qty_diff']>0
    assert report['passed'] is False
    shutil.copy(ref+'_transaction.csv',path/'transaction.csv')
    tx=pd.read_csv(path/'transaction.csv');tx.loc[0,'手续费']+=1;tx.to_csv(path/'transaction.csv',index=False)
    assert reconcile(str(path),ref)['transactions']['passed'] is False
    tx.loc[0,'手续费']-=1;tx.loc[0,'成交额']+=10;tx.to_csv(path/'transaction.csv',index=False)
    assert reconcile(str(path),ref)['transactions']['max_amount_diff']==10
    shutil.copy(ref+'_transaction.csv',path/'transaction.csv')
    result=pd.read_csv(path/'result.csv');result.iloc[1:].to_csv(path/'result.csv',index=False)
    assert reconcile(str(path),ref)['curve']['calendar_match'] is False
    shutil.copy(ref+'_result.csv',path/'result.csv')
    (path/'log.txt').write_text('')
    assert reconcile(str(path),ref)['signals']['passed'] is False


def test_empty_transactions_and_cash_first_latest_empty(data,tmp_path):
    path=tmp_path/'out'
    run_backtest(strategy(tmp_path,'pass'),DAYS[1],DAYS[2],data_dir=str(data),out_dir=str(path))
    assert pd.read_csv(path/'transaction.csv').empty
    assert _build_transactions(str(path),'id')['summary']['total_count']==0
    (path/'transaction.csv').write_text('\n')
    assert _build_transactions(str(path),'id')['items']==[]
    report=reconcile(str(path),str(ROOT/'track1_live/backtests/v2.19'))
    assert report['passed'] is False and report['transactions']['local_tx_count']==0
    source=ROOT/'track1_live/backtests/v2.19_position.csv'
    lines=source.read_text().splitlines();cash=next(i for i,line in enumerate(lines) if ',Cash,' in line)
    (path/'position.csv').write_text('\n'.join([lines[0],lines[cash],*lines[1:cash],*lines[cash+1:]])+'\n')
    frame=_read_position_df(str(path/'position.csv'))
    row=frame[frame['标的'].str.contains('002899',na=False)].iloc[0]
    assert row['仓位占比']=='7.58%' and row['总资产']=='99904.5'
    result=_build_positions(str(path),'id',['2099-01-01'])
    assert result['latest_snapshot']==[] and result['weights']['现金']==[100.]


def test_merged_upload_keeps_priority_over_repository_csv(tmp_path):
    from runner.prepare_data import merge_parts
    upload=tmp_path/'upload';fallback=tmp_path/'fallback';dest=tmp_path/'dest'
    for directory in [upload,fallback,dest]:directory.mkdir()
    import gzip
    payload=gzip.compress(b'new upload')
    (upload/'px_factor_2025.csv.gz.part_aa').write_bytes(payload)
    (fallback/'px_factor_2025.csv').write_text('old repo copy')
    merge_parts([str(upload),str(fallback)],str(dest),{})
    copy_single_files([str(upload),str(fallback)],str(dest))
    assert (dest/'px_factor_2025.csv.gz').read_bytes()==payload
    assert not (dest/'px_factor_2025.csv').exists()


def test_factor_manifest_is_copied_and_verified(tmp_path):
    src=tmp_path/'src';dest=tmp_path/'dst';src.mkdir();dest.mkdir()
    frame=pd.DataFrame({'time':[DAYS[0]],'code':[CODE],'factor':[1.]})
    meta=publish(frame,str(src),'px_factor_2025.csv.gz')
    manifest={'version':1,'files':{'px_factor_2025.csv.gz':meta},'overlap_checks':[]}
    (src/'factor_manifest.json').write_text(json.dumps(manifest))
    copy_single_files([str(src)],str(dest))
    assert json.loads((dest/'factor_manifest.json').read_text())==manifest
    manifest['files']['px_factor_2025.csv.gz']['sha256']='bad'
    (src/'factor_manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match='manifest mismatch'):copy_single_files([str(src)],str(dest))


def test_export_script_fails_nonzero_without_partial_annual(tmp_path):
    # Standalone research script gets an injected fake jqdata, never live credentials.
    (tmp_path/'jqdata.py').write_text("""import pandas as pd
class Info:
    start_date='2000-01-01'
    end_date='2200-01-01'
def get_security_info(c): return Info()
def get_all_securities(types):
    return pd.DataFrame({'start_date':['2000-01-01'],'end_date':['2200-01-01']},index=['STOCK'])
def get_trade_days(**kwargs):return ['2022-01-04']
def get_price(codes,**kwargs):
    if 'STOCK' in codes: raise RuntimeError('injected block failure')
    return pd.DataFrame({'time':['2022-01-04']*len(codes),'code':codes,'factor':[1.]*len(codes)})
""")
    env=dict(os.environ,PYTHONPATH=str(tmp_path))
    result=subprocess.run([sys.executable,str(ROOT/'tools/jq_export/export_factor_supplement.py')],cwd=tmp_path,env=env,capture_output=True,text=True)
    assert result.returncode!=0 and 'injected block failure' in result.stderr
    assert not (tmp_path/'jq_factor_export/px_factor_2022.csv.gz').exists()
    assert not (tmp_path/'jq_factor_export/factor_manifest.json').exists()
    assert not list((tmp_path/'jq_factor_export').glob('*.tmp.gz'))


def test_rounding_split_boundary_still_conserves_account():
    pf=Portfolio(0);pos=Position('x');pos.total_amount=1000;pos.avg_cost=10
    _apply_corporate_action('x',pos,pf,1.0975,10,'stock')
    assert pos.total_amount==1100
    assert pos.total_amount*10/1.0975+pf.available_cash==pytest.approx(10000,abs=.01)


def test_export_rejects_silently_missing_active_code():
    lifetime={CODE:('2000-01-01','2200-01-01')}
    def fetch(*a,**k):return pd.DataFrame(columns=['time','code','factor'])
    with pytest.raises(ValueError,match='Incomplete factor block'):
        export_blocks([CODE],DAYS[0],DAYS[-1],fetch,lifetime,DAYS)


def test_st_name_fallback_only_without_snapshot(runtime):
    rt=runtime;rt.ds.has_is_st=False
    assert rt.get_current_data()[CODE].is_st  # Master name ST OLD is the documented fallback.
    rt.ds.has_is_st=True;rt.ds.st_by_day={};rt._current_data_cache=None
    assert not rt.get_current_data()[CODE].is_st


def test_null_rhs_and_missing_open_do_not_leak_close(runtime):
    expr=ColumnProxy('valuation','x')!=np.nan
    assert expr.evaluate(pd.DataFrame({'x':[1,np.nan]})).tolist()==[False,False]
    rt=runtime;rt.ds.px_panels={key:np.array(value) for key,value in rt.ds.px_panels.items()}
    rt.ds.px_panels['open'][rt.ds.px_day_idx[DAYS[2]],rt.ds.px_code_idx[CODE]]=np.nan
    unit=rt.get_current_data()[CODE]
    assert unit.paused and np.isnan(unit.last_price)
