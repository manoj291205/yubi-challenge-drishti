"""Walk-forward backtest (CLAUDE.md §3.13, PSEUDOCODE M7).

Each refit month trains on rows dated before the calibration window (expanding), calibrates on
the `conformal.calibration_days` working days before the month, and predicts the month's rows in
date order. Embargo and window lengths count working days on the bond grid. For every row both
bands are recorded at every alpha: the static split-conformal band, and the band of the online
quantile tracker, which sees each row's outcome only after that row is recorded.

Only the raw model band, outcome, cell and baselines are kept, so a warm config change that
moves alpha or the staleness edges re-buckets cached rows without a refit.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from valuation import conformal, engine, log, model, stats
from valuation.config import Settings
from valuation.conformal import Tracker
from valuation.curve import BP
from valuation.features import positions

logger = logging.getLogger("valuation.backtest")

FloatArray = NDArray[np.float64]
BASELINES = ("b0", "b1", "b2")
FACE = 100.0


@dataclass(frozen=True)
class Predictions:
    """Out-of-sample rows in trade order. `bands[alpha]` has columns split_lo, split_hi,
    track_lo, track_hi (spread bounds in bp, NaN without enough evidence), same index as frame."""

    frame: pd.DataFrame
    bands: dict[float, pd.DataFrame]
    refits: int
    skipped_months: int
    inputs: list[MonthInputs]


def levels_of(s: Settings) -> tuple[float, ...]:
    return tuple(sorted({*s.eval.alphas, s.conformal.alpha}, reverse=True))


class BacktestRangeError(ValueError):
    """The data gives the walk-forward no month it can test; the message names the setting."""


def month_starts(rows: pd.DataFrame, s: Settings) -> pd.DatetimeIndex:
    last = pd.Timestamp(rows["date"].max())
    return pd.date_range(pd.Timestamp(s.backtest.start), last, freq=s.backtest.refit_freq)


def _month_bands(
    calibration: engine.Calibration,
    test: pd.DataFrame,
    predicted: model.Prediction,
    y: FloatArray,
    s: Settings,
) -> tuple[
    dict[float, pd.DataFrame], list[str], list[str], FloatArray, FloatArray, dict[float, Tracker]
]:
    rating, stale = engine.cells(test, s)
    labels = engine.labels_of(s)
    levels = levels_of(s)
    split: dict[float, tuple[FloatArray, FloatArray]] = {}
    track: dict[float, tuple[FloatArray, FloatArray]] = {}
    final: dict[float, Tracker] = {}
    eta = np.full(len(test), np.nan)
    trk_q = np.full(len(test), np.nan)
    for level in levels:
        table = calibration.tables[level]
        keys = [table.key(int(r), int(c)) for r, c in zip(rating, stale, strict=True)]
        split[level] = table.lookup(rating, stale)[:2]
        lo, hi, final[level] = conformal.replay(
            calibration.trackers[level], keys, predicted.low, predicted.high, y
        )
        track[level] = (lo, hi)
        if level == s.conformal.alpha:
            eta = np.array([calibration.trackers[level].eta.get(k, np.nan) for k in keys])
            trk_q = (lo + hi) / 2
    bands: dict[float, pd.DataFrame] = {}
    for position, alpha in enumerate(levels):
        columns: dict[str, FloatArray] = {}
        for name, qs in (("split", split), ("track", track)):
            lo, hi = engine.nest_levels(
                [qs[a][0] for a in levels[: position + 1]],
                [qs[a][1] for a in levels[: position + 1]],
            )
            low, high = conformal.interval(predicted.low, predicted.median, predicted.high, lo, hi)
            columns[f"{name}_lo"], columns[f"{name}_hi"] = low, high
        bands[alpha] = pd.DataFrame(columns)
    rating_names = [labels.rating[r] if r >= 0 else "unrated" for r in rating]
    stale_names = [labels.stale[c] for c in stale]
    return bands, rating_names, stale_names, eta, trk_q, final


@dataclass(frozen=True)
class MonthInputs:
    """What one refit month needs to redo its bands for another config without a model call."""

    month: pd.Timestamp
    models: model.Models
    cal_frame: pd.DataFrame
    cal_predicted: model.Prediction
    cal_y: FloatArray
    test: pd.DataFrame
    predicted: model.Prediction
    y: FloatArray
    base: pd.DataFrame


def _month_frame(
    inputs: MonthInputs, calibration: engine.Calibration, s: Settings
) -> tuple[pd.DataFrame, dict[float, pd.DataFrame], dict[float, Tracker]]:
    test, predicted, y = inputs.test, inputs.predicted, inputs.y
    bands, rating_names, stale_names, eta, trk_q, final = _month_bands(
        calibration, test, predicted, y, s
    )
    out = pd.DataFrame(
        {
            "date": test["date"].to_numpy(),
            "isin": test["isin"].to_numpy(),
            "month": inputs.month,
            "y_true": y,
            "anchor": test["anchor"].to_numpy(),
            "median": predicted.median,
            "low": predicted.low,
            "high": predicted.high,
            "mod_duration": test["mod_duration"].to_numpy(),
            "cell": [f"{r} | {c}" for r, c in zip(rating_names, stale_names, strict=True)],
            "rating_bucket": rating_names,
            "stale_bucket": stale_names,
            "eta": eta,
            "trk_q": trk_q,
            "score": np.maximum(predicted.low - y, y - predicted.high),
        }
    )
    for name in BASELINES:
        out[name] = inputs.base[name].to_numpy()
    return out, bands, final


def _stack(
    parts: list[pd.DataFrame],
    band_parts: dict[float, list[pd.DataFrame]],
    refits: int,
    skipped: int,
    inputs: list[MonthInputs],
) -> Predictions:
    if not parts:
        raise ValueError("the backtest produced no test month; check backtest.start and the data")
    frame = pd.concat(parts, ignore_index=True)
    bands_all = {a: pd.concat(p, ignore_index=True) for a, p in band_parts.items()}
    return Predictions(frame, bands_all, refits, skipped, inputs)


def walk_forward(
    rows: pd.DataFrame, base: pd.DataFrame, grid: NDArray[np.datetime64], s: Settings
) -> Predictions:
    """Refit, calibrate and predict month by month; nothing after a row's date reaches it."""
    when = positions(grid, rows["date"])
    starts = month_starts(rows, s)
    embargo = s.backtest.embargo_days
    parts: list[pd.DataFrame] = []
    band_parts: dict[float, list[pd.DataFrame]] = {a: [] for a in levels_of(s)}
    cache: list[MonthInputs] = []
    refits = skipped = 0
    carry: dict[float, Tracker] | None = None
    for index, month in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else None
        in_test = (rows["date"] >= month) & (rows["date"] < end if end is not None else True)
        first = int(np.searchsorted(grid, np.datetime64(month.date())))
        cal_end = first - embargo
        cal_start = cal_end - s.conformal.calibration_days
        train = rows[when < cal_start - embargo]
        cal = rows[(when >= cal_start) & (when < cal_end)]
        if not in_test.any() or train.empty or cal.empty:
            skipped += 1
            continue
        test = rows[in_test].sort_values(["date", "isin"], kind="stable")
        fitted = model.fit(train, s, s.seed)
        cal_predicted = model.predict(fitted, cal)
        cal_y = (cal["y"] + cal["anchor"]).to_numpy(np.float64)
        calibration = engine.calibrate_cached(fitted, cal_predicted, cal_y, cal, s, carry=carry)
        inputs = MonthInputs(
            month,
            fitted,
            cal.reset_index(drop=True),
            cal_predicted,
            cal_y,
            test,
            model.predict(fitted, test),
            (test["y"] + test["anchor"]).to_numpy(np.float64),
            base.loc[test.index, list(BASELINES)],
        )
        out, bands, final = _month_frame(inputs, calibration, s)
        carry = final if s.conformal.tracker.carry_over else None
        parts.append(out)
        for alpha, frame in bands.items():
            band_parts[alpha].append(frame)
        cache.append(inputs)
        refits += 1
        log.event(
            logger,
            "backtest_month",
            logging.INFO,
            month=str(month.date()),
            train_rows=len(train),
            calibration_rows=len(cal),
            test_rows=len(test),
        )
    if not parts:
        first, last = (pd.Timestamp(day).date() for day in (rows["date"].min(), rows["date"].max()))
        raise BacktestRangeError(
            f"the backtest produced no test month: backtest.start is {s.backtest.start}, the data "
            f"runs {first} to {last}, and a test month needs training rows and "
            f"{s.conformal.calibration_days} calibration days before it; "
            "set YUBI__backtest__start to a month inside the data with that much history"
        )
    return _stack(parts, band_parts, refits, skipped, cache)


