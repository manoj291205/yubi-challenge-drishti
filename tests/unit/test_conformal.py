"""Conformal layer (CLAUDE.md §3.10): quantile rule, cells, nesting, tracker."""

from __future__ import annotations

import time

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from valuation.conformal import (
    ALL_KEY,
    Tracker,
    calibrate,
    cell_table,
    interval,
    nested_tables,
    quantile,
    replay,
    resolve,
    staleness_bucket,
)

EDGES = (0, 5, 20, 60)


def _scores(seed: int = 0, n: int = 400, n_rating: int = 2, scale: float = 1.0):  # type: ignore[no-untyped-def]
    rng = np.random.default_rng(seed)
    rating = rng.integers(0, n_rating, n)
    stale = rng.integers(0, len(EDGES), n)
    spread = rng.normal(0, 1, n) * (1 + stale) * scale
    low, high = np.full(n, -1.0), np.full(n, 1.0)
    return calibrate(low, high, spread, rating, stale, n_rating, len(EDGES)), (
        low,
        high,
        spread,
        rating,
        stale,
    )


def test_the_quantile_is_the_kth_smallest_with_k_from_the_finite_sample_rule() -> None:
    values = np.arange(1.0, 20.0)
    assert quantile(values, 0.1) == 19.0
    assert quantile(values[:18], 0.1) is None
    assert quantile(np.arange(1.0, 40.0), 0.2) == 36.0
    assert quantile(np.array([]), 0.1) is None


def test_staleness_buckets_follow_the_edges_and_unanchored_rows_are_the_stalest() -> None:
    delta = np.array([0.0, 4.0, 5.0, 19.0, 20.0, 59.0, 60.0, 900.0, np.nan])
    assert staleness_bucket(delta, EDGES).tolist() == [0, 0, 1, 1, 2, 2, 3, 3, 3]


def test_calibration_scores_are_the_tail_distances_sorted_per_cell() -> None:
    low = np.array([0.0, 0.0, 0.0])
    high = np.array([10.0, 10.0, 10.0])
    y = np.array([-2.0, 12.0, 5.0])
    scores = calibrate(low, high, y, np.array([0, 0, 0]), np.array([1, 1, 1]), 1, 2)
    pool = scores.pools[(0, 1, 1)]
    assert sorted(pool.e_lo.tolist()) == pool.e_lo.tolist()
    assert pool.e_lo.tolist() == sorted([2.0, -12.0, -5.0])
    assert pool.e_hi.tolist() == sorted([-12.0, 2.0, -5.0])
    assert pool.max_abs == 12.0
    assert scores.pools[ALL_KEY].n == 3


def test_a_cell_with_enough_scores_stands_alone() -> None:
    scores, _ = _scores()
    assert resolve(scores, 0, 2, min_cell=20) == (0, 2, 2)


def test_a_thin_cell_pools_with_neighbouring_staleness_then_rating_then_everything() -> None:
    low, high = np.zeros(6), np.ones(6)
    y = np.zeros(6)
    rating = np.array([0, 0, 0, 0, 0, 1])
    stale = np.array([0, 0, 0, 1, 2, 3])
    scores = calibrate(low, high, y, rating, stale, 2, 4)
    assert resolve(scores, 0, 0, min_cell=3) == (0, 0, 0)
    assert resolve(scores, 0, 1, min_cell=4) == (0, 0, 2)
    assert resolve(scores, 0, 3, min_cell=5) == (0, 0, 3)
    assert resolve(scores, 1, 3, min_cell=6) == ALL_KEY
    assert resolve(scores, 0, 0, min_cell=100) == ALL_KEY
    assert resolve(scores, -1, 0, min_cell=1) == ALL_KEY


def test_I15_a_cell_with_too_few_scores_has_no_band() -> None:
    scores, _ = _scores(n=15, n_rating=1)
    table = cell_table(scores, 0.1, min_cell=1)
    assert np.isnan(table.q_lo).all()
    q_lo, q_hi, n = table.lookup(np.array([0]), np.array([0]))
    low, high, med = np.array([0.0]), np.array([2.0]), np.array([1.0])
    lower, upper = interval(low, med, high, q_lo, q_hi)
    assert np.isnan(lower).all() and np.isnan(upper).all()
    assert 0 < n[0] <= 15


