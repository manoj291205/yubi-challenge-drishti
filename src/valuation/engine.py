"""Valuation engine (CLAUDE.md §3.11): price map, fan, action tier, priced-like flag, evidence.

A valuation is the model's median spread priced on the day's zero curve, with a conformal band
from the Mondrian cell of the bond. Prices are exact images of spreads: price is strictly
decreasing in spread, so the price band is the spread band mapped through the pricing function.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from valuation import conformal, model
from valuation.baselines import matrix_key
from valuation.calendar import Calendar
from valuation.config import Settings
from valuation.conformal import CellTable, PoolKey, Scores, Tracker
from valuation.curve import BP, CurveFit, discount_factor
from valuation.features import (
    STEPS,
    FloatArray,
    IntArray,
    Universe,
    attributes,
    rating_bucket_codes,
)
from valuation.pricing import (
    cashflow_arrays,
    dirty_from_yield,
    dirty_from_z,
    round_price,
    settlement_date,
    use_payment_dates,
)
from valuation.schedule import accrued
from valuation.solver import solve_yield, solve_zspread

PERCENT = 100.0


@dataclass(frozen=True)
class Market:
    """Everything a valuation reads besides the bond's own feature row."""

    uni: Universe
    curves: Mapping[date, CurveFit]
    cal: Calendar
    matrix: FloatArray
    counts: FloatArray


@dataclass(frozen=True)
class Calibration:
    """Fitted models, calibration scores and the online trackers of every alpha level.

    `observed` holds the model bands and outcomes seen since calibration, in trade order, so
    the trackers can be rebuilt for a different set of levels (PSEUDOCODE D-5).
    """

    models: model.Models
    scores: Scores
    levels: tuple[float, ...]
    tables: Mapping[float, CellTable]
    trackers: Mapping[float, Tracker]
    observed: tuple[FloatArray, FloatArray, FloatArray, IntArray, IntArray]

    def with_levels(
        self,
        s: Settings,
        extra: Sequence[float] = (),
        carry: Mapping[float, Tracker] | None = None,
    ) -> Calibration:
        """Rebuild tables and trackers for the configured levels plus `extra`, replaying the
        errors observed since calibration. Reads cached scores only; no refit."""
        levels = tuple(sorted({*s.eval.alphas, s.conformal.alpha, *extra}, reverse=True))
        tables = conformal.nested_tables(self.scores, levels, s.conformal.min_cell)
        low, high, y, rating, stale = self.observed
        trackers: dict[float, Tracker] = {}
        for alpha, table in tables.items():
            tracker = Tracker.start(self.scores, table, s.conformal.tracker.eta_factor)
            if carry is not None and alpha in carry:
                tracker = tracker.carried(carry[alpha])
            keys = [table.key(int(r), int(c)) for r, c in zip(rating, stale, strict=True)]
            trackers[alpha] = conformal.replay(tracker, keys, low, high, y)[2]
        return Calibration(self.models, self.scores, levels, tables, trackers, self.observed)

    def observe(
        self,
        low: FloatArray,
        high: FloatArray,
        y: FloatArray,
        rating: IntArray,
        stale: IntArray,
    ) -> Calibration:
        """Feed realised outcomes (in trade order) to every tracker."""
        trackers = dict(self.trackers)
        for alpha, table in self.tables.items():
            keys = [table.key(int(r), int(c)) for r, c in zip(rating, stale, strict=True)]
            trackers[alpha] = conformal.replay(trackers[alpha], keys, low, high, y)[2]
        observed = (
            np.concatenate([self.observed[0], low]),
            np.concatenate([self.observed[1], high]),
            np.concatenate([self.observed[2], y]),
            np.concatenate([self.observed[3], rating]),
            np.concatenate([self.observed[4], stale]),
        )
        return Calibration(self.models, self.scores, self.levels, self.tables, trackers, observed)


def calibrate(
    models: model.Models,
    frame: pd.DataFrame,
    s: Settings,
    extra: Sequence[float] = (),
    carry: Mapping[float, Tracker] | None = None,
) -> Calibration:
    """Calibrate fitted models on held-out feature rows that carry their outcome `y`."""
    predicted = model.predict(models, frame)
    return calibrate_cached(
        models,
        predicted,
        (frame["y"] + frame["anchor"]).to_numpy(np.float64),
        frame,
        s,
        extra,
        carry,
    )


