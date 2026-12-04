from __future__ import annotations

from datetime import date

import pytest

from valuation.calendar import Calendar

REPUBLIC_DAY = date(2021, 1, 26)  # a Tuesday
CAL = Calendar(frozenset({REPUBLIC_DAY}))


def test_weekend_and_holiday_are_not_working() -> None:
    assert not CAL.is_working(date(2021, 1, 23))  # Saturday
    assert not CAL.is_working(date(2021, 1, 24))  # Sunday
    assert not CAL.is_working(REPUBLIC_DAY)
    assert CAL.is_working(date(2021, 1, 25))


def test_next_and_prev_working_keep_working_days() -> None:
    assert CAL.next_working(date(2021, 1, 25)) == date(2021, 1, 25)
    assert CAL.prev_working(date(2021, 1, 25)) == date(2021, 1, 25)


def test_roll_directions_across_a_holiday() -> None:
    assert CAL.next_working(REPUBLIC_DAY) == date(2021, 1, 27)
    assert CAL.prev_working(REPUBLIC_DAY) == date(2021, 1, 25)


def test_roll_across_weekend_plus_holiday() -> None:
    friday_holiday = Calendar(frozenset({date(2021, 1, 22)}))
    assert friday_holiday.next_working(date(2021, 1, 22)) == date(2021, 1, 25)
    assert friday_holiday.prev_working(date(2021, 1, 23)) == date(2021, 1, 21)


def test_add_working_skips_weekend_and_holiday() -> None:
    assert CAL.add_working(date(2021, 1, 22), 1) == date(2021, 1, 25)  # Fri -> Mon
    assert CAL.add_working(date(2021, 1, 25), 1) == date(2021, 1, 27)  # Mon -> Wed (Tue holiday)
    assert CAL.add_working(date(2021, 1, 23), 0) == date(2021, 1, 25)


def test_add_working_rejects_negative() -> None:
    with pytest.raises(ValueError):
        CAL.add_working(date(2021, 1, 25), -1)
