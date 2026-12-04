from __future__ import annotations

from datetime import date
from decimal import Decimal

import numpy as np

from bond_factory import CALENDAR, NO_HOLIDAYS
from valuation.config import Settings
from valuation.daycount import accrued_interest
from valuation.pricing import (
    cashflow_arrays,
    dirty_from_yield,
    dirty_from_yield_dec,
    round_price,
)
from valuation.schedule import BondTerms, build_schedule


def _dec_price(bond: BondTerms, settle: date, y: str, cfg: Settings, cal=NO_HOLIDAYS) -> Decimal:
    flows = build_schedule(bond, cal)
    return dirty_from_yield_dec(flows, settle, Decimal(y), cfg.pricing, False)


def test_par_bond_prices_at_par(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2021, 3, 12), Decimal("0.10"), 1)
    price = _dec_price(bond, date(2019, 3, 12), "0.10", cfg)
    assert round_price(price, cfg.pricing) == Decimal("100.0000")
    assert abs(price - 100) < Decimal("1e-20")


def test_zero_coupon_one_year(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2020, 3, 12), Decimal(0), 1)
    price = _dec_price(bond, date(2019, 3, 12), "0.05", cfg)
    assert round_price(price, cfg.pricing) == Decimal("95.2381")


def test_semiannual_bond_against_hand_computed_times(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2022, 3, 12), Decimal("0.08"), 2)
    half = 184 / 365
    times = [half, 1.0, 1 + half, 2.0, 2 + half, 3.0]
    expected = sum(4.0 * 1.07**-t for t in times) + 100 * 1.07**-3.0
    price = _dec_price(bond, date(2019, 3, 12), "0.07", cfg)
    assert abs(float(price) - expected) < 1e-9


def test_float_batch_matches_decimal_within_1e8(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2024, 3, 12), Decimal("0.0925"), 2)
    settle = date(2019, 8, 20)
    flows = build_schedule(bond, CALENDAR)
    t, cf = cashflow_arrays([flows], [settle], [True])
    float_price = dirty_from_yield(t, cf, np.array([0.0813]), 1)[0]
    decimal_price = dirty_from_yield_dec(flows, settle, Decimal("0.0813"), cfg.pricing, True)
    assert abs(float_price - float(decimal_price)) < 1e-8


def test_clean_is_dirty_minus_accrued(cfg: Settings) -> None:
    bond = BondTerms(date(2019, 3, 12), date(2021, 3, 12), Decimal("0.10"), 1)
    flows = build_schedule(bond, NO_HOLIDAYS)
    settle = date(2019, 9, 12)
    accrued = accrued_interest(
        [f.pay for f in flows], [f.coupon for f in flows], bond.issue_date, settle
    )
    dirty = dirty_from_yield_dec(flows, settle, Decimal("0.10"), cfg.pricing, False)
    assert accrued == Decimal(10) * Decimal(184) / Decimal(366)
    first_period = 182 / 366  # 12 Sep 2019 to 12 Mar 2020 spans 29 Feb 2020
    expected_dirty = 10 * 1.1**-first_period + 110 * 1.1 ** -(1 + first_period)
    assert abs(float(dirty) - expected_dirty) < 1e-9
    assert abs(float(dirty - accrued) - (expected_dirty - 10 * 184 / 366)) < 1e-9
