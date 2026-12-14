# -*- coding: utf-8 -*-
"""
本地回测与 2018+ 离线研究数据层：
读取 ~/jqsim/data 与仓库 data/jq/（原生支持 Parquet / CSV.GZ / CSV 及本地每日四门对账增量表），
自动构建 .cache 二进制 float32 内存映射面板（mmap_mode='r'）。
"""
import bisect
import contextlib
import datetime as dt
import glob
import hashlib
import json
import os
import pickle
import re
import threading
import warnings
from typing import Any, Dict, Iterator, List, Optional, Sequence

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]

import numpy as np
import pandas as pd


@contextlib.contextmanager
def data_dir_lock(
    data_dir: Optional[str],
    lock_name: str = '.jqsim_data.lock',
    exclusive: bool = False,
) -> Iterator[None]:
    """Cross-process advisory file lock on data_dir so sync_daily, paper_runner, and mac_runner never race."""
    if not data_dir or fcntl is None:
        yield
        return
    os.makedirs(data_dir, exist_ok=True)
    lock_path = os.path.join(data_dir, lock_name)
    fh = open(lock_path, 'a+', encoding='utf-8')
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield
    finally:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


def _atomic_save_npy(path: str, arr: np.ndarray) -> None:
    tmp_path = f'{path}.tmp.{os.getpid()}.{threading.get_ident()}'
    try:
        with open(tmp_path, 'wb') as f:
            np.save(f, arr)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _atomic_dump_pickle(path: str, obj: Any) -> None:
    tmp_path = f'{path}.tmp.{os.getpid()}.{threading.get_ident()}'
    try:
        with open(tmp_path, 'wb') as f:
            pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


PRICE_FIELDS = [
    'open',
    'high',
    'low',
    'close',
    'volume',
    'money',
    'high_limit',
    'low_limit',
    'paused',
    'factor',
    'px_1030',
]

FUND_FIELDS = [
    'market_cap',
    'circulating_market_cap',
    'pe_ratio',
    'pb_ratio',
    'ps_ratio',
    'pcf_ratio',
    'dividend_ratio',
    'turnover_ratio',
    'roe',
    'roa',
    'gross_profit_margin',
    'net_profit_margin',
    'inc_revenue_year_on_year',
    'inc_net_profit_year_on_year',
    'inc_net_profit_to_shareholders_year_on_year',
    'ocf_to_revenue',
    'debt_to_assets',
]


def _to_date(val) -> dt.date:
    if isinstance(val, dt.datetime):
        return val.date()
    if isinstance(val, dt.date):
        return val
    return pd.Timestamp(val).date()


def _to_str(val) -> str:
    return _to_date(val).strftime('%Y-%m-%d')


def _read_table(
    path: str,
    usecols: Optional[Sequence[str]] = None,
    dtype: Optional[Dict[str, Any]] = None,
) -> pd.DataFrame:
    """Read Parquet or CSV(.gz) transparently."""
    if path.endswith('.parquet'):
        df = pd.read_parquet(path, columns=list(usecols) if usecols is not None else None)
        if dtype:
            for col, tp in dtype.items():
                if col in df.columns and tp is str:
                    df[col] = df[col].astype(str)
        return df
    try:
        return pd.read_csv(path, usecols=usecols, dtype=dtype)
    except pd.errors.EmptyDataError:
        return pd.DataFrame(columns=list(usecols) if usecols is not None else [])


