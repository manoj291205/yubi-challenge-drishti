from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from conftest import Panel
from valuation import backtest, engine, model
from valuation.config import Settings
from valuation.features import positions


def test_walk_forward_covers_every_month_from_the_start_in_trade_order(
    walk: backtest.Predictions, panel: Panel, cfg: Settings
) -> None:
    frame = walk.frame
    assert walk.refits == frame["month"].nunique() >= 15 and walk.skipped_months == 0
    assert (frame["date"] >= pd.Timestamp(cfg.backtest.start)).all()
    assert frame.sort_values(["month", "date", "isin"]).index.equals(frame.index)
    assert (frame["date"] >= frame["month"]).all()
    expected = (panel.rows["date"] >= pd.Timestamp(cfg.backtest.start)).sum()
    assert len(frame) == expected
    for band in walk.bands.values():
        assert band.index.equals(frame.index)


def test_each_month_trains_and_calibrates_strictly_before_it_with_an_embargo(
    panel: Panel, cfg: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The frames walk_forward hands to model.fit and engine.calibrate_cached, checked against
    the test month they serve: train ends `embargo` working days before calibration starts,
    calibration ends `embargo` working days before the month, and the month's rows are all on
    or after it."""
    grid = panel.hist.uni.grid
    seen: list[tuple[str, pd.DataFrame]] = []
    fit, calibrate, month_bands = model.fit, engine.calibrate_cached, backtest._month_bands

    def spy_fit(train: pd.DataFrame, s: Settings, seed: int) -> model.Models:
        seen.append(("train", train))
        return fit(train, s, seed)

    def spy_calibrate(
        models: model.Models,
        predicted: model.Prediction,
        y: np.ndarray,
        cal: pd.DataFrame,
        s: Settings,
        **kwargs: object,
    ) -> engine.Calibration:
        seen.append(("cal", cal))
        return calibrate(models, predicted, y, cal, s, **kwargs)  # type: ignore[arg-type]

    def spy_bands(
        calibration: engine.Calibration,
        test: pd.DataFrame,
        predicted: model.Prediction,
        y: np.ndarray,
        s: Settings,
    ) -> tuple[object, ...]:
        seen.append(("test", test))
        return month_bands(calibration, test, predicted, y, s)

    monkeypatch.setattr(model, "fit", spy_fit)
    monkeypatch.setattr(engine, "calibrate_cached", spy_calibrate)
    monkeypatch.setattr(backtest, "_month_bands", spy_bands)
    rows = panel.rows[panel.rows["date"] < pd.Timestamp("2018-10-01")]
    walk = backtest.walk_forward(rows, panel.base, grid, cfg)
    assert walk.refits == 2 and [name for name, _ in seen] == ["train", "cal", "test"] * 2
    embargo = cfg.backtest.embargo_days
    for index in range(walk.refits):
        train, cal, test = (frame for _, frame in seen[3 * index : 3 * index + 3])
        p_train, p_cal = positions(grid, train["date"]), positions(grid, cal["date"])
        p_test = positions(grid, test["date"])
        month = pd.Timestamp(walk.frame["month"].unique()[index])
        first = int(np.searchsorted(grid, np.datetime64(month.date())))
        assert (test["date"] >= month).all()
        assert p_train.max() < p_cal.min() - embargo
        assert p_cal.max() < first - embargo <= p_test.min() - embargo
        assert p_cal.max() - p_cal.min() < cfg.conformal.calibration_days


def test_rewriting_later_data_leaves_earlier_predictions_bit_identical(
    walk: backtest.Predictions, panel: Panel, cfg: Settings
) -> None:
    """I5 at the backtest level: predictions of months up to M do not move when every row dated
    after M is changed."""
    cut = pd.Timestamp("2019-02-01")
    rows = panel.rows.copy()
    later = rows["date"] >= cut
    rows.loc[later, "y"] = rows.loc[later, "y"] + 100.0
    short = backtest.walk_forward(rows, panel.base, panel.hist.uni.grid, cfg)
    before = walk.frame["month"] < cut
    quick = short.frame["month"] < cut
    for column in ("median", "low", "high"):
        np.testing.assert_array_equal(
            walk.frame.loc[before, column].to_numpy(), short.frame.loc[quick, column].to_numpy()
        )
    for alpha, band in walk.bands.items():
        for column in band.columns:
            np.testing.assert_array_equal(
                band.loc[before, column].to_numpy(),
                short.bands[alpha].loc[quick, column].to_numpy(),
            )


def test_bands_nest_as_alpha_falls_for_both_methods(walk: backtest.Predictions) -> None:
    ordered = sorted(walk.bands, reverse=True)
    for wide, narrow in zip(ordered, ordered[1:], strict=False):
        for kind in ("split", "track"):
            a, b = walk.bands[wide], walk.bands[narrow]
            both = a[f"{kind}_lo"].notna() & b[f"{kind}_lo"].notna()
            assert (b.loc[both, f"{kind}_lo"] <= a.loc[both, f"{kind}_lo"] + 1e-9).all()
            assert (b.loc[both, f"{kind}_hi"] >= a.loc[both, f"{kind}_hi"] - 1e-9).all()


def test_every_band_contains_the_median(walk: backtest.Predictions) -> None:
    for band in walk.bands.values():
        for kind in ("split", "track"):
            ok = band[f"{kind}_lo"].notna()
            assert (band.loc[ok, f"{kind}_lo"] <= walk.frame.loc[ok, "median"] + 1e-9).all()
            assert (band.loc[ok, f"{kind}_hi"] >= walk.frame.loc[ok, "median"] - 1e-9).all()


def test_the_tracker_band_for_a_row_does_not_see_that_rows_outcome(
    walk: backtest.Predictions, panel: Panel, cfg: Settings
) -> None:
    """Changing only the last row's outcome of a month leaves that row's own bands unchanged."""
    frame = walk.frame
    month = frame["month"].iloc[-1]
    last = frame.index[frame["month"] == month][-1]
    key = (frame.loc[last, "date"], frame.loc[last, "isin"])
    rows = panel.rows.copy()
    pick = (rows["date"] == key[0]) & (rows["isin"] == key[1])
    rows.loc[pick, "y"] = rows.loc[pick, "y"] + 500.0
    again = backtest.walk_forward(rows, panel.base, panel.hist.uni.grid, cfg)
    for alpha, band in walk.bands.items():
        for column in band.columns:
            assert again.bands[alpha].loc[last, column] == band.loc[last, column]


def test_evaluation_scores_and_tests_are_complete(
    walk: backtest.Predictions, cfg: Settings
) -> None:
    ev = backtest.evaluate(walk, cfg)
    assert set(ev.scores) == {"model", "B0", "B1", "B2"}
    assert set(ev.tests) == {
        "kupiec",
        "christoffersen_ind",
        "christoffersen_cc",
        "dm_vs_B0",
        "dm_vs_B1",
        "dm_vs_B2",
    }
    assert [level for level, _ in ev.reliability] == list(cfg.eval.alphas)
    assert ev.overall.n + ev.n_insufficient == ev.n_rows
    assert 0.8 < ev.overall.coverage < 0.97
    assert ev.interval_score > ev.overall.mean_width


def test_a_run_with_no_test_month_is_an_error(panel: Panel, cfg: Settings) -> None:
    rows = panel.rows[panel.rows["date"] < pd.Timestamp("2017-06-01")]
    config = cfg.model_copy(
        update={
            "backtest": cfg.backtest.model_copy(update={"start": pd.Timestamp("2017-03-01").date()})
        }
    )
    with pytest.raises(backtest.BacktestRangeError, match="no test month.*YUBI__backtest__start"):
        backtest.walk_forward(rows, panel.base, panel.hist.uni.grid, config)
