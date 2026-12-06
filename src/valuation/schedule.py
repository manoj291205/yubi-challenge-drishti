"""Coupon schedule with due and payment dates (CLAUDE.md §3.2, PSEUDOCODE M1, D-1)."""

from __future__ import annotations

import calendar as stdlib_calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from valuation.calendar import Calendar
from valuation.daycount import accrued_interest, yearfrac_actact

PER_100 = Decimal(100)
MONTHS_PER_YEAR = 12


@dataclass(frozen=True)
class BondTerms:
    issue_date: date
    maturity_date: date
    coupon_rate: Decimal
    coupon_freq: int


@dataclass(frozen=True)
class CashFlow:
    due: date
    pay: date
    coupon: Decimal
    principal: Decimal

    @property
    def amount(self) -> Decimal:
        return self.coupon + self.principal


def add_months_eom(day: date, months: int) -> date:
    """Move by whole months; a month-end date stays on the month end, others clamp."""
    index = day.year * MONTHS_PER_YEAR + (day.month - 1) + months
    year, month = divmod(index, MONTHS_PER_YEAR)
    month += 1
    last = stdlib_calendar.monthrange(year, month)[1]
    on_month_end = day.day == stdlib_calendar.monthrange(day.year, day.month)[1]
    return date(year, month, last if on_month_end else min(day.day, last))


def build_schedule(bond: BondTerms, cal: Calendar) -> list[CashFlow]:
    """Cash flows per 100 face, oldest first.

    Due dates roll back from maturity in steps of 12 / coupon_freq months, each computed from
    maturity so month-end clamping never drifts. A first period shorter than a full step is a
    stub whose coupon is pro-rated by the Act/Act-SEBI fraction (D-1). A coupon falling on a
    holiday is paid on the next working day; the redemption on the previous one (SEBI WG Annex E).
    """
    if bond.maturity_date <= bond.issue_date:
        raise ValueError("maturity_date must be after issue_date")
    if bond.coupon_freq < 1 or MONTHS_PER_YEAR % bond.coupon_freq:
        raise ValueError("coupon_freq must divide 12")
    if bond.coupon_rate == 0:
        pay = cal.prev_working(bond.maturity_date)
        return [CashFlow(bond.maturity_date, pay, Decimal(0), PER_100)]

    step = MONTHS_PER_YEAR // bond.coupon_freq
    dues: list[date] = []
    k = 0
    while (due := add_months_eom(bond.maturity_date, -step * k)) > bond.issue_date:
        dues.append(due)
        k += 1
    dues.reverse()

    regular_coupon = PER_100 * bond.coupon_rate / bond.coupon_freq
    flows: list[CashFlow] = []
    for index, due in enumerate(dues):
        coupon = regular_coupon
        if index == 0:
            full_period_start = add_months_eom(bond.maturity_date, -step * len(dues))
            if bond.issue_date > full_period_start:
                fraction = yearfrac_actact(bond.issue_date, due)
                coupon = (
                    PER_100
                    * bond.coupon_rate
                    * Decimal(fraction.numerator)
                    / Decimal(fraction.denominator)
                )
        is_last = due == bond.maturity_date
        pay = cal.prev_working(due) if is_last else cal.next_working(due)
        flows.append(CashFlow(due, pay, coupon, PER_100 if is_last else Decimal(0)))
    return flows


def accrued(flows: list[CashFlow], issue: date, settle: date) -> Decimal:
    return accrued_interest([f.pay for f in flows], [f.coupon for f in flows], issue, settle)
