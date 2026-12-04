"""I1 (face scaling), I2 (yield round trip, solver convergence), I3 (due vs payment dates)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from bond_factory import CALENDAR, NO_HOLIDAYS, random_bonds
from valuation.calendar import Calendar
from valuation.config import Settings
from valuation.pricing import (
    cashflow_arrays,
    dirty_from_yield,
    dirty_from_yield_dec,
    polish_yield_dec,
    round_price,
)
from valuation.schedule import BondTerms, CashFlow, build_schedule
from valuation.solver import solve_yield

bond_strategy = st.builds(
    lambda issue_offset, tenor, rate_bp, freq: BondTerms(
        date(2018, 1, 1) + timedelta(days=issue_offset),
        date(2018, 1, 1) + timedelta(days=issue_offset + tenor),
        Decimal(rate_bp) / Decimal(10000),
        freq,
    ),
    st.integers(0, 700),
    st.integers(400, 3600),
    st.integers(0, 1500),
    st.sampled_from([1, 2]),
)


def _scaled(flows: list[CashFlow], factor: int) -> list[CashFlow]:
    return [CashFlow(f.due, f.pay, f.coupon * factor, f.principal * factor) for f in flows]


@given(bond_strategy, st.integers(1, 2500), st.integers(100, 2500))
def test_I1_doubling_face_doubles_the_decimal_price(
    cfg: Settings, bond: BondTerms, settle_offset: int, yield_bp: int
) -> None:
    settle = bond.issue_date + timedelta(
        days=settle_offset % (bond.maturity_date - bond.issue_date).days
    )
    flows = build_schedule(bond, CALENDAR)
    y = Decimal(yield_bp) / Decimal(10000)
    single = dirty_from_yield_dec(flows, settle, y, cfg.pricing, True)
    doubled = dirty_from_yield_dec(_scaled(flows, 2), settle, y, cfg.pricing, True)
    assert round_price(doubled, cfg.pricing) == round_price(2 * single, cfg.pricing)
    assert abs(doubled - 2 * single) < Decimal(10) ** -(cfg.pricing.decimal_prec - 4)


@given(bond_strategy, st.integers(1, 3500), st.integers(100, 2500))
def test_I2_price_to_yield_to_price_round_trips(
    cfg: Settings, bond: BondTerms, settle_offset: int, yield_bp: int
) -> None:
    span = (bond.maturity_date - bond.issue_date).days
    settle = bond.issue_date + timedelta(days=1 + settle_offset % (span - 2))
    flows = build_schedule(bond, NO_HOLIDAYS)
    t, cf = cashflow_arrays([flows], [settle], [False])
    dirty = dirty_from_yield(t, cf, np.array([yield_bp / 10000]), 1)
    solution = solve_yield(t, cf, dirty, 1, cfg.solver)
    assert solution.converged.all()
    assert abs(dirty_from_yield(t, cf, solution.x, 1)[0] - dirty[0]) < 1e-8


def test_I2_solver_converges_on_a_generated_universe(cfg: Settings) -> None:
    bonds, settles = random_bonds(10_000, seed=11)
    schedules = [build_schedule(b, NO_HOLIDAYS) for b in bonds]
    t, cf = cashflow_arrays(schedules, settles, [False] * len(bonds))
    rng = np.random.default_rng(12)
    true_yield = rng.uniform(0.03, 0.25, len(bonds))
    dirty = dirty_from_yield(t, cf, true_yield, 1)
    solution = solve_yield(t, cf, dirty, 1, cfg.solver)
    assert solution.converged.mean() >= 0.999
    assert (solution.converged & (solution.iterations <= 6)).mean() >= 0.999
    assert np.abs(solution.x - true_yield)[solution.converged].max() < 1e-8


def test_I2_decimal_polish_recovers_the_yield_to_decimal_precision(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2026, 3, 12), Decimal("0.0875"), 2)
    flows = build_schedule(bond, NO_HOLIDAYS)
    settle = date(2019, 11, 4)
    dirty = dirty_from_yield_dec(flows, settle, Decimal("0.0912345678"), cfg.pricing, False)
    t, cf = cashflow_arrays([flows], [settle], [False])
    approx = solve_yield(t, cf, np.array([float(dirty)]), 1, cfg.solver).x[0]
    polished = polish_yield_dec(approx, flows, settle, dirty, cfg.pricing, False)
    assert abs(polished - Decimal("0.0912345678")) < Decimal("1e-15")


def test_I3_due_date_price_equals_payment_date_price_without_holidays_or_weekends(
    cfg: Settings,
) -> None:
    # Due dates on working days only, so due == pay for every flow.
    bond = BondTerms(date(2019, 3, 12), date(2021, 3, 12), Decimal("0.09"), 1)
    flows = build_schedule(bond, NO_HOLIDAYS)
    assert all(f.due == f.pay for f in flows)
    settle = date(2019, 5, 2)
    on_due = dirty_from_yield_dec(flows, settle, Decimal("0.08"), cfg.pricing, False)
    on_pay = dirty_from_yield_dec(flows, settle, Decimal("0.08"), cfg.pricing, True)
    assert on_due == on_pay


def test_I3_payment_date_pricing_differs_when_a_holiday_shifts_a_flow(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2021, 3, 12), Decimal("0.09"), 1)
    flows = build_schedule(bond, Calendar(frozenset({date(2020, 3, 12)})))  # a Thursday
    assert [f.due == f.pay for f in flows] == [False, True]
    settle = date(2019, 5, 2)
    on_due = dirty_from_yield_dec(flows, settle, Decimal("0.08"), cfg.pricing, False)
    on_pay = dirty_from_yield_dec(flows, settle, Decimal("0.08"), cfg.pricing, True)
    assert on_pay < on_due


def test_I2_decimal_and_float_prices_agree_on_a_generated_universe(cfg: Settings) -> None:
    bonds, settles = random_bonds(300, seed=31)
    schedules = [build_schedule(b, CALENDAR) for b in bonds]
    t, cf = cashflow_arrays(schedules, settles, [True] * len(bonds))
    yields = np.random.default_rng(32).uniform(0.03, 0.25, len(bonds))
    float_prices = dirty_from_yield(t, cf, yields, cfg.pricing.compounding_per_year)
    for flows, settle, y, price in zip(schedules, settles, yields, float_prices, strict=True):
        exact = dirty_from_yield_dec(flows, settle, Decimal(float(y)), cfg.pricing, True)
        assert abs(float(exact) - price) < 1e-8
