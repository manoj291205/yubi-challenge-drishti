"""Vectorised yield solve vs a scalar Decimal loop on the same bonds (PDF "throughput speedups")."""

from __future__ import annotations

import json
import time
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from bond_factory import NO_HOLIDAYS, random_bonds
from valuation.config import Settings
from valuation.pricing import cashflow_arrays, dirty_from_yield, polish_yield_dec
from valuation.schedule import build_schedule
from valuation.solver import approx_ytm, solve_yield

N_BONDS = 10_000
MIN_SPEEDUP = 50


@pytest.fixture(scope="module")
def universe():  # type: ignore[no-untyped-def]
    bonds, settles = random_bonds(N_BONDS, seed=21)
    schedules = [build_schedule(b, NO_HOLIDAYS) for b in bonds]
    t, cf = cashflow_arrays(schedules, settles, [False] * N_BONDS)
    true_yield = np.random.default_rng(22).uniform(0.03, 0.25, N_BONDS)
    return schedules, settles, t, cf, dirty_from_yield(t, cf, true_yield, 1)


def _scalar_decimal_solve(universe, cfg: Settings) -> list[Decimal]:  # type: ignore[no-untyped-def]
    schedules, settles, t, cf, dirty = universe
    solved = []
    for i, flows in enumerate(schedules):
        years = t[i].max()
        coupon = (cf[i].sum() - 100.0) / years
        y = float(
            approx_ytm(np.array([coupon]), np.array([100.0]), dirty[i : i + 1], np.array([years]))[
                0
            ]
        )
        target = Decimal(float(dirty[i]))
        for _ in range(6):
            y_dec = polish_yield_dec(y, flows, settles[i], target, cfg.pricing, False)
            converged = abs(float(y_dec) - y) < 1e-12
            y = float(y_dec)
            if converged:
                break
        solved.append(y_dec)
    return solved


def test_vectorised_solver_speedup_over_scalar_decimal(benchmark, universe, cfg: Settings) -> None:  # type: ignore[no-untyped-def]
    _, _, t, cf, dirty = universe
    solution = benchmark(solve_yield, t, cf, dirty, 1, cfg.solver)
    assert solution.converged.all()
    vector_seconds = benchmark.stats.stats.mean

    started = time.perf_counter()
    scalar = _scalar_decimal_solve(universe, cfg)
    scalar_seconds = time.perf_counter() - started

    assert np.abs(np.array([float(y) for y in scalar]) - solution.x).max() < 1e-8
    benchmark.extra_info["bonds"] = N_BONDS
    benchmark.extra_info["vectorised_seconds"] = vector_seconds
    benchmark.extra_info["scalar_decimal_seconds"] = scalar_seconds
    benchmark.extra_info["speedup_x"] = scalar_seconds / vector_seconds
    Path("artifacts").mkdir(exist_ok=True)
    Path("artifacts/bench_pricing.json").write_text(
        json.dumps(benchmark.extra_info, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    assert scalar_seconds / vector_seconds > MIN_SPEEDUP
