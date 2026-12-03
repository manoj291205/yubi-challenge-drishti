from __future__ import annotations

from datetime import date
from decimal import Decimal
from fractions import Fraction

import pytest

from valuation.daycount import accrued_interest, add_years, contains_feb29, yearfrac_actact


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (date(2019, 3, 1), date(2020, 3, 1), Fraction(1)),
        (date(2019, 7, 1), date(2020, 2, 29), Fraction(243, 366)),
        (date(2020, 3, 1), date(2020, 12, 31), Fraction(305, 365)),
        (date(2020, 2, 28), date(2020, 3, 1), Fraction(2, 366)),
        (date(2019, 2, 28), date(2020, 2, 29), Fraction(1)),
        (date(2016, 2, 28), date(2020, 2, 29), Fraction(4) + Fraction(1, 366)),
        (date(2019, 3, 12), date(2019, 9, 12), Fraction(184, 365)),
        (date(2019, 3, 12), date(2020, 9, 12), 1 + Fraction(184, 365)),
        (date(2019, 3, 12), date(2019, 3, 12), Fraction(0)),
    ],
)
def test_actact_sebi_leap_year_goldens(start: date, end: date, expected: Fraction) -> None:
    assert yearfrac_actact(start, end) == expected


def test_reversed_arguments_negate() -> None:
    assert yearfrac_actact(date(2020, 3, 1), date(2019, 7, 1)) == -yearfrac_actact(
        date(2019, 7, 1), date(2020, 3, 1)
    )


def test_feb29_membership_is_half_open() -> None:
    assert not contains_feb29(date(2020, 2, 29), date(2020, 3, 1))  # start excluded
    assert contains_feb29(date(2020, 2, 28), date(2020, 2, 29))  # end included
    assert not contains_feb29(date(2021, 1, 1), date(2021, 12, 31))


def test_add_years_clamps_feb29() -> None:
    assert add_years(date(2020, 2, 29), -1) == date(2019, 2, 28)
    assert add_years(date(2020, 2, 29), -4) == date(2016, 2, 29)


def test_accrued_mid_period_uses_days_between_payment_dates() -> None:
    pays = [date(2020, 3, 12), date(2021, 3, 12)]
    coupons = [Decimal(10), Decimal(10)]
    accrued = accrued_interest(pays, coupons, date(2019, 3, 12), date(2019, 9, 12))
    assert accrued == Decimal(10) * Decimal(184) / Decimal(366)


def test_accrued_is_zero_on_a_coupon_date_and_after_the_last() -> None:
    pays = [date(2020, 3, 12), date(2021, 3, 12)]
    coupons = [Decimal(10), Decimal(10)]
    assert accrued_interest(pays, coupons, date(2019, 3, 12), date(2020, 3, 12)) == 0
    assert accrued_interest(pays, coupons, date(2019, 3, 12), date(2021, 3, 12)) == 0
