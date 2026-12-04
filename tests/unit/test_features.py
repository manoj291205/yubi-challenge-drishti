"""Features and anchor (CLAUDE.md §3.7): the helpers against naive loops, and no look-ahead."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from conftest import Panel
from valuation.config import Settings
from valuation.features import FEATURES, median_table, window_sum
from valuation.pipeline import build_features


def _naive_window(key, pos, value, q_key, q_pos, window):  # type: ignore[no-untyped-def]
    sums, counts = [], []
    for k, p in zip(q_key, q_pos, strict=True):
        low = 0 if window is None else p - window
        mask = (key == k) & (pos >= low) & (pos < p)
        sums.append(value[mask].sum())
        counts.append(mask.sum())
    return np.array(sums), np.array(counts)


@pytest.mark.parametrize("window", [None, 3, 10])
def test_window_sum_matches_a_naive_loop(window: int | None) -> None:
    rng = np.random.default_rng(7)
    key, pos = rng.integers(0, 4, 300), rng.integers(0, 40, 300)
    value = rng.normal(size=300)
    q_key, q_pos = rng.integers(0, 4, 80), rng.integers(0, 45, 80)
    got_sum, got_count = window_sum(key, pos, value, q_key, q_pos, window)
    want_sum, want_count = _naive_window(key, pos, value, q_key, q_pos, window)
    np.testing.assert_allclose(got_sum, want_sum, atol=1e-9)
    np.testing.assert_array_equal(got_count, want_count)


def test_window_sum_never_counts_the_query_day() -> None:
    key, pos = np.array([0, 0]), np.array([5, 6])
    total, count = window_sum(key, pos, np.array([1.0, 10.0]), np.array([0]), np.array([6]), None)
    assert (total[0], count[0]) == (1.0, 1)


def test_median_table_matches_a_naive_loop_and_carries_gaps_forward() -> None:
    rng = np.random.default_rng(3)
    key, pos = rng.integers(0, 3, 120), rng.integers(0, 30, 120)
    value = rng.normal(size=120)
    table = median_table(key, pos, value, 35, 3, 5)
    for day in range(35):
        for k in range(3):
            past = value[(key == k) & (pos >= max(day - 5, 0)) & (pos < day)]
            if past.size:
                assert table[day, k] == pytest.approx(np.median(past))
            elif day > 0 and np.isfinite(table[day - 1, k]):
                assert table[day, k] == table[day - 1, k]
    assert np.isnan(table[0]).all()


def test_the_last_print_is_strictly_earlier_and_bonds_start_without_an_anchor(
    panel: Panel,
) -> None:
    rows = panel.rows
    anchored = rows[rows["has_anchor"] == 1]
    assert (anchored["last_date"] < anchored["date"]).all()
    assert (anchored["delta_days"] >= 1).all()
    opening = panel.daily.groupby("isin")["date"].min().rename("first_date")
    first = rows.join(opening, on="isin").query("date == first_date")
    assert len(first) > 100
    assert (first["has_anchor"] == 0).all()
    assert rows.loc[rows["has_anchor"] == 0, ["delta_days", "index_move"]].isna().all().all()


def test_a_trade_day_sees_no_print_of_its_own_day(panel: Panel) -> None:
    rows, daily = panel.rows, panel.daily.set_index(["isin", "date"])["s_bp"]
    sample = rows[rows["has_anchor"] == 1].sample(200, random_state=1)
    for row in sample.itertuples():
        before = daily.loc[row.isin]
        before = before[before.index < row.date]
        assert before.index.max() == row.last_date


def test_features_before_a_cut_do_not_change_when_later_data_is_rewritten(
    panel: Panel, cfg: Settings
) -> None:
    cut = pd.Timestamp("2018-06-01")
    later = panel.daily["date"] >= cut
    rewritten = panel.daily.assign(
        s_bp=np.where(later, panel.daily["s_bp"] * 3 + 50, panel.daily["s_bp"]),
        n_trades=np.where(later, panel.daily["n_trades"] + 5, panel.daily["n_trades"]),
        notional=np.where(later, panel.daily["notional"] * 4, panel.daily["notional"]),
    )
    _, changed, _ = build_features(panel.market, panel.cal, rewritten, cfg)
    columns = ["anchor", "step", "own_trades", "issuer_trades", *FEATURES]
    keep = lambda f: f[f["date"] <= cut].set_index(["isin", "date"]).sort_index()  # noqa: E731
    pd.testing.assert_frame_equal(
        keep(panel.rows)[columns], keep(changed)[columns], check_exact=True
    )
    before = lambda f: f[f["date"] < cut].set_index(["isin", "date"]).sort_index()["y"]  # noqa: E731
    pd.testing.assert_series_equal(before(panel.rows), before(changed), check_exact=True)


def test_the_anchor_is_the_last_spread_plus_the_index_move(panel: Panel) -> None:
    rows = panel.rows[panel.rows["has_anchor"] == 1]
    daily = panel.daily.set_index(["isin", "date"])["s_bp"]
    last = daily.loc[list(zip(rows["isin"], rows["last_date"], strict=True))].to_numpy()
    np.testing.assert_allclose(rows["anchor"] - rows["index_move"], last)


def test_waterfall_step_one_means_the_bond_traded_in_the_window(panel: Panel) -> None:
    rows = panel.rows
    assert (rows.loc[rows["step"] == 1, "own_trades"] > 0).all()
    assert (rows.loc[rows["step"] > 1, "own_trades"] == 0).all()
    assert set(rows["step"]) <= {1, 2, 3, 4}


def test_the_opening_rating_is_not_a_rating_action(panel: Panel) -> None:
    early = panel.rows[panel.rows["date"] < pd.Timestamp("2017-02-01")]
    assert early["rating_action"].mean() < 0.05


def test_issuer_effect_is_zero_for_an_issuer_with_no_earlier_residuals(panel: Panel) -> None:
    rows = panel.rows.sort_values("date")
    first_issuer_rows = rows.groupby("issuer_id").head(1)
    assert (first_issuer_rows["issuer_effect"] == 0).all()


def test_window_sum_ignores_other_keys_to_the_last_bit() -> None:
    key = np.array([0, 0, 1, 1])
    pos = np.array([1, 2, 1, 2])
    huge = np.array([1e16, 1.0, 0.1, 0.2])
    total, _ = window_sum(key, pos, huge, np.array([1]), np.array([3]), None)
    assert total[0] == 0.1 + 0.2


def test_window_sum_is_invariant_to_input_order() -> None:
    rng = np.random.default_rng(1)
    key, pos, value = rng.integers(0, 3, 200), rng.integers(0, 20, 200), rng.normal(size=200)
    q_key, q_pos = rng.integers(0, 3, 50), rng.integers(0, 25, 50)
    first, _ = window_sum(key, pos, value, q_key, q_pos, None)
    order = rng.permutation(200)
    second, _ = window_sum(key[order], pos[order], value[order], q_key, q_pos, None)
    np.testing.assert_array_equal(first, second)