def calibrate_cached(
    models: model.Models,
    predicted: model.Prediction,
    y: FloatArray,
    frame: pd.DataFrame,
    s: Settings,
    extra: Sequence[float] = (),
    carry: Mapping[float, Tracker] | None = None,
) -> Calibration:
    """As `calibrate`, from cached predictions: only the bucketing and quantiles are redone, so
    a warm config change needs no model call. `frame` needs `rating` and `delta_days`."""
    rating, stale = cells(frame, s)
    scores = conformal.calibrate(
        predicted.low,
        predicted.high,
        y,
        rating,
        stale,
        len(s.conformal.rating_buckets),
        len(s.conformal.staleness_edges_days),
    )
    empty_f, empty_i = np.zeros(0), np.zeros(0, dtype=np.int64)
    start = Calibration(models, scores, (), {}, {}, (empty_f, empty_f, empty_f, empty_i, empty_i))
    return start.with_levels(s, extra, carry)


def cells(frame: pd.DataFrame, s: Settings) -> tuple[IntArray, IntArray]:
    rating = frame["rating"].map(rating_bucket_codes(s)).fillna(conformal.UNKNOWN)
    stale = conformal.staleness_bucket(
        frame["delta_days"].to_numpy(np.float64), s.conformal.staleness_edges_days
    )
    return np.asarray(rating, dtype=np.int64), stale


def band_quantiles(
    calibration: Calibration, rating: IntArray, stale: IntArray, alpha: float, s: Settings
) -> tuple[FloatArray, FloatArray, IntArray, list[PoolKey]]:
    """Per-row tail quantiles at `alpha`: the tracker's when enabled, else the conformal ones,
    never below those of any wider alpha level (PSEUDOCODE D-6). NaN means no band."""
    if alpha not in calibration.tables:
        calibration = calibration.with_levels(s, [alpha])
    use_tracker = s.conformal.tracker.enabled
    wider = sorted((a for a in calibration.levels if a >= alpha), reverse=True)
    lows: list[FloatArray] = []
    highs: list[FloatArray] = []
    for level in wider:
        table = calibration.tables[level]
        lo, hi, _ = table.lookup(rating, stale)
        if use_tracker:
            tracker = calibration.trackers[level]
            level_keys = [table.key(int(r), int(c)) for r, c in zip(rating, stale, strict=True)]
            lo = np.array([tracker.q.get(k, (np.nan, np.nan))[0] for k in level_keys])
            hi = np.array([tracker.q.get(k, (np.nan, np.nan))[1] for k in level_keys])
        lows.append(lo)
        highs.append(hi)
    q_lo, q_hi = nest_levels(lows, highs)
    table = calibration.tables[alpha]
    n = table.lookup(rating, stale)[2]
    keys = [table.key(int(r), int(c)) for r, c in zip(rating, stale, strict=True)]
    return q_lo, q_hi, n, keys


def nest_levels(
    lows: Sequence[FloatArray], highs: Sequence[FloatArray]
) -> tuple[FloatArray, FloatArray]:
    """Tail quantiles of the last level, widened to at least those of every earlier (wider-alpha)
    level that has a value; NaN where the last level has none (PSEUDOCODE D-6)."""
    q_lo = np.full(len(lows[0]), -np.inf)
    q_hi = np.full(len(lows[0]), -np.inf)
    for position, (lo, hi) in enumerate(zip(lows, highs, strict=True)):
        both = np.isfinite(lo) & np.isfinite(hi)
        last = position == len(lows) - 1
        q_lo = np.where(both, np.maximum(q_lo, lo), np.nan if last else q_lo)
        q_hi = np.where(both, np.maximum(q_hi, hi), np.nan if last else q_hi)
    q_lo[~np.isfinite(q_lo)] = np.nan
    q_hi[~np.isfinite(q_hi)] = np.nan
    return q_lo, q_hi


@dataclass(frozen=True)
class Book:
    """Cash flows, curve discount factors and accrued interest of each row's bond."""

    t: FloatArray
    cf: FloatArray
    df: FloatArray
    accrued: FloatArray


def make_book(frame: pd.DataFrame, market: Market, s: Settings) -> Book:
    uni, cal = market.uni, market.cal
    days = [d.date() for d in frame["date"]]
    flows = [uni.schedules[i] for i in frame["isin"]]
    settles = [settlement_date(d, cal, s.pricing) for d in days]
    t, cf = cashflow_arrays(flows, settles, [use_payment_dates(d, s.pricing) for d in days])
    issue = uni.bonds.loc[frame["isin"], "issue_date"]
    accrued_per_100 = np.array(
        [
            float(accrued(schedule, i.date(), settle))
            for schedule, i, settle in zip(flows, issue, settles, strict=True)
        ]
    )
    df = np.ones_like(t)
    for position, day in enumerate(days):
        df[position] = discount_factor(
            market.curves[day], t[position], s.pricing.compounding_per_year
        )
    return Book(t, cf, df, accrued_per_100)


