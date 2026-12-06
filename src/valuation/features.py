"""Point-in-time features, anchor and target (CLAUDE.md §3.7).

Every quantity a row uses is read from eligible daily rows dated strictly before the row's date.
The anchor carries the bond's last spread forward by the move of a sector x rating index; the
model predicts the residual to it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from valuation.calendar import Calendar
from valuation.config import RATING_SCALE, SECTORS, Settings
from valuation.pricing import cashflow_arrays, d_dirty_dy, dirty_from_yield
from valuation.schedule import BondTerms, CashFlow, build_schedule

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

FEATURES = (
    "delta_days",
    "log_delta_days",
    "rating_notch",
    "sector",
    "resid_maturity",
    "mod_duration",
    "coupon",
    "has_anchor",
    "index_move",
    "notional_bucket",
    "rating_action",
    "issuer_effect",
)
MONOTONE_FEATURE = "rating_notch"
STEPS = ("same_isin", "same_issuer", "similar_issuer", "matrix")
UNKNOWN = -1
DAYS_PER_YEAR = 365


def rating_bucket_codes(s: Settings) -> dict[str, int]:
    return {
        rating: code
        for code, names in enumerate(s.conformal.rating_buckets.values())
        for rating in names
    }


def grade_codes(s: Settings) -> dict[str, int]:
    """Letter grade (notches merged) of each rating on the scale; D has none."""
    index = {grade: code for code, grade in enumerate(s.waterfall.grades)}
    return {r: index[r.rstrip("+-")] for r in RATING_SCALE if r.rstrip("+-") in index}


def positions(grid: NDArray[np.datetime64], dates: pd.Series) -> IntArray:
    """Index of each date on the working-day grid (the next grid day for an off-grid date)."""
    return np.searchsorted(grid, dates.to_numpy("datetime64[D]")).astype(np.int64)


def window_sum(
    key: IntArray,
    pos: IntArray,
    value: FloatArray,
    q_key: IntArray,
    q_pos: IntArray,
    window: int | None,
) -> tuple[FloatArray, IntArray]:
    """Sum and count of `value` over rows with the query's key and pos in [q_pos - window, q_pos).

    `window` None means the whole history before the query. Positions must be non-negative.
    Sums are running totals that restart at each key and add in a fixed (key, pos, value) order,
    so no other key's rows, and no input row order, can change a result even in the last bit.
    """
    keep = np.isin(key, q_key)
    if not keep.any():
        return np.zeros(len(q_key)), np.zeros(len(q_key), dtype=np.int64)
    key, pos, value = key[keep], pos[keep], value[keep]
    span = int(max(pos.max(initial=0), q_pos.max(initial=0))) + 2
    flat = key * span + pos
    order = np.lexsort((value, flat))
    flat, value = flat[order], value[order]
    running = pd.Series(value).groupby(flat // span).cumsum().to_numpy()
    first = 0 if window is None else np.maximum(q_pos - window, 0)
    lo = np.searchsorted(flat, q_key * span + first, side="left")
    hi = np.searchsorted(flat, q_key * span + q_pos, side="left")
    top = np.where(hi > lo, running[np.maximum(hi - 1, 0)], 0.0)
    own_before = (lo > 0) & (flat[np.maximum(lo - 1, 0)] // span == q_key)
    base = np.where(own_before & (hi > lo), running[np.maximum(lo - 1, 0)], 0.0)
    return top - base, (hi - lo).astype(np.int64)


def median_table(
    key: IntArray, pos: IntArray, value: FloatArray, n_days: int, n_keys: int, window: int
) -> FloatArray:
    """Trailing-window median per key and grid day; gaps carry the last value forward.

    Row p holds the median of `value` over rows with pos in [p - window, p).
    """
    keep = key >= 0
    key, pos, value = key[keep], pos[keep], value[keep]
    order = np.argsort(pos, kind="stable")
    key, pos, value = key[order], pos[order], value[order]
    table = np.full((n_days, n_keys), np.nan)
    for day in range(n_days):
        lo = np.searchsorted(pos, max(day - window, 0), side="left")
        hi = np.searchsorted(pos, day, side="left")
        if hi > lo:
            medians = pd.Series(value[lo:hi]).groupby(key[lo:hi]).median()
            table[day, medians.index.to_numpy()] = medians.to_numpy()
    filled: FloatArray = pd.DataFrame(table).ffill().to_numpy()
    return filled


def lookup(table: FloatArray, pos: IntArray, key: IntArray) -> FloatArray:
    out = np.full(len(pos), np.nan)
    ok = (key >= 0) & (pos < table.shape[0])
    out[ok] = table[pos[ok], key[ok]]
    return out


@dataclass(frozen=True)
class Universe:
    """Static bond facts, schedules and the working-day grid."""

    bonds: pd.DataFrame
    grid: NDArray[np.datetime64]
    schedules: dict[str, list[CashFlow]]
    isin_code: dict[str, int]
    issuer_code: dict[str, int]


def make_universe(bonds: pd.DataFrame, cal: Calendar, grid_days: Sequence[date]) -> Universe:
    book = bonds.set_index("isin", drop=False)
    schedules = {
        str(isin): build_schedule(
            BondTerms(
                row["issue_date"].date(),
                row["maturity_date"].date(),
                Decimal(row["coupon_rate"]),
                int(row["coupon_freq"]),
            ),
            cal,
        )
        for isin, row in book.iterrows()
    }
    return Universe(
        bonds=book,
        grid=np.array(grid_days, dtype="datetime64[D]"),
        schedules=schedules,
        isin_code={isin: k for k, isin in enumerate(book.index)},
        issuer_code={i: k for k, i in enumerate(sorted(book["issuer_id"].unique()))},
    )


def attributes(frame: pd.DataFrame, uni: Universe, s: Settings) -> pd.DataFrame:
    """Static facts of each (isin, date) row: grid position, codes, buckets, maturity."""
    book = uni.bonds.loc[frame["isin"]]
    when = frame["date"].to_numpy("datetime64[D]")
    years = (book["maturity_date"].to_numpy("datetime64[D]") - when).astype(float) / DAYS_PER_YEAR
    n_buckets = len(s.conformal.rating_buckets)
    bucket = frame["rating"].map(rating_bucket_codes(s)).fillna(UNKNOWN).to_numpy(np.int64)
    sector = book["sector"].map(SECTORS.index).to_numpy(np.int64)
    notch = frame["rating"].map({r: float(k) for k, r in enumerate(RATING_SCALE)})
    return pd.DataFrame(
        {
            "pos": positions(uni.grid, frame["date"]),
            "isin_code": frame["isin"].map(uni.isin_code).to_numpy(np.int64),
            "issuer_code": book["issuer_id"].map(uni.issuer_code).to_numpy(np.int64),
            "sector": sector,
            "bucket": bucket,
            "cell": np.where(bucket >= 0, sector * n_buckets + bucket, UNKNOWN),
            "grade": frame["rating"].map(grade_codes(s)).fillna(UNKNOWN).to_numpy(np.int64),
            "tenor": np.searchsorted(s.waterfall.maturity_buckets, years, side="right"),
            "resid_days": years * DAYS_PER_YEAR,
            "resid_maturity": years,
            "rating_notch": notch.to_numpy(np.float64),
            "coupon": book["coupon_rate"].astype(float).to_numpy(),
        },
        index=frame.index,
    )


@dataclass(frozen=True)
class History:
    """Eligible daily rows with their attributes, and the trailing medians built from them."""

    uni: Universe
    rows: pd.DataFrame
    events: pd.DataFrame
    cell_index: FloatArray
    bucket_index: FloatArray
    all_index: FloatArray


def build_history(
    daily: pd.DataFrame,
    rating_at: pd.Series,
    events: pd.DataFrame,
    uni: Universe,
    s: Settings,
) -> History:
    """`rating_at` is each daily row's rating published before its date; `events` are rating
    publications (issuer_id, published_date), the first of each issuer being the opening rating.
    """
    base = daily.reset_index(drop=True).assign(rating=rating_at.to_numpy())
    rows = pd.concat([base, attributes(base, uni, s)], axis=1)
    rows = rows.sort_values(["pos", "isin_code"], kind="stable").reset_index(drop=True)
    n_days = len(uni.grid)
    window = s.index.window_days
    n_cells = len(SECTORS) * len(s.conformal.rating_buckets)
    pos, spread = rows["pos"].to_numpy(), rows["s_bp"].to_numpy()
    zeros = np.zeros(len(rows), dtype=np.int64)
    changes = events.sort_values(["published_date", "issuer_id"], kind="stable")
    changes = changes[changes.groupby("issuer_id").cumcount() > 0]
    return History(
        uni=uni,
        rows=rows,
        events=changes.reset_index(drop=True),
        cell_index=median_table(rows["cell"].to_numpy(), pos, spread, n_days, n_cells, window),
        bucket_index=median_table(
            rows["bucket"].to_numpy(), pos, spread, n_days, len(s.conformal.rating_buckets), window
        ),
        all_index=median_table(zeros, pos, spread, n_days, 1, window),
    )


def _anchor(
    attrs: pd.DataFrame,
    pos_then: IntArray,
    has_anchor: NDArray[np.bool_],
    s_last: FloatArray,
    hist: History,
) -> tuple[FloatArray, FloatArray]:
    """Anchor and index move. The index falls back from (sector, rating) to rating to all bonds
    (PSEUDOCODE D-4); a level must exist on both dates to give a move."""
    n = len(attrs)
    keys = (attrs["cell"].to_numpy(), attrs["bucket"].to_numpy(), np.zeros(n, dtype=np.int64))
    tables = (hist.cell_index, hist.bucket_index, hist.all_index)
    pos = attrs["pos"].to_numpy()
    move = np.full(n, np.nan)
    level = np.full(n, np.nan)
    for table, key in zip(tables, keys, strict=True):
        now = lookup(table, pos, key)
        then = lookup(table, pos_then, key)
        both = has_anchor & np.isnan(move) & np.isfinite(now) & np.isfinite(then)
        move[both] = (now - then)[both]
        first = ~has_anchor & np.isnan(level) & np.isfinite(now)
        level[first] = now[first]
    move = np.where(has_anchor & np.isnan(move), 0.0, move)
    anchor = np.where(has_anchor, s_last + move, level)
    return anchor, np.where(has_anchor, move, np.nan)


def _modified_duration(
    uni: Universe, frame: pd.DataFrame, attrs: pd.DataFrame, m: int
) -> FloatArray:
    """Modified duration at the bond's own coupon as yield, from the date itself as settlement."""
    flows = [uni.schedules[i] for i in frame["isin"]]
    days = [d.date() for d in frame["date"]]
    t, cf = cashflow_arrays(flows, days, [False] * len(days))
    y = attrs["coupon"].to_numpy()
    dirty = dirty_from_yield(t, cf, y, m)
    slope = d_dirty_dy(t, cf, y, m)
    out = np.full(len(frame), np.nan)
    np.divide(-slope, dirty, out=out, where=dirty > 0)
    return out


