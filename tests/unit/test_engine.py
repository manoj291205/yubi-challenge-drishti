"""Engine (CLAUDE.md §3.11): price map, bands, fan, tiers, priced-like flag, evidence."""

from __future__ import annotations

import time
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from conftest import Panel
from valuation import engine, model
from valuation.config import Settings
from valuation.engine import Calibration, Market, PricedLike, value_rows

TRAIN_END = pd.Timestamp("2018-05-01")
CAL_END = pd.Timestamp("2019-01-01")
TEST_START = pd.Timestamp("2019-03-01")
TEST_END = pd.Timestamp("2019-04-01")


@pytest.fixture(scope="module")
def market(panel: Panel) -> Market:
    return Market(panel.hist.uni, panel.curves, panel.cal, panel.matrix, panel.counts)


@pytest.fixture(scope="module")
def state(panel: Panel, cfg: Settings) -> Calibration:
    rows = panel.rows
    fitted = model.fit(rows[rows["date"] < TRAIN_END], cfg, cfg.seed)
    calibration = rows[(rows["date"] >= TRAIN_END) & (rows["date"] < CAL_END)]
    return engine.calibrate(fitted, calibration, cfg)


@pytest.fixture(scope="module")
def test_rows(panel: Panel) -> pd.DataFrame:
    rows = panel.rows
    return rows[(rows["date"] >= TEST_START) & (rows["date"] < TEST_END)].reset_index(drop=True)


@pytest.fixture(scope="module")
def valued(state: Calibration, market: Market, test_rows: pd.DataFrame, cfg: Settings):  # type: ignore[no-untyped-def]
    return value_rows(test_rows.head(120), state, market, cfg, explain=False)


def test_a_valuation_has_a_median_inside_its_band_and_a_price_inside_its_price_band(valued) -> None:  # type: ignore[no-untyped-def]
    with_band = [v for v in valued if v.band is not None]
    assert len(with_band) > 60
    for v in with_band:
        assert v.band is not None
        assert v.band.spread_bp[0] <= v.spread_bp <= v.band.spread_bp[1]
        assert v.band.clean_price[0] <= v.clean_price <= v.band.clean_price[1]
        assert v.band.yield_pct[0] <= v.yield_pct <= v.band.yield_pct[1]


def test_I10_price_band_is_the_spread_band_through_the_price_function(
    market: Market,
    test_rows: pd.DataFrame,
    cfg: Settings,
    valued,  # type: ignore[no-untyped-def]
) -> None:
    frame = test_rows.head(120)
    book = engine.make_book(frame, market, cfg)
    actual = (frame["y"] + frame["anchor"]).to_numpy()
    clean_actual, _, _ = engine.price_map(book, actual, cfg)
    for i, v in enumerate(valued):
        if v.band is None:
            continue
        in_spread = v.band.spread_bp[0] <= actual[i] <= v.band.spread_bp[1]
        low, high = (float(p) for p in v.band.clean_price)
        eps = 10**-cfg.pricing.round_dp
        in_price = low - eps <= clean_actual[i] <= high + eps
        if abs(clean_actual[i] - low) > 2 * eps and abs(clean_actual[i] - high) > 2 * eps:
            assert in_spread == in_price


