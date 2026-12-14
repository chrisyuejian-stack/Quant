# -*- coding: utf-8 -*-
"""
JoinQuant 策略执行兼容层（本地回测用）。
实现策略代码用到的最小且严格的 API 集合：
- g / context / Portfolio / Position / Order
- query DSL + valuation / indicator / macro / finance / bond
- get_price / get_fundamentals / get_index_stocks / get_all_securities / get_security_info / get_trade_days / get_current_data
- order / order_target / order_value / order_target_value
- set_benchmark / set_option / set_slippage / set_order_cost / run_daily / unschedule_all / record / log
"""
import datetime as dt
import math
from typing import Any, Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from .data_store import DataStore, _to_date, _to_str

# 债券/货币等支持 T+0 的基金代码（可由配置扩充）
DEFAULT_T0_FUNDS = {'511380.XSHG', '511010.XSHG', '511260.XSHG', '511880.XSHG', '511990.XSHG'}


# ======================================================================
# 成本与滑点模型
# ======================================================================
class OrderCost:
    def __init__(
        self,
        open_tax: float = 0.0,
        close_tax: float = 0.001,
        open_commission: float = 0.0003,
        close_commission: float = 0.0003,
        close_today_commission: float = 0.0,
        min_commission: float = 5.0,
    ):
        self.open_tax = float(open_tax)
        self.close_tax = float(close_tax)
        self.open_commission = float(open_commission)
        self.close_commission = float(close_commission)
        self.close_today_commission = float(close_today_commission)
        self.min_commission = float(min_commission)

    def calc_fee(self, amount: float, is_buy: bool) -> float:
        amt = abs(float(amount))
        if amt <= 0:
            return 0.0
        if is_buy:
            comm = max(self.min_commission, amt * self.open_commission)
            tax = amt * self.open_tax
        else:
            comm = max(self.min_commission, amt * self.close_commission)
            tax = amt * self.close_tax
        return comm + tax


class PriceRelatedSlippage:
    def __init__(self, ratio: float = 0.00246):
        self.ratio = float(ratio)

    def apply(self, price: float, is_buy: bool) -> float:
        half = self.ratio / 2.0
        return price * (1.0 + half if is_buy else 1.0 - half)


class FixedSlippage:
    def __init__(self, spread: float = 0.002):
        self.spread = float(spread)

    def apply(self, price: float, is_buy: bool) -> float:
        half = self.spread / 2.0
        return max(0.001, price + (half if is_buy else -half))


# ======================================================================
# 全局 g 与日志
# ======================================================================
class GState:
    def clear(self):
        self.__dict__.clear()


class JQLogger:
    def __init__(self):
        self.lines: List[str] = []
        self.error_count = 0
        self.warn_count = 0
        self.levels: Dict[str, str] = {}
        self.current_dt: Optional[dt.datetime] = None

    def set_level(self, category: str, level: str):
        self.levels[category] = level

    def _emit(self, level: str, msg: str):
        ts = self.current_dt.strftime('%Y-%m-%d %H:%M:%S') if self.current_dt else '0000-00-00 00:00:00'
        text = str(msg)
        if text:
            line = f'{ts} - {level}  - {text}'
        else:
            line = f'{ts} - {level}  -'
        self.lines.append(line)

    def info(self, msg: str):
        self._emit('INFO', msg)

    def warn(self, msg: str):
        self.warn_count += 1
        self._emit('WARNING', msg)

    def warning(self, msg: str):
        self.warn(msg)

    def error(self, msg: str):
        self.error_count += 1
        self._emit('ERROR', msg)


# ======================================================================
# 组合、持仓与委托对象
# ======================================================================
class Position:
    def __init__(self, security: str):
        self.security = security
        self.total_amount: int = 0
        self.closeable_amount: int = 0
        self.today_amount: int = 0
        self.avg_cost: float = 0.0
        self.price: float = 0.0
        self.acc_avg_cost: float = 0.0

    @property
    def value(self) -> float:
        return float(self.total_amount) * float(self.price)


class Portfolio:
    def __init__(self, starting_cash: float):
        self.starting_cash = float(starting_cash)
        self.available_cash = float(starting_cash)
        self.positions: Dict[str, Position] = {}

    @property
    def positions_value(self) -> float:
        return sum(p.value for p in self.positions.values())

    @property
    def total_value(self) -> float:
        return float(self.available_cash) + self.positions_value

    @property
    def cash(self) -> float:
        return self.available_cash


class Context:
    def __init__(self, starting_cash: float):
        self.portfolio = Portfolio(starting_cash)
        self.subportfolios = [self.portfolio]
        self.current_dt: Optional[dt.datetime] = None
        self.previous_date: Optional[dt.date] = None
        self.run_params: Dict[str, Any] = {}


class Order:
    def __init__(self, order_id: int, security: str, amount: int, price: float, filled: int, is_buy: bool, add_time: dt.datetime):
        self.order_id = order_id
        self.security = security
        self.amount = amount
        self.filled = filled
        self.price = price
        self.is_buy = is_buy
        self.add_time = add_time
        self.status = 'held' if abs(filled) == abs(amount) else 'filled'


