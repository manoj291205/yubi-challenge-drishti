"""Seeded random bonds and a small holiday calendar for pricing tests."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import numpy as np

from valuation.calendar import Calendar
from valuation.schedule import BondTerms

HOLIDAYS = frozenset(
    date(2019, 1, 1) + timedelta(days=offset) for offset in (25, 74, 226, 288, 300, 350, 400, 700)
)
CALENDAR = Calendar(HOLIDAYS)
NO_HOLIDAYS = Calendar(frozenset())


def random_bonds(n: int, seed: int) -> tuple[list[BondTerms], list[date]]:
    rng = np.random.default_rng(seed)
    bonds: list[BondTerms] = []
    settles: list[date] = []
    for _ in range(n):
        issue = date(2017, 1, 2) + timedelta(days=int(rng.integers(0, 900)))
        tenor_days = int(rng.integers(365, 3650))
        maturity = issue + timedelta(days=tenor_days)
        rate = Decimal(int(rng.integers(300, 1400))) / Decimal(10000)
        freq = int(rng.choice([1, 2]))
        bonds.append(BondTerms(issue, maturity, rate, freq))
        settles.append(issue + timedelta(days=int(rng.integers(1, tenor_days - 30))))
    return bonds, settles