def _evidence(
    attrs: pd.DataFrame, hist: History, s: Settings
) -> tuple[IntArray, IntArray, IntArray]:
    """Waterfall step (1-4), own eligible trades and the issuer's other trades, all from the
    previous `waterfall.same_isin_days` working days (PSEUDOCODE D-7, D-11)."""
    rows, window = hist.rows, s.waterfall.same_isin_days
    n_tenor = len(s.waterfall.maturity_buckets) + 1
    trades = rows["n_trades"].to_numpy(np.float64)
    q_pos = attrs["pos"].to_numpy()

    def count(key_rows: IntArray, key_query: IntArray) -> IntArray:
        total, _ = window_sum(key_rows, rows["pos"].to_numpy(), trades, key_query, q_pos, window)
        return total.astype(np.int64)

    own = count(rows["isin_code"].to_numpy(), attrs["isin_code"].to_numpy())
    issuer = count(rows["issuer_code"].to_numpy(), attrs["issuer_code"].to_numpy())
    same_issuer_tenor = count(
        rows["issuer_code"].to_numpy() * n_tenor + rows["tenor"].to_numpy(),
        attrs["issuer_code"].to_numpy() * n_tenor + attrs["tenor"].to_numpy(),
    )
    in_cell = np.where(
        attrs["cell"].to_numpy() >= 0,
        count(rows["cell"].to_numpy(), np.maximum(attrs["cell"].to_numpy(), 0)),
        0,
    )
    step = np.select([own > 0, same_issuer_tenor > 0, in_cell > 0], [1, 2, 3], default=4)
    return step.astype(np.int64), own, issuer - own


