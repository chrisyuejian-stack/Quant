# -*- coding: utf-8 -*-
"""
China A-share (SSE / SZSE) official trading-day calendar helper for next-open preview
and weekly/monthly periodic schedule resolution.

Sources:
- 2025: SSE Notice on 2025 Holiday Schedule (2024-12-20)
- 2026: SSE Notice on 2026 Holiday Schedule (2025-12-22, 上证公告)
- 2027: State Council 2027 Holiday Schedule (国办发明电〔2026〕10号, 2026-11-05; weekends always closed on A-share)
"""
from __future__ import annotations

import datetime as dt
from typing import Iterable, List, Optional, Set, Tuple


def _date_range(start_iso: str, end_iso: str) -> List[dt.date]:
    s = dt.date.fromisoformat(start_iso)
    e = dt.date.fromisoformat(end_iso)
    out: List[dt.date] = []
    cur = s
    while cur <= e:
        out.append(cur)
        cur += dt.timedelta(days=1)
    return out


# Official China A-share (SSE/SZSE) statutory holiday closed dates (weekdays & holiday spans;
# weekends are ALWAYS closed on A-share even on State Council make-up working weekends).
CN_STATUTORY_HOLIDAYS: Set[dt.date] = set(
    # --- 2025 ---
    _date_range('2025-01-01', '2025-01-01')  # 元旦
    + _date_range('2025-01-28', '2025-02-04')  # 春节
    + _date_range('2025-04-04', '2025-04-06')  # 清明
    + _date_range('2025-05-01', '2025-05-05')  # 劳动节
    + _date_range('2025-05-31', '2025-06-02')  # 端午
    + _date_range('2025-10-01', '2025-10-08')  # 国庆+中秋
    # --- 2026 (SSE 2025-12-22 公告) ---
    + _date_range('2026-01-01', '2026-01-03')  # 元旦 (1/5 开市)
    + _date_range('2026-02-15', '2026-02-23')  # 春节 (2/24 开市)
    + _date_range('2026-04-04', '2026-04-06')  # 清明 (4/7 开市)
    + _date_range('2026-05-01', '2026-05-05')  # 劳动节 (5/6 开市)
    + _date_range('2026-06-19', '2026-06-21')  # 端午 (6/22 开市)
    + _date_range('2026-09-25', '2026-09-27')  # 中秋 (9/28 开市)
    + _date_range('2026-10-01', '2026-10-07')  # 国庆 (10/8 开市)
    # --- 2027 (国办发明电〔2026〕10号; 周末一律休市) ---
    + _date_range('2027-01-01', '2027-01-03')  # 元旦 (1/4 开市)
    + _date_range('2027-02-05', '2027-02-13')  # 春节 (2/14 周日休市, 2/15 开市)
    + _date_range('2027-04-03', '2027-04-05')  # 清明 (4/6 开市)
    + _date_range('2027-05-01', '2027-05-05')  # 劳动节 (5/6 开市)
    + _date_range('2027-06-09', '2027-06-09')  # 端午 (6/10 开市)
    + _date_range('2027-09-15', '2027-09-15')  # 中秋 (9/16 开市)
    + _date_range('2027-10-01', '2027-10-07')  # 国庆 (10/8 开市)
)

CALENDAR_VERIFIED_FROM = dt.date(2025, 1, 1)
CALENDAR_VERIFIED_THROUGH = dt.date(2027, 12, 31)


def _normalize_known(known_trade_days: Optional[Iterable[dt.date]]) -> Tuple[List[dt.date], Set[dt.date]]:
    if not known_trade_days:
        return [], set()
    uniq = sorted({d for d in known_trade_days if isinstance(d, dt.date)})
    return uniq, set(uniq)


def is_cn_trade_day(
    day: dt.date,
    known_trade_days: Optional[Iterable[dt.date]] = None,
) -> Tuple[bool, bool]:
    """Return (is_trade_day, calendar_verified) for a given date."""
    sorted_known, known_set = _normalize_known(known_trade_days)
    if sorted_known and sorted_known[0] <= day <= sorted_known[-1]:
        return (day in known_set), True
    if day.weekday() >= 5:
        return False, True
    if CALENDAR_VERIFIED_FROM <= day <= CALENDAR_VERIFIED_THROUGH:
        return (day not in CN_STATUTORY_HOLIDAYS), True
    # Outside verified range: weekday guess only, explicitly unverified
    return True, False


def next_cn_trade_day(
    after_day: dt.date,
    known_trade_days: Optional[Iterable[dt.date]] = None,
) -> Tuple[dt.date, bool, str]:
    """
    Resolve the next China A-share trading day strictly after `after_day`.
    Returns `(next_day, calendar_verified, calendar_source)`.
    """
    sorted_known, _ = _normalize_known(known_trade_days)
    future_known = [d for d in sorted_known if d > after_day]
    if future_known:
        return future_known[0], True, 'datastore_calendar'

    cur = after_day + dt.timedelta(days=1)
    for _ in range(30):
        is_td, verified = is_cn_trade_day(cur)
        if is_td:
            src = 'builtin_sse_2025_2027' if verified else 'unverified_weekday_fallback'
            return cur, verified, src
        cur += dt.timedelta(days=1)
    # Fallback safety (should never happen within 30 days)
    return after_day + dt.timedelta(days=1), False, 'unverified_weekday_fallback'


def get_week_trade_days(
    target_day: dt.date,
    known_trade_days: Optional[Iterable[dt.date]] = None,
) -> Tuple[List[dt.date], bool]:
    """Return all trading days in target_day's ISO week plus whether the whole week is calendar-verified."""
    monday = target_day - dt.timedelta(days=target_day.weekday())
    days: List[dt.date] = []
    all_verified = True
    for offset in range(7):
        d = monday + dt.timedelta(days=offset)
        is_td, verified = is_cn_trade_day(d, known_trade_days=known_trade_days)
        all_verified = all_verified and verified
        if is_td:
            days.append(d)
    return days, all_verified


def get_month_trade_days(
    target_day: dt.date,
    known_trade_days: Optional[Iterable[dt.date]] = None,
) -> Tuple[List[dt.date], bool]:
    """Return all trading days in target_day's calendar month plus whether the whole month is calendar-verified."""
    cur = dt.date(target_day.year, target_day.month, 1)
    days: List[dt.date] = []
    all_verified = True
    while cur.month == target_day.month:
        is_td, verified = is_cn_trade_day(cur, known_trade_days=known_trade_days)
        all_verified = all_verified and verified
        if is_td:
            days.append(cur)
        cur += dt.timedelta(days=1)
    return days, all_verified
