from __future__ import annotations

from datetime import date
from decimal import Decimal

from bond_factory import CALENDAR, NO_HOLIDAYS
from valuation.calendar import Calendar
from valuation.schedule import BondTerms, add_months_eom, build_schedule


def test_semiannual_dues_roll_back_from_maturity() -> None:
    bond = BondTerms(date(2019, 3, 12), date(2021, 3, 12), Decimal("0.08"), 2)
    flows = build_schedule(bond, NO_HOLIDAYS)
    assert [f.due for f in flows] == [
        date(2019, 9, 12),
        date(2020, 3, 12),
        date(2020, 9, 12),
        date(2021, 3, 12),
    ]
    assert [f.coupon for f in flows] == [Decimal(4)] * 4
    assert [f.principal for f in flows] == [0, 0, 0, 100]


def test_month_end_maturity_keeps_month_end_dues() -> None:
    bond = BondTerms(date(2019, 1, 1), date(2020, 6, 30), Decimal("0.08"), 2)
    dues = [f.due for f in build_schedule(bond, NO_HOLIDAYS)]
    assert dues == [date(2019, 6, 30), date(2019, 12, 31), date(2020, 6, 30)]


def test_non_month_end_does_not_drift_through_february() -> None:
    assert add_months_eom(date(2020, 8, 30), -6) == date(2020, 2, 29)
    bond = BondTerms(date(2019, 1, 1), date(2020, 8, 30), Decimal("0.08"), 2)
    dues = [f.due for f in build_schedule(bond, NO_HOLIDAYS)]
    assert dues == [date(2019, 2, 28), date(2019, 8, 30), date(2020, 2, 29), date(2020, 8, 30)]


def test_short_first_period_pays_a_pro_rata_coupon() -> None:
    bond = BondTerms(date(2019, 5, 1), date(2021, 3, 15), Decimal("0.08"), 2)
    first = build_schedule(bond, NO_HOLIDAYS)[0]
    assert first.due == date(2019, 9, 15)
    assert first.coupon == Decimal(8) * Decimal(137) / Decimal(365)


def test_redemption_on_a_holiday_is_paid_the_previous_working_day() -> None:
    republic_day = date(2021, 1, 26)
    bond = BondTerms(date(2019, 1, 26), republic_day, Decimal("0.09"), 1)
    flows = build_schedule(bond, Calendar(frozenset({republic_day})))
    assert flows[-1].due == republic_day
    assert flows[-1].pay == date(2021, 1, 25)


def test_coupon_on_a_holiday_is_paid_the_next_working_day() -> None:
    holiday = date(2020, 1, 27)
    bond = BondTerms(date(2019, 1, 27), date(2021, 1, 27), Decimal("0.09"), 1)
    flows = build_schedule(bond, Calendar(frozenset({holiday})))
    assert flows[0].due == holiday
    assert flows[0].pay == date(2020, 1, 28)
    assert flows[0].coupon == Decimal(9)


def test_weekend_due_dates_roll_by_direction() -> None:
    bond = BondTerms(date(2019, 3, 15), date(2020, 3, 15), Decimal("0.09"), 1)  # a Sunday
    flows = build_schedule(bond, NO_HOLIDAYS)
    assert flows[-1].pay == date(2020, 3, 13)


def test_zero_coupon_has_a_single_flow() -> None:
    bond = BondTerms(date(2019, 3, 12), date(2020, 3, 12), Decimal(0), 2)
    flows = build_schedule(bond, CALENDAR)
    assert len(flows) == 1
    assert flows[0].amount == 100


def test_maturity_not_after_issue_is_rejected() -> None:
    import pytest

    with pytest.raises(ValueError):
        build_schedule(BondTerms(date(2020, 1, 1), date(2020, 1, 1), Decimal("0.05"), 1), CALENDAR)
