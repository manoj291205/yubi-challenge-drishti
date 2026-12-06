"""Dirty-price functions: float64 arrays for batches, Decimal twins for reported numbers.

P(y) = sum_j CF_j (1 + y/m)^(-m t_j) with t_j the Act/Act-SEBI fraction from settlement to the
cash flow's due date (CLAUDE.md §3.3). Padding cash flows have CF = 0 and t = 0, so they add
nothing.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

import numpy as np
from numpy.typing import NDArray

from valuation.calendar import Calendar
from valuation.config import PricingCfg
from valuation.daycount import yearfrac_actact
from valuation.schedule import CashFlow

FloatArray = NDArray[np.float64]


def use_payment_dates(trade_date: date, cfg: PricingCfg) -> bool:
    return cfg.pre_aug2025_use_payment_date and trade_date < cfg.due_date_rule_from


def _pricing_date(flow: CashFlow, on_payment_date: bool) -> date:
    return flow.pay if on_payment_date else flow.due


def cashflow_arrays(
    schedules: Sequence[Sequence[CashFlow]],
    settles: Sequence[date],
    on_payment_date: Sequence[bool],
) -> tuple[FloatArray, FloatArray]:
    """Padded (t, cf) matrices, one row per bond, keeping only flows after settlement."""
    kept: list[list[tuple[float, float]]] = []
    years: dict[tuple[date, date], float] = {}
    for flows, settle, use_pay in zip(schedules, settles, on_payment_date, strict=True):
        rows: list[tuple[float, float]] = []
        for flow in flows:
            when = _pricing_date(flow, use_pay)
            if when <= settle:
                continue
            if (settle, when) not in years:
                years[settle, when] = float(yearfrac_actact(settle, when))
            rows.append((years[settle, when], float(flow.amount)))
        kept.append(rows)
    width = max((len(rows) for rows in kept), default=0)
    t = np.zeros((len(kept), width))
    cf = np.zeros((len(kept), width))
    for i, rows in enumerate(kept):
        for j, (t_j, cf_j) in enumerate(rows):
            t[i, j] = t_j
            cf[i, j] = cf_j
    return t, cf


def dirty_from_yield(t: FloatArray, cf: FloatArray, y: FloatArray, m: int) -> FloatArray:
    base = 1.0 + y[:, None] / m
    result: FloatArray = (cf * base ** (-m * t)).sum(axis=1)
    return result


def d_dirty_dy(t: FloatArray, cf: FloatArray, y: FloatArray, m: int) -> FloatArray:
    base = 1.0 + y[:, None] / m
    result: FloatArray = (-t * cf * base ** (-m * t - 1.0)).sum(axis=1)
    return result


def dirty_from_z(
    t: FloatArray, cf: FloatArray, df_curve: FloatArray, z: FloatArray, m: int
) -> FloatArray:
    base = 1.0 + z[:, None] / m
    result: FloatArray = (cf * df_curve * base ** (-m * t)).sum(axis=1)
    return result


def d_dirty_dz(
    t: FloatArray, cf: FloatArray, df_curve: FloatArray, z: FloatArray, m: int
) -> FloatArray:
    base = 1.0 + z[:, None] / m
    result: FloatArray = (-t * cf * df_curve * base ** (-m * t - 1.0)).sum(axis=1)
    return result


def _decimal_terms(
    flows: Sequence[CashFlow], settle: date, on_payment_date: bool
) -> list[tuple[Decimal, Decimal]]:
    terms = []
    for flow in flows:
        when = _pricing_date(flow, on_payment_date)
        if when > settle:
            frac = yearfrac_actact(settle, when)
            terms.append((Decimal(frac.numerator) / Decimal(frac.denominator), flow.amount))
    return terms


def dirty_from_yield_dec(
    flows: Sequence[CashFlow],
    settle: date,
    y: Decimal,
    cfg: PricingCfg,
    on_payment_date: bool,
) -> Decimal:
    m = cfg.compounding_per_year
    with localcontext() as ctx:
        ctx.prec = cfg.decimal_prec
        base = 1 + y / m
        terms = _decimal_terms(flows, settle, on_payment_date)
        return sum((amount * base ** (-(m * t)) for t, amount in terms), Decimal(0))


def polish_yield_dec(
    y: float,
    flows: Sequence[CashFlow],
    settle: date,
    dirty: Decimal,
    cfg: PricingCfg,
    on_payment_date: bool,
) -> Decimal:
    """One Newton step in Decimal, so a reported yield is exact to the Decimal context."""
    m = cfg.compounding_per_year
    with localcontext() as ctx:
        ctx.prec = cfg.decimal_prec
        y_dec = Decimal(y)
        base = 1 + y_dec / m
        terms = _decimal_terms(flows, settle, on_payment_date)
        price = sum((amount * base ** (-(m * t)) for t, amount in terms), Decimal(0))
        slope = sum((-t * amount * base ** (-(m * t) - 1) for t, amount in terms), Decimal(0))
        return y_dec - (price - dirty) / slope


def settlement_date(trade_day: date, cal: Calendar, cfg: PricingCfg) -> date:
    return cal.add_working(trade_day, cfg.settlement_lag_days)


def round_price(price: Decimal, cfg: PricingCfg) -> Decimal:
    return price.quantize(Decimal(1).scaleb(-cfg.round_dp), rounding=ROUND_HALF_EVEN)