def rebucket(preds: Predictions, s: Settings) -> Predictions:
    """The same backtest under another config, from cached predictions: only the cells, quantiles
    and trackers are redone, so an alpha or bucket change needs no refit."""
    chosen = preds.inputs
    parts: list[pd.DataFrame] = []
    band_parts: dict[float, list[pd.DataFrame]] = {a: [] for a in levels_of(s)}
    carry: dict[float, Tracker] | None = None
    for inputs in chosen:
        calibration = engine.calibrate_cached(
            inputs.models, inputs.cal_predicted, inputs.cal_y, inputs.cal_frame, s, carry=carry
        )
        out, bands, final = _month_frame(inputs, calibration, s)
        carry = final if s.conformal.tracker.carry_over else None
        parts.append(out)
        for alpha, frame in bands.items():
            band_parts[alpha].append(frame)
    return _stack(parts, band_parts, len(chosen), preds.skipped_months, list(chosen))


@dataclass(frozen=True)
class Evaluation:
    """Metrics of the backtest at the headline alpha on the band the product ships (`kind`)."""

    alpha: float
    n_rows: int
    n_insufficient: int
    overall: stats.Group
    kind: str
    other_overall: stats.Group
    other_under_covered: list[str]
    cells: dict[str, stats.Group]
    unions: dict[str, stats.Group]
    reliability: list[tuple[float, stats.Group]]
    tests: dict[str, stats.Test]
    scores: dict[str, tuple[float, float]]
    interval_score: float
    width_inr_per_100: float
    worst_cell_gap: float
    worst_union_gap: float
    under_covered: list[str]


