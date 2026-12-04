"""I4: discount factors are in (0, 1] and non-increasing, known parameters are recovered, and
the fit is deterministic."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pytest

from valuation.config import DEFAULT_CONFIG, CurveCfg, Settings, load_settings
from valuation.curve import (
    BP,
    CurveFit,
    GsecDay,
    discount_factor,
    fit_all,
    fit_day,
    ns_basis,
    tau_grid,
    zero_rate,
)
from valuation.market.schema import load_dir
from valuation.store import gsec_inputs

MATURITIES = np.arange(1, 13, dtype=float)
COUPON = 6.0


def _annual_bonds(beta: np.ndarray, tau: float, m: int = 1) -> GsecDay:
    """One annual-coupon bond per maturity, priced exactly off a Nelson-Siegel zero curve."""
    width = int(MATURITIES.max())
    t = np.zeros((len(MATURITIES), width))
    cf = np.zeros_like(t)
    for row, maturity in enumerate(MATURITIES):
        n = int(maturity)
        t[row, :n] = np.arange(1, n + 1)
        cf[row, :n] = COUPON
        cf[row, n - 1] += 100.0
    zero = ns_basis(t, tau) @ beta
    dirty = (cf * (1.0 + zero / m) ** (-m * t)).sum(axis=1)
    return GsecDay(t, cf, dirty)


def test_a_known_curve_on_the_tau_grid_is_recovered(cfg: Settings) -> None:
    tau = float(tau_grid(cfg.curve)[22])
    beta = np.array([0.072, -0.018, -0.009])
    day = _annual_bonds(beta, tau)
    fit = fit_day(day, cfg.pricing.compounding_per_year, cfg.solver, cfg.curve)
    assert fit.tau == pytest.approx(tau)
    np.testing.assert_allclose(fit.beta, beta, atol=1e-6)
    repriced = (day.cf * discount_factor(fit, day.t, 1)).sum(axis=1)
    assert np.abs(repriced / day.dirty - 1.0).max() < 0.5e-4
    assert fit.rmse_bp < 0.01


def test_a_curve_between_grid_points_prices_inside_one_basis_point(cfg: Settings) -> None:
    grid = tau_grid(cfg.curve)
    tau = float(np.sqrt(grid[22] * grid[23]))
    day = _annual_bonds(np.array([0.072, -0.018, -0.009]), tau)
    fit = fit_day(day, 1, cfg.solver, cfg.curve)
    repriced = (day.cf * discount_factor(fit, day.t, 1)).sum(axis=1)
    assert np.abs(repriced / day.dirty - 1.0).max() < 1e-4


def test_semiannual_compounding_is_supported(cfg: Settings) -> None:
    tau = float(tau_grid(cfg.curve)[30])
    day = _annual_bonds(np.array([0.07, -0.01, 0.005]), tau, m=2)
    fit = fit_day(day, 2, cfg.solver, cfg.curve)
    np.testing.assert_allclose(fit.beta, [0.07, -0.01, 0.005], atol=1e-5)


def test_the_fit_is_deterministic(cfg: Settings) -> None:
    day = _annual_bonds(np.array([0.07, -0.02, -0.01]), 1.4)
    first = fit_day(day, 1, cfg.solver, cfg.curve)
    second = fit_day(day, 1, cfg.solver, cfg.curve)
    assert first.tau == second.tau
    np.testing.assert_array_equal(first.beta, second.beta)


def test_too_few_quotes_are_rejected(cfg: Settings) -> None:
    day = _annual_bonds(np.array([0.07, -0.02, -0.01]), 1.4)
    few = GsecDay(day.t[:2], day.cf[:2], day.dirty[:2])
    with pytest.raises(ValueError, match="at least"):
        fit_day(few, 1, cfg.solver, cfg.curve)


def test_a_price_the_solver_cannot_invert_is_rejected(cfg: Settings) -> None:
    day = _annual_bonds(np.array([0.07, -0.02, -0.01]), 1.4)
    broken = GsecDay(day.t, day.cf, np.full_like(day.dirty, 1e9))
    with pytest.raises(ValueError, match="did not converge"):
        fit_day(broken, 1, cfg.solver, cfg.curve)


def test_ridge_and_condition_penalty_paths_still_fit(cfg: Settings) -> None:
    penalised = CurveCfg.model_validate(
        {**cfg.curve.model_dump(), "ridge": 1e-12, "cond_penalty": 1e-30}
    )
    day = _annual_bonds(np.array([0.07, -0.02, -0.01]), float(tau_grid(cfg.curve)[25]))
    fit = fit_day(day, 1, cfg.solver, penalised)
    assert fit.rmse_bp < 0.5


def test_fit_all_returns_one_curve_per_day_in_date_order(cfg: Settings) -> None:
    day = _annual_bonds(np.array([0.07, -0.02, -0.01]), 1.4)
    fits = fit_all({date(2019, 1, 3): day, date(2019, 1, 2): day}, 1, cfg.solver, cfg.curve)
    assert list(fits) == [date(2019, 1, 2), date(2019, 1, 3)]


@pytest.fixture(scope="module")
def sample_days() -> dict[date, GsecDay]:
    settings = load_settings(DEFAULT_CONFIG, {})
    md = load_dir(Path("data/sample"), settings.data)
    days = gsec_inputs(md, md.calendar(), settings)
    keys = sorted(days)[:: len(days) // 30]
    return {k: days[k] for k in keys}


def test_I4_discount_factors_are_in_unit_interval_and_non_increasing(
    sample_days: dict[date, GsecDay], cfg: Settings
) -> None:
    for day, inputs in sample_days.items():
        fit = fit_day(inputs, 1, cfg.solver, cfg.curve)
        grid = np.linspace(0.0, float(inputs.t.max()), 400)
        df = discount_factor(fit, grid, 1)
        assert df[0] == pytest.approx(1.0), day
        assert (df > 0).all() and (df <= 1.0 + 1e-12).all(), day
        assert (np.diff(df) <= 1e-12).all(), day


def test_the_median_fit_error_on_the_sample_is_small(
    sample_days: dict[date, GsecDay], cfg: Settings
) -> None:
    errors = [fit_day(d, 1, cfg.solver, cfg.curve).rmse_bp for d in sample_days.values()]
    assert 0.0 < float(np.median(errors)) < 3.0


def test_zero_rate_and_discount_factor_agree_with_the_basis() -> None:
    fit = CurveFit(beta=np.array([0.07, -0.02, 0.01]), tau=1.5, rmse_bp=0.0)
    t = np.array([0.0, 1.0, 5.0])
    expected = ns_basis(t, 1.5) @ fit.beta
    np.testing.assert_allclose(zero_rate(fit, t), expected)
    np.testing.assert_allclose(discount_factor(fit, t, 2), (1 + expected / 2) ** (-2 * t))
    assert BP == 1e4