# ======================================================================
# get_current_data / get_security_info
# ======================================================================
class SecurityUnitData:
    __slots__ = ('paused', 'is_st', 'name', 'last_price', 'day_open', 'high_limit', 'low_limit')

    def __init__(self, paused: bool, is_st: bool, name: str, last_price: float, day_open: float, high_limit: float, low_limit: float):
        self.paused = paused
        self.is_st = is_st
        self.name = name
        self.last_price = last_price
        self.day_open = day_open
        self.high_limit = high_limit
        self.low_limit = low_limit


class CurrentDataProxy:
    def __init__(self, ds: DataStore, cur_date_str: str, price_mode: str = 'open', current_dt=None, price_sources=None):
        self.ds = ds
        self.cur_date_str = cur_date_str
        self.price_mode = price_mode
        self.current_dt = current_dt
        self.price_sources = price_sources if price_sources is not None else set()
        self._cache: Dict[str, SecurityUnitData] = {}

    def __contains__(self, code: object) -> bool:
        return isinstance(code, str) and (code in self.ds.px_code_idx or code in self.ds.sec_info)

    def __getitem__(self, code: str) -> SecurityUnitData:
        if code in self._cache:
            return self._cache[code]
        info = self.ds.sec_info.get(code, {})
        name = info.get('display_name', '')
        is_st = (self.ds.is_st_on(code, self.cur_date_str) if self.ds.has_is_st else ('ST' in name))
        if self.ds.has_is_st:
            if not is_st and ('ST' in name or '*' in name):
                name = code  # No historical name is available; do not propagate today's ST label.
            elif is_st and 'ST' not in name:
                name = 'ST ' + name
        paused_raw = self.ds.get_px_scalar(code, self.cur_date_str, 'paused')
        day_open = self.ds.get_px_scalar(code, self.cur_date_str, 'open')
        close_px = self.ds.get_px_scalar(code, self.cur_date_str, 'close')
        high_limit = self.ds.get_px_scalar(code, self.cur_date_str, 'high_limit')
        low_limit = self.ds.get_px_scalar(code, self.cur_date_str, 'low_limit')

        paused = True if (np.isnan(paused_raw) or paused_raw >= 0.5 or np.isnan(day_open)) else False
        source = 'open'
        if self.price_mode == 'preview_close':
            last_price = close_px if np.isfinite(close_px) else day_open
            paused = True if (np.isnan(paused_raw) or paused_raw >= 0.5 or not np.isfinite(last_price)) else False
            if np.isfinite(last_price) and last_price > 0:
                day_open = float(last_price)
                # Compute next-trading-day theoretical price limits centered on T-day close,
                # so a T-day limit-up/limit-down close does NOT falsely block T+1 open orders.
                band = 0.20 if code.startswith(('588', '159915', '159949', '300', '301', '688')) else 0.10
                if (
                    np.isfinite(high_limit)
                    and np.isfinite(low_limit)
                    and high_limit > low_limit > 0
                ):
                    est_band = (high_limit - low_limit) / (high_limit + low_limit)
                    if 0.04 <= est_band <= 0.25:
                        band = round(est_band * 20.0) / 20.0  # snap to nearest 5% (5%/10%/20%)
                decimals = 3 if code.startswith(('51', '56', '58', '159', '16', '50')) else 2
                high_limit = round(float(last_price) * (1.0 + band), decimals)
                low_limit = round(float(last_price) * (1.0 - band), decimals)
            source = 'preview_close'
        elif self.price_mode == 'mid' and np.isfinite(day_open) and np.isfinite(close_px):
            last_price = 0.5 * (day_open + close_px)
            source = 'mid'
        else:
            last_price = day_open if np.isfinite(day_open) else float('nan')

        if self.price_mode not in ('mid', 'preview_close') and self.current_dt and self.current_dt.time() >= dt.time(10, 30):
            if 'px_1030' in self.ds.px_panels:
                px = self.ds.get_px_scalar(code, self.cur_date_str, 'px_1030')
                if np.isfinite(px) and px > 0:
                    last_price, source = px, 'px_1030'
        self.price_sources.add(source)

        unit = SecurityUnitData(
            paused=paused,
            is_st=is_st,
            name=name,
            last_price=float(last_price) if np.isfinite(last_price) else float('nan'),
            day_open=float(day_open) if np.isfinite(day_open) else float('nan'),
            high_limit=float(high_limit) if np.isfinite(high_limit) else float('nan'),
            low_limit=float(low_limit) if np.isfinite(low_limit) else float('nan'),
        )
        self._cache[code] = unit
        return unit


class SecurityInfoObj:
    def __init__(self, d: dict):
        self.code = d['code']
        self.display_name = d['display_name']
        self.name = d['name']
        self.start_date = d['start_date']
        self.end_date = d['end_date']
        self.type = d['type']


# ======================================================================
# 轻量 Query DSL（支持 valuation / indicator / macro / finance / bond）
# ======================================================================
class FilterExpr:
    def evaluate(self, df: pd.DataFrame) -> pd.Series:
        raise NotImplementedError

    def __and__(self, other):
        return AndExpr([self, other])

    def __or__(self, other):
        return OrExpr([self, other])


