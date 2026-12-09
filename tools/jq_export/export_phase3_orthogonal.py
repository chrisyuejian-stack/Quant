# -*- coding: utf-8 -*-
"""
Phase 3 正交新大类资产扩容导出脚本（聚宽研究环境 Jupyter 一键直贴版）
================================================================================
在聚宽研究环境（Jupyter Notebook）新建一个 Cell，整段粘贴运行（预计 2~4 分钟，产出约 15~30 MB）。

导出内容（与现有 Mac mini 离线全景仓严格互补、零覆盖）：
  1. `px_phase3_etf.csv.gz`：全量 10 列日线（open/high/low/close/volume/money/high_limit/low_limit/paused + 真实前复权 factor 就地合并），覆盖 `2014-01-01` ~ 最新交易日：
     - **全市场上市公募 REITs**（自动从聚宽全量探测 5080xx.XSHG / 180xxx.XSHE 产权与特许经营权 REITs，~50~65 只）；
     - **全球能源 / 白银 / 黄金股 / 新兴市场 / 港股红利 / 跨境细分 QDII & LOF**（南方/嘉实原油、国投白银、印度基金、东南亚科技、沙特、标普油气、纳指科技/生物科技、港股红利/香港证券等）；
     - **中债/地方债/国开债/公司债精细久期阶梯**；
     - **A 股高辨识度补充因子与行业 ETF**（红利低波100、自由现金流、AI/软件、化工、钢铁、稀土、农业、养殖、家电、物流、国防、生物医药等）。
  2. `etf_phase3_nav_daily.csv.gz`：全部新增标的每日 `unit_nav` / `acc_nav` / `premium_rate_pct`，供引擎 T-2/T-1 防高溢价守卫使用。
  3. `securities_phase3.csv.gz`：新增标的上市/退市元数据。
  4. `macro_phase3_yields.csv.gz`：中债国债 1Y/3Y/5Y/10Y/30Y 收益率曲线（若聚宽 macro 表有权限则自动导出，无权限自动跳过不报错）。
  5. `phase3_manifest.json` + 自动打包 `jq_phase3_orthogonal.tar.gz`。

下载回 Mac mini 后部署命令（零覆盖、即插即用）：
  tar -xzf ~/Downloads/jq_phase3_orthogonal.tar.gz -C ~/jqsim/data/jq/
  rm -rf ~/jqsim/data/jq/.cache
================================================================================
"""
import builtins
import datetime as dt
import hashlib
import json
import os
import tarfile
import tempfile
import time

import numpy as np
import pandas as pd

OUT_DIR = 'jq_phase3_orthogonal'
TAR_NAME = 'jq_phase3_orthogonal.tar.gz'
START_DATE = '2014-01-01'

RAW_FIELDS = ['open', 'high', 'low', 'close', 'volume', 'money', 'high_limit', 'low_limit', 'paused']
FULL_FIELDS = RAW_FIELDS + ['factor']

# 严格与现有 PANORAMIC_ETF_UNIVERSE 互补的新增正交标的池（不存在或未上市的会自动跳过，绝不报错）
PHASE3_CURATED_UNIVERSE = {
    '全球原油·白银·黄金股': [
        '501018.XSHG',  # 南方原油 LOF (2016上市)
        '160723.XSHE',  # 嘉实原油 LOF (2018上市)
        '161129.XSHE',  # 原油基金 LOF (2016上市)
        '161226.XSHE',  # 国投白银 LOF (2015上市)
        '517520.XSHG',  # 黄金股 ETF
        '159562.XSHE',  # 黄金股 ETF 华夏
    ],
    '新兴市场·跨境细分QDII': [
        '164824.XSHE',  # 印度基金 LOF (2018上市，极低相关性!)
        '513730.XSHG',  # 东南亚科技 ETF
        '520830.XSHG',  # 沙特 ETF
        '159518.XSHE',  # 标普油气 ETF
        '513350.XSHG',  # 标普油气 ETF 富国
        '159509.XSHE',  # 纳指科技 ETF
        '513290.XSHG',  # 纳指生物科技 ETF
        '513300.XSHG',  # 纳斯达克 ETF 华夏
        '159655.XSHE',  # 标普 ETF 华夏
        '513880.XSHG',  # 日经225 ETF 华安
    ],
    '港股红利·港股垂直': [
        '513690.XSHG',  # 港股红利 ETF 博时
        '513950.XSHG',  # 恒生红利 ETF
        '159545.XSHE',  # 恒生红利低波 ETF
        '159691.XSHE',  # 港股红利 ETF 工银
        '513090.XSHG',  # 香港证券 ETF
        '513330.XSHG',  # 恒生互联网 ETF
    ],
    '债券细分久期与信用': [
        '511020.XSHG',  # 活跃国债 ETF (5Y)
        '511030.XSHG',  # 公司债 ETF (2019上市)
        '511060.XSHG',  # 5年地方债 ETF (2019上市)
        '511270.XSHG',  # 10年地方债 ETF (2018上市)
        '511100.XSHG',  # 基准国债 ETF
        '511130.XSHG',  # 30年国债 ETF 博时
        '159649.XSHE',  # 国开债 ETF 华安
        '159650.XSHE',  # 国开债 ETF 博时
        '159651.XSHE',  # 国开债券 ETF 平安
        '511580.XSHG',  # 国债政金债 ETF
    ],
    'A股正交因子与补充行业': [
        '515100.XSHG',  # 红利低波100 ETF
        '515180.XSHG',  # 红利100 ETF
        '159201.XSHE',  # 自由现金流 ETF
        '159819.XSHE',  # 人工智能 ETF
        '515230.XSHG',  # 软件 ETF
        '516160.XSHG',  # 新能源 ETF
        '516020.XSHG',  # 化工 ETF
        '515210.XSHG',  # 钢铁 ETF
        '516150.XSHG',  # 稀土 ETF
        '159865.XSHE',  # 养殖 ETF
        '159825.XSHE',  # 农业 ETF
        '159996.XSHE',  # 家电 ETF
        '516910.XSHG',  # 物流/交运 ETF
        '512670.XSHG',  # 国防 ETF
        '512290.XSHG',  # 生物医药 ETF
        '512070.XSHG',  # 证券保险 ETF (2014上市)
    ],
}