def _rating_action(
    attrs: pd.DataFrame, frame: pd.DataFrame, hist: History, s: Settings
) -> FloatArray:
    events = hist.events
    day = events["published_date"].to_numpy("datetime64[D]").astype(np.int64)
    key = np.asarray(events["issuer_id"].map(hist.uni.issuer_code), dtype=np.int64)
    _, count = window_sum(
        key, day, np.ones(len(events)), attrs["issuer_code"].to_numpy(np.int64),
        frame["date"].to_numpy("datetime64[D]").astype(np.int64), s.events.window_days,
    )  # fmt: skip
    return (count > 0).astype(np.float64)


def _issuer_effect(
    attrs: pd.DataFrame, residuals: pd.DataFrame, uni: Universe, s: Settings
) -> FloatArray:
    """Empirical-Bayes mean residual of the issuer's other bonds, dated before the row."""
    known = residuals[np.isfinite(residuals["y"])]
    pos = positions(uni.grid, known["date"])
    isin = known["isin"].map(uni.isin_code).to_numpy(np.int64)
    issuer = known["isin"].map(uni.bonds["issuer_id"]).map(uni.issuer_code).to_numpy(np.int64)
    y = known["y"].to_numpy(np.float64)
    q_pos = attrs["pos"].to_numpy()
    sum_issuer, n_issuer = window_sum(issuer, pos, y, attrs["issuer_code"].to_numpy(), q_pos, None)
    sum_own, n_own = window_sum(isin, pos, y, attrs["isin_code"].to_numpy(), q_pos, None)
    return (sum_issuer - sum_own) / ((n_issuer - n_own) + s.issuer.shrink_k)


