# -*- coding: utf-8 -*-
"""
本地回测数据层（读取 ~/jqsim/data 与仓库 data/jq/，自动构建 .cache 二进制面板）。
"""
import datetime as dt
import glob
import os
import pickle
import hashlib
import warnings
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

PRICE_FIELDS = ['open', 'close', 'volume', 'money', 'high_limit', 'low_limit', 'paused', 'factor', 'px_1030']
FUND_FIELDS = [
    'market_cap',
    'circulating_market_cap',
    'pe_ratio',
    'pb_ratio',
    'turnover_ratio',
    'roe',
    'roa',
    'gross_profit_margin',
    'net_profit_margin',
]


def _to_date(val) -> dt.date:
    if isinstance(val, dt.datetime):
        return val.date()
    if isinstance(val, dt.date):
        return val
    return pd.Timestamp(val).date()


def _to_str(val) -> str:
    return _to_date(val).strftime('%Y-%m-%d')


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
        self._load_macro_and_conbond()
        self._load_price_panels()
        self._load_fund_panels()

    # ------------------------------------------------------------------
    # 文件查找（优先 data_dir，其次 fallback_dir，支持 .csv / .csv.gz）
    # ------------------------------------------------------------------
    def _find_file(self, stem: str) -> Optional[str]:
        candidates = []
        for base in [self.data_dir, self.fallback_dir]:
            if not base or not os.path.isdir(base):
                continue
            for ext in ['.csv.gz', '.csv']:
                p = os.path.join(base, stem + ext)
                if os.path.isfile(p):
                    candidates.append(p)
        return candidates[0] if candidates else None

    def _find_year_files(self, prefix: str) -> List[str]:
        found = {}
        for base in [self.fallback_dir, self.data_dir]:
            if not base or not os.path.isdir(base):
                continue
            for pat in [f'{prefix}_*.csv', f'{prefix}_*.csv.gz']:
                for p in sorted(glob.glob(os.path.join(base, pat))):
                    # 忽略分卷文件 .part_aa
                    if '.part_' in os.path.basename(p):
                        continue
                    key = os.path.basename(p).replace('.csv.gz', '').replace('.csv', '')
                    # data_dir 覆盖 fallback_dir；同名优先 .csv.gz 或较新文件
                    if key not in found or base == self.data_dir:
                        found[key] = p
        return [found[k] for k in sorted(found)]

    def _cache_signature(self, files):
        sig = [('schema', 2)]
        for path in sorted(files):
            digest = hashlib.sha256()
            with open(path, 'rb') as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b''):
                    digest.update(block)
            sig.append((os.path.realpath(path), os.stat(path).st_size, digest.hexdigest()))
        return tuple(sig)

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
        df = pd.read_csv(p)
        dates = pd.to_datetime(df['date']).dt.date.sort_values().unique().tolist()
        self.trade_days: List[dt.date] = list(dates)
        self.trade_day_strs: List[str] = [d.strftime('%Y-%m-%d') for d in self.trade_days]
        self.day_to_idx: Dict[dt.date, int] = {d: i for i, d in enumerate(self.trade_days)}
        self.str_to_idx: Dict[str, int] = {s: i for i, s in enumerate(self.trade_day_strs)}

    def _load_securities(self):
        p = self._find_file('securities')
        if not p:
            raise FileNotFoundError(f'Missing securities.csv[.gz] in {self.data_dir} or {self.fallback_dir}')
        df = pd.read_csv(p)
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
        df = pd.read_csv(p, dtype={'day': str, 'code': str})
        df['day'] = df['day'].str.slice(0, 10)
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
        files = self._find_year_files('index_members_000852')
        self.index_members: Dict[str, Dict[str, List[str]]] = {'000852.XSHG': {}}
        self.index_dates: Dict[str, List[str]] = {'000852.XSHG': []}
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
        parts = [pd.read_csv(p, dtype={'day': str, 'code': str}) for p in files]
        df = pd.concat(parts, ignore_index=True)
        df['day'] = df['day'].str.slice(0, 10)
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

    def _load_macro_and_conbond(self):
        p = self._find_file('shibor_1w')
        if p:
            df = pd.read_csv(p)
            df['day_date'] = pd.to_datetime(df['day']).dt.date
            self.shibor_df = df
        else:
            self.shibor_df = pd.DataFrame()

        p = self._find_file('margin_total')
        if p:
            df = pd.read_csv(p)
            df['date_date'] = pd.to_datetime(df['date']).dt.date
            self.margin_df = df
        else:
            self.margin_df = pd.DataFrame()

        p = self._find_file('conbond_daily_median')
        if p:
            df = pd.read_csv(p)
            df['date_date'] = pd.to_datetime(df['date']).dt.date
            self.conbond_median_df = df
        else:
            self.conbond_median_df = pd.DataFrame()

        p = self._find_file('conbond_basic_info')
        self.conbond_basic_df = pd.read_csv(p) if p else pd.DataFrame()

        p = self._find_file('conbond_daily_convert')
        self.conbond_convert_df = pd.read_csv(p) if p else pd.DataFrame()

        p = self._find_file('conbond_daily_price')
        self.conbond_price_df = pd.read_csv(p) if p else pd.DataFrame()

        p = self._find_file('macro_erp_valuation')
        if p:
            df = pd.read_csv(p)
            if 'date' in df.columns:
                df['date'] = df['date'].astype(str).str.slice(0, 10)
            self.macro_erp_df = df
        else:
            self.macro_erp_df = pd.DataFrame()

    def get_macro_erp(self, date_str: str) -> Optional[dict]:
        if self.macro_erp_df.empty or 'date' not in self.macro_erp_df.columns:
            return None
        sub = self.macro_erp_df[self.macro_erp_df['date'] <= str(date_str)[:10]]
        if sub.empty:
            return None
        row = sub.iloc[-1].to_dict()
        return {k: (None if pd.isna(v) else v) for k, v in row.items()}

    # ------------------------------------------------------------------
    # 行情面板 (N_days x N_codes float32)
    # ------------------------------------------------------------------
    def _load_price_panels(self):
        px_files = []
        etf_file = self._find_file('px_index_etf')
        if etf_file:
            px_files.append(etf_file)
        alloc_etf_file = self._find_file('px_alloc_etf')
        if alloc_etf_file:
            px_files.append(alloc_etf_file)
        px_files.extend(self._find_year_files('px_stock'))
        factor_files = self._find_year_files('px_factor')
        etf_factor = self._find_file('px_index_etf_factor')
        if etf_factor:
            factor_files.append(etf_factor)
        alloc_factor = self._find_file('px_alloc_etf_factor')
        if alloc_factor:
            factor_files.append(alloc_factor)

        all_src = px_files + factor_files
        meta_p = os.path.join(self.cache_dir, 'px_meta.pkl')
        sig = self._cache_signature(all_src + ([self._find_file('securities')] if self._find_file('securities') else []))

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

        if not px_files:
            self.factor_overlay = 'unity_placeholder'
            self.px_days, self.px_codes = [], []
            self.px_day_idx, self.px_code_idx = {}, {}
            self.px_panels = {}
            return

        dfs = []
        for p in px_files:
            df = pd.read_csv(p, dtype={'time': str, 'code': str})
            if 'px_1030' not in df:
                df['px_1030'] = np.nan
            df = df[['time', 'code'] + PRICE_FIELDS]
            df['time'] = df['time'].str.slice(0, 10)
            dfs.append(df)
        full = pd.concat(dfs, ignore_index=True)
        full.drop_duplicates(subset=['time', 'code'], keep='last', inplace=True)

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
        # Non-unity native factors identify a genuinely adjusted native series, including its unity tail.
        native_real = np.any(np.isfinite(panels['factor']) & (panels['factor'] != 1), axis=0)
        coverage[:, native_real] = np.isfinite(panels['factor'][:, native_real]) & (panels['factor'][:, native_real] > 0)
        # 如果补充导出了真实复权因子表，则覆盖 factor 面板
        if factor_files:
            fdf_list = [pd.read_csv(p, usecols=['time', 'code', 'factor'], dtype={'time': str, 'code': str}) for p in factor_files]
            fdf = pd.concat(fdf_list, ignore_index=True)
            fdf['time'] = fdf['time'].str.slice(0, 10)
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

        for fld, arr in panels.items():
            np.save(os.path.join(self.cache_dir, f'px_{fld}.npy'), arr)
        with open(meta_p, 'wb') as f:
            pickle.dump({'sig': sig, 'days': days, 'codes': codes, 'factor_overlay': self.factor_overlay}, f, protocol=pickle.HIGHEST_PROTOCOL)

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
            df = pd.read_csv(p, dtype={'day': str, 'code': str})
            df['day'] = df['day'].str.slice(0, 10)
            dfs.append(df)
        full = pd.concat(dfs, ignore_index=True)
        full.drop_duplicates(subset=['day', 'code'], keep='last', inplace=True)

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

        for fld, arr in panels.items():
            np.save(os.path.join(self.cache_dir, f'fund_{fld}.npy'), arr)
        with open(meta_p, 'wb') as f:
            pickle.dump({'sig': sig, 'days': days, 'codes': codes}, f, protocol=pickle.HIGHEST_PROTOCOL)

        self.fund_days = days
        self.fund_codes = codes
        self.fund_day_idx = day_idx
        self.fund_code_idx = code_idx
        self.fund_panels = {
            fld: np.load(os.path.join(self.cache_dir, f'fund_{fld}.npy'), mmap_mode='r')
            for fld in FUND_FIELDS
        }

    # ------------------------------------------------------------------
    # 查询接口（供 jq_compat 调用）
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
        # 回退到不超过 ds 的最近日期
        dates = self.index_dates.get(index_symbol, [])
        if not dates:
            return []
        import bisect
        pos = bisect.bisect_right(dates, ds) - 1
        if pos >= 0:
            return list(members[dates[pos]])
        return []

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

        # 确定日期切片
        import bisect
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
            # 若 factor 全为 1 或缺失则保持 1.0
            valid_f = np.isfinite(f_mat) & np.isfinite(f_ref[None, :]) & (f_ref[None, :] > 0)
            adj_ratio = np.where(valid_f, f_mat / np.where(f_ref[None, :] > 0, f_ref[None, :], 1.0), 1.0)
        elif fq == 'post':
            adj_ratio = np.asarray(self.px_panels['factor'][start_i:end_i, :][:, ci_arr], dtype=np.float64)

        data = {
            'time': np.repeat(times.values, n_c),
            'code': np.tile(np.array(valid_codes, dtype=object), n_d),
        }
        price_cols = {'open', 'close', 'high_limit', 'low_limit'}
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
            import bisect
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
        # 过滤掉当日完全无数据的股票（全 NaN）
        mask = df['market_cap'].notna() | df['circulating_market_cap'].notna()
        return df[mask].reset_index(drop=True)