def _resolve_jq_api(name):
    if name in globals():
        return globals()[name]
    if hasattr(builtins, name):
        return getattr(builtins, name)
    for mod_name in ('jqdata', 'jqresearch.api', 'kuanke.user_space_api', 'jqdatasdk'):
        try:
            mod = __import__(mod_name, fromlist=[name])
            if hasattr(mod, name):
                return getattr(mod, name)
        except Exception:
            pass
    raise ImportError(f'Cannot resolve JoinQuant API: {name}')


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _save_gz(df, out_dir, name):
    os.makedirs(out_dir, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=out_dir, suffix='.tmp.gz')
    os.close(fd)
    dst = os.path.join(out_dir, name)
    try:
        df.to_csv(tmp, index=False, compression='gzip')
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return {'sha256': _sha256_file(dst), 'rows': int(len(df)), 'bytes': int(os.path.getsize(dst))}


def _discover_all_reits(get_all_securities):
    """自动探测聚宽中全部上市公募 REITs（5080xx.XSHG / 180xxx.XSHE）。"""
    reit_codes = set()
    for t in (['reits'], ['fund'], ['etf'], ['fja'], None):
        try:
            df = get_all_securities(types=t) if t is not None else get_all_securities()
            if df is None or len(df.index) == 0:
                continue
            for code in df.index:
                c = str(code)
                if c.startswith('5080') and c.endswith('.XSHG'):
                    reit_codes.add(c)
                elif c.startswith('180') and c.endswith('.XSHE'):
                    reit_codes.add(c)
            if t == ['reits'] and len(reit_codes) > 0:
                # 仍继续扫一遍 fund 以防少量 REITs 归在 fund 类
                continue
        except Exception:
            continue
    return sorted(reit_codes)


def _fetch_merged_ohlcv_factor(get_price, codes, lifetimes, start_dt, end_dt, batch_size=30):
    frames = []
    for i in range(0, len(codes), batch_size):
        batch = codes[i:i + batch_size]
        raw = get_price(
            batch, start_date=start_dt, end_date=end_dt,
            frequency='daily', fields=RAW_FIELDS, skip_paused=False, fq=None, panel=False,
        )
        if raw is None or raw.empty:
            continue
        if 'time' not in raw.columns:
            raw = raw.reset_index().rename(columns={'index': 'time'})
        raw['time'] = pd.to_datetime(raw['time']).dt.strftime('%Y-%m-%d')

        fac = get_price(
            batch, start_date=start_dt, end_date=end_dt,
            frequency='daily', fields=['factor'], skip_paused=False, fq='pre', panel=False,
        )
        if fac is not None and not fac.empty:
            if 'time' not in fac.columns:
                fac = fac.reset_index().rename(columns={'index': 'time'})
            fac['time'] = pd.to_datetime(fac['time']).dt.strftime('%Y-%m-%d')
            fac = fac[['time', 'code', 'factor']].drop_duplicates(['time', 'code'], keep='last')
            merged = raw.merge(fac, on=['time', 'code'], how='left')
        else:
            merged = raw.copy()
            merged['factor'] = 1.0

        merged['factor'] = merged['factor'].fillna(1.0)
        starts = {c: lifetimes[c][0] for c in batch}
        ends = {c: lifetimes[c][1] for c in batch}
        mask = (merged['time'] >= merged['code'].map(starts)) & (merged['time'] <= merged['code'].map(ends))
        merged = merged.loc[mask, ['time', 'code'] + FULL_FIELDS].dropna(subset=['close'])
        frames.append(merged)
    if not frames:
        return pd.DataFrame(columns=['time', 'code'] + FULL_FIELDS)
    out = pd.concat(frames, ignore_index=True).drop_duplicates(['time', 'code'], keep='last')
    out = out.sort_values(['time', 'code']).reset_index(drop=True)
    for col in FULL_FIELDS:
        if out[col].dtype == 'float64':
            out[col] = out[col].astype('float32')
    return out


