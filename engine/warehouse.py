# -*- coding: utf-8 -*-
"""
Mac mini 本地量化数据湖查询与资产配置生命周期映射层 (Parquet + DuckDB/SQLite + 2018+ 标的生命周期表)。

特点：
1. 零守护进程：安装了 `duckdb` 时直接零拷贝对 Parquet / CSV.GZ 执行向量化 SQL；未安装时自动回退到内置 `sqlite3` 内存引擎，保证任何环境（含最小 CI）100% 可跑。
2. 严守实盘可交易性 vs 研究代理边界：提供 `ASSET_SLEEVE_LIFECYCLE`，在事件驱动引擎中默认按真实上市日切换当时高流动性老牌 ETF（如 2018-2019 红利腿用 `510880.XSHG`），在向量化研究层可选用底层指数扣费回溯并显式标记 `[INDEX_PROXY]`。
"""
import glob
import os
import sqlite3
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from .data_store import DataStore, _read_table, _to_str


# 2018+ 核心配置子腿生命周期映射：
# candidates 按优先级排列（优先选已上市且满足流动性的品种）；proxy_index 仅用于研究层长周期相关性回溯
ASSET_SLEEVE_LIFECYCLE: Dict[str, Dict[str, Any]] = {
    'A股大盘宽基': {
        'candidates': ['510300.XSHG', '159919.XSHE', '510050.XSHG'],
        'proxy_index': '000300.XSHG',
        'annual_fee_drag': 0.0020,
    },
    'A股中小盘成长': {
        'candidates': ['512100.XSHG', '510500.XSHG', '159915.XSHE'],
        'proxy_index': '000852.XSHG',
        'annual_fee_drag': 0.0025,
    },
    '红利低波价值': {
        # 510880 (2006上市) 完整覆盖 2018；512890 (2018-12上市) / 515080 (2019-12上市) 上市后可无缝衔接
        'candidates': ['512890.XSHG', '515080.XSHG', '510880.XSHG'],
        'proxy_index': '000922.XSHG',
        'annual_fee_drag': 0.0025,
    },
    '长久期利率债': {
        # 511260 十年国债 (2017-08上市) 完整覆盖 2018+；511010 五年国债 (2013上市) 兜底
        'candidates': ['511260.XSHG', '511010.XSHG', '511090.XSHG'],
        'proxy_index': None,
        'annual_fee_drag': 0.0020,
    },
    '可转债增强': {
        # 511380 可转债ETF (2020-04上市)；2018-2020.04 研究层由中证转债指数 000832.XSHG 扣费代理
        'candidates': ['511380.XSHG', '511180.XSHG'],
        'proxy_index': '000832.XSHG',
        'annual_fee_drag': 0.0025,
    },
    '黄金抗通胀': {
        # 518880 黄金ETF (2013上市) 完整覆盖 2018+
        'candidates': ['518880.XSHG', '159934.XSHE', '518800.XSHG'],
        'proxy_index': None,
        'annual_fee_drag': 0.0050,
    },
    '美股科技宽基': {
        # 513100 纳指 (2013上市) / 513500 标普 (2014上市) 完整覆盖 2018+
        'candidates': ['513100.XSHG', '513500.XSHG', '159941.XSHE'],
        'proxy_index': None,
        'annual_fee_drag': 0.0065,
    },
    '港股与海外分散': {
        # 159920 恒生ETF (2012上市) & 513050 中概互联 (2017-01上市) 完整覆盖 2018+；513180 恒科 2021 上市
        'candidates': ['513180.XSHG', '513050.XSHG', '159920.XSHE'],
        'proxy_index': None,
        'annual_fee_drag': 0.0060,
    },
    '现金货币管理': {
        'candidates': ['511880.XSHG', '511990.XSHG'],
        'proxy_index': None,
        'annual_fee_drag': 0.0,
    },
}


def resolve_tradable_sleeve(
    sleeve_name: str,
    as_of_date,
    ds: DataStore,
    min_avg_money_20d: float = 5_000_000.0,
) -> Optional[str]:
    """
    实盘严格可交易模式：在 `as_of_date` 为指定配置子腿选择当时已上市、未停牌且满足 20 日均成交额门槛的真实 ETF。
    绝不返回未上市标的或指数代码。
    """
    cfg = ASSET_SLEEVE_LIFECYCLE.get(sleeve_name)
    if not cfg:
        return None
    d_date = pd.Timestamp(as_of_date).date()
    d_str = d_date.strftime('%Y-%m-%d')

    for code in cfg['candidates']:
        info = ds.sec_info.get(code)
        if info is None:
            continue
        if info['start_date'] > d_date or info['end_date'] < d_date:
            continue
        if code not in ds.px_code_idx:
            continue
        px_df = ds.get_price(code, end_date=d_str, count=20, fields=['close', 'money', 'paused'], fq='pre')
        if px_df.empty:
            continue
        sub = px_df[px_df['code'] == code] if 'code' in px_df.columns else px_df
        if sub.empty or not np.isfinite(sub['close'].iloc[-1]):
            continue
        if float(sub['paused'].iloc[-1] or 0.0) > 0:
            continue
        avg_money = float(sub['money'].dropna().mean()) if sub['money'].notna().any() else 0.0
        if avg_money >= min_avg_money_20d:
            return code
    return None