def price_map(
    book: Book, spread_bp: FloatArray, s: Settings
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Clean price, dirty price and yield (percent) of each row at the given z-spread."""
    m = s.pricing.compounding_per_year
    dirty = dirty_from_z(book.t, book.cf, book.df, spread_bp / BP, m)
    solved = solve_yield(book.t, book.cf, dirty, m, s.solver)
    return dirty - book.accrued, dirty, solved.x * PERCENT


@dataclass(frozen=True)
class Interval:
    level: float
    spread_bp: tuple[float, float]
    clean_price: tuple[Decimal, Decimal]
    yield_pct: tuple[float, float]


@dataclass(frozen=True)
class PricedLike:
    actual_grade: str
    implied_grade: str
    gap_grades: int
    flag: bool


@dataclass(frozen=True)
class Valuation:
    isin: str
    date: date
    status: str
    spread_bp: float
    yield_pct: float
    clean_price: Decimal
    dirty_price: Decimal
    accrued: Decimal
    band: Interval | None
    fan: tuple[tuple[int, Interval | None], ...]
    anchor_bp: float
    last_spread_bp: float | None
    index_move_bp: float
    has_anchor: bool
    waterfall_step: str
    residual_bp: float
    contributions: tuple[tuple[str, float], ...]
    tier: str
    tier_reason: str
    priced_like: PricedLike | None
    own_trades: int
    days_since_trade: int | None
    issuer_trades: int
    cell_n: int
    rating_bucket: str
    staleness_bucket: str
    merged_into: str | None
    half_width_bp: float | None


def priced_like(
    spread_bp: FloatArray, frame: pd.DataFrame, market: Market, s: Settings
) -> tuple[IntArray, IntArray, NDArray[np.bool_]]:
    """Grade whose matrix median is nearest to each spread, the gap to the rated grade, and
    whether the row can be judged. Ties go to the worse grade; fewer than two grades with
    enough trades in the bond's tenor bucket means no judgement (CLAUDE.md §3.11)."""
    attrs = attributes(frame, market.uni, s)
    pos = attrs["pos"].to_numpy(np.int64)
    n_grades = len(s.waterfall.grades)
    keys = np.stack(
        [
            matrix_key(np.full(len(pos), g), attrs["tenor"].to_numpy(np.int64), s)
            for g in range(n_grades)
        ],
        axis=1,
    )
    median = market.matrix[pos[:, None], keys]
    enough = market.counts[pos[:, None], keys] >= s.flags.min_matrix_trades
    usable = enough & np.isfinite(median)
    distance = np.where(usable, np.abs(median - spread_bp[:, None]), np.inf)
    implied = (n_grades - 1 - np.argmin(distance[:, ::-1], axis=1)).astype(np.int64)
    actual = attrs["grade"].to_numpy(np.int64)
    judged = (usable.sum(axis=1) >= 2) & (actual >= 0)
    return implied, np.where(judged, implied - actual, 0).astype(np.int64), judged


def priced_like_rows(
    spread_bp: FloatArray, frame: pd.DataFrame, market: Market, s: Settings
) -> list[PricedLike | None]:
    implied, gap, judged = priced_like(spread_bp, frame, market, s)
    actual = attributes(frame, market.uni, s)["grade"].to_numpy(np.int64)
    grades = s.waterfall.grades
    return [
        PricedLike(
            grades[actual[i]],
            grades[implied[i]],
            int(gap[i]),
            bool(gap[i] >= s.flags.priced_like_min_grades),
        )
        if judged[i]
        else None
        for i in range(len(frame))
    ]


def _step_name(step: int) -> str:
    return STEPS[step - 1]


def _interval(
    s: Settings,
    level: float,
    spread: tuple[float, float],
    prices: tuple[float, float],
    yields: tuple[float, float],
) -> Interval:
    return Interval(
        level,
        spread,
        (
            round_price(Decimal(repr(prices[0])), s.pricing),
            round_price(Decimal(repr(prices[1])), s.pricing),
        ),
        yields,
    )


@dataclass(frozen=True)
class Labels:
    rating: tuple[str, ...]
    stale: tuple[str, ...]
    edges: tuple[int, ...]

    def span(self, key: PoolKey) -> str:
        if key == conformal.ALL_KEY:
            return "all"
        _, first, last = key
        end = self.edges[last + 1] if last + 1 < len(self.edges) else None
        tail = f"{self.edges[first]}d+" if end is None else f"{self.edges[first]}-{end}d"
        return f"{self.rating[key[0]]} | {tail}"


def labels_of(s: Settings) -> Labels:
    edges = tuple(s.conformal.staleness_edges_days)
    stale = tuple(
        f"{edges[k]}-{edges[k + 1]}d" if k + 1 < len(edges) else f"{edges[k]}d+"
        for k in range(len(edges))
    )
    return Labels(tuple(s.conformal.rating_buckets), stale, edges)


def _fan(
    frame: pd.DataFrame,
    calibration: Calibration,
    book: Book,
    s: Settings,
    alpha: float,
) -> dict[int, list[Interval | None]]:
    """The band if the bond went h more working days without a trade: staleness features and
    the staleness cell both move to delta + h (CLAUDE.md §3.11)."""
    fans: dict[int, list[Interval | None]] = {}
    for horizon in s.fan.horizons_days:
        delta = frame["delta_days"] + horizon
        later = frame.assign(delta_days=delta, log_delta_days=np.log1p(delta))
        rating, stale = cells(later, s)
        predicted = model.predict(calibration.models, later)
        q_lo, q_hi, _, _ = band_quantiles(calibration, rating, stale, alpha, s)
        lower, upper = conformal.interval(
            predicted.low, predicted.median, predicted.high, q_lo, q_hi
        )
        ok = np.isfinite(lower)
        c_hi, _, y_hi = price_map(book, np.where(ok, lower, predicted.median), s)
        c_lo, _, y_lo = price_map(book, np.where(ok, upper, predicted.median), s)
        fans[horizon] = [
            _interval(
                s,
                1 - alpha,
                (float(lower[i]), float(upper[i])),
                (float(c_lo[i]), float(c_hi[i])),
                (float(y_hi[i]), float(y_lo[i])),
            )  # fmt: skip
            if ok[i]
            else None
            for i in range(len(frame))
        ]
    return fans


def _tier(
    band: bool,
    half_width_bp: float,
    row: pd.Series,
    like: PricedLike | None,
    cell: str,
    n: int,
    s: Settings,
) -> tuple[str, str]:
    """Action tier and the first reason for it."""
    t = s.tiers
    if not band:
        return "challenge", f"Not enough comparable trades in cell {cell} (n={n})"
    if half_width_bp > t.challenge_bp:
        return "challenge", f"Range of ±{half_width_bp:.0f} bp of price is too wide"
    if row["rating_action"] == 1:
        return "challenge", f"Rating action in the last {s.events.window_days} days"
    flagged = like is not None and like.flag
    step = int(row["step"])
    if (
        half_width_bp <= t.auto_bp
        and step <= t.auto_max_step
        and row["has_anchor"] == 1
        and not flagged
    ):
        return (
            "auto",
            f"Range of ±{half_width_bp:.0f} bp of price from a recent trade of the bond",
        )
    if half_width_bp > t.auto_bp:
        reason = (
            f"Range of ±{half_width_bp:.0f} bp of price is above the auto limit of {t.auto_bp:g} bp"
        )
    elif step > t.auto_max_step:
        reason = f"Valued from the {_step_name(step).replace('_', ' ')} step, below the auto level"
    elif row["has_anchor"] != 1:
        reason = "The bond has no earlier trade"
    else:
        reason = ""
    if like is not None and like.flag:
        text = f"Rated {like.actual_grade}, priced like {like.implied_grade}"
        reason = f"{reason}; {text}" if reason else text
    return "review", reason


def value_rows(
    frame: pd.DataFrame,
    calibration: Calibration,
    market: Market,
    s: Settings,
    alpha: float | None = None,
    explain: bool = True,
    fan: bool = True,
    predicted: model.Prediction | None = None,
) -> list[Valuation]:
    """Value each feature row: median, conformal band, fan, tier, flag and evidence.
    `predicted` is the model's output for exactly these rows when the caller already has it."""
    alpha = s.conformal.alpha if alpha is None else alpha
    frame = frame.reset_index(drop=True)
    book = make_book(frame, market, s)
    rating, stale = cells(frame, s)
    if predicted is None:
        predicted = model.predict(calibration.models, frame)
    q_lo, q_hi, n_cell, keys = band_quantiles(calibration, rating, stale, alpha, s)
    lower, upper = conformal.interval(predicted.low, predicted.median, predicted.high, q_lo, q_hi)
    has_band = np.isfinite(lower)
    clean, dirty, yield_pct = price_map(book, predicted.median, s)
    c_hi, _, y_hi = price_map(book, np.where(has_band, lower, predicted.median), s)
    c_lo, _, y_lo = price_map(book, np.where(has_band, upper, predicted.median), s)
    half_width = np.where(has_band, (c_hi - c_lo) / 2 / clean * BP, np.nan)
    fans = _fan(frame, calibration, book, s, alpha) if fan else {}
    likes = priced_like_rows(predicted.median, frame, market, s)
    labels = labels_of(s)
    out: list[Valuation] = []
    for i in range(len(frame)):
        row = frame.iloc[i]
        like = likes[i]
        used = labels.span(keys[i])
        tier, reason = _tier(
            bool(has_band[i]), float(half_width[i]), row, like, used, int(n_cell[i]), s
        )
        anchored = bool(row["has_anchor"] == 1)
        own = (int(rating[i]), int(stale[i]), int(stale[i]))
        out.append(
            Valuation(
                isin=str(row["isin"]),
                date=row["date"].date(),
                status="ok" if has_band[i] else "insufficient_evidence",
                spread_bp=float(predicted.median[i]),
                yield_pct=float(yield_pct[i]),
                clean_price=round_price(Decimal(repr(float(clean[i]))), s.pricing),
                dirty_price=round_price(Decimal(repr(float(dirty[i]))), s.pricing),
                accrued=round_price(Decimal(repr(float(book.accrued[i]))), s.pricing),
                band=_interval(
                    s,
                    1 - alpha,
                    (float(lower[i]), float(upper[i])),
                    (float(c_lo[i]), float(c_hi[i])),
                    (float(y_hi[i]), float(y_lo[i])),
                )  # fmt: skip
                if has_band[i]
                else None,
                fan=tuple((h, fans[h][i] if has_band[i] else None) for h in fans),
                anchor_bp=float(row["anchor"]),
                last_spread_bp=float(row["anchor"] - row["index_move"]) if anchored else None,
                index_move_bp=float(row["index_move"]) if anchored else 0.0,
                has_anchor=anchored,
                waterfall_step=_step_name(int(row["step"])),
                residual_bp=float(predicted.median[i] - row["anchor"]),
                contributions=tuple(
                    model.contributions(
                        calibration.models, frame.iloc[[i]], s.model.top_contributions
                    )
                )
                if explain
                else (),
                tier=tier,
                tier_reason=reason,
                priced_like=like,
                own_trades=int(row["own_trades"]),
                days_since_trade=int(row["delta_days"]) if anchored else None,
                issuer_trades=int(row["issuer_trades"]),
                cell_n=int(n_cell[i]),
                rating_bucket=labels.rating[rating[i]] if rating[i] >= 0 else "unrated",
                staleness_bucket=labels.stale[stale[i]],
                merged_into=None if keys[i] == own else used,
                half_width_bp=float(half_width[i]) if has_band[i] else None,
            )
        )
    return out


def quote_to_spread(
    book: Book, s: Settings, clean_price: float | None, yield_pct: float | None
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """z-spread (bp), clean price and yield (percent) of a quote on the book's curve and
    settlement. A price goes through the z-spread solver; a yield is first priced with
    `pricing.compounding_per_year` on due dates (OQ-19), so both take one conversion path."""
    if (clean_price is None) == (yield_pct is None):
        raise ValueError("give exactly one of clean_price or yield_pct")
    m = s.pricing.compounding_per_year
    if yield_pct is not None:
        dirty = dirty_from_yield(book.t, book.cf, np.array([yield_pct / PERCENT]), m)
        clean = dirty - book.accrued
    else:
        clean = np.array([float(clean_price)])  # type: ignore[arg-type]
        dirty = clean + book.accrued
    solved = solve_zspread(book.t, book.cf, book.df, dirty, m, s.solver)
    if not solved.converged.all():
        raise ValueError("the quote could not be converted to a z-spread")
    yield_out = solve_yield(book.t, book.cf, dirty, m, s.solver).x * PERCENT
    return solved.x * BP, clean, yield_out