def _fetch_nav_and_premium(get_extras, px_df, codes, start_dt, end_dt, batch_size=25):
    frames = []
    for i in range(0, len(codes), batch_size):
        batch = codes[i:i + batch_size]
        try:
            u_df = get_extras('unit_net_value', batch, start_date=start_dt, end_date=end_dt, df=True)
        except Exception:
            u_df = None
        try:
            a_df = get_extras('acc_net_value', batch, start_date=start_dt, end_date=end_dt, df=True)
        except Exception:
            a_df = None
        if u_df is None or u_df.empty:
            continue
        u_long = u_df.stack().reset_index()
        u_long.columns = ['time', 'code', 'unit_nav']
        u_long['time'] = pd.to_datetime(u_long['time']).dt.strftime('%Y-%m-%d')
        if a_df is not None and not a_df.empty:
            a_long = a_df.stack().reset_index()
            a_long.columns = ['time', 'code', 'acc_nav']
            a_long['time'] = pd.to_datetime(a_long['time']).dt.strftime('%Y-%m-%d')
            u_long = u_long.merge(a_long, on=['time', 'code'], how='left')
        else:
            u_long['acc_nav'] = np.nan
        frames.append(u_long)
    if not frames:
        return pd.DataFrame(columns=['time', 'code', 'unit_nav', 'acc_nav', 'premium_rate_pct'])
    nav_df = pd.concat(frames, ignore_index=True).drop_duplicates(['time', 'code'], keep='last')
    px_close = px_df[['time', 'code', 'close']].drop_duplicates(['time', 'code'], keep='last').rename(columns={'close': 'close_raw'})
    nav_df = nav_df.merge(px_close, on=['time', 'code'], how='left')
    close_arr = pd.to_numeric(nav_df['close_raw'], errors='coerce').values.astype(float)
    nav_arr = pd.to_numeric(nav_df['unit_nav'], errors='coerce').values.astype(float)
    valid = np.isfinite(close_arr) & np.isfinite(nav_arr) & (nav_arr > 0)
    nav_df['premium_rate_pct'] = np.where(valid, (close_arr / nav_arr - 1.0) * 100.0, np.nan)
    nav_df = nav_df[['time', 'code', 'unit_nav', 'acc_nav', 'premium_rate_pct']].sort_values(['time', 'code']).reset_index(drop=True)
    return nav_df


def _export_macro_yield_curve(start_dt, end_dt):
    """Best-effort 导出中债多期限国债收益率曲线（1Y/3Y/5Y/10Y/30Y）。"""
    try:
        macro = _resolve_jq_api('macro')
        query = _resolve_jq_api('query')
        if not hasattr(macro, 'MAC_BOND_YIELD_CURVE'):
            return pd.DataFrame()
        tbl = macro.MAC_BOND_YIELD_CURVE
        cols = [tbl.day]
        col_names = ['date']
        for attr, alias in [
            ('yield_1y', 'cn1y_yield_pct'),
            ('yield_3y', 'cn3y_yield_pct'),
            ('yield_5y', 'cn5y_yield_pct'),
            ('yield_10y', 'cn10y_yield_pct'),
            ('yield_30y', 'cn30y_yield_pct'),
        ]:
            if hasattr(tbl, attr):
                cols.append(getattr(tbl, attr))
                col_names.append(alias)
        if len(cols) <= 1:
            return pd.DataFrame()
        df = macro.run_query(query(*cols).filter(tbl.day >= start_dt, tbl.day <= end_dt))
        if df is None or df.empty:
            return pd.DataFrame()
        df.columns = col_names
        df['date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')
        return df.drop_duplicates('date', keep='last').sort_values('date').reset_index(drop=True)
    except Exception as exc:
        print(f'[WARN] macro_phase3_yields 跳过（非必需）: {exc}')
        return pd.DataFrame()


