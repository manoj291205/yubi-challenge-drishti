"""Baselines (CLAUDE.md §3.8) checked against naive pandas computations."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from conftest import Panel
from valuation.baselines import (
    STEP_MATRIX,
    STEP_SAME_ISIN,
    baselines,
    matrix_key,
    matrix_table,
    outliers,
    windowed_medians,
)
from valuation.config import Settings
from valuation.features import grade_codes


def test_windowed_medians_match_a_naive_loop() -> None:
    rng = np.random.default_rng(5)
    key, pos = rng.integers(0, 3, 150), rng.integers(0, 30, 150)
    value = rng.normal(size=150)
    q_key, q_pos = rng.integers(0, 3, 60), rng.integers(0, 35, 60)
    got = windowed_medians(key, pos, value, q_key, q_pos, 6)
    for k, p, g in zip(q_key, q_pos, got, strict=True):
        past = value[(key == k) & (pos >= max(p - 6, 0)) & (pos < p)]
        assert (np.isnan(g) and past.size == 0) or g == pytest.approx(np.median(past))


def test_matrix_key_marks_unknown_grades(cfg: Settings) -> None:
    keys = matrix_key(np.array([0, 2, -1]), np.array([1, 3, 2]), cfg)
    assert keys.tolist() == [1, 2 * 4 + 3, -1]


def test_b0_is_the_last_eligible_spread(panel: Panel) -> None:
    rows, base = panel.rows, panel.base
    daily = panel.daily.set_index(["isin", "date"])["s_bp"]
    anchored = rows["has_anchor"] == 1
    last = daily.loc[
        list(zip(rows.loc[anchored, "isin"], rows.loc[anchored, "last_date"], strict=True))
    ]
    np.testing.assert_allclose(base.loc[anchored, "b0"], last.to_numpy())


def test_b1_rolls_the_last_spread_by_the_matrix_move(panel: Panel, cfg: Settings) -> None:
    hist, rows, base = panel.hist, panel.rows, panel.base
    matrix = matrix_table(hist, cfg)
    r = hist.rows
    window = cfg.index.window_days

    def naive(pos: int, grade: int, tenor: int) -> float:
        inside = (r["pos"] >= max(pos - window, 0)) & (r["pos"] < pos)
        return float(r.loc[inside & (r["grade"] == grade) & (r["tenor"] == tenor), "s_bp"].median())

    checked = 0
    for row in rows[rows["has_anchor"] == 1].sample(300, random_state=2).itertuples():
        pos_now = int(np.searchsorted(hist.uni.grid, row.date.to_datetime64()))
        pos_then = int(np.searchsorted(hist.uni.grid, row.last_date.to_datetime64()))
        tenor = int(
            np.searchsorted(cfg.waterfall.maturity_buckets, row.resid_maturity, side="right")
        )
        g = grade_codes(cfg).get(row.rating, -1)
        now, then = naive(pos_now, g, tenor), naive(pos_then, g, tenor)
        if np.isfinite(now) and np.isfinite(then):
            assert base.loc[row.Index, "b1"] == pytest.approx(
                base.loc[row.Index, "b0"] + now - then
            )
            checked += 1
    assert checked > 20
    assert np.isfinite(matrix).any()


def test_b2_uses_the_latest_clean_print_of_the_same_bond(panel: Panel, cfg: Settings) -> None:
    hist, rows, base = panel.hist, panel.rows, panel.base
    clean = hist.rows[~outliers(hist, matrix_table(hist, cfg), cfg)]
    pos = hist.uni.grid
    checked = 0
    for row in rows[base["b2_step"] == STEP_SAME_ISIN].sample(150, random_state=4).itertuples():
        p = int(np.searchsorted(pos, row.date.to_datetime64()))
        mine = clean[
            (clean["isin"] == row.isin)
            & (clean["pos"] < p)
            & (clean["pos"] >= p - cfg.waterfall.same_isin_days)
        ]
        assert not mine.empty
        assert base.loc[row.Index, "b2"] == pytest.approx(mine.sort_values("pos")["s_bp"].iloc[-1])
        checked += 1
    assert checked == 150


def test_b2_falls_back_to_b1_at_the_matrix_step(panel: Panel) -> None:
    base = panel.base
    matrix_rows = base["b2_step"] == STEP_MATRIX
    assert matrix_rows.any()
    np.testing.assert_allclose(base.loc[matrix_rows, "b2"], base.loc[matrix_rows, "b1"])


def test_the_outlier_filter_removes_a_minority_of_prints(panel: Panel, cfg: Settings) -> None:
    share = outliers(panel.hist, matrix_table(panel.hist, cfg), cfg).mean()
    assert 0 < share < 0.3


def test_baselines_are_invariant_to_row_order(panel: Panel, cfg: Settings) -> None:
    shuffled = panel.rows.sample(frac=1, random_state=9)
    again = baselines(shuffled, panel.hist, matrix_table(panel.hist, cfg), cfg)
    pd.testing.assert_frame_equal(again.sort_index(), panel.base.loc[again.index].sort_index())


def test_latest_in_window_with_no_candidate_rows_is_all_nan() -> None:
    from valuation.baselines import _latest_in_window

    empty = np.array([], dtype=np.int64)
    out = _latest_in_window(
        empty, empty, np.array([]), np.array([0, 1]), np.array([5, 6]), window=3
    )
    assert np.isnan(out).all()


def test_an_unrated_query_never_matches_other_unrated_rows() -> None:
    key = np.array([-1, -1, 2])
    pos = np.array([1, 2, 2])
    out = windowed_medians(
        key, pos, np.array([10.0, 20.0, 5.0]), np.array([-1, 2]), np.array([4, 4]), 5
    )
    assert np.isnan(out[0])
    assert out[1] == 5.0
