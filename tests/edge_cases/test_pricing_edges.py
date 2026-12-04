from __future__ import annotations

from datetime import date
from decimal import Decimal

import numpy as np
import pytest

from bond_factory import NO_HOLIDAYS
from valuation.calendar import Calendar
from valuation.config import Settings
from valuation.daycount import accrued_interest
from valuation.pricing import (
    SEBI_DUE_DATE_RULE_FROM,
    cashflow_arrays,
    dirty_from_yield,
    round_price,
    settlement_date,
    use_payment_dates,
)
from valuation.schedule import BondTerms, build_schedule
from valuation.solver import solve_yield


def test_settlement_on_a_coupon_date_drops_that_coupon() -> None:
    bond = BondTerms(date(2019, 3, 12), date(2021, 3, 12), Decimal("0.10"), 1)
    flows = build_schedule(bond, NO_HOLIDAYS)
    t, cf = cashflow_arrays([flows], [date(2020, 3, 12)], [False])
    assert t.shape == (1, 1)
    assert cf[0, 0] == 110.0


def test_matured_bond_is_rejected_by_the_solver(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2020, 3, 12), Decimal("0.10"), 1)
    flows = build_schedule(bond, NO_HOLIDAYS)
    t, cf = cashflow_arrays([flows], [date(2020, 3, 12)], [False])
    assert t.shape == (1, 0)
    with pytest.raises(ValueError, match="cash flow"):
        solve_yield(t, cf, np.array([100.0]), 1, cfg.solver)


@pytest.mark.parametrize("bad", [np.nan, np.inf, 0.0, -5.0])
def test_invalid_dirty_price_is_rejected_not_returned_as_nan(cfg: Settings, bad: float) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2024, 3, 12), Decimal("0.10"), 1)
    t, cf = cashflow_arrays([build_schedule(bond, NO_HOLIDAYS)], [date(2019, 3, 12)], [False])
    with pytest.raises(ValueError, match="dirty prices"):
        solve_yield(t, cf, np.array([bad]), 1, cfg.solver)


@pytest.mark.parametrize("freq", [0, 5, -1])
def test_coupon_frequency_must_divide_twelve(freq: int) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2024, 3, 12), Decimal("0.10"), freq)
    with pytest.raises(ValueError, match="coupon_freq"):
        build_schedule(bond, NO_HOLIDAYS)


def test_settlement_adds_working_days_from_config(cfg: Settings) -> None:
    friday = date(2021, 1, 22)
    assert settlement_date(friday, Calendar(frozenset()), cfg.pricing) == date(2021, 1, 25)


def test_accrued_before_issue_is_rejected() -> None:
    with pytest.raises(ValueError, match="before the issue"):
        accrued_interest([date(2020, 3, 12)], [Decimal(10)], date(2019, 3, 12), date(2019, 3, 1))


def test_solver_bracket_must_keep_prices_defined(cfg: Settings) -> None:
    with pytest.raises(ValueError, match="solver.lo"):
        Settings.model_validate(
            {**cfg.model_dump(), "solver": {**cfg.solver.model_dump(), "lo": -1.0}}
        )


def test_last_coupon_period_prices_a_single_flow(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2020, 3, 12), Decimal("0.10"), 1)
    flows = build_schedule(bond, NO_HOLIDAYS)
    t, cf = cashflow_arrays([flows], [date(2019, 12, 12)], [False])
    price = dirty_from_yield(t, cf, np.array([0.10]), 1)[0]
    assert price == pytest.approx(110 * 1.1 ** -(91 / 366), rel=1e-12)
    solution = solve_yield(t, cf, np.array([price]), 1, cfg.solver)
    assert solution.converged.all()
    assert solution.x[0] == pytest.approx(0.10, abs=1e-9)


def test_padding_rows_do_not_change_prices() -> None:
    short = BondTerms(date(2019, 3, 12), date(2020, 3, 12), Decimal("0.10"), 1)
    long = BondTerms(date(2019, 3, 12), date(2029, 3, 12), Decimal("0.07"), 2)
    flows = [build_schedule(short, NO_HOLIDAYS), build_schedule(long, NO_HOLIDAYS)]
    settle = date(2019, 3, 12)
    both = dirty_from_yield(
        *cashflow_arrays(flows, [settle] * 2, [False] * 2), np.array([0.09] * 2), 1
    )
    alone = dirty_from_yield(*cashflow_arrays(flows[:1], [settle], [False]), np.array([0.09]), 1)
    assert both[0] == alone[0]


def test_negative_yield_inside_the_bracket_is_solved(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2024, 3, 12), Decimal("0.01"), 1)
    t, cf = cashflow_arrays([build_schedule(bond, NO_HOLIDAYS)], [date(2019, 3, 12)], [False])
    dirty = dirty_from_yield(t, cf, np.array([-0.02]), 1)
    solution = solve_yield(t, cf, dirty, 1, cfg.solver)
    assert solution.converged.all()
    assert solution.x[0] == pytest.approx(-0.02, abs=1e-9)


def test_price_beyond_the_bracket_is_flagged_not_nan(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2024, 3, 12), Decimal("0.10"), 1)
    t, cf = cashflow_arrays([build_schedule(bond, NO_HOLIDAYS)], [date(2019, 3, 12)], [False])
    solution = solve_yield(t, cf, np.array([1e-3]), 1, cfg.solver)
    assert not solution.converged[0]
    assert np.isfinite(solution.x[0])


def test_due_date_rule_switch_is_18_aug_2025(cfg: Settings) -> None:
    assert use_payment_dates(date(2025, 8, 17), cfg.pricing)
    assert not use_payment_dates(SEBI_DUE_DATE_RULE_FROM, cfg.pricing)


def test_rounding_is_half_even_to_four_places(cfg: Settings) -> None:
    assert round_price(Decimal("98.12345"), cfg.pricing) == Decimal("98.1234")
    assert round_price(Decimal("98.12355"), cfg.pricing) == Decimal("98.1236")


def test_redemption_on_holiday_moves_the_payment_date_only() -> None:
    holiday = date(2021, 1, 26)
    cal = Calendar(frozenset({holiday}))
    bond = BondTerms(date(2019, 1, 26), holiday, Decimal("0.09"), 1)
    flows = build_schedule(bond, cal)
    settle = date(2020, 6, 1)
    due_t, cf = cashflow_arrays([flows], [settle], [False])
    pay_t, _ = cashflow_arrays([flows], [settle], [True])
    assert pay_t[0, -1] < due_t[0, -1]
    assert cf[0, -1] == 109.0
