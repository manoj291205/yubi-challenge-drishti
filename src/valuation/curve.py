"""Separable Nelson-Siegel zero curve fitted to G-sec prices (CLAUDE.md §3.4).

For each decay tau on a grid the three betas are fitted by Gauss-Newton on price errors, weighted
by 1 / modified duration; the tau with the smallest weighted sum of squares wins. The fit is
deterministic and has no local minima in tau because tau is searched exhaustively.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray

from valuation.config import CurveCfg, SolverCfg
from valuation.pricing import d_dirty_dy
from valuation.solver import solve_yield

FloatArray = NDArray[np.float64]

BP = 1e4  # yield decimals to basis points


@dataclass(frozen=True)
class GsecDay:
    """Cash-flow matrices (padded with zeros) and dirty prices of one day's G-secs."""

    t: FloatArray
    cf: FloatArray
    dirty: FloatArray


@dataclass(frozen=True)
class CurveFit:
    beta: FloatArray
    tau: float
    rmse_bp: float


def ns_basis(t: FloatArray, tau: float | FloatArray) -> FloatArray:
    """Columns [1, (1 - e^-x)/x, (1 - e^-x)/x - e^-x], x = t/tau; at x = 0 they are [1, 1, 0].

    `tau` broadcasts against `t`; the three columns are stacked on a new last axis.
    """
    x = np.asarray(t, dtype=np.float64) / tau
    decay = np.exp(-x)
    slope = np.where(x > 0, -np.expm1(-x) / np.where(x > 0, x, 1.0), 1.0)
    return np.stack([np.ones_like(x), slope, slope - decay], axis=-1)


def tau_grid(cfg: CurveCfg) -> FloatArray:
    return np.geomspace(cfg.tau_min, cfg.tau_max, cfg.tau_points)


def zero_rate(fit: CurveFit, t: FloatArray) -> FloatArray:
    rate: FloatArray = ns_basis(t, fit.tau) @ fit.beta
    return rate


def discount_factor(fit: CurveFit, t: FloatArray, m: int) -> FloatArray:
    """(1 + z(t)/m)^(-m t), the same compounding the bond price uses."""
    df: FloatArray = (1.0 + zero_rate(fit, t) / m) ** (-m * np.asarray(t))
    return df


def _yield_and_duration(day: GsecDay, m: int, solver: SolverCfg) -> tuple[FloatArray, FloatArray]:
    solution = solve_yield(day.t, day.cf, day.dirty, m, solver)
    if not solution.converged.all():
        raise ValueError("a G-sec yield did not converge, so its duration weight is undefined")
    duration: FloatArray = -d_dirty_dy(day.t, day.cf, solution.x, m) / day.dirty
    return solution.x, duration


def fit_day(day: GsecDay, m: int, solver: SolverCfg, cfg: CurveCfg) -> CurveFit:
    """Weighted least squares on price errors, all taus at once; returns the best tau."""
    if len(day.dirty) < cfg.min_quotes:
        raise ValueError(f"need at least {cfg.min_quotes} G-sec quotes, got {len(day.dirty)}")
    start_yield, duration = _yield_and_duration(day, m, solver)
    weight2 = (1.0 / duration) ** 2
    taus = tau_grid(cfg)
    basis = ns_basis(day.t[None, :, :], taus[:, None, None])
    maturity = day.t.max(axis=1)
    beta = np.einsum(
        "tkn,n->tk", np.linalg.pinv(ns_basis(maturity[None, :], taus[:, None])), start_yield
    )
    ridge = cfg.ridge * np.eye(3)

    def linearise(
        betas: FloatArray,
    ) -> tuple[FloatArray, FloatArray, FloatArray]:
        zero = np.einsum("tnwk,tk->tnw", basis, betas)
        base = 1.0 + zero / m
        discount_over_base = base ** (-m * day.t - 1.0)
        residual = (day.cf * base * discount_over_base).sum(axis=-1) - day.dirty
        slope_z = -day.t * day.cf * discount_over_base
        jacobian = np.einsum("tnw,tnwk->tnk", slope_z, basis)
        normal = np.einsum("tnk,n,tnl->tkl", jacobian, weight2, jacobian) + ridge
        gradient = np.einsum("tnk,n,tn->tk", jacobian, weight2, residual)
        return residual, normal, gradient

    for _ in range(cfg.gn_iters):
        _, normal, gradient = linearise(beta)
        beta = beta - np.einsum("tkl,tl->tk", np.linalg.pinv(normal), gradient)
    residual, normal, _ = linearise(beta)
    sse = (weight2 * residual**2).sum(axis=1)
    if cfg.cond_penalty > 0:
        sse = sse + cfg.cond_penalty * np.linalg.cond(normal)
    sse = np.where(np.isfinite(sse), sse, np.inf)
    if not np.isfinite(sse).any():
        raise ValueError("the curve fit is not finite for any tau")
    best = int(np.argmin(sse))
    yield_error = residual[best] / (day.dirty * duration)
    return CurveFit(
        beta=beta[best],
        tau=float(taus[best]),
        rmse_bp=float(np.sqrt(np.mean(yield_error**2)) * BP),
    )


def fit_all(
    days: Mapping[date, GsecDay], m: int, solver: SolverCfg, cfg: CurveCfg
) -> dict[date, CurveFit]:
    return {day: fit_day(inputs, m, solver, cfg) for day, inputs in sorted(days.items())}
