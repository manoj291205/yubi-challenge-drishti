"""Vectorised safeguarded Newton ("rtsafe") for yield and z-spread (CLAUDE.md §3.3)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from valuation.config import SolverCfg
from valuation.pricing import (
    FloatArray,
    d_dirty_dy,
    d_dirty_dz,
    dirty_from_yield,
    dirty_from_z,
)
from valuation.schedule import PER_100

BoolArray = NDArray[np.bool_]
IntArray = NDArray[np.int64]
PriceAndSlope = Callable[[IntArray, FloatArray], tuple[FloatArray, FloatArray]]


@dataclass(frozen=True)
class Solution:
    x: FloatArray
    converged: BoolArray
    iterations: IntArray


def solve(
    price_and_slope: PriceAndSlope,
    target: FloatArray,
    x0: FloatArray,
    cfg: SolverCfg,
) -> Solution:
    """Find x with price(x) = target for every row; price must fall as x rises.

    `price_and_slope(rows, x)` returns the price and dP/dx for the given rows at x. A Newton step
    that leaves the current bracket is replaced by bisection. Rows that miss the tolerance are
    flagged in `converged`; their x is the last iterate, never NaN.
    """
    n = len(target)
    x = np.clip(x0, cfg.lo, cfg.hi)
    low = np.full(n, cfg.lo)
    high = np.full(n, cfg.hi)
    active = np.ones(n, dtype=np.bool_)
    converged = np.zeros(n, dtype=np.bool_)
    iterations = np.zeros(n, dtype=np.int64)
    for step in range(cfg.max_iter + 1):
        rows = np.flatnonzero(active)
        if rows.size == 0:
            break
        price, slope = price_and_slope(rows, x[rows])
        residual = price - target[rows]
        done = np.abs(residual) < cfg.price_tol
        converged[rows[done]] = True
        active[rows[done]] = False
        if step == cfg.max_iter:
            break
        keep = ~done
        rows, residual, slope = rows[keep], residual[keep], slope[keep]
        if rows.size == 0:
            break
        too_high = residual > 0
        low[rows] = np.where(too_high, x[rows], low[rows])
        high[rows] = np.where(~too_high, x[rows], high[rows])
        with np.errstate(divide="ignore", invalid="ignore"):
            newton = x[rows] - residual / slope
        outside = ~np.isfinite(newton) | (newton <= low[rows]) | (newton >= high[rows])
        x[rows] = np.where(outside, 0.5 * (low[rows] + high[rows]), newton)
        iterations[rows] += 1
    return Solution(x, converged, iterations)


def approx_ytm(
    annual_coupon: FloatArray, redemption: FloatArray, dirty: FloatArray, years: FloatArray
) -> FloatArray:
    """(C + (F - P) / n) / ((F + P) / 2): the textbook starting yield."""
    numerator = annual_coupon + (redemption - dirty) / years
    result: FloatArray = numerator / ((redemption + dirty) / 2.0)
    return result


def _start_yield(
    t: FloatArray, cf: FloatArray, dirty: FloatArray
) -> tuple[FloatArray, FloatArray, IntArray]:
    """Starting yield, years to the last flow and its column; rejects bonds with no flows left."""
    if t.shape[1] == 0 or (t.max(axis=1) <= 0).any():
        raise ValueError("every bond needs at least one cash flow after settlement")
    if not (np.isfinite(dirty) & (dirty > 0)).all():
        raise ValueError("dirty prices must be finite and positive")
    years = t.max(axis=1)
    redemption = np.full(len(t), float(PER_100))
    annual_coupon = (cf.sum(axis=1) - redemption) / years
    return approx_ytm(annual_coupon, redemption, dirty, years), years, t.argmax(axis=1)


def solve_yield(
    t: FloatArray,
    cf: FloatArray,
    dirty: FloatArray,
    m: int,
    cfg: SolverCfg,
) -> Solution:
    x0, _, _ = _start_yield(t, cf, dirty)

    def price_and_slope(rows: IntArray, y: FloatArray) -> tuple[FloatArray, FloatArray]:
        return dirty_from_yield(t[rows], cf[rows], y, m), d_dirty_dy(t[rows], cf[rows], y, m)

    return solve(price_and_slope, dirty, x0, cfg)


def solve_zspread(
    t: FloatArray,
    cf: FloatArray,
    df_curve: FloatArray,
    dirty: FloatArray,
    m: int,
    cfg: SolverCfg,
) -> Solution:
    ytm0, years, column = _start_yield(t, cf, dirty)
    last_df = df_curve[np.arange(len(t)), column]
    curve_zero = m * (last_df ** (-1.0 / (m * years)) - 1.0)

    def price_and_slope(rows: IntArray, z: FloatArray) -> tuple[FloatArray, FloatArray]:
        args = (t[rows], cf[rows], df_curve[rows], z, m)
        return dirty_from_z(*args), d_dirty_dz(*args)

    return solve(price_and_slope, dirty, ytm0 - curve_zero, cfg)