def _banded(
    preds: Predictions, alpha: float, kind: str
) -> tuple[pd.Series, FloatArray, FloatArray]:
    band = preds.bands[alpha]
    low = band[f"{kind}_lo"].to_numpy(np.float64)
    high = band[f"{kind}_hi"].to_numpy(np.float64)
    return pd.Series(np.isfinite(low) & np.isfinite(high)), low, high


def shipped_kind(s: Settings) -> str:
    """The band the product serves: the tracker's when enabled, else the static split band."""
    return "track" if s.conformal.tracker.enabled else "split"


def _unions(
    frame: pd.DataFrame,
    ok: NDArray[np.bool_],
    hits: NDArray[np.bool_],
    width: FloatArray,
    sig: float,
) -> dict[str, stats.Group]:
    """Coverage of every rating bucket over all staleness buckets ("AA | all") and of every
    staleness bucket over all ratings ("all | 60d+"); `hits` and `width` are already masked."""
    rating = [f"{r} | all" for r in frame["rating_bucket"].to_numpy()[ok]]
    stale = [f"all | {c}" for c in frame["stale_bucket"].to_numpy()[ok]]
    return stats.group_stats(hits, width, rating, sig) | stats.group_stats(hits, width, stale, sig)


def _under(preds: Predictions, s: Settings, kind: str) -> list[str]:
    """Cells and unions whose Clopper-Pearson upper limit is below the target."""
    alpha = s.conformal.alpha
    frame = preds.frame
    have, low, high = _banded(preds, alpha, kind)
    ok = have.to_numpy()
    y = frame["y_true"].to_numpy(np.float64)
    hits = ((y >= low) & (y <= high))[ok]
    width = (high - low)[ok]
    sig = s.eval.significance
    cells = stats.group_stats(hits, width, frame["cell"].to_numpy()[ok].tolist(), sig)
    target, min_n = 1 - alpha, s.eval.min_cell_trades
    return stats.under_covered(cells, target, min_n) + stats.under_covered(
        _unions(frame, ok, hits, width, sig), target, min_n
    )


def banded_rows(preds: Predictions, s: Settings) -> int:
    """Backtest rows that carry a band at the configured alpha."""
    have, _, _ = _banded(preds, s.conformal.alpha, shipped_kind(s))
    return int(have.sum())