class BinaryExpr(FilterExpr):
    def __init__(self, col: str, op: str, val: Any):
        self.col = col
        self.op = op
        self.val = val

    def evaluate(self, df: pd.DataFrame) -> pd.Series:
        if self.col not in df.columns:
            return pd.Series(False, index=df.index)
        s = df[self.col]
        val = self.val
        # 日期字符串对比兼容
        if isinstance(val, (dt.date, dt.datetime)):
            val = _to_str(val)
            s = s.astype(str).str.slice(0, 10)
        if self.op == '==':
            return s == val
        if self.op == '!=':
            return s.notna() & (s != val) if pd.notna(val) else pd.Series(False, index=df.index)
        if self.op == '>=':
            return s >= val
        if self.op == '<=':
            return s <= val
        if self.op == '>':
            return s > val
        if self.op == '<':
            return s < val
        raise ValueError(f'Unsupported op: {self.op}')


class InExpr(FilterExpr):
    def __init__(self, col: str, vals: Any):
        self.col = col
        self.vals = set(vals)

    def evaluate(self, df: pd.DataFrame) -> pd.Series:
        if self.col not in df.columns:
            return pd.Series(False, index=df.index)
        return df[self.col].isin(self.vals)


class BoolExpr(FilterExpr):
    def __init__(self, value):
        self.value = bool(value)

    def evaluate(self, df):
        return pd.Series(self.value, index=df.index)


class AndExpr(FilterExpr):
    def __init__(self, exprs: List[FilterExpr]):
        self.exprs = exprs

    def evaluate(self, df: pd.DataFrame) -> pd.Series:
        res = pd.Series(True, index=df.index)
        for e in self.exprs:
            res = res & e.evaluate(df)
        return res


class OrExpr(FilterExpr):
    def __init__(self, exprs: List[FilterExpr]):
        self.exprs = exprs

    def evaluate(self, df: pd.DataFrame) -> pd.Series:
        res = pd.Series(False, index=df.index)
        for e in self.exprs:
            res = res | e.evaluate(df)
        return res


class ColumnProxy:
    def __init__(self, table: str, name: str):
        self.table = table
        self.name = name

    def __eq__(self, other):  # type: ignore[override]
        return BinaryExpr(self.name, '==', other)

    def __ne__(self, other):  # type: ignore[override]
        return BinaryExpr(self.name, '!=', other)

    def __ge__(self, other):
        return BinaryExpr(self.name, '>=', other)

    def __le__(self, other):
        return BinaryExpr(self.name, '<=', other)

    def __gt__(self, other):
        return BinaryExpr(self.name, '>', other)

    def __lt__(self, other):
        return BinaryExpr(self.name, '<', other)

    def in_(self, vals):
        return InExpr(self.name, vals)


class TableProxy:
    def __init__(self, name: str):
        self._table_name = name

    def __getattr__(self, item: str) -> ColumnProxy:
        if item.startswith('_'):
            raise AttributeError(item)
        return ColumnProxy(self._table_name, item)


class QueryObject:
    def __init__(self, *items):
        self.tables: List[str] = []
        self.columns: List[str] = []
        self.select_all = False
        self.filters: List[FilterExpr] = []
        for it in items:
            if isinstance(it, TableProxy):
                self.tables.append(it._table_name)
                self.select_all = True
            elif isinstance(it, ColumnProxy):
                if it.table not in self.tables:
                    self.tables.append(it.table)
                if it.name not in self.columns:
                    self.columns.append(it.name)

    def filter(self, *exprs) -> 'QueryObject':
        for e in exprs:
            if isinstance(e, FilterExpr):
                self.filters.append(e)
            elif isinstance(e, (bool, np.bool_)):
                self.filters.append(BoolExpr(e))
            else:
                raise TypeError(f'Unsupported query filter: {type(e).__name__}')
        return self


def query(*items) -> QueryObject:
    return QueryObject(*items)


def or_(*exprs) -> OrExpr:
    return OrExpr(list(exprs))