def main():
    t0 = time.time()
    get_price = _resolve_jq_api('get_price')
    get_extras = _resolve_jq_api('get_extras')
    get_security_info = _resolve_jq_api('get_security_info')
    get_all_securities = _resolve_jq_api('get_all_securities')
    get_trade_days = _resolve_jq_api('get_trade_days')

    today = dt.date.today()
    tdays = get_trade_days(start_date=START_DATE, end_date=today)
    end_dt = pd.to_datetime(tdays[-1]).strftime('%Y-%m-%d')
    print(f'=== Phase 3 正交新大类资产导出开始 ({START_DATE} ~ {end_dt}) ===')

    reit_codes = _discover_all_reits(get_all_securities)
    print(f'[1/5] 自动探测到全市场公募 REITs: {len(reit_codes)} 只')

    universe = dict(PHASE3_CURATED_UNIVERSE)
    universe['公募REITs全市场'] = reit_codes
    all_cands = list(dict.fromkeys(c for codes in universe.values() for c in codes))

    valid_codes = []
    lifetimes = {}
    sec_rows = []
    for c in all_cands:
        try:
            info = get_security_info(c)
        except Exception:
            info = None
        if info is None:
            continue
        s_dt = str(info.start_date)[:10]
        e_dt = str(info.end_date)[:10]
        if s_dt > end_dt or e_dt < START_DATE:
            continue
        valid_codes.append(c)
        lifetimes[c] = (s_dt, e_dt)
        sec_rows.append({
            'code': c,
            'display_name': str(getattr(info, 'display_name', c)),
            'name': str(getattr(info, 'name', c)),
            'start_date': s_dt,
            'end_date': e_dt,
            'type': str(getattr(info, 'type', 'etf')),
        })

    print(f'[2/5] 有效标的合计: {len(valid_codes)} 只（REITs {len([c for c in valid_codes if c in reit_codes])} + 新增ETF/LOF {len([c for c in valid_codes if c not in reit_codes])}）')

    px_df = _fetch_merged_ohlcv_factor(get_price, valid_codes, lifetimes, START_DATE, end_dt)
    print(f'[3/5] 导出日线+真实前复权因子: {len(px_df):,} 行, 覆盖 {px_df["code"].nunique()} 只标的')

    nav_df = _fetch_nav_and_premium(get_extras, px_df, valid_codes, START_DATE, end_dt)
    print(f'[4/5] 导出净值与场内溢价率: {len(nav_df):,} 行, 覆盖 {nav_df["code"].nunique() if not nav_df.empty else 0} 只标的')

    sec_df = pd.DataFrame(sec_rows)
    yields_df = _export_macro_yield_curve(START_DATE, end_dt)

    manifest = {
        'schema_version': 2,
        'phase': 'phase3_orthogonal',
        'exported_at': dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'start_date': START_DATE,
        'end_date': end_dt,
        'reits_count': len([c for c in valid_codes if c in reit_codes]),
        'total_codes': len(valid_codes),
        'universe': {k: [c for c in v if c in lifetimes] for k, v in universe.items()},
        'files': {},
    }
    manifest['files']['px_phase3_etf.csv.gz'] = _save_gz(px_df, OUT_DIR, 'px_phase3_etf.csv.gz')
    manifest['files']['etf_phase3_nav_daily.csv.gz'] = _save_gz(nav_df, OUT_DIR, 'etf_phase3_nav_daily.csv.gz')
    manifest['files']['securities_phase3.csv.gz'] = _save_gz(sec_df, OUT_DIR, 'securities_phase3.csv.gz')
    if not yields_df.empty:
        manifest['files']['macro_phase3_yields.csv.gz'] = _save_gz(yields_df, OUT_DIR, 'macro_phase3_yields.csv.gz')
        print(f'[+] 导出中债多期限收益率曲线: {len(yields_df):,} 行')

    m_path = os.path.join(OUT_DIR, 'phase3_manifest.json')
    with open(m_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # 自动打成单一 tar.gz 方便一键下载
    with tarfile.open(TAR_NAME, 'w:gz') as tf:
        for fname in sorted(os.listdir(OUT_DIR)):
            tf.add(os.path.join(OUT_DIR, fname), arcname=fname)
    tar_mb = os.path.getsize(TAR_NAME) / (1024 * 1024)
    print(f'[5/5] 全部完成! 耗时 {time.time() - t0:.1f}s -> 请在左侧文件栏下载: {TAR_NAME} ({tar_mb:.2f} MB)')
    print('Mac mini 解压命令: tar -xzf ~/Downloads/jq_phase3_orthogonal.tar.gz -C ~/jqsim/data/jq/ && rm -rf ~/jqsim/data/jq/.cache')


if __name__ == '__main__':
    main()