def test_the_interval_always_contains_the_median() -> None:
    lower, upper = interval(
        np.array([5.0, 5.0]), np.array([1.0, 9.0]), np.array([6.0, 6.0]),
        np.array([-3.0, -3.0]), np.array([-3.0, -3.0]),
    )  # fmt: skip
    assert lower.tolist() == [1.0, 8.0]
    assert upper.tolist() == [3.0, 9.0]
    assert (lower <= np.array([1.0, 9.0])).all() and (upper >= np.array([1.0, 9.0])).all()


@given(
    seed=st.integers(0, 10_000),
    median_offset=st.floats(-3, 3),
    width=st.floats(0.1, 5),
)
@settings(max_examples=40)
def test_I9_a_smaller_alpha_gives_a_band_that_contains_the_larger_alpha_band(
    seed: int, median_offset: float, width: float
) -> None:
    scores, _ = _scores(seed=seed)
    tables = nested_tables(scores, [0.2, 0.1, 0.05], min_cell=20)
    low = np.array([-width])
    high = np.array([width])
    med = np.array([median_offset * width / 3])
    rating, stale = np.array([0]), np.array([1])
    edges = {}
    for alpha, table in tables.items():
        q_lo, q_hi, _ = table.lookup(rating, stale)
        edges[alpha] = interval(low, med, high, q_lo, q_hi)
    for wide, narrow in ((0.05, 0.1), (0.1, 0.2)):
        if np.isfinite(edges[wide][0][0]):
            assert edges[wide][0][0] <= edges[narrow][0][0] + 1e-12
            assert edges[wide][1][0] >= edges[narrow][1][0] - 1e-12
    for lower, upper in edges.values():
        assert not np.isfinite(lower[0]) or lower[0] <= med[0] <= upper[0]


def test_I8_width_never_shrinks_when_only_the_staleness_bucket_grows() -> None:
    scores, _ = _scores(n=2000, n_rating=1)
    table = cell_table(scores, 0.1, min_cell=20)
    low, high, med = np.array([-1.0]), np.array([1.0]), np.array([0.0])
    widths = []
    for bucket in range(len(EDGES)):
        q_lo, q_hi, _ = table.lookup(np.array([0]), np.array([bucket]))
        lower, upper = interval(low, med, high, q_lo, q_hi)
        widths.append(float(upper[0] - lower[0]))
    assert widths == sorted(widths)
    assert widths[-1] > widths[0]


def test_changing_alpha_rereads_scores_in_well_under_a_second() -> None:
    scores, _ = _scores(n=20_000, n_rating=4)
    started = time.perf_counter()
    for alpha in (0.2, 0.1, 0.05, 0.02):
        nested_tables(scores, [0.2, 0.1, 0.05, alpha], min_cell=20)
    assert time.perf_counter() - started < 1.0


def test_split_conformal_covers_at_least_the_nominal_level_on_exchangeable_data() -> None:
    rng = np.random.default_rng(11)
    n_cal, n_test, repeats, alpha = 100, 100, 400, 0.1
    covered = 0
    for _ in range(repeats):
        cal = rng.normal(size=n_cal) * 1.5
        scores = calibrate(
            np.full(n_cal, -1.0), np.full(n_cal, 1.0), cal, np.zeros(n_cal, np.int64),
            np.zeros(n_cal, np.int64), 1, 1,
        )  # fmt: skip
        q_lo, q_hi, _ = cell_table(scores, alpha, 20).lookup(np.array([0]), np.array([0]))
        y = rng.normal(size=n_test) * 1.5
        covered += int(np.sum((y >= -1.0 - q_lo[0]) & (y <= 1.0 + q_hi[0])))
    assert covered / (repeats * n_test) >= 1 - alpha - 0.01