class DataStore:
    def __init__(self, data_dir: Optional[str] = None, fallback_dir: Optional[str] = None):
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if data_dir is None:
            data_dir = os.environ.get('JQ_DATA_DIR', os.path.expanduser('~/jqsim/data'))
        if fallback_dir is None:
            fallback_dir = os.path.join(repo_root, 'data', 'jq')

        self.data_dir = os.path.abspath(data_dir)
        self.fallback_dir = os.path.abspath(fallback_dir)
        self.cache_dir = os.path.join(self.data_dir, '.cache')
        os.makedirs(self.cache_dir, exist_ok=True)

        try:
            self._initialize()
        except BaseException:
            self.close()
            raise

    def _initialize(self):
        self._load_trade_days()
        self._load_securities()
        self._load_is_st()
        self._load_index_members()
        self._load_industry()
        self._load_etf_nav()
        self._load_macro_and_conbond()
        self._load_price_panels()
        self._load_fund_panels()

    # ------------------------------------------------------------------
    # 文件查找（优先 data_dir，其次 fallback_dir，支持 .parquet / .csv.gz / .csv）
    # ------------------------------------------------------------------
    def _find_file(self, stem: str) -> Optional[str]:
        for base in [self.data_dir, self.fallback_dir]:
            if not base or not os.path.isdir(base):
                continue
            for sub in ('', os.path.join('warehouse', 'parquet')):
                folder = os.path.join(base, sub) if sub else base
                if not os.path.isdir(folder):
                    continue
                for ext in ('.parquet', '.csv.gz', '.csv'):
                    p = os.path.join(folder, stem + ext)
                    if os.path.isfile(p):
                        return p
        return None

    def _find_year_files(self, prefix: str) -> List[str]:
        found: Dict[str, str] = {}
        for base in [self.fallback_dir, self.data_dir]:
            if not base or not os.path.isdir(base):
                continue
            for sub in ('', os.path.join('warehouse', 'parquet')):
                folder = os.path.join(base, sub) if sub else base
                if not os.path.isdir(folder):
                    continue
                for pat in (f'{prefix}_*.csv', f'{prefix}_*.csv.gz', f'{prefix}_*.parquet'):
                    for p in sorted(glob.glob(os.path.join(folder, pat))):
                        bname = os.path.basename(p)
                        if '.part_' in bname:
                            continue
                        key = (
                            bname.removesuffix('.parquet')
                            .removesuffix('.csv.gz')
                            .removesuffix('.csv')
                        )
                        # Only match year/partition files like px_stock_2022, not px_index_etf_factor
                        if not re.fullmatch(rf'{re.escape(prefix)}_\d{{4}}', key):
                            continue
                        if key not in found or base == self.data_dir or p.endswith('.parquet'):
                            found[key] = p
        return [found[k] for k in sorted(found)]

    def _cache_signature(self, files):
        sig = [('schema', 3)]
        for path in sorted(files):
            digest = hashlib.sha256()
            with open(path, 'rb') as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b''):
                    digest.update(block)
            sig.append((os.path.realpath(path), os.stat(path).st_size, digest.hexdigest()))
        return tuple(sig)

    def _load_certified_manifest_shas(self) -> set:
        """Return SHA256 digests certified by warehouse_manifest.json / phase3_manifest.json (schema_version >= 2)."""
        certified = set()
        for base in (self.data_dir, self.fallback_dir):
            if not base:
                continue
            for mname in ('warehouse_manifest.json', 'phase3_manifest.json'):
                mpath = os.path.join(base, mname)
                if os.path.isfile(mpath):
                    try:
                        with open(mpath, 'r', encoding='utf-8') as f:
                            obj = json.load(f)
                        if isinstance(obj, dict) and int(obj.get('schema_version', 0)) >= 2:
                            for meta in (obj.get('files') or {}).values():
                                if isinstance(meta, dict) and meta.get('sha256'):
                                    certified.add(str(meta['sha256']))
                    except Exception:
                        pass
        return certified

    def close(self):
        for name in ('px_panels', 'fund_panels'):
            for arr in getattr(self, name, {}).values():
                mmap = getattr(arr, '_mmap', None)
                if mmap is not None and not mmap.closed:
                    mmap.close()
            setattr(self, name, {})

    def require_factors(self):
        if self.factor_overlay != 'full':
            raise ValueError(f'Real factors required: factor_overlay={self.factor_overlay}')

    # ------------------------------------------------------------------
    # 基础表加载
    # ------------------------------------------------------------------
    def _load_trade_days(self):
        p = self._find_file('trade_days')
        if not p:
            raise FileNotFoundError(f'Missing trade_days.csv[.gz] in {self.data_dir} or {self.fallback_dir}')
        df = _read_table(p)
        date_series = [pd.to_datetime(df['date']).dt.date]
        p_auto = self._find_file('trade_days_auto')
        if p_auto:
            try:
                dfa = _read_table(p_auto)
                if 'date' in dfa.columns and not dfa.empty:
                    date_series.append(pd.to_datetime(dfa['date']).dt.date)
            except Exception:
                pass
        merged_dates = sorted(set(pd.concat(date_series, ignore_index=True).dropna().tolist()))
        self.trade_days: List[dt.date] = list(merged_dates)
        self.trade_day_strs: List[str] = [d.strftime('%Y-%m-%d') for d in self.trade_days]
        self.day_to_idx: Dict[dt.date, int] = {d: i for i, d in enumerate(self.trade_days)}
        self.str_to_idx: Dict[str, int] = {s: i for i, s in enumerate(self.trade_day_strs)}
        cal_dates = list(merged_dates)
        p_cal = self._find_file('trade_days_calendar')
        if p_cal:
            try:
                dfc = _read_table(p_cal)
                if 'date' in dfc.columns and not dfc.empty:
                    cal_dates = sorted(set(cal_dates) | set(pd.to_datetime(dfc['date']).dt.date.dropna().tolist()))
            except Exception:
                pass
        self.calendar_trade_days: List[dt.date] = cal_dates

    def _load_securities(self):
        p = self._find_file('securities')
        if not p:
            raise FileNotFoundError(f'Missing securities.csv[.gz] in {self.data_dir} or {self.fallback_dir}')
        df = _read_table(p)
        p3 = self._find_file('securities_phase3')
        if p3:
            df3 = _read_table(p3)
            if not df3.empty:
                df = pd.concat([df, df3], ignore_index=True).drop_duplicates(subset=['code'], keep='first')
        df['start_date'] = pd.to_datetime(df['start_date']).dt.date
        df['end_date'] = pd.to_datetime(df['end_date']).dt.date
        self.securities_df = df.set_index('code')
        self.sec_info: Dict[str, dict] = {}
        for code, row in self.securities_df.iterrows():
            self.sec_info[str(code)] = {
                'code': str(code),
                'display_name': str(row['display_name']),
                'name': str(row['name']),
                'start_date': row['start_date'],
                'end_date': row['end_date'],
                'type': str(row['type']),
            }

    def _load_is_st(self):
        p = self._find_file('is_st')
        self.st_by_day: Dict[str, set] = {}
        self.has_is_st = p is not None
        if not p:
            return
        cache_p = os.path.join(self.cache_dir, 'is_st.pkl')
        sig = self._cache_signature([p])
        if os.path.isfile(cache_p):
            try:
                with open(cache_p, 'rb') as f:
                    obj = pickle.load(f)
                if obj.get('sig') == sig:
                    self.st_by_day = obj['data']
                    return
            except Exception:
                pass
        df = _read_table(p, dtype={'day': str, 'code': str})
        df['day'] = df['day'].astype(str).str.slice(0, 10)
        st_map: Dict[str, set] = {}
        for day, grp in df.groupby('day')['code']:
            st_map[str(day)] = set(grp.tolist())
        self.st_by_day = st_map
        try:
            with open(cache_p, 'wb') as f:
                pickle.dump({'sig': sig, 'data': st_map}, f, protocol=pickle.HIGHEST_PROTOCOL)
        except Exception:
            pass

    def _load_index_members(self):
        self.index_members: Dict[str, Dict[str, List[str]]] = {'000852.XSHG': {}}
        self.index_dates: Dict[str, List[str]] = {'000852.XSHG': []}
        self.index_intervals: Dict[str, pd.DataFrame] = {}

        # 1) Compact multi-index interval table (2017+ 000300 / 000905 / 000852 / 000922 / 399006 ...)
        int_p = self._find_file('index_members_intervals')
        if int_p:
            idf = _read_table(int_p, dtype={'index_code': str, 'code': str, 'in_date': str, 'out_date': str})
            if not idf.empty and {'index_code', 'code', 'in_date', 'out_date'}.issubset(idf.columns):
                idf['in_date'] = idf['in_date'].astype(str).str.slice(0, 10)
                idf['out_date'] = idf['out_date'].astype(str).str.slice(0, 10)
                for idx_code, grp in idf.groupby('index_code'):
                    self.index_intervals[str(idx_code)] = grp[['code', 'in_date', 'out_date']].reset_index(drop=True)

        # 2) Legacy daily snapshot files (e.g. index_members_000852_2022..2026)
        files = self._find_year_files('index_members_000852')
        if not files:
            return
        cache_p = os.path.join(self.cache_dir, 'index_000852.pkl')
        sig = self._cache_signature(files)
        if os.path.isfile(cache_p):
            try:
                with open(cache_p, 'rb') as f:
                    obj = pickle.load(f)
                if obj.get('sig') == sig:
                    self.index_members['000852.XSHG'] = obj['data']
                    self.index_dates['000852.XSHG'] = sorted(obj['data'].keys())
                    return
            except Exception:
                pass
        parts = [_read_table(p, dtype={'day': str, 'code': str}) for p in files]
        df = pd.concat(parts, ignore_index=True)
        df['day'] = df['day'].astype(str).str.slice(0, 10)
        members: Dict[str, List[str]] = {}
        for day, grp in df.groupby('day')['code']:
            members[str(day)] = grp.tolist()
        self.index_members['000852.XSHG'] = members
        self.index_dates['000852.XSHG'] = sorted(members.keys())
        try:
            with open(cache_p, 'wb') as f:
                pickle.dump({'sig': sig, 'data': members}, f, protocol=pickle.HIGHEST_PROTOCOL)
        except Exception:
            pass

    def _load_industry(self):
        p = self._find_file('industry_sw_l1')
        if p:
            df = _read_table(
                p,
                dtype={'code': str, 'industry_code': str, 'industry_name': str, 'in_date': str, 'out_date': str},
            )
            df['in_date'] = df['in_date'].astype(str).str.slice(0, 10)
            df['out_date'] = df['out_date'].astype(str).str.slice(0, 10)
            self.industry_sw_l1_df = df
        else:
            self.industry_sw_l1_df = pd.DataFrame()

    def _load_etf_nav(self):
        frames = []
        for stem in ('etf_nav_daily', 'etf_phase3_nav_daily', 'etf_nav_auto_daily'):
            p = self._find_file(stem)
            if p:
                df = _read_table(p, dtype={'time': str, 'code': str})
                df['time'] = df['time'].astype(str).str.slice(0, 10)
                frames.append(df)
        if frames:
            # Keep first (authoritative JQ etf_nav_daily wins over etf_nav_auto_daily on overlap)
            merged = pd.concat(frames, ignore_index=True)
            merged = merged.drop_duplicates(subset=['time', 'code'], keep='first')
            self.etf_nav_df = merged.sort_values(['time', 'code']).reset_index(drop=True)
        else:
            self.etf_nav_df = pd.DataFrame()

    def _load_macro_and_conbond(self):
        p = self._find_file('shibor_1w')
        if p:
            df = _read_table(p)
            df['day_date'] = pd.to_datetime(df['day']).dt.date
            self.shibor_df = df
        else:
            self.shibor_df = pd.DataFrame()

        p = self._find_file('margin_total')
        if p:
            df = _read_table(p)
            df['date_date'] = pd.to_datetime(df['date']).dt.date
            self.margin_df = df
        else:
            self.margin_df = pd.DataFrame()

        p = self._find_file('conbond_daily_median')
        if p:
            df = _read_table(p)
            df['date_date'] = pd.to_datetime(df['date']).dt.date
            self.conbond_median_df = df
        else:
            self.conbond_median_df = pd.DataFrame()

        def _canon_cb_codes(df: pd.DataFrame) -> pd.Series:
            raw = df['code'].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
            exch = df['exchange_code'].astype(str).str.strip().str.upper() if 'exchange_code' in df.columns else pd.Series('', index=df.index)
            out = []
            for c, ex in zip(raw.tolist(), exch.tolist()):
                if not c or c.lower() == 'nan':
                    out.append('')
                elif '.' in c:
                    if c.endswith('.SH'):
                        out.append(c[:-3] + '.XSHG')
                    elif c.endswith('.SZ'):
                        out.append(c[:-3] + '.XSHE')
                    else:
                        out.append(c)
                elif ex in ('XSHG', 'XSHE'):
                    out.append(f'{c}.{ex}')
                elif ex in ('SH', 'SSE'):
                    out.append(f'{c}.XSHG')
                elif ex in ('SZ', 'SZSE'):
                    out.append(f'{c}.XSHE')
                elif len(c) == 6 and c.isdigit():
                    out.append(f'{c}.XSHG' if c.startswith(('11', '13')) else (f'{c}.XSHE' if c.startswith('12') else c))
                else:
                    out.append(c)
            return pd.Series(out, index=df.index, dtype=str)

        p = self._find_file('conbond_basic_info')
        self.conbond_basic_df = _read_table(p) if p else pd.DataFrame()
        if not self.conbond_basic_df.empty and 'code' in self.conbond_basic_df.columns:
            self.conbond_basic_df['code'] = _canon_cb_codes(self.conbond_basic_df)
            name_col = next((c for c in ('short_name', 'display_name', 'bond_name', 'name') if c in self.conbond_basic_df.columns), None)
            for _, r in self.conbond_basic_df.iterrows():
                c_code = str(r['code'])
                if c_code and c_code not in self.sec_info:
                    dn = str(r[name_col]) if (name_col and pd.notna(r.get(name_col))) else c_code
                    self.sec_info[c_code] = {
                        'code': c_code,
                        'display_name': dn,
                        'name': dn,
                        'start_date': str(r.get('list_date', ''))[:10] if pd.notna(r.get('list_date')) else '',
                        'end_date': str(r.get('delist_date', r.get('maturity_date', '')))[:10] if pd.notna(r.get('delist_date', r.get('maturity_date'))) else '',
                        'type': 'bond',
                    }

        p = self._find_file('conbond_daily_convert')
        self.conbond_convert_df = _read_table(p) if p else pd.DataFrame()
        self.conbond_convert_by_date: Dict[str, pd.DataFrame] = {}
        if not self.conbond_convert_df.empty:
            if 'day' in self.conbond_convert_df.columns and 'date' not in self.conbond_convert_df.columns:
                self.conbond_convert_df = self.conbond_convert_df.rename(columns={'day': 'date'})
            if 'date' in self.conbond_convert_df.columns:
                self.conbond_convert_df['date'] = self.conbond_convert_df['date'].astype(str).str.slice(0, 10)
                if 'code' in self.conbond_convert_df.columns:
                    self.conbond_convert_df['code'] = _canon_cb_codes(self.conbond_convert_df)
                self.conbond_convert_by_date = {
                    str(d): g.reset_index(drop=True)
                    for d, g in self.conbond_convert_df.groupby('date', sort=False)
                }

        p = self._find_file('conbond_daily_price')
        self.conbond_price_df = _read_table(p) if p else pd.DataFrame()
        self.conbond_price_by_date: Dict[str, pd.DataFrame] = {}
        if not self.conbond_price_df.empty:
            if 'day' in self.conbond_price_df.columns and 'date' not in self.conbond_price_df.columns:
                self.conbond_price_df = self.conbond_price_df.rename(columns={'day': 'date'})
            if 'date' in self.conbond_price_df.columns:
                self.conbond_price_df['date'] = self.conbond_price_df['date'].astype(str).str.slice(0, 10)
            if 'code' in self.conbond_price_df.columns:
                self.conbond_price_df['code'] = _canon_cb_codes(self.conbond_price_df)
                name_col = next((c for c in ('name', 'short_name', 'display_name') if c in self.conbond_price_df.columns), None)
                if name_col:
                    for c_code, dn in self.conbond_price_df[['code', name_col]].drop_duplicates('code').itertuples(index=False):
                        if c_code and c_code not in self.sec_info:
                            disp = str(dn) if pd.notna(dn) else c_code
                            self.sec_info[c_code] = {
                                'code': c_code, 'display_name': disp, 'name': disp,
                                'start_date': '', 'end_date': '', 'type': 'bond',
                            }
                else:
                    for c_code in self.conbond_price_df['code'].unique():
                        if c_code and c_code not in self.sec_info:
                            self.sec_info[c_code] = {
                                'code': c_code, 'display_name': c_code, 'name': c_code,
                                'start_date': '', 'end_date': '', 'type': 'bond',
                            }
            if 'date' in self.conbond_price_df.columns:
                self.conbond_price_by_date = {
                    str(d): g.reset_index(drop=True)
                    for d, g in self.conbond_price_df.groupby('date', sort=False)
                }

        p = self._find_file('macro_erp_valuation')
        if p:
            df = _read_table(p)
            if 'date' in df.columns:
                df['date'] = df['date'].astype(str).str.slice(0, 10)
            self.macro_erp_df = df
        else:
            self.macro_erp_df = pd.DataFrame()

        # Global & CN daily rates / FX / VIX with strict cross-timezone available_at_cst guard
        p_rates = self._find_file('macro_rates_daily')
        if p_rates:
            rdf = _read_table(p_rates)
            if 'date' in rdf.columns:
                rdf['date'] = rdf['date'].astype(str).str.slice(0, 10)
            if 'available_at_cst' in rdf.columns:
                rdf['available_at_cst'] = rdf['available_at_cst'].astype(str)
            self.macro_rates_df = rdf.sort_values('date').reset_index(drop=True)
        else:
            self.macro_rates_df = pd.DataFrame()

        # Point-in-time CN monthly macro series with strict release_date guard
        p_pit = self._find_file('macro_cn_pit')
        if p_pit:
            pdf = _read_table(p_pit)
            for col in ('period_date', 'release_date'):
                if col in pdf.columns:
                    pdf[col] = pdf[col].astype(str).str.slice(0, 10)
            self.macro_pit_df = pdf.sort_values('release_date').reset_index(drop=True)
        else:
            self.macro_pit_df = pd.DataFrame()

    def get_macro_erp(self, date_str: str) -> Optional[dict]:
        if self.macro_erp_df.empty or 'date' not in self.macro_erp_df.columns:
            return None
        sub = self.macro_erp_df[self.macro_erp_df['date'] <= str(date_str)[:10]]
        if sub.empty:
            return None
        row = sub.iloc[-1].to_dict()
        return {k: (None if pd.isna(v) else v) for k, v in row.items()}

    def get_macro_rates(self, as_of_dt_cst) -> Dict[str, float]:
        """Return latest causal CN/US yields, FX, DXY & VIX strictly visible by as_of_dt_cst (Beijing time)."""
        if self.macro_rates_df.empty:
            return {}
        if isinstance(as_of_dt_cst, dt.datetime):
            cutoff_ts = as_of_dt_cst.strftime('%Y-%m-%d %H:%M:%S')
            cutoff_d = as_of_dt_cst.strftime('%Y-%m-%d')
        else:
            d_str = _to_str(as_of_dt_cst)
            cutoff_ts = f'{d_str} 23:59:59'
            cutoff_d = d_str

        df = self.macro_rates_df
        if 'available_at_cst' in df.columns:
            vis = df[df['available_at_cst'] <= cutoff_ts]
        else:
            vis = df[df['date'] <= cutoff_d]
        if vis.empty:
            return {}
        if 'indicator' in vis.columns and 'value' in vis.columns:
            latest = vis.drop_duplicates(subset=['indicator'], keep='last')
            return {
                str(r['indicator']): float(r['value'])
                for _, r in latest.iterrows()
                if pd.notna(r['value'])
            }
        row = vis.iloc[-1].to_dict()
        return {
            str(k): float(v)
            for k, v in row.items()
            if k not in ('date', 'available_at_cst') and pd.notna(v)
        }

    def get_macro_pit(self, as_of_date) -> Dict[str, dict]:
        """Return latest point-in-time CN macro indicators where release_date <= as_of_date (zero lookahead)."""
        if self.macro_pit_df.empty or 'release_date' not in self.macro_pit_df.columns:
            return {}
        d_str = _to_str(as_of_date)
        vis = self.macro_pit_df[self.macro_pit_df['release_date'] <= d_str]
        if vis.empty or 'indicator' not in vis.columns:
            return {}
        latest = vis.sort_values(['release_date', 'period_date']).drop_duplicates(subset=['indicator'], keep='last')
        out: Dict[str, dict] = {}
        for _, r in latest.iterrows():
            out[str(r['indicator'])] = {
                'period_date': str(r.get('period_date', '')),
                'release_date': str(r['release_date']),
                'value': float(r['value']) if pd.notna(r.get('value')) else None,
            }
        return out

    # ------------------------------------------------------------------
    # 行情面板 (N_days x N_codes float32)
    # ------------------------------------------------------------------
    def _load_price_panels(self):
        jq_px_files = []
        for stem in ('px_index_etf', 'px_alloc_etf', 'px_phase3_etf'):
            fpath = self._find_file(stem)
            if fpath:
                jq_px_files.append(fpath)
        jq_px_files.extend(self._find_year_files('px_stock'))

        auto_px_file = self._find_file('px_auto_daily')
        cb_px_file = self._find_file('conbond_daily_price')
        px_files = list(jq_px_files) + ([auto_px_file] if auto_px_file else [])

        factor_files = self._find_year_files('px_factor')
        for fstem in ('px_index_etf_factor', 'px_alloc_etf_factor', 'px_phase3_etf_factor'):
            ff = self._find_file(fstem)
            if ff:
                factor_files.append(ff)

        manifest_files = [
            p for p in [
                os.path.join(self.data_dir, 'warehouse_manifest.json'),
                os.path.join(self.fallback_dir, 'warehouse_manifest.json'),
                os.path.join(self.data_dir, 'phase3_manifest.json'),
                os.path.join(self.fallback_dir, 'phase3_manifest.json'),
            ]
            if p and os.path.isfile(p)
        ]
        sec_f = self._find_file('securities')
        sec_p3 = self._find_file('securities_phase3')
        all_src = px_files + factor_files + manifest_files + [x for x in (sec_f, sec_p3, cb_px_file) if x]
        meta_p = os.path.join(self.cache_dir, 'px_meta.pkl')
        sig = self._cache_signature(all_src)
        if cb_px_file:
            sig = f'{sig}|cb_canon_v2'

        if os.path.isfile(meta_p):
            try:
                with open(meta_p, 'rb') as f:
                    meta = pickle.load(f)
                if meta.get('sig') == sig and all(
                    os.path.isfile(os.path.join(self.cache_dir, f'px_{fld}.npy')) for fld in PRICE_FIELDS
                ):
                    self.factor_overlay = meta['factor_overlay']
                    if self.factor_overlay != 'full':
                        warnings.warn(f'WARN factor_overlay={self.factor_overlay}; not a verified reconciliation run', RuntimeWarning)
                    self.px_days: List[str] = meta['days']
                    self.px_codes: List[str] = meta['codes']
                    self.px_day_idx = {d: i for i, d in enumerate(self.px_days)}
                    self.px_code_idx = {c: i for i, c in enumerate(self.px_codes)}
                    self.px_panels = {
                        fld: np.load(os.path.join(self.cache_dir, f'px_{fld}.npy'), mmap_mode='r')
                        for fld in PRICE_FIELDS
                    }
                    return
            except Exception:
                pass

        if not px_files and not cb_px_file:
            self.factor_overlay = 'unity_placeholder'
            self.px_days, self.px_codes = [], []
            self.px_day_idx, self.px_code_idx = {}, {}
            self.px_panels = {}
            return

        certified_shas = self._load_certified_manifest_shas()

        def _file_is_certified(fpath: str) -> bool:
            if not certified_shas:
                return False
            targets = [fpath]
            if fpath.endswith('.parquet'):
                stem = os.path.basename(fpath).removesuffix('.parquet')
                cand_dirs = [
                    os.path.dirname(fpath),
                    os.path.dirname(os.path.dirname(os.path.dirname(fpath))),
                ]
                for cdir in cand_dirs:
                    for ext in ('.csv.gz', '.csv'):
                        sib = os.path.join(cdir, stem + ext)
                        if os.path.isfile(sib):
                            targets.append(sib)
            for cand in targets:
                h = hashlib.sha256()
                with open(cand, 'rb') as fh:
                    for blk in iter(lambda: fh.read(1024 * 1024), b''):
                        h.update(blk)
                if h.hexdigest() in certified_shas:
                    return True
            return False

        jq_dfs = []
        for p in jq_px_files:
            df = _read_table(p, dtype={'time': str, 'code': str})
            is_cert = _file_is_certified(p)
            for opt_col in PRICE_FIELDS:
                if opt_col not in df.columns:
                    df[opt_col] = np.nan
            df['__verified_factor'] = bool(is_cert)
            df = df[['time', 'code'] + PRICE_FIELDS + ['__verified_factor']]
            df['time'] = df['time'].astype(str).str.slice(0, 10)
            jq_dfs.append(df)

        if jq_dfs:
            jq_full = pd.concat(jq_dfs, ignore_index=True)
            jq_full = jq_full.drop_duplicates(subset=['time', 'code'], keep='last')
        else:
            jq_full = pd.DataFrame(columns=['time', 'code'] + PRICE_FIELDS + ['__verified_factor'])

        if auto_px_file:
            adf = _read_table(auto_px_file, dtype={'time': str, 'code': str})
            ver_col = (
                adf['factor_verified'].astype(float) > 0
                if 'factor_verified' in adf.columns
                else pd.Series(False, index=adf.index)
            )
            for opt_col in PRICE_FIELDS:
                if opt_col not in adf.columns:
                    adf[opt_col] = np.nan
            adf['__verified_factor'] = ver_col.to_numpy(dtype=bool)
            adf = adf[['time', 'code'] + PRICE_FIELDS + ['__verified_factor']]
            adf['time'] = adf['time'].astype(str).str.slice(0, 10)
            adf = adf.drop_duplicates(subset=['time', 'code'], keep='last')
            # Authoritative JoinQuant rows ALWAYS win over auto_daily on any overlapping (time, code)
            full = pd.concat([jq_full, adf], ignore_index=True)
            full = full.drop_duplicates(subset=['time', 'code'], keep='first')
        else:
            full = jq_full

        if cb_px_file and not self.conbond_price_df.empty and 'code' in self.conbond_price_df.columns:
            cbdf = self.conbond_price_df.copy()
            if 'date' in cbdf.columns and 'time' not in cbdf.columns:
                cbdf['time'] = cbdf['date'].astype(str).str.slice(0, 10)
            elif 'day' in cbdf.columns and 'time' not in cbdf.columns:
                cbdf['time'] = cbdf['day'].astype(str).str.slice(0, 10)
            if 'time' in cbdf.columns and 'close' in cbdf.columns:
                cbdf['code'] = cbdf['code'].astype(str)
                cbdf['close'] = pd.to_numeric(cbdf['close'], errors='coerce')
                cbdf = cbdf[cbdf['close'].notna() & (cbdf['close'] > 0)].copy()
                if not cbdf.empty:
                    for col in ('open', 'high', 'low'):
                        if col not in cbdf.columns:
                            cbdf[col] = cbdf['close']
                        else:
                            vals = pd.to_numeric(cbdf[col], errors='coerce')
                            cbdf[col] = vals.where(vals > 0).fillna(cbdf['close'])
                    has_vol = 'volume' in cbdf.columns
                    has_mny = 'money' in cbdf.columns
                    if has_vol:
                        cbdf['volume'] = pd.to_numeric(cbdf['volume'], errors='coerce').fillna(0.0)
                    else:
                        cbdf['volume'] = pd.to_numeric(cbdf['money'], errors='coerce').fillna(0.0) if has_mny else 0.0
                    if has_mny:
                        cbdf['money'] = pd.to_numeric(cbdf['money'], errors='coerce').fillna(0.0)
                    else:
                        cbdf['money'] = 0.0
                    cbdf['factor'] = 1.0
                    if has_vol or has_mny:
                        cbdf['paused'] = ((cbdf['volume'] <= 0.0) & (cbdf['money'] <= 0.0)).astype(float)
                    else:
                        cbdf['paused'] = 0.0
                    cbdf['high_limit'] = np.nan
                    cbdf['low_limit'] = np.nan
                    for opt_col in PRICE_FIELDS:
                        if opt_col not in cbdf.columns:
                            cbdf[opt_col] = np.nan
                    # Convertible bond prices are not equity-split adjusted (native factor=1.0)
                    cbdf['__verified_factor'] = True
                    cbdf = cbdf[['time', 'code'] + PRICE_FIELDS + ['__verified_factor']]
                    cbdf = cbdf.drop_duplicates(subset=['time', 'code'], keep='last')
                    full = pd.concat([full, cbdf], ignore_index=True)
                    full = full.drop_duplicates(subset=['time', 'code'], keep='first')

        days = sorted(full['time'].unique().tolist())
        codes = sorted(full['code'].unique().tolist())
        day_idx = {d: i for i, d in enumerate(days)}
        code_idx = {c: i for i, c in enumerate(codes)}

        di = pd.Index(days).get_indexer(full['time'])
        ci = pd.Index(codes).get_indexer(full['code'])
        panels: Dict[str, np.ndarray] = {}
        for fld in PRICE_FIELDS:
            arr = np.full((len(days), len(codes)), np.nan, dtype=np.float32)
            arr[di, ci] = full[fld].to_numpy(dtype=np.float32)
            panels[fld] = arr

        coverage = np.zeros(panels['factor'].shape, dtype=bool)
        # 1) Rows explicitly certified by warehouse_manifest v2 or 4-gate verified auto_daily
        ver_mask = full['__verified_factor'].to_numpy(dtype=bool)
        if ver_mask.any():
            v_di, v_ci = di[ver_mask], ci[ver_mask]
            f_vals = panels['factor'][v_di, v_ci]
            coverage[v_di, v_ci] = np.isfinite(f_vals) & (f_vals > 0)

        # 2) Non-unity native factors identify a genuinely adjusted native series, including its unity tail.
        native_real = np.any(np.isfinite(panels['factor']) & (panels['factor'] != 1), axis=0)
        coverage[:, native_real] = np.isfinite(panels['factor'][:, native_real]) & (panels['factor'][:, native_real] > 0)

        # 3) Supplemental factor tables override factor panel
        if factor_files:
            fdf_list = [_read_table(p, usecols=['time', 'code', 'factor'], dtype={'time': str, 'code': str}) for p in factor_files]
            fdf = pd.concat(fdf_list, ignore_index=True)
            fdf['time'] = fdf['time'].astype(str).str.slice(0, 10)
            if fdf.duplicated(['time', 'code']).any():
                raise ValueError('Duplicate factor keys')
            if not (np.isfinite(fdf['factor']) & (fdf['factor'] > 0)).all():
                raise ValueError('Factors must be finite and positive')
            fdf = fdf[fdf['time'].isin(day_idx) & fdf['code'].isin(code_idx)]
            fdi = pd.Index(days).get_indexer(fdf['time'])
            fci = pd.Index(codes).get_indexer(fdf['code'])
            factors = fdf['factor'].to_numpy(dtype=np.float32)
            if not (np.isfinite(factors) & (factors > 0)).all():
                raise ValueError('Factors exceed panel precision range')
            panels['factor'][fdi, fci] = factors
            coverage[fdi, fci] = True

        required = np.isfinite(panels['close']) | np.isfinite(panels['open'])
        for code, i in code_idx.items():
            if self.sec_info.get(code, {}).get('type') == 'index':
                required[:, i] = False
        n = int(required.sum())
        covered = int((coverage & required).sum())
        self.factor_overlay = 'full' if n > 0 and covered == n else ('partial' if covered else 'unity_placeholder')
        if self.factor_overlay != 'full':
            warnings.warn(f'WARN factor_overlay={self.factor_overlay}; not a verified reconciliation run', RuntimeWarning)

        with data_dir_lock(self.cache_dir, '.cache_write.lock', exclusive=True):
            for fld, arr in panels.items():
                _atomic_save_npy(os.path.join(self.cache_dir, f'px_{fld}.npy'), arr)
            _atomic_dump_pickle(
                meta_p,
                {'sig': sig, 'days': days, 'codes': codes, 'factor_overlay': self.factor_overlay},
            )

        self.px_days = days
        self.px_codes = codes
        self.px_day_idx = day_idx
        self.px_code_idx = code_idx
        self.px_panels = {
            fld: np.load(os.path.join(self.cache_dir, f'px_{fld}.npy'), mmap_mode='r')
            for fld in PRICE_FIELDS
        }

    # ------------------------------------------------------------------
    # 基本面估值+财务面板 (N_days x N_codes float32)
    # ------------------------------------------------------------------
    def _load_fund_panels(self):
        fund_files = self._find_year_files('fund')
        meta_p = os.path.join(self.cache_dir, 'fund_meta.pkl')
        sig = self._cache_signature(fund_files)

        if os.path.isfile(meta_p):
            try:
                with open(meta_p, 'rb') as f:
                    meta = pickle.load(f)
                if meta.get('sig') == sig and all(
                    os.path.isfile(os.path.join(self.cache_dir, f'fund_{fld}.npy')) for fld in FUND_FIELDS
                ):
                    self.fund_days: List[str] = meta['days']
                    self.fund_codes: List[str] = meta['codes']
                    self.fund_day_idx = {d: i for i, d in enumerate(self.fund_days)}
                    self.fund_code_idx = {c: i for i, c in enumerate(self.fund_codes)}
                    self.fund_panels = {
                        fld: np.load(os.path.join(self.cache_dir, f'fund_{fld}.npy'), mmap_mode='r')
                        for fld in FUND_FIELDS
                    }
                    return
            except Exception:
                pass

        if not fund_files:
            self.fund_days, self.fund_codes = [], []
            self.fund_day_idx, self.fund_code_idx = {}, {}
            self.fund_panels = {}
            return

        dfs = []
        for p in fund_files:
            df = _read_table(p, dtype={'day': str, 'code': str})
            df['day'] = df['day'].astype(str).str.slice(0, 10)
            dfs.append(df)
        full = pd.concat(dfs, ignore_index=True)
        full = full.drop_duplicates(subset=['day', 'code'], keep='last')

        days = sorted(full['day'].unique().tolist())
        codes = sorted(full['code'].unique().tolist())
        day_idx = {d: i for i, d in enumerate(days)}
        code_idx = {c: i for i, c in enumerate(codes)}

        di = pd.Index(days).get_indexer(full['day'])
        ci = pd.Index(codes).get_indexer(full['code'])
        panels: Dict[str, np.ndarray] = {}
        for fld in FUND_FIELDS:
            arr = np.full((len(days), len(codes)), np.nan, dtype=np.float32)
            if fld in full.columns:
                arr[di, ci] = full[fld].to_numpy(dtype=np.float32)
            panels[fld] = arr

        with data_dir_lock(self.cache_dir, '.cache_write.lock', exclusive=True):
            for fld, arr in panels.items():
                _atomic_save_npy(os.path.join(self.cache_dir, f'fund_{fld}.npy'), arr)
            _atomic_dump_pickle(meta_p, {'sig': sig, 'days': days, 'codes': codes})

        self.fund_days = days
        self.fund_codes = codes
        self.fund_day_idx = day_idx
        self.fund_code_idx = code_idx
        self.fund_panels = {
            fld: np.load(os.path.join(self.cache_dir, f'fund_{fld}.npy'), mmap_mode='r')
            for fld in FUND_FIELDS
        }

    # ------------------------------------------------------------------
    # 查询接口（供 jq_compat 与离线研究工具调用）
    # ------------------------------------------------------------------
    def get_trade_days(self, start_date=None, end_date=None, count=None) -> np.ndarray:
        days = self.trade_days
        if end_date is not None:
            ed = _to_date(end_date)
            days = [d for d in days if d <= ed]
        if start_date is not None:
            sd = _to_date(start_date)
            days = [d for d in days if d >= sd]
        if count is not None and start_date is None:
            days = days[-int(count):]
        return np.array(days, dtype=object)

    def get_index_stocks(self, index_symbol: str, date_val) -> List[str]:
        ds = _to_str(date_val)
        members = self.index_members.get(index_symbol, {})
        if ds in members:
            return list(members[ds])
        dates = self.index_dates.get(index_symbol, [])
        if dates:
            pos = bisect.bisect_right(dates, ds) - 1
            if pos >= 0:
                return list(members[dates[pos]])
        idf = getattr(self, 'index_intervals', {}).get(index_symbol)
        if idf is not None and not idf.empty:
            sub = idf[(idf['in_date'] <= ds) & (idf['out_date'] >= ds)]
            return sorted(sub['code'].unique().tolist())
        return []

    def get_industry(self, codes: Sequence[str], date_val) -> Dict[str, Dict[str, Dict[str, str]]]:
        ds = _to_str(date_val)
        out: Dict[str, Dict[str, Dict[str, str]]] = {str(c): {} for c in codes}
        df = getattr(self, 'industry_sw_l1_df', pd.DataFrame())
        if df.empty:
            return out
        code_set = set(out.keys())
        sub = df[df['code'].isin(code_set) & (df['in_date'] <= ds) & (df['out_date'] >= ds)]
        for _, r in sub.iterrows():
            out[str(r['code'])]['sw_l1'] = {
                'industry_code': str(r['industry_code']),
                'industry_name': str(r['industry_name']),
            }
        return out

    def get_etf_nav(self, code: str, date_val) -> Optional[Dict[str, float]]:
        df = getattr(self, 'etf_nav_df', pd.DataFrame())
        if df.empty:
            return None
        ds = _to_str(date_val)
        sub = df[(df['code'] == str(code)) & (df['time'] <= ds)]
        if sub.empty:
            return None
        row = sub.iloc[-1]
        return {
            'time': str(row['time']),
            'unit_nav': float(row['unit_nav']) if pd.notna(row.get('unit_nav')) else float('nan'),
            'acc_nav': float(row['acc_nav']) if pd.notna(row.get('acc_nav')) else float('nan'),
            'premium_rate_pct': float(row['premium_rate_pct']) if pd.notna(row.get('premium_rate_pct')) else float('nan'),
        }

    def get_etf_nav_matrix(
        self,
        field: str,
        codes: Sequence[str],
        start_date=None,
        end_date=None,
        count: Optional[int] = None,
    ) -> pd.DataFrame:
        col_map = {
            'unit_net_value': 'unit_nav',
            'acc_net_value': 'acc_nav',
            'premium_rate': 'premium_rate_pct',
        }
        col = col_map.get(field, field)
        days = [d.strftime('%Y-%m-%d') for d in self.get_trade_days(start_date=start_date, end_date=end_date, count=count)]
        idx = pd.to_datetime(days)
        df = getattr(self, 'etf_nav_df', pd.DataFrame())
        if df.empty or not days or col not in df.columns:
            return pd.DataFrame(np.nan, index=idx, columns=list(codes))
        sub = df[df['code'].isin(codes) & (df['time'] >= days[0]) & (df['time'] <= days[-1])]
        piv = sub.pivot(index='time', columns='code', values=col)
        piv = piv.reindex(index=days, columns=list(codes))
        piv.index = idx
        return piv

    def is_st_on(self, code: str, date_val) -> bool:
        return code in self.st_by_day.get(_to_str(date_val), ())

    def get_px_scalar(self, code: str, date_str: str, field: str) -> float:
        di = self.px_day_idx.get(date_str)
        ci = self.px_code_idx.get(code)
        if di is None or ci is None or field not in self.px_panels:
            return float('nan')
        return float(self.px_panels[field][di, ci])

    def get_price(
        self,
        security,
        start_date=None,
        end_date=None,
        count=None,
        fields=None,
        fq='pre',
        ref_date=None,
    ) -> pd.DataFrame:
        if fields is None:
            fields = ['open', 'close', 'volume', 'money']
        elif isinstance(fields, str):
            fields = [fields]

        codes = [security] if isinstance(security, str) else list(security)
        if not self.px_days or not codes:
            return pd.DataFrame(columns=['time', 'code'] + list(fields))

        if end_date is not None:
            ed_str = _to_str(end_date)
            end_i = bisect.bisect_right(self.px_days, ed_str)
        else:
            end_i = len(self.px_days)

        if start_date is not None:
            sd_str = _to_str(start_date)
            start_i = bisect.bisect_left(self.px_days, sd_str)
        elif count is not None:
            start_i = max(0, end_i - int(count))
        else:
            start_i = 0

        if end_i <= start_i:
            return pd.DataFrame(columns=['time', 'code'] + list(fields))

        valid_codes = [c for c in codes if c in self.px_code_idx]
        if not valid_codes:
            return pd.DataFrame(columns=['time', 'code'] + list(fields))

        ci_arr = np.array([self.px_code_idx[c] for c in valid_codes], dtype=np.int64)
        n_d = end_i - start_i
        n_c = len(valid_codes)
        day_slice = self.px_days[start_i:end_i]
        times = pd.to_datetime(day_slice)

        # 复权比例计算（use_real_price 动态前复权以 ref_date 为基准）
        adj_ratio = None
        if fq == 'pre':
            ref_str = _to_str(ref_date) if ref_date is not None else self.px_days[end_i - 1]
            ref_i = self.px_day_idx.get(ref_str)
            if ref_i is None:
                ref_pos = bisect.bisect_right(self.px_days, ref_str) - 1
                ref_i = max(0, ref_pos)
            f_mat = np.asarray(self.px_panels['factor'][start_i:end_i, :][:, ci_arr], dtype=np.float64)
            f_ref = np.asarray(self.px_panels['factor'][ref_i, ci_arr], dtype=np.float64)
            valid_f = np.isfinite(f_mat) & np.isfinite(f_ref[None, :]) & (f_ref[None, :] > 0)
            adj_ratio = np.where(valid_f, f_mat / np.where(f_ref[None, :] > 0, f_ref[None, :], 1.0), 1.0)
        elif fq == 'post':
            adj_ratio = np.asarray(self.px_panels['factor'][start_i:end_i, :][:, ci_arr], dtype=np.float64)

        data = {
            'time': np.repeat(times.values, n_c),
            'code': np.tile(np.array(valid_codes, dtype=object), n_d),
        }
        price_cols = {'open', 'high', 'low', 'close', 'high_limit', 'low_limit', 'px_1030'}
        for fld in fields:
            if fld not in self.px_panels:
                data[fld] = np.full(n_d * n_c, np.nan, dtype=np.float64)
                continue
            mat = np.asarray(self.px_panels[fld][start_i:end_i, :][:, ci_arr], dtype=np.float64)
            if adj_ratio is not None and fld in price_cols:
                mat = mat * adj_ratio
            data[fld] = mat.reshape(-1)

        return pd.DataFrame(data)

    def get_fundamentals_day(self, date_val, codes: Optional[Sequence[str]] = None) -> pd.DataFrame:
        if not self.fund_days:
            return pd.DataFrame()
        ds = _to_str(date_val)
        di = self.fund_day_idx.get(ds)
        if di is None:
            pos = bisect.bisect_right(self.fund_days, ds) - 1
            if pos < 0:
                return pd.DataFrame()
            di = pos

        if codes is not None:
            valid = [c for c in codes if c in self.fund_code_idx]
            if not valid:
                return pd.DataFrame()
            ci_arr = np.array([self.fund_code_idx[c] for c in valid], dtype=np.int64)
            out = {'code': valid}
            for fld in FUND_FIELDS:
                out[fld] = np.asarray(self.fund_panels[fld][di, ci_arr], dtype=np.float64)
            return pd.DataFrame(out)

        out = {'code': self.fund_codes}
        for fld in FUND_FIELDS:
            out[fld] = np.asarray(self.fund_panels[fld][di, :], dtype=np.float64)
        df = pd.DataFrame(out)
        # 过滤掉当日完全无记录的股票（以 market_cap 非空为准）
        return df[df['market_cap'].notna()].reset_index(drop=True)
