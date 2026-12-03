"""Act/Act-SEBI year fractions and accrued interest, in exact integer / Fraction arithmetic."""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal
from fractions import Fraction

DAYS_IN_YEAR = 365
DAYS_IN_LEAP_YEAR = 366


def add_years(day: date, years: int) -> date:
    """Move by whole years; 29 Feb lands on 28 Feb in a non-leap target year."""
    target = day.year + years
    if day.month == 2 and day.day == 29 and not calendar.isleap(target):
        return date(target, 2, 28)
    return day.replace(year=target)


def contains_feb29(start: date, end: date) -> bool:
    """True when 29 February lies in (start, end]."""
    return any(
        start < date(year, 2, 29) <= end
        for year in range(start.year, end.year + 1)
        if calendar.isleap(year)
    )


def yearfrac_actact(start: date, end: date) -> Fraction:
    """Whole anniversary years counted back from `end`, each worth 1, plus the stub.

    The stub is days / 366 when it spans a 29 February, otherwise days / 365.
    """
    if end == start:
        return Fraction(0)
    if end < start:
        return -yearfrac_actact(end, start)
    years = end.year - start.year
    while add_years(end, -years) < start:
        years -= 1
    anchor = add_years(end, -years)
    stub_days = (anchor - start).days
    denominator = DAYS_IN_LEAP_YEAR if contains_feb29(start, anchor) else DAYS_IN_YEAR
    return Fraction(years) + Fraction(stub_days, denominator)


def accrued_interest(
    coupon_payment_dates: list[date],
    coupons: list[Decimal],
    issue_date: date,
    settle: date,
) -> Decimal:
    """Accrued per 100 at `settle`: the next coupon pro-rated over the current coupon period.

    The period runs between coupon payment dates (the issue date before the first coupon).
    Zero on a coupon date and after the last coupon.
    """
    if settle < issue_date:
        raise ValueError("settlement before the issue date")
    previous = issue_date
    for pay, coupon in zip(coupon_payment_dates, coupons, strict=True):
        if pay <= settle:
            previous = pay
            continue
        elapsed = (settle - previous).days
        period = (pay - previous).days
        return coupon * Decimal(elapsed) / Decimal(period)
    return Decimal(0)