# ======================================================================
# 回测运行时环境（连接 DataStore 与策略代码）
# ======================================================================
class JQRuntime:
    def __init__(
        self,
        data_store: DataStore,
        starting_cash: float = 100000.0,
        price_mode: str = 'open',
        t0_funds: Optional[set] = None,
    ):
        self.ds = data_store
        self.g = GState()
        self.log = JQLogger()
        self.context = Context(starting_cash)
        self.price_mode = price_mode
        self._explicit_t0 = t0_funds is not None
        self.t0_funds = set(t0_funds) if t0_funds is not None else set(DEFAULT_T0_FUNDS)

        self.benchmark = '000300.XSHG'
        self.options: Dict[str, Any] = {'use_real_price': True, 'avoid_future_data': True}
        self.slippages: Dict[str, Any] = {
            'stock': PriceRelatedSlippage(0.00246),
            'fund': PriceRelatedSlippage(0.00246),
            'bond': PriceRelatedSlippage(0.00246),
        }
        self.order_costs: Dict[str, OrderCost] = {
            'stock': OrderCost(open_tax=0, close_tax=0.001, open_commission=0.0003, close_commission=0.0003, min_commission=5.0),
            'fund': OrderCost(open_tax=0, close_tax=0, open_commission=0.0003, close_commission=0.0003, min_commission=5.0),
            'bond': OrderCost(open_tax=0, close_tax=0, open_commission=0.0001, close_commission=0.0001, min_commission=0.0),
        }

        self.scheduled_daily: List[tuple] = []
        self.scheduled_periodic: List[tuple] = []
        self.transactions: List[dict] = []
        self.records: List[dict] = []
        self.records_by_date: Dict[str, Dict[str, Any]] = {}
        self._order_seq = 0
        self._current_data_cache: Optional[CurrentDataProxy] = None
        self.price_sources = set()
        self._current_data_time = None
        self._preview_price_date: Optional[str] = None
        self._preview_rejected_orders: List[Dict[str, Any]] = []
        self.day_buy_amount = 0.0
        self.day_sell_amount = 0.0

        # 命名空间代理
        self.valuation = TableProxy('valuation')
        self.indicator = TableProxy('indicator')
        self.balance = TableProxy('balance')
        self.macro = self._MacroNS(self)
        self.finance = self._FinanceNS(self)
        self.bond = self._BondNS(self)

    class _MacroNS:
        def __init__(self, rt: 'JQRuntime'):
            self._rt = rt
            self.MAC_LEND_RATE = TableProxy('MAC_LEND_RATE')

        def run_query(self, q: QueryObject) -> pd.DataFrame:
            return self._rt.run_query(q)

    class _FinanceNS:
        def __init__(self, rt: 'JQRuntime'):
            self._rt = rt
            self.STK_MT_TOTAL = TableProxy('STK_MT_TOTAL')

        def run_query(self, q: QueryObject) -> pd.DataFrame:
            return self._rt.run_query(q)

    class _BondNS:
        def __init__(self, rt: 'JQRuntime'):
            self._rt = rt
            self.CONBOND_DAILY_CONVERT = TableProxy('CONBOND_DAILY_CONVERT')
            self.CONBOND_DAILY_PRICE = TableProxy('CONBOND_DAILY_PRICE')
            self.CONBOND_BASIC_INFO = TableProxy('CONBOND_BASIC_INFO')

        def run_query(self, q: QueryObject) -> pd.DataFrame:
            return self._rt.run_query(q)

    # ------------------------------------------------------------------
    # 配置与定时任务 API
    # ------------------------------------------------------------------
    def set_benchmark(self, code: str):
        self.benchmark = code

    def set_option(self, key: str, value: Any):
        self.options[key] = value

    def set_slippage(self, obj: Any, type: str = 'all'):
        if type == 'all':
            for k in list(self.slippages.keys()):
                self.slippages[k] = obj
        else:
            self.slippages[type] = obj

    def set_order_cost(self, cost: OrderCost, type: str = 'stock'):
        self.order_costs[type] = cost

    def unschedule_all(self):
        self.scheduled_daily.clear()
        self.scheduled_periodic.clear()

    def run_daily(self, func: Callable, time: str = 'open', reference_security: Optional[str] = None):
        self.scheduled_daily.append((func, time))

    def run_weekly(self, func: Callable, weekday: int, time: str = 'open', reference_security: Optional[str] = None):
        idx = int(weekday)
        if idx == 0:
            raise ValueError('run_weekly weekday must be non-zero (1..5 or -5..-1)')
        self.scheduled_periodic.append(('weekly', func, idx, time))

    def run_monthly(self, func: Callable, monthday: int, time: str = 'open', reference_security: Optional[str] = None):
        idx = int(monthday)
        if idx == 0:
            raise ValueError('run_monthly monthday must be non-zero (1..31 or -31..-1)')
        self.scheduled_periodic.append(('monthly', func, idx, time))

    def record(self, **kwargs):
        d_str = self.context.current_dt.strftime('%Y-%m-%d') if self.context.current_dt else ''
        row = {'date': d_str}
        cleaned: Dict[str, Any] = {}
        for k, v in kwargs.items():
            if isinstance(v, (bool, int, float, np.number)):
                fv = float(v)
                cleaned[k] = round(fv, 6) if math.isfinite(fv) else None
            elif v is None or isinstance(v, str):
                cleaned[k] = v
            else:
                try:
                    fv = float(v)
                    cleaned[k] = round(fv, 6) if math.isfinite(fv) else None
                except Exception:
                    cleaned[k] = str(v)
        row.update(cleaned)
        self.records.append(row)
        if d_str:
            day_map = self.records_by_date.setdefault(d_str, {})
            day_map.update(cleaned)

    # ------------------------------------------------------------------
    # 数据查询 API
    # ------------------------------------------------------------------
    def get_trade_days(self, start_date=None, end_date=None, count=None):
        return self.ds.get_trade_days(start_date=start_date, end_date=end_date, count=count)

    def get_all_securities(self, types=None, date=None) -> pd.DataFrame:
        df = self.ds.securities_df
        if types is not None:
            if isinstance(types, str):
                types = [types]
            df = df[df['type'].isin(types)]
        if date is not None:
            d = _to_date(date)
            df = df[(df['start_date'] <= d) & (df['end_date'] >= d)]
        return df.copy()

    def get_security_info(self, code: str, date=None) -> Optional[SecurityInfoObj]:
        d = self.ds.sec_info.get(code)
        return SecurityInfoObj(d) if d else None

    def get_index_stocks(self, index_symbol: str, date=None) -> List[str]:
        q_date = self._safe_date(date)
        return self.ds.get_index_stocks(index_symbol, q_date)

    def get_industry(self, security, date=None) -> Dict[str, Dict[str, Dict[str, str]]]:
        q_date = self._safe_date(date)
        codes = [security] if isinstance(security, str) else list(security)
        return self.ds.get_industry(codes, q_date)

    @staticmethod
    def _is_cross_timezone_qdii(code: str) -> bool:
        """Cross-border QDII ETFs publish official T-1 NAV after T market open (typically T evening / T+1)."""
        c = str(code or '')
        if c.startswith('513'):
            return True
        sz_qdii_prefixes = (
            '159941', '159920', '159605', '159632', '159509', '159501',
            '159655', '159659', '159696', '159612', '159518', '159529',
            '159502', '159740', '159792', '159892', '159570', '159636',
        )
        return c.startswith(sz_qdii_prefixes)

    def get_extras(
        self,
        info: str,
        security_list,
        start_date=None,
        end_date=None,
        df: bool = True,
        count: Optional[int] = None,
    ):
        codes = [security_list] if isinstance(security_list, str) else list(security_list)
        end_dt = self._safe_date(end_date)
        if info == 'is_st':
            days = [d.strftime('%Y-%m-%d') for d in self.ds.get_trade_days(start_date=start_date, end_date=end_dt, count=count)]
            rows = [[self.ds.is_st_on(c, d) for c in codes] for d in days]
            frame = pd.DataFrame(rows, index=pd.to_datetime(days), columns=codes, dtype=bool)
        elif info in ('unit_net_value', 'acc_net_value', 'premium_rate'):
            frame = self.ds.get_etf_nav_matrix(
                info, codes, start_date=start_date, end_date=end_dt, count=count
            )
            # Fail-closed cross-timezone QDII publication lag guard:
            # At T < 15:00 CST, official QDII unit_nav(T-1) is NOT yet published (US/EU markets
            # closed overnight and fund managers publish T-1 NAV on T evening / T+1), so mask > T-2.
            if (
                not frame.empty
                and self.options.get('avoid_future_data')
                and self.context.current_dt is not None
            ):
                qdii_cols = [c for c in codes if c in frame.columns and self._is_cross_timezone_qdii(c)]
                if qdii_cols:
                    base_ceiling = self._safe_date(None)
                    prev_two = list(self.ds.get_trade_days(end_date=base_ceiling, count=2))
                    if len(prev_two) >= 2:
                        qdii_ceiling = pd.Timestamp(prev_two[-2])
                        mask_future = frame.index > qdii_ceiling
                        if mask_future.any():
                            frame = frame.copy()
                            frame.loc[mask_future, qdii_cols] = np.nan
                    else:
                        frame = frame.copy()
                        frame[qdii_cols] = np.nan
        else:
            raise NotImplementedError(f'Unsupported get_extras info={info!r}')
        if df:
            return frame
        return {c: frame[c].to_numpy() for c in codes}

    def _safe_date(self, value=None):
        """Clamp historical snapshots, independently of the real-price adjustment anchor."""
        current = self.context.current_dt
        default = self.context.previous_date
        if self.options.get('avoid_future_data') and current:
            ceiling = default if current.time() < dt.time(15) else current.date()
            return min(_to_date(value), ceiling) if value is not None else ceiling
        return value if value is not None else default

    def get_current_data(self) -> CurrentDataProxy:
        if self.price_mode == 'mid' and self.options.get('avoid_future_data'):
            raise ValueError("price_mode='mid' requires avoid_future_data=False (post-hoc research only)")
        if self._current_data_cache is None or self._current_data_time != self.context.current_dt:
            cur_str = self._preview_price_date or self.context.current_dt.strftime('%Y-%m-%d')
            self._current_data_cache = CurrentDataProxy(self.ds, cur_str, self.price_mode,
                                                       self.context.current_dt, self.price_sources)
            self._current_data_time = self.context.current_dt
        return self._current_data_cache

    def get_price(
        self,
        security,
        start_date=None,
        end_date=None,
        frequency: str = 'daily',
        fields=None,
        skip_paused: bool = False,
        fq: str = 'pre',
        count=None,
        panel: bool = False,
        fill_paused: bool = True,
    ) -> pd.DataFrame:
        if frequency not in ('daily', '1d'):
            raise NotImplementedError('Only daily historical panels are available')
        end_date = self._safe_date(end_date)
        ref_date = self.context.current_dt.date() if (self.options.get('use_real_price', True) and self.context.current_dt) else end_date
        df = self.ds.get_price(
            security=security,
            start_date=start_date,
            end_date=end_date,
            count=count,
            fields=fields,
            fq=fq,
            ref_date=ref_date,
        )
        if isinstance(security, str):
            # 聚宽单标的行为：DatetimeIndex，列为 fields
            if df.empty:
                return df
            out = df.set_index('time').drop(columns=['code'])
            out.index.name = None
            return out
        return df

    def attribute_history(
        self,
        security: str,
        count: int,
        unit: str = '1d',
        fields=None,
        skip_paused: bool = True,
        df: bool = True,
        fq: Optional[str] = 'pre',
    ):
        """JoinQuant attribute_history: daily historical bars for one security, strictly excluding today."""
        end_dt = self.context.previous_date
        if end_dt is None:
            return pd.DataFrame() if df else {}
        req_fields = list(fields) if fields is not None else ['open', 'close', 'volume', 'money']
        if skip_paused and 'paused' not in req_fields:
            fetch_fields = req_fields + ['paused']
        else:
            fetch_fields = req_fields
        out = self.get_price(
            security,
            end_date=end_dt,
            count=count,
            frequency='daily',
            fields=fetch_fields,
            skip_paused=skip_paused,
            fq=fq,
            panel=False,
        )
        if not out.empty and skip_paused and 'paused' in out.columns:
            out = out[out['paused'].fillna(0) == 0]
            if 'paused' not in req_fields:
                out = out.drop(columns=['paused'])
        if df:
            return out
        return {col: out[col].to_numpy() for col in out.columns}

    def get_fundamentals(self, query_obj: QueryObject, date=None, statDate=None) -> pd.DataFrame:
        q_date = self._safe_date(date)
        codes_filter = None
        for f in query_obj.filters:
            if isinstance(f, InExpr) and f.col == 'code':
                codes_filter = list(f.vals)
        df = self.ds.get_fundamentals_day(q_date, codes=codes_filter)
        if df.empty:
            return df
        for f in query_obj.filters:
            df = df[f.evaluate(df)]
        if not query_obj.select_all and query_obj.columns:
            cols = [c for c in query_obj.columns if c in df.columns]
            df = df[cols]
        return df.reset_index(drop=True)

    def get_valuation(self, security_list, start_date=None, end_date=None, fields=None, count=None) -> pd.DataFrame:
        codes = [security_list] if isinstance(security_list, str) else list(security_list)
        if not codes:
            return pd.DataFrame()
        end_date = self._safe_date(end_date)
        if start_date is not None and end_date is not None and _to_str(start_date) == _to_str(end_date):
            days = [_to_date(end_date)]
        elif count is not None and end_date is not None:
            days = list(self.ds.get_trade_days(end_date=end_date, count=int(count)))
        elif start_date is not None or end_date is not None:
            days = list(self.ds.get_trade_days(start_date=start_date, end_date=end_date))
        else:
            days = [self.context.previous_date]

        parts = []
        req_fields = list(fields) if fields is not None else [
            'market_cap', 'circulating_market_cap', 'pe_ratio', 'pb_ratio', 'turnover_ratio'
        ]
        for d in days:
            df = self.ds.get_fundamentals_day(d, codes=codes)
            if not df.empty:
                df['day'] = _to_str(d)
                cols = ['code', 'day'] + [c for c in req_fields if c in df.columns and c not in ('code', 'day')]
                parts.append(df[cols])
        if not parts:
            return pd.DataFrame(columns=['code', 'day'] + req_fields)
        return pd.concat(parts, ignore_index=True)

    def run_query(self, q: QueryObject) -> pd.DataFrame:
        if not q.tables:
            return pd.DataFrame()
        tname = q.tables[0]
        if tname == 'MAC_LEND_RATE':
            df = self.ds.shibor_df
        elif tname == 'STK_MT_TOTAL':
            df = self.ds.margin_df
        elif tname == 'CONBOND_DAILY_CONVERT':
            if not self.ds.conbond_convert_df.empty:
                df = self.ds.conbond_convert_df
            else:
                df = self._synthetic_conbond_table('convert')
        elif tname == 'CONBOND_DAILY_PRICE':
            if not self.ds.conbond_price_df.empty:
                df = self.ds.conbond_price_df
            else:
                df = self._synthetic_conbond_table('price')
        elif tname == 'CONBOND_BASIC_INFO':
            df = self.ds.conbond_basic_df
        else:
            return pd.DataFrame()

        if df is None or df.empty:
            return pd.DataFrame()

        # O(1) fast path for single-date CONBOND daily queries (avoids scanning 500k+ rows per call)
        fast_indexed = False
        if tname in ('CONBOND_DAILY_CONVERT', 'CONBOND_DAILY_PRICE'):
            by_date = self.ds.conbond_convert_by_date if tname == 'CONBOND_DAILY_CONVERT' else self.ds.conbond_price_by_date
            if by_date:
                eq_dates = [
                    _to_str(f.val)
                    for f in q.filters
                    if isinstance(f, BinaryExpr) and f.col in ('date', 'day') and f.op == '=='
                ]
                if len(eq_dates) == 1:
                    d_req = eq_dates[0]
                    if self.options.get('avoid_future_data') and self.context.current_dt:
                        if d_req > _to_str(self._safe_date(self.context.current_dt)):
                            return pd.DataFrame(columns=df.columns)
                    df = by_date.get(d_req)
                    if df is None or df.empty:
                        return pd.DataFrame()
                    df = df.copy()
                    fast_indexed = True

        if not fast_indexed:
            df = df.copy()
            if self.options.get('avoid_future_data') and self.context.current_dt:
                safe_str = _to_str(self._safe_date(self.context.current_dt))
                for col in ('date', 'day'):
                    if col in df.columns:
                        df = df[df[col].astype(str).str.slice(0, 10) <= safe_str]
        if 'code' in df.columns and set(df['code']) == {'MEDIAN.CB'}:
            if not any(isinstance(f, BinaryExpr) and f.col == 'date' and f.op == '==' for f in q.filters):
                self.log.warn('[conbond] 无个券表，跳过双低清单；合成数据仅支持单日中位数')
                return pd.DataFrame(columns=df.columns)
        mask = pd.Series(True, index=df.index)
        for f in q.filters:
            mask = mask & f.evaluate(df)
        out = df[mask]
        if 'code' in out.columns and len(out) and set(out['code']) == {'MEDIAN.CB'}:
            self.log.warn('[conbond] 无个券表，跳过双低清单；仅提供信号中位数')
            out = out.drop(columns=['code'])
        if not q.select_all and q.columns:
            cols = [c for c in q.columns if c in out.columns]
            out = out[cols]
        return out.reset_index(drop=True)

    def _synthetic_conbond_table(self, kind: str) -> pd.DataFrame:
        """
        若未导出全市场可转债个券表，仅用 conbond_daily_median.csv 构造兼容的单日行，
        使 Layer1 的 median() 计算严格等价；若被用于多日范围个券选券则返回空。
        """
        m = self.ds.conbond_median_df
        if m is None or m.empty:
            return pd.DataFrame()
        if kind == 'convert':
            return pd.DataFrame({
                'code': 'MEDIAN.CB',
                'date': m['date'].astype(str).str.slice(0, 10),
                'convert_premium_rate': m['premium_median'],
            })
        return pd.DataFrame({
            'code': 'MEDIAN.CB',
            'date': m['date'].astype(str).str.slice(0, 10),
            'close': m['price_median'],
        })

    # ------------------------------------------------------------------
    # 下单与撮合
    # ------------------------------------------------------------------
    def _asset_type(self, security: str) -> str:
        info = self.ds.sec_info.get(security)
        if info:
            t = info.get('type', 'stock')
            if t in ('etf', 'fund', 'lof', 'fja', 'fjb'):
                return 'fund'
            if t == 'bond':
                return 'bond'
        if security.startswith(('51', '15', '56', '58')):
            return 'fund'
        # A-share individual convertible bonds (SSE 110/111/113/118, SZSE 123/127/128)
        if security.startswith(('110', '111', '113', '118', '123', '127', '128')):
            return 'bond'
        return 'stock'

    def _lot_size(self, security: str) -> int:
        # Individual A-share convertible bonds trade in lots of 10 bonds (1手=10张=面值1000元)
        return 10 if self._asset_type(security) == 'bond' else 100

    def _is_t0(self, security: str) -> bool:
        if security in self.t0_funds:
            return True
        if self._asset_type(security) == 'bond':
            return True
        if self._explicit_t0:
            return False
        # SSE exchange rules: 511* (Bond/Conbond/Money), 513* (Cross-border/HK QDII), 518* (Gold/Commodity)
        if security.startswith(('511', '513', '518')):
            return True
        # Known SZSE T+0 ETFs (Gold, Commodity Futures, Money, Bond, HK/US QDII)
        sz_t0_prefixes = (
            '159001', '159003', '159005', '159920', '159934', '159937', '159941',
            '159972', '159980', '159981', '159985', '159605', '159632', '159650', '159509',
        )
        if security.startswith(sz_t0_prefixes):
            return True
        info = self.ds.sec_info.get(security)
        if info and info.get('type') in ('etf', 'fund', 'bond'):
            dn = str(info.get('display_name', '')).upper()
            t0_keywords = (
                '黄金', '国债', '政金债', '转债', '短融', '城投', '信用债', '货币', '日利', '添益',
                '纳指', '纳斯达克', '标普', '道琼斯', '日经', '恒生', '恒科', '德国', '法国', '美国', '中概', 'QDII',
                '豆粕', '有色期货', '能源化工',
            )
            if any(k in dn for k in t0_keywords):
                return True
        return False

    def _exec_price(self, security: str, is_buy: bool) -> Optional[float]:
        cd = self.get_current_data()[security]
        if cd.paused or not np.isfinite(cd.last_price) or cd.last_price <= 0:
            return None
        atype = self._asset_type(security)
        slip = self.slippages.get(atype, self.slippages.get('stock'))
        px = slip.apply(cd.last_price, is_buy)
        # 涨跌停约束
        if np.isfinite(cd.high_limit):
            px = min(px, cd.high_limit)
        if np.isfinite(cd.low_limit):
            px = max(px, cd.low_limit)
        decimals = 3 if atype in ('fund', 'bond') else 2
        return round(px, decimals)

    def _record_preview_reject(self, security: str, side: str, reason: str) -> None:
        if self.price_mode == 'preview_close':
            info = self.ds.sec_info.get(security, {})
            self._preview_rejected_orders.append({
                'code': security,
                'name': info.get('display_name') or security,
                'side': side,
                'reason': reason,
            })

    def order(self, security: str, amount: int) -> Optional[Order]:
        if security == 'MEDIAN.CB':
            self.log.warn('[conbond] 无个券表，跳过双低清单；禁止交易合成券')
            return None
        req = int(amount)
        if req == 0:
            return None
        side_label = 'buy' if req > 0 else 'sell'
        cd = self.get_current_data()[security]
        if cd.paused or not np.isfinite(cd.last_price) or cd.last_price <= 0:
            self.log.warn(f'[order] 停牌或无价格，撤单: {security}')
            self._record_preview_reject(security, side_label, 'paused_or_no_price')
            return None

        atype = self._asset_type(security)
        lot = self._lot_size(security)
        cost_model = self.order_costs.get(atype, self.order_costs['stock'])
        pos = self.context.portfolio.positions.get(security)
        cur_amt = pos.total_amount if pos else 0
        closeable = pos.closeable_amount if pos else 0

        is_buy = req > 0
        if is_buy:
            if np.isfinite(cd.high_limit) and cd.last_price >= cd.high_limit:
                self.log.warn(f'[order] 涨停无法买入: {security}')
                self._record_preview_reject(security, 'buy', 'high_limit')
                return None
            exec_px = self._exec_price(security, True)
            if exec_px is None or exec_px <= 0:
                return None
            lots = (req // lot) * lot
            if lots < lot:
                return None
            # 检查现金是否够买入（若不足则按可用现金下调手数，不足1手则报资金不足）
            cash = self.context.portfolio.available_cash
            while lots >= lot:
                trade_amt = lots * exec_px
                fee = cost_model.calc_fee(trade_amt, True)
                if trade_amt + fee <= cash + 1e-6:
                    break
                lots -= lot
            if lots < lot:
                self.log.error(
                    f'下单 {security} 买入失败: 可用资金不足 (available_cash={cash:.2f}, price={exec_px:.3f})'
                )
                self._record_preview_reject(security, 'buy', 'insufficient_cash')
                return None
            filled = lots
            trade_amt = filled * exec_px
            fee = cost_model.calc_fee(trade_amt, True)
            self.context.portfolio.available_cash -= (trade_amt + fee)
            if pos is None:
                pos = Position(security)
                self.context.portfolio.positions[security] = pos
            prev_cost_total = pos.avg_cost * pos.total_amount
            pos.total_amount += filled
            if self._is_t0(security):
                pos.closeable_amount += filled
            else:
                pos.today_amount += filled
            pos.avg_cost = (prev_cost_total + trade_amt) / pos.total_amount
            pos.price = cd.last_price
            realized_pnl = 0.0
        else:
            if np.isfinite(cd.low_limit) and cd.last_price <= cd.low_limit:
                self.log.warn(f'[order] 跌停无法卖出: {security}')
                self._record_preview_reject(security, 'sell', 'low_limit')
                return None
            if closeable <= 0:
                self.log.warn(f'[order] 无可卖数量(T+1): {security}')
                self._record_preview_reject(security, 'sell', 't1_locked')
                return None
            exec_px = self._exec_price(security, False)
            if exec_px is None or exec_px <= 0:
                return None
            want_sell = min(abs(req), closeable)
            # 只有全部清仓时允许零股，否则按1手向下取整
            if want_sell < closeable:
                want_sell = (want_sell // lot) * lot
            if want_sell <= 0:
                return None
            filled = -want_sell
            trade_amt = want_sell * exec_px
            fee = cost_model.calc_fee(trade_amt, False)
            realized_pnl = (exec_px - pos.avg_cost) * want_sell
            self.context.portfolio.available_cash += (trade_amt - fee)
            pos.total_amount -= want_sell
            pos.closeable_amount -= want_sell
            if pos.total_amount <= 0:
                self.context.portfolio.positions.pop(security, None)
            else:
                pos.price = cd.last_price

        self._order_seq += 1
        if is_buy:
            self.day_buy_amount += abs(filled) * exec_px
        else:
            self.day_sell_amount += abs(filled) * exec_px

        info = self.ds.sec_info.get(security, {})
        disp = info.get('display_name', security)
        kind_label = '债券' if atype == 'bond' else ('基金' if atype == 'fund' else '股票')
        self.transactions.append({
            '日期': self.context.current_dt.strftime('%Y-%m-%d'),
            '委托时间': self.context.current_dt.strftime('%H:%M:%S'),
            '品种': kind_label,
            '标的': f'{disp}({security})',
            'code': security,
            '交易类型': '买' if is_buy else '卖',
            '下单类型': '市价单',
            '成交数量': filled,
            '成交价': exec_px,
            '成交额': round(filled * exec_px, 2),
            '平仓盈亏': round(realized_pnl, 2),
            '手续费': round(fee, 2),
            '状态': '全部成交',
        })
        return Order(self._order_seq, security, req, exec_px, filled, is_buy, self.context.current_dt)

    def order_target(self, security: str, amount: int) -> Optional[Order]:
        target = max(0, int(amount))
        pos = self.context.portfolio.positions.get(security)
        cur = pos.total_amount if pos else 0
        diff = target - cur
        if diff == 0:
            return None
        lot = self._lot_size(security)
        if target > 0 and diff > 0:
            diff = (diff // lot) * lot
            if diff <= 0:
                return None
        elif target > 0 and diff < 0:
            diff = -((abs(diff) // lot) * lot)
            if diff == 0:
                return None
        return self.order(security, diff)

    def order_value(self, security: str, value: float) -> Optional[Order]:
        cd = self.get_current_data()[security]
        if cd.paused or not np.isfinite(cd.last_price) or cd.last_price <= 0:
            self._record_preview_reject(security, 'buy' if value >= 0 else 'sell', 'paused_or_no_price')
            return None
        lot = self._lot_size(security)
        amt = int(value / cd.last_price)
        if amt > 0:
            amt = (amt // lot) * lot
        elif amt < 0:
            amt = -((abs(amt) // lot) * lot)
        return self.order(security, amt)

    def order_target_value(self, security: str, value: float) -> Optional[Order]:
        target_val = max(0.0, float(value))
        if target_val <= 0:
            return self.order_target(security, 0)
        cd = self.get_current_data()[security]
        if cd.paused or not np.isfinite(cd.last_price) or cd.last_price <= 0:
            self.log.warn(f'[order_target_value] 停牌或无价格，跳过: {security}')
            self._record_preview_reject(security, 'rebalance', 'paused_or_no_price')
            return None
        pos = self.context.portfolio.positions.get(security)
        cur_amt = pos.total_amount if pos else 0
        lot = self._lot_size(security)
        # Target sizing uses the observable price; order() applies execution costs/cash limits.
        target_shares = int(target_val / cd.last_price / lot) * lot
        if target_shares == cur_amt:
            return None
        return self.order(security, target_shares - cur_amt)