def build_rows(
    targets: pd.DataFrame,
    last: pd.DataFrame,
    hist: History,
    s: Settings,
    residuals: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """One feature row per target (isin, date, rating[, s_next]); rows with no anchor level drop.

    `last` holds each target's latest earlier daily row (last_date, s_bp, notional), aligned
    with `targets`. `residuals` (isin, date, y) are the known past targets for the issuer
    effect; without it the rows' own targets are used, each seeing only earlier dates.
    """
    frame = targets.reset_index(drop=True)
    last = last.reset_index(drop=True)
    uni = hist.uni
    attrs = attributes(frame, uni, s)
    has_anchor = last["last_date"].notna().to_numpy()
    last_day = last["last_date"].where(last["last_date"].notna(), frame["date"])
    pos_then = positions(uni.grid, last_day)
    s_last = last["s_bp"].to_numpy(np.float64)
    anchor, move = _anchor(attrs, pos_then, has_anchor, s_last, hist)
    delta = np.where(has_anchor, attrs["pos"].to_numpy() - pos_then, np.nan).astype(np.float64)
    edges = s.features.notional_edges_cr
    notional = last["notional"].to_numpy(np.float64)
    step, own, issuer = _evidence(attrs, hist, s)
    out = pd.DataFrame(
        {
            "isin": frame["isin"],
            "date": frame["date"],
            "issuer_id": frame["isin"].map(uni.bonds["issuer_id"]),
            "rating": frame["rating"],
            "anchor": anchor,
            "y": (frame["s_next"].to_numpy(np.float64) - anchor)
            if "s_next" in frame
            else np.full(len(frame), np.nan),
            "step": step,
            "own_trades": own,
            "issuer_trades": issuer,
            "last_date": last["last_date"],
            "delta_days": delta,
            "log_delta_days": np.log1p(delta),
            "rating_notch": attrs["rating_notch"],
            "sector": attrs["sector"],
            "resid_maturity": attrs["resid_maturity"],
            "mod_duration": _modified_duration(uni, frame, attrs, s.pricing.compounding_per_year),
            "coupon": attrs["coupon"],
            "has_anchor": has_anchor.astype(np.float64),
            "index_move": move,
            "notional_bucket": np.where(has_anchor, np.searchsorted(edges, notional), np.nan),
            "rating_action": _rating_action(attrs, frame, hist, s),
        }
    )
    source = out if residuals is None else residuals
    out["issuer_effect"] = _issuer_effect(attrs, source, uni, s)
    usable: pd.DataFrame = out[np.isfinite(out["anchor"])]
    return usable.reset_index(drop=True)