def build_research_return_matrix(
    sleeves: Sequence[str],
    start_date: str,
    end_date: str,
    ds: DataStore,
    allow_index_proxy: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    为 `2018+` 离线研究构建多子腿日收益率矩阵 `(returns_df, source_audit_df)`：
    - 当某子腿已有真实上市 ETF 数据时，使用真实前复权日收益率并标记代码；
    - 当某子腿在早期尚未有 ETF 上市（如 2018-2020.03 的可转债 ETF）且 `allow_index_proxy=True` 时，
      采用 `proxy_index` 日收益率扣减 `annual_fee_drag / 244` 拼接，并在 `source_audit_df` 显式标记 `[INDEX_PROXY:<idx>]`。
    """
    days = [d.strftime('%Y-%m-%d') for d in ds.get_trade_days(start_date=start_date, end_date=end_date)]
    if not days:
        empty = pd.DataFrame()
        return empty, empty

    # 多取前 1 个交易日以便计算首日收益率
    all_td = ds.trade_day_strs
    first_pos = all_td.index(days[0]) if days[0] in all_td else 0
    fetch_start = all_td[first_pos - 1] if first_pos > 0 else days[0]

    ret_dict: Dict[str, pd.Series] = {}
    src_dict: Dict[str, pd.Series] = {}
    dt_index = pd.to_datetime(days)

    for s_name in sleeves:
        cfg = ASSET_SLEEVE_LIFECYCLE.get(s_name)
        if cfg is None:
            # 允许直接传入具体 ETF/证券代码
            candidates = [s_name]
            proxy_idx = None
            fee_drag = 0.0
        else:
            candidates = list(cfg['candidates'])
            proxy_idx = cfg.get('proxy_index')
            fee_drag = float(cfg.get('annual_fee_drag', 0.0))

        combined_ret = pd.Series(np.nan, index=dt_index, dtype=float)
        combined_src = pd.Series('', index=dt_index, dtype=object)

        for code in candidates:
            if code not in ds.px_code_idx:
                continue
            df = ds.get_price(code, start_date=fetch_start, end_date=end_date, fields=['close'], fq='pre', ref_date=end_date)
            if df.empty:
                continue
            s_close = df.set_index('time')['close'].sort_index()
            s_ret = s_close.pct_change().reindex(dt_index)
            fill_mask = combined_ret.isna() & s_ret.notna()
            combined_ret.loc[fill_mask] = s_ret.loc[fill_mask]
            combined_src.loc[fill_mask] = code

        if allow_index_proxy and proxy_idx and proxy_idx in ds.px_code_idx and combined_ret.isna().any():
            idf = ds.get_price(proxy_idx, start_date=fetch_start, end_date=end_date, fields=['close'], fq=None)
            if not idf.empty:
                i_close = idf.set_index('time')['close'].sort_index()
                i_ret = (i_close.pct_change() - fee_drag / 244.0).reindex(dt_index)
                p_mask = combined_ret.isna() & i_ret.notna()
                combined_ret.loc[p_mask] = i_ret.loc[p_mask]
                combined_src.loc[p_mask] = f'[INDEX_PROXY:{proxy_idx}]'

        ret_dict[s_name] = combined_ret
        src_dict[s_name] = combined_src

    return pd.DataFrame(ret_dict, index=dt_index), pd.DataFrame(src_dict, index=dt_index)


class WarehouseDB:
    """
    零运维本地列式数据仓与 SQL 分析引擎：
    - `convert_all_to_parquet()`：当 Mac mini 安装了 `pyarrow` 时，一键把 CSV/CSV.GZ 转为高速 Parquet；
    - `sql(query)`：优先使用 `duckdb` 直接查询 Parquet/CSV，未装 `duckdb` 时自动回退到 `sqlite3` 内存桥。
    """

    SINGLE_TABLES = (
        'trade_days',
        'trade_days_auto',
        'securities',
        'px_index_etf',
        'px_alloc_etf',
        'px_auto_daily',
        'etf_nav_daily',
        'etf_nav_auto_daily',
        'index_members_intervals',
        'industry_sw_l1',
        'is_st',
        'shibor_1w',
        'margin_total',
        'conbond_daily_median',
        'macro_erp_valuation',
        'macro_rates_daily',
        'macro_cn_pit',
    )

    def __init__(self, data_dir: Optional[str] = None, fallback_dir: Optional[str] = None):
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.data_dir = os.path.abspath(data_dir or os.environ.get('JQ_DATA_DIR', os.path.expanduser('~/jqsim/data')))
        self.fallback_dir = os.path.abspath(fallback_dir or os.path.join(repo_root, 'data', 'jq'))
        self.parquet_dir = os.path.join(self.data_dir, 'warehouse', 'parquet')
        self._sqlite_conn: Optional[sqlite3.Connection] = None
        self._sqlite_loaded: set = set()

    @staticmethod
    def has_parquet_engine() -> bool:
        try:
            import pyarrow  # noqa: F401
            return True
        except ImportError:
            return False

    @staticmethod
    def has_duckdb() -> bool:
        try:
            import duckdb  # noqa: F401
            return True
        except ImportError:
            return False

    def _locate_table_files(self) -> Dict[str, List[str]]:
        tables: Dict[str, List[str]] = {}
        for stem in self.SINGLE_TABLES:
            for base in (self.data_dir, self.fallback_dir):
                found = None
                for sub in (os.path.join('warehouse', 'parquet'), ''):
                    folder = os.path.join(base, sub) if sub else base
                    for ext in ('.parquet', '.csv.gz', '.csv'):
                        p = os.path.join(folder, stem + ext)
                        if os.path.isfile(p):
                            found = p
                            break
                    if found:
                        break
                if found:
                    tables[stem] = [found]
                    break

        for prefix in ('px_stock', 'fund'):
            by_key: Dict[str, str] = {}
            for base in (self.fallback_dir, self.data_dir):
                for sub in ('', os.path.join('warehouse', 'parquet')):
                    folder = os.path.join(base, sub) if sub else base
                    if not os.path.isdir(folder):
                        continue
                    for ext in ('.csv', '.csv.gz', '.parquet'):
                        for p in sorted(glob.glob(os.path.join(folder, f'{prefix}_20*{ext}'))):
                            if '.part_' in os.path.basename(p):
                                continue
                            k = os.path.basename(p).split('.')[0]
                            by_key[k] = p
            if by_key:
                tables[prefix] = [by_key[k] for k in sorted(by_key)]
        return tables

    def convert_all_to_parquet(self) -> Dict[str, Dict[str, Any]]:
        """Convert CSV/CSV.GZ tables in data_dir into Zstd Parquet files under warehouse/parquet/."""
        if not self.has_parquet_engine():
            raise RuntimeError('pyarrow is required for Parquet conversion (pip install pyarrow)')
        os.makedirs(self.parquet_dir, exist_ok=True)
        report: Dict[str, Dict[str, Any]] = {}
        for tname, paths in self._locate_table_files().items():
            for src in paths:
                if src.endswith('.parquet'):
                    continue
                stem = os.path.basename(src).removesuffix('.csv.gz').removesuffix('.csv')
                dst = os.path.join(self.parquet_dir, f'{stem}.parquet')
                df = pd.read_csv(src)
                df.to_parquet(dst, index=False, compression='zstd')
                report[stem] = {
                    'rows': int(len(df)),
                    'src_bytes': int(os.stat(src).st_size),
                    'parquet_bytes': int(os.stat(dst).st_size),
                }
        return report

    def sql(self, query: str, params: Optional[Sequence[Any]] = None) -> pd.DataFrame:
        """Execute analytical SQL over all available local warehouse tables."""
        tables = self._locate_table_files()
        if self.has_duckdb():
            import duckdb

            con = duckdb.connect(':memory:')
            try:
                for tname, paths in tables.items():
                    q_paths = ', '.join("'" + p.replace("'", "''") + "'" for p in paths)
                    reader = 'read_parquet' if all(p.endswith('.parquet') for p in paths) else 'read_csv_auto'
                    con.execute(f'CREATE OR REPLACE VIEW {tname} AS SELECT * FROM {reader}([{q_paths}], union_by_name=true)')
                if params:
                    return con.execute(query, list(params)).df()
                return con.execute(query).df()
            finally:
                con.close()

        # Zero-dependency stdlib sqlite3 fallback
        if self._sqlite_conn is None:
            self._sqlite_conn = sqlite3.connect(':memory:')
        q_lower = query.lower()
        for tname, paths in tables.items():
            if tname not in self._sqlite_loaded and tname in q_lower:
                frames = [_read_table(p) for p in paths]
                df = pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0]
                df.to_sql(tname, self._sqlite_conn, index=False, if_exists='replace')
                self._sqlite_loaded.add(tname)
        return pd.read_sql_query(query, self._sqlite_conn, params=params)

    def close(self):
        if self._sqlite_conn is not None:
            self._sqlite_conn.close()
            self._sqlite_conn = None
            self._sqlite_loaded.clear()