def evaluate(preds: Predictions, s: Settings, kind: str | None = None) -> Evaluation:
    """Metrics on the shipped band by default; the other band is summarised for comparison."""
    kind = shipped_kind(s) if kind is None else kind
    other = "split" if kind == "track" else "track"
    alpha = s.conformal.alpha
    frame = preds.frame
    y = frame["y_true"].to_numpy(np.float64)
    have, low, high = _banded(preds, alpha, kind)
    ok = have.to_numpy()
    hits = (y >= low) & (y <= high)
    sig = s.eval.significance
    width = (high - low)[ok]
    overall = stats.group_stats(hits[ok], width, ["all"] * int(ok.sum()), sig)["all"]
    t_have, t_low, t_high = _banded(preds, alpha, other)
    t_ok = t_have.to_numpy()
    t_hits = (y >= t_low) & (y <= t_high)
    alternative = stats.group_stats(
        t_hits[t_ok], (t_high - t_low)[t_ok], ["all"] * int(t_ok.sum()), sig
    )["all"]
    cells = stats.group_stats(hits[ok], width, frame["cell"].to_numpy()[ok].tolist(), sig)
    unions = _unions(frame, ok, hits[ok], width, sig)
    target = 1 - alpha
    reliability: list[tuple[float, stats.Group]] = []
    for level in s.eval.alphas:
        ok_l, lo_l, hi_l = _banded(preds, level, kind)
        mask = ok_l.to_numpy()
        hit_l = ((y >= lo_l) & (y <= hi_l))[mask]
        reliability.append(
            (
                level,
                stats.group_stats(hit_l, (hi_l - lo_l)[mask], ["all"] * int(mask.sum()), sig)[
                    "all"
                ],
            )
        )
    miss = ~hits[ok]
    ind, cc = stats.christoffersen(miss, alpha)
    tests: dict[str, stats.Test] = {
        "kupiec": stats.kupiec(miss, alpha),
        "christoffersen_ind": ind,
        "christoffersen_cc": cc,
    }
    error_model = y - frame["median"].to_numpy(np.float64)
    scores: dict[str, tuple[float, float]] = {}
    for name, series in (("model", frame["median"]), *((b.upper(), frame[b]) for b in BASELINES)):
        err = y - series.to_numpy(np.float64)
        finite = np.isfinite(err)
        scores[name] = (
            float(np.mean(np.abs(err[finite]))),
            float(np.sqrt(np.mean(err[finite] ** 2))),
        )
        if name != "model":
            both = finite & np.isfinite(error_model)
            tests[f"dm_vs_{name}"] = stats.diebold_mariano(
                error_model[both], err[both], s.eval.dm_lag
            )
    interval = float(np.mean(stats.winkler(low[ok], high[ok], y[ok], alpha)))
    price_width = (high - low)[ok] / BP * FACE * frame["mod_duration"].to_numpy(np.float64)[ok]
    min_n = s.eval.min_cell_trades
    return Evaluation(
        alpha=alpha,
        n_rows=len(frame),
        n_insufficient=int((~ok).sum()),
        overall=overall,
        kind=kind,
        other_overall=alternative,
        other_under_covered=_under(preds, s, other),
        cells=cells,
        unions=unions,
        reliability=reliability,
        tests=tests,
        scores=scores,
        interval_score=interval,
        width_inr_per_100=float(np.mean(price_width)),
        worst_cell_gap=stats.worst_gap(cells, target, min_n),
        worst_union_gap=stats.worst_gap(unions, target, min_n),
        under_covered=stats.under_covered(cells, target, min_n)
        + stats.under_covered(unions, target, min_n),
    )


def _coverage_stat(name: str, g: stats.Group, target: float) -> dict[str, object]:
    return {
        "group": name,
        "n": g.n,
        "covered": g.covered,
        "coverage": g.coverage,
        "ci_low": g.ci_low,
        "ci_high": g.ci_high,
        "mean_width_bp": g.mean_width,
        "within_target": g.ci_high >= target,
    }


def calibration_artifact(
    ev: Evaluation, s: Settings, config_hash: str, as_of: str
) -> dict[str, object]:
    """The CalibrationSummary artifact (field names match api/schemas.py)."""
    target = 1 - ev.alpha
    return {
        "meta": {"config_hash": config_hash, "as_of": as_of},
        "alpha": ev.alpha,
        "overall": _coverage_stat("all", ev.overall, target),
        "cells": [_coverage_stat(k, g, target) for k, g in ev.cells.items()],
        "unions": [_coverage_stat(k, g, target) for k, g in ev.unions.items()],
        "reliability": [
            {
                "nominal": 1 - level,
                "empirical": g.coverage,
                "ci_low": g.ci_low,
                "ci_high": g.ci_high,
            }
            for level, g in ev.reliability
        ],
        "tests": [
            {
                "name": name,
                "statistic": t.statistic,
                "p_value": t.p_value,
                "reject_at_5pct": t.p_value < s.eval.significance,
            }
            for name, t in ev.tests.items()
        ],
        "scores": [
            {
                "method": name,
                "mae_bp": mae,
                "rmse_bp": rmse,
                "interval_score": ev.interval_score if name == "model" else None,
            }
            for name, (mae, rmse) in ev.scores.items()
        ],
    }