def _tracker_setup(alpha: float = 0.1) -> tuple[Tracker, float]:
    rng = np.random.default_rng(2)
    n = 200
    y = rng.normal(0, 2, n)
    scores = calibrate(
        np.full(n, -1.0), np.full(n, 1.0), y, np.zeros(n, np.int64), np.zeros(n, np.int64), 1, 1
    )
    table = cell_table(scores, alpha, 20)
    return Tracker.start(scores, table, eta_factor=0.1), scores.pools[ALL_KEY].max_abs


@given(
    y=st.lists(st.floats(-50, 50), min_size=1, max_size=120),
    alpha=st.sampled_from([0.05, 0.1, 0.2]),
)
@settings(max_examples=60)
def test_I12_tracker_miss_rate_stays_within_the_bound_on_any_sequence(
    y: list[float], alpha: float
) -> None:
    tracker, max_abs = _tracker_setup(alpha)
    key = next(iter(tracker.q))
    eta = tracker.eta[key]
    q0_lo, q0_hi = tracker.q[key]
    low, high = np.full(len(y), -1.0), np.full(len(y), 1.0)
    outcomes = np.array(y)
    q_lo, q_hi, final = replay(tracker, [key] * len(y), low, high, outcomes)
    miss_lo = outcomes < low - q_lo
    miss_hi = outcomes > high + q_hi
    score_lo, score_hi = low - outcomes, outcomes - high
    for tail, miss, score, q0 in (
        ("lo", miss_lo, score_lo, q0_lo),
        ("hi", miss_hi, score_hi, q0_hi),
    ):
        bound_range = max(q0, score.max()) - min(q0, score.min())
        for t in range(1, len(y) + 1):
            drift = abs(miss[:t].mean() - alpha / 2)
            assert drift <= (bound_range + eta) / (eta * t) + 1e-9, tail
    assert final.q[key][0] != q0_lo or final.q[key][1] != q0_hi or len(y) == 0
    assert max_abs > 0


def test_the_tracker_widens_after_misses_and_narrows_after_hits() -> None:
    tracker, _ = _tracker_setup(0.1)
    key = next(iter(tracker.q))
    start = tracker.q[key]
    missed = tracker.update(key, -1.0, 1.0, 100.0)
    assert missed.q[key][1] > start[1]
    assert missed.q[key][0] < start[0]
    hit = tracker.update(key, -1.0, 1.0, 0.0)
    assert hit.q[key][0] < start[0] and hit.q[key][1] < start[1]
    assert tracker.q[key] == start


def test_an_untracked_cell_leaves_the_tracker_unchanged() -> None:
    tracker, _ = _tracker_setup()
    assert tracker.update((9, 9, 9), 0.0, 1.0, 5.0) is tracker


def test_replay_reports_the_quantiles_in_force_before_each_row() -> None:
    tracker, _ = _tracker_setup()
    key = next(iter(tracker.q))
    q_lo, q_hi, _ = replay(
        tracker, [key, key], np.array([-1.0, -1.0]), np.array([1.0, 1.0]), np.array([100.0, 0.0])
    )
    assert (q_lo[0], q_hi[0]) == tracker.q[key]
    assert q_hi[1] > q_hi[0]


def test_a_negative_staleness_is_rejected() -> None:
    with pytest.raises(ValueError, match="negative"):
        staleness_bucket(np.array([-1.0]), EDGES)


def test_a_carried_tracker_keeps_the_correction_the_prior_one_learned() -> None:
    key = (0, 0, 0)
    prior = Tracker(0.1, {key: (12.0, 15.0)}, {key: 1.0}, {key: (10.0, 10.0)})
    fresh = Tracker(0.1, {key: (20.0, 30.0), (1, 0, 0): (5.0, 5.0)}, {key: 1.0}, {})
    carried = fresh.carried(prior)
    assert carried.q[key] == (22.0, 35.0)  # conformal start plus (+2, +5)
    assert carried.q[(1, 0, 0)] == (5.0, 5.0)  # a pool the prior tracker had no state for
    assert carried.base == fresh.base
