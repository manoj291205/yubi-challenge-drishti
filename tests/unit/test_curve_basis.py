from __future__ import annotations

import numpy as np

from valuation.curve import ns_basis


def test_limit_at_zero_maturity_is_level_slope_curvature_of_1_1_0() -> None:
    np.testing.assert_array_equal(ns_basis(np.array([0.0]), 2.0), [[1.0, 1.0, 0.0]])


def test_columns_match_the_closed_form() -> None:
    t = np.array([0.5, 2.0, 10.0])
    tau = 1.37
    x = t / tau
    expected = np.stack(
        [np.ones(3), (1 - np.exp(-x)) / x, (1 - np.exp(-x)) / x - np.exp(-x)], axis=1
    )
    np.testing.assert_allclose(ns_basis(t, tau), expected, rtol=1e-13)


def test_tiny_maturity_stays_finite_and_continuous() -> None:
    near = ns_basis(np.array([1e-12]), 1.0)
    np.testing.assert_allclose(near, [[1.0, 1.0, 0.0]], atol=1e-9)