_KIND_NAME = {"split": "static split-conformal band", "track": "band with the online tracker"}


def _names(groups: list[str]) -> str:
    """A count and the group names, with the pipe escaped for a Markdown table cell."""
    listed = ", ".join(name.replace("|", r"\|") for name in groups)
    return f"{len(groups)} ({listed})" if groups else "0"


def _other(kind: str) -> str:
    return "split" if kind == "track" else "track"


def benchmarks_markdown(
    ev: Evaluation, crisis: dict[str, object] | None, preds: Predictions
) -> str:
    """The calibration part of docs/BENCHMARKS.md, generated from one backtest run."""
    target = 1 - ev.alpha
    lines = [
        "# Benchmarks (generated)",
        "",
        "The calibration sections are written by `make benchmarks` from the walk-forward "
        "backtest and are overwritten by it. The performance section is copied from "
        "`make bench` runs.",
        "",
        f"Out-of-sample rows: {ev.n_rows} ({preds.refits} monthly refits, "
        f"{ev.n_insufficient} without a band for lack of evidence).",
        "",
        f"## Coverage at {target:.0%} ({_KIND_NAME[ev.kind]})",
        "",
        "| Measure | Value |",
        "|---|---|",
        f"| Coverage | {ev.overall.coverage:.3f} (95% CI {ev.overall.ci_low:.3f} to "
        f"{ev.overall.ci_high:.3f}) |",
        f"| Coverage, {_KIND_NAME[_other(ev.kind)]} | {ev.other_overall.coverage:.3f} "
        f"(under-covered cells and unions: {_names(ev.other_under_covered)}) |",
        f"| Mean width | {ev.overall.mean_width:.1f} bp, about "
        f"{ev.width_inr_per_100:.2f} per 100 face |",
        f"| Interval (Winkler) score | {ev.interval_score:.1f} |",
        f"| Worst Mondrian cell shortfall | {ev.worst_cell_gap:.3f} |",
        f"| Worst union shortfall | {ev.worst_union_gap:.3f} |",
        f"| Cells and unions significantly under-covered | {_names(ev.under_covered)} |",
        "",
        "## Reliability",
        "",
        "| Nominal | Empirical | 95% CI |",
        "|---|---|---|",
        *(
            f"| {1 - level:.2f} | {g.coverage:.3f} | {g.ci_low:.3f} to {g.ci_high:.3f} |"
            for level, g in ev.reliability
        ),
        "",
        "## Median accuracy against the baselines",
        "",
        "| Method | MAE (bp) | RMSE (bp) |",
        "|---|---|---|",
        *(f"| {name} | {mae:.1f} | {rmse:.1f} |" for name, (mae, rmse) in ev.scores.items()),
        "",
        "## Statistical tests",
        "",
        "| Test | Statistic | p-value |",
        "|---|---|---|",
        *(f"| {name} | {t.statistic:.3f} | {t.p_value:.4f} |" for name, t in ev.tests.items()),
        "",
        "A negative Diebold-Mariano statistic means the model has the smaller absolute error.",
    ]
    if crisis is not None:
        summary = crisis["summary"]
        assert isinstance(summary, dict)
        lines += [
            "",
            "## Crisis replay",
            "",
            f"Shock {crisis['shock_date']}; rolling window of {crisis['window_trades']} trades; "
            f"target {float(str(crisis['target'])):.2f}.",
            "",
            "| Measure | Value |",
            "|---|---|",
            f"| Minimum rolling coverage, static band | {summary['split_min_coverage']:.3f} |",
            f"| Minimum rolling coverage, tracker | {summary['tracker_min_coverage']:.3f} |",
            "| Trades for the tracker quantile to reach the post-shock level, observed | "
            f"{summary['recovery_trades_observed']} |",
            "| The same, predicted (lower bound: every trade a miss) | "
            f"{summary['recovery_trades_predicted']:.0f} |",
            "| Trades for the static band's rolling coverage to come back, observed | "
            f"{summary['recovery_trades_split_observed']} |",
        ]
    return "\n".join(lines) + "\n"