def test_price_falls_as_spread_rises(
    market: Market, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    frame = test_rows.head(40)
    book = engine.make_book(frame, market, cfg)
    base = np.full(len(frame), 200.0)
    cheap = engine.price_map(book, base, cfg)[0]
    rich = engine.price_map(book, base + 25, cfg)[0]
    assert (rich < cheap).all()


def test_the_price_of_the_median_matches_an_independent_discounting(
    market: Market, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    frame = test_rows.head(10)
    book = engine.make_book(frame, market, cfg)
    spread = np.full(len(frame), 150.0)
    clean, dirty, _ = engine.price_map(book, spread, cfg)
    for i in range(len(frame)):
        w = book.cf[i] > 0
        manual = (book.cf[i, w] * book.df[i, w] * (1 + 150.0 / 1e4) ** (-book.t[i, w])).sum()
        assert dirty[i] == pytest.approx(manual, rel=1e-12)
        assert clean[i] == pytest.approx(manual - book.accrued[i], rel=1e-12)


def test_I15_an_insufficient_cell_gives_no_band_no_fan_and_the_challenge_tier(
    panel: Panel, market: Market, test_rows: pd.DataFrame, state: Calibration, cfg: Settings
) -> None:
    rows = panel.rows
    few = rows[(rows["date"] >= TRAIN_END) & (rows["date"] < CAL_END)].head(10)
    thin = engine.calibrate(state.models, few, cfg)
    out = value_rows(test_rows.head(30), thin, market, cfg, explain=False)
    assert all(v.status == "insufficient_evidence" and v.band is None for v in out)
    assert all(
        v.tier == "challenge" and "Not enough comparable trades" in v.tier_reason for v in out
    )
    assert all(band is None for v in out for _, band in v.fan)
    assert all(v.half_width_bp is None and v.cell_n == 10 for v in out)


def test_I20_a_valuation_is_never_auto_without_an_anchor_or_beyond_the_allowed_step(
    valued,
    cfg: Settings,  # type: ignore[no-untyped-def]
) -> None:
    allowed = ("same_isin", "same_issuer", "similar_issuer", "matrix")[: cfg.tiers.auto_max_step]
    for v in valued:
        if v.tier == "auto":
            assert v.has_anchor
            assert v.waterfall_step in allowed
            assert v.half_width_bp is not None and v.half_width_bp <= cfg.tiers.auto_bp
    assert {v.tier for v in valued} <= {"auto", "review", "challenge"}


def test_a_row_without_an_anchor_is_downgraded_from_auto(
    state: Calibration, market: Market, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    anchored = test_rows[(test_rows["has_anchor"] == 1) & (test_rows["step"] == 1)].head(40)
    base = value_rows(anchored, state, market, cfg, explain=False)
    stripped = anchored.assign(has_anchor=0.0)
    after = value_rows(stripped, state, market, cfg, explain=False)
    assert any(v.tier == "auto" for v in base)
    assert all(v.tier != "auto" for v in after)


def test_a_recent_rating_action_forces_the_challenge_tier(
    state: Calibration, market: Market, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    out = value_rows(
        test_rows.head(30).assign(rating_action=1.0), state, market, cfg, explain=False
    )
    banded = [
        v for v in out if v.status == "ok" and (v.half_width_bp or 0) <= cfg.tiers.challenge_bp
    ]
    assert banded
    assert all(v.tier == "challenge" and "Rating action" in v.tier_reason for v in banded)


def test_a_wide_band_is_challenged_and_a_priced_like_flag_blocks_auto(cfg: Settings) -> None:
    row = pd.Series({"rating_action": 0.0, "step": 1, "has_anchor": 1.0})
    flagged = PricedLike("BBB", "BB", 1, True)
    clear = PricedLike("BBB", "BBB", 0, False)
    assert engine._tier(True, cfg.tiers.challenge_bp + 1, row, None, "x", 50, cfg)[0] == "challenge"
    assert engine._tier(True, cfg.tiers.auto_bp, row, clear, "x", 50, cfg)[0] == "auto"
    tier, reason = engine._tier(True, cfg.tiers.auto_bp, row, flagged, "x", 50, cfg)
    assert tier == "review" and "priced like BB" in reason
    assert engine._tier(True, cfg.tiers.auto_bp + 1, row, None, "x", 50, cfg)[0] == "review"
    deep = row.copy()
    deep["step"] = 4
    assert engine._tier(True, 5.0, deep, None, "x", 5, cfg)[0] == "review"
    unanchored = row.copy()
    unanchored["has_anchor"] = 0.0
    assert engine._tier(True, 5.0, unanchored, None, "x", 5, cfg)[0] == "review"


def test_I9_a_narrower_alpha_contains_the_wider_band_and_the_point(
    state: Calibration, market: Market, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    frame = test_rows.head(80)
    bands = {
        alpha: value_rows(frame, state, market, cfg, alpha=alpha, explain=False)
        for alpha in (0.2, 0.1, 0.05)
    }
    checked = 0
    for wide, narrow in ((0.05, 0.1), (0.1, 0.2)):
        for a, b in zip(bands[wide], bands[narrow], strict=True):
            if a.band is None or b.band is None:
                continue
            assert a.band.spread_bp[0] <= b.band.spread_bp[0] + 1e-9
            assert a.band.spread_bp[1] >= b.band.spread_bp[1] - 1e-9
            assert a.band.clean_price[0] <= b.band.clean_price[0]
            assert a.band.clean_price[1] >= b.band.clean_price[1]
            assert a.band.spread_bp[0] <= a.spread_bp <= a.band.spread_bp[1]
            checked += 1
    assert checked > 50


def test_an_alpha_change_rebuilds_the_bands_in_under_a_second_without_a_refit(
    state: Calibration, cfg: Settings
) -> None:
    started = time.perf_counter()
    other = state.with_levels(cfg, [0.07])
    assert time.perf_counter() - started < 1.0
    assert 0.07 in other.tables and other.models is state.models


def test_the_tracker_rebuilt_from_observed_errors_equals_the_online_one(
    state: Calibration, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    sample = test_rows.head(150)
    predicted = model.predict(state.models, sample)
    rating, stale = engine._cells(sample, cfg)
    y = (sample["y"] + sample["anchor"]).to_numpy()
    online = state.observe(predicted.low, predicted.high, y, rating, stale)
    rebuilt = online.with_levels(cfg)
    for alpha in online.levels:
        assert online.trackers[alpha].q.keys() == rebuilt.trackers[alpha].q.keys()
        for key, value in online.trackers[alpha].q.items():
            assert np.allclose(value, rebuilt.trackers[alpha].q[key])
    assert online.trackers[0.1].q != state.trackers[0.1].q


def test_I22_the_implied_grade_never_improves_as_the_spread_rises(
    market: Market, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    row = test_rows[test_rows["rating_notch"] < 12].head(1)
    frame = pd.concat([row] * 60, ignore_index=True)
    spread = np.linspace(-100, 2500, 60)
    implied, _, judged = engine.priced_like(spread, frame, market, cfg)
    assert judged.sum() > 10
    assert (np.diff(implied[judged]) >= 0).all()


def test_I22_a_tenor_bucket_with_fewer_than_two_graded_cells_is_not_judged(
    market: Market, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    empty = Market(
        market.uni, market.curves, market.cal, market.matrix, np.zeros_like(market.counts)
    )
    frame = test_rows.head(20)
    _, gap, judged = engine.priced_like(np.full(20, 300.0), frame, empty, cfg)
    assert not judged.any() and (gap == 0).all()


def test_the_flag_reads_the_gap_in_letter_grades(
    market: Market, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    frame = test_rows.head(300)
    _, gap, judged = engine.priced_like(frame["anchor"].to_numpy(), frame, market, cfg)
    assert judged.sum() > 100
    assert gap.min() < 0 < gap.max() or (gap == 0).mean() > 0.2


def test_the_fan_starts_at_the_main_band_and_covers_each_configured_horizon(
    valued,
    cfg: Settings,  # type: ignore[no-untyped-def]
) -> None:
    for v in valued:
        assert [h for h, _ in v.fan] == list(cfg.fan.horizons_days)
        if v.band is not None:
            first = v.fan[0][1]
            assert first is not None
            assert first.spread_bp == pytest.approx(v.band.spread_bp)


def test_the_explanation_and_evidence_come_from_the_feature_row(
    state: Calibration, market: Market, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    out = value_rows(test_rows.head(6), state, market, cfg, explain=True)
    for v, (_, row) in zip(out, test_rows.head(6).iterrows(), strict=True):
        assert len(v.contributions) == 3
        assert v.anchor_bp == pytest.approx(row["anchor"])
        assert v.own_trades == row["own_trades"] and v.issuer_trades == row["issuer_trades"]
        assert v.has_anchor == (row["has_anchor"] == 1)
        assert (v.days_since_trade is None) == (not v.has_anchor)
        assert v.residual_bp == pytest.approx(v.spread_bp - v.anchor_bp)
        assert v.cell_n > 0
        assert isinstance(v.clean_price, Decimal)


def test_half_width_is_half_the_price_band_over_the_clean_price_in_bp(valued) -> None:  # type: ignore[no-untyped-def]
    for v in valued:
        if v.band is None:
            continue
        low, high = v.band.clean_price
        expected = float((high - low) / 2 / v.clean_price) * 1e4
        assert v.half_width_bp == pytest.approx(expected, rel=2e-3)


def test_I9_nesting_survives_trackers_that_have_moved_apart(
    state: Calibration, cfg: Settings
) -> None:
    key = state.tables[0.1].key(0, 0)
    moved, crossed = state, False
    for _ in range(400):
        raw = {a: moved.trackers[a].q[key][1] for a in (0.1, 0.05)}
        if raw[0.1] > raw[0.05]:
            crossed = True
            break
        y = 1.0 + (raw[0.1] + raw[0.05]) / 2
        moved = moved.observe(
            np.array([-1.0]), np.array([1.0]), np.array([y]), np.array([0]), np.array([0])
        )
    assert crossed
    got = {
        a: engine.band_quantiles(moved, np.array([0]), np.array([0]), a, cfg)
        for a in (0.2, 0.1, 0.05)
    }
    for wide, narrow in ((0.05, 0.1), (0.1, 0.2)):
        assert got[wide][0][0] >= got[narrow][0][0]
        assert got[wide][1][0] >= got[narrow][1][0]


def test_a_row_with_no_band_has_no_fan_even_if_a_staler_cell_has_enough_scores(
    state: Calibration, market: Market, test_rows: pd.DataFrame, cfg: Settings
) -> None:
    from valuation import conformal

    n_stale = len(cfg.conformal.staleness_edges_days)
    stale = np.array([0] * 20 + [n_stale - 1] * 60)
    scores = conformal.calibrate(
        np.full(80, -1.0),
        np.full(80, 1.0),
        np.random.default_rng(1).normal(size=80),
        np.zeros(80, dtype=np.int64),
        stale,
        len(cfg.conformal.rating_buckets),
        n_stale,
    )
    calibration = Calibration(state.models, scores, (), {}, {}, state.observed).with_levels(cfg)
    late = engine.band_quantiles(calibration, np.array([0]), np.array([n_stale - 1]), 0.05, cfg)
    assert np.isfinite(late[0][0])
    row = test_rows.head(1).assign(
        rating="AAA", rating_notch=0.0, delta_days=2.0, log_delta_days=np.log1p(2.0), has_anchor=1.0
    )
    out = value_rows(row, calibration, market, cfg, alpha=0.05, explain=False)[0]
    assert out.status == "insufficient_evidence"
    assert all(band is None for _, band in out.fan)


def test_matrix_counts_equal_a_brute_force_window_count(panel: Panel, cfg: Settings) -> None:
    rows = panel.hist.rows
    n_tenor = len(cfg.waterfall.maturity_buckets) + 1
    window = cfg.index.window_days
    for p in (30, 200, 400, 700):
        inside = rows[(rows["pos"] >= p - window) & (rows["pos"] < p) & (rows["grade"] >= 0)]
        want = inside.groupby(inside["grade"] * n_tenor + inside["tenor"])["n_trades"].sum()
        for key, count in want.items():
            assert panel.counts[p, key] == count
        assert panel.counts[p].sum() == want.sum()


def test_I22_priced_like_reads_only_data_before_the_valuation_date(
    panel: Panel, cfg: Settings
) -> None:
    from valuation.baselines import matrix_counts, matrix_table
    from valuation.features import build_history

    cut = pd.Timestamp("2018-06-01")
    later = panel.daily["date"] >= cut
    rewritten = panel.daily.assign(
        s_bp=np.where(later, panel.daily["s_bp"] + 400, panel.daily["s_bp"]),
        n_trades=np.where(later, panel.daily["n_trades"] + 9, panel.daily["n_trades"]),
    )
    hist = panel.hist
    ratings = hist.rows.set_index(["isin", "date"])["rating"]
    rating_at = pd.Series(
        ratings.reindex(list(zip(rewritten["isin"], rewritten["date"], strict=True))).to_numpy()
    )
    changed = build_history(rewritten, rating_at, hist.events, hist.uni, cfg)
    original = Market(hist.uni, panel.curves, panel.cal, panel.matrix, panel.counts)
    after = Market(
        hist.uni, panel.curves, panel.cal, matrix_table(changed, cfg), matrix_counts(changed, cfg)
    )
    frame = panel.rows[panel.rows["date"] <= cut].tail(400)
    spread = frame["anchor"].to_numpy()
    for a, b in zip(
        engine.priced_like(spread, frame, original, cfg),
        engine.priced_like(spread, frame, after, cfg),
        strict=True,
    ):
        np.testing.assert_array_equal(a, b)
