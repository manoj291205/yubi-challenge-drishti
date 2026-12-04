from __future__ import annotations

import math

import numpy as np
import pytest

from valuation import stats


def test_clopper_pearson_matches_the_known_interval() -> None:
    low, high = stats.clopper_pearson(5, 10, 0.05)
    assert low == pytest.approx(0.18709, abs=1e-4)
    assert high == pytest.approx(0.81291, abs=1e-4)


def test_clopper_pearson_edges() -> None:
    assert stats.clopper_pearson(0, 0, 0.05) == (0.0, 1.0)
    low, high = stats.clopper_pearson(0, 20, 0.05)
    assert low == 0.0 and high == pytest.approx(1 - 0.025 ** (1 / 20), abs=1e-9)
    assert stats.clopper_pearson(20, 20, 0.05)[1] == 1.0


def test_kupiec_matches_a_hand_computed_likelihood_ratio() -> None:
    miss = np.array([True] * 20 + [False] * 80)
    p_hat, alpha = 0.2, 0.1
    expected = -2 * (
        80 * math.log(1 - alpha)
        + 20 * math.log(alpha)
        - 80 * math.log(1 - p_hat)
        - 20 * math.log(p_hat)
    )
    result = stats.kupiec(miss, alpha)
    assert result.statistic == pytest.approx(expected)
    assert result.p_value == pytest.approx(math.erfc(math.sqrt(expected / 2)))


def test_kupiec_is_zero_at_the_nominal_rate_and_handles_no_misses() -> None:
    assert stats.kupiec(np.array([True] + [False] * 9), 0.1).statistic == pytest.approx(0.0)
    none = stats.kupiec(np.zeros(50, dtype=bool), 0.1)
    assert none.statistic == pytest.approx(-2 * 50 * math.log(0.9))


def test_christoffersen_detects_clustering_and_periodicity_but_not_independence() -> None:
    clustered = np.array(([True] * 10 + [False] * 90) * 5)
    periodic = np.array(([True] + [False] * 9) * 50)
    independent = np.random.default_rng(1).random(2000) < 0.1
    ind_c, cc_c = stats.christoffersen(clustered, 0.1)
    assert ind_c.p_value < 1e-6 and cc_c.statistic >= ind_c.statistic
    assert stats.christoffersen(periodic, 0.1)[0].p_value < 0.01
    assert stats.christoffersen(independent, 0.1)[0].p_value > 0.05


def test_diebold_mariano_sign_and_symmetry() -> None:
    rng = np.random.default_rng(1)
    good, bad = rng.normal(0, 1, 400), rng.normal(0, 3, 400)
    better = stats.diebold_mariano(good, bad, 5)
    worse = stats.diebold_mariano(bad, good, 5)
    assert better.statistic < -5 and better.p_value < 1e-6
    assert worse.statistic == pytest.approx(-better.statistic)
    same = stats.diebold_mariano(good, good, 5)
    assert same.statistic == 0.0 and same.p_value == 1.0


def test_diebold_mariano_uses_the_newey_west_variance() -> None:
    d = np.array([1.0, -1.0, 2.0, -2.0, 1.5, -0.5, 0.5, 1.0])
    stat = stats.diebold_mariano(d, np.zeros_like(d), 2).statistic
    abs_d = np.abs(d)
    c = abs_d - abs_d.mean()
    n = len(c)
    long_run = c @ c / n + 2 * (2 / 3) * (c[1:] @ c[:-1]) / n + 2 * (1 / 3) * (c[2:] @ c[:-2]) / n
    assert stat == pytest.approx(abs_d.mean() / math.sqrt(long_run / n))


def test_winkler_formula() -> None:
    low, high = np.array([0.0, 0.0, 0.0]), np.array([10.0, 10.0, 10.0])
    y = np.array([5.0, -2.0, 13.0])
    np.testing.assert_allclose(stats.winkler(low, high, y, 0.1), [10.0, 10 + 20 * 2, 10 + 20 * 3])


def test_group_stats_and_under_covered() -> None:
    hits = np.array([True] * 50 + [False] * 50 + [True] * 100)
    labels = ["a"] * 100 + ["b"] * 100
    groups = stats.group_stats(hits, np.ones(200), labels, 0.05)
    assert groups["a"].n == 100 and groups["a"].covered == 50 and groups["b"].coverage == 1.0
    assert stats.under_covered(groups, 0.9, 30) == ["a"]
    assert stats.under_covered(groups, 0.9, 500) == []
    assert stats.worst_gap(groups, 0.9, 30) == pytest.approx(0.4)
