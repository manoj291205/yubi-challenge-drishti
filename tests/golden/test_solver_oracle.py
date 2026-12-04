"""The vectorised solver against SciPy's Chandrupatla root finder (used only here, as an oracle)."""

from __future__ import annotations

import numpy as np
from scipy.optimize import elementwise

from bond_factory import NO_HOLIDAYS, random_bonds
from valuation.config import Settings
from valuation.pricing import cashflow_arrays, dirty_from_yield, dirty_from_z
from valuation.schedule import build_schedule
from valuation.solver import solve_yield, solve_zspread


def _universe(n: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    bonds, settles = random_bonds(n, seed)
    schedules = [build_schedule(b, NO_HOLIDAYS) for b in bonds]
    return cashflow_arrays(schedules, settles, [False] * n)


def test_yield_matches_chandrupatla(cfg: Settings) -> None:
    t, cf = _universe(500, seed=3)
    true_yield = np.random.default_rng(4).uniform(0.02, 0.30, len(t))
    dirty = dirty_from_yield(t, cf, true_yield, 1)
    ours = solve_yield(t, cf, dirty, 1, cfg.solver).x

    def residual(y: np.ndarray, row: np.ndarray) -> np.ndarray:
        rows = row.astype(int)
        return (cf[rows] * (1.0 + y[:, None]) ** -t[rows]).sum(axis=1) - dirty[rows]

    bracket = (np.full(len(t), cfg.solver.lo), np.full(len(t), cfg.solver.hi))
    oracle = elementwise.find_root(residual, bracket, args=(np.arange(len(t)),))
    assert oracle.success.all()
    assert np.abs(ours - oracle.x).max() < 1e-8


def test_zspread_recovers_the_spread_over_a_curve(cfg: Settings) -> None:
    t, cf = _universe(2000, seed=5)
    zero = 0.065
    df_curve = (1 + zero) ** -t
    true_z = np.random.default_rng(6).uniform(0.0005, 0.12, len(t))
    dirty = dirty_from_z(t, cf, df_curve, true_z, 1)
    solution = solve_zspread(t, cf, df_curve, dirty, 1, cfg.solver)
    assert solution.converged.mean() >= 0.999
    assert np.abs(solution.x - true_z)[solution.converged].max() < 1e-8


def test_zspread_over_a_flat_curve_is_the_compounded_yield_difference(cfg: Settings) -> None:
    t, cf = _universe(300, seed=7)
    zero = 0.06
    y = np.random.default_rng(8).uniform(0.07, 0.2, len(t))
    dirty = dirty_from_yield(t, cf, y, 1)
    z = solve_zspread(t, cf, (1 + zero) ** -t, dirty, 1, cfg.solver).x
    assert np.abs((1 + zero) * (1 + z) - (1 + y)).max() < 1e-8
