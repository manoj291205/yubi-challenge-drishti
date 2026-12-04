"""Baselines the model must beat (CLAUDE.md §3.8): carry-forward, matrix roll, AMFI-style waterfall.

All three read only eligible daily rows dated before the row being valued.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from valuation.config import Settings
from valuation.features import (
    UNKNOWN,
    FloatArray,
    History,
    IntArray,
    attributes,
    lookup,
    median_table,
    positions,
    window_sum,
)

STEP_SAME_ISIN, STEP_SAME_ISSUER, STEP_SIMILAR_ISSUER, STEP_MATRIX = 1, 2, 3, 4


def matrix_key(grade: IntArray, tenor: IntArray, s: Settings) -> IntArray:
    """Column of the (letter grade, tenor bucket) matrix; unknown grades give -1."""
    n_tenor = len(s.waterfall.maturity_buckets) + 1
    return np.where(grade >= 0, grade * n_tenor + tenor, UNKNOWN).astype(np.int64)


def matrix_table(hist: History, s: Settings) -> FloatArray:
    """Median eligible daily spread per grade x tenor bucket over the trailing index window."""
    rows = hist.rows
    n_columns = len(s.waterfall.grades) * (len(s.waterfall.maturity_buckets) + 1)
    return median_table(
        matrix_key(rows["grade"].to_numpy(np.int64), rows["tenor"].to_numpy(np.int64), s),
        rows["pos"].to_numpy(np.int64),
        rows["s_bp"].to_numpy(np.float64),
        len(hist.uni.grid),
        n_columns,
        s.index.window_days,
    )


def _liquidity_class(hist: History, s: Settings) -> IntArray:
    """0 liquid, 1 semi-liquid, 2 illiquid, from the share of recent days the bond traded."""
    rows, w = hist.rows, s.waterfall
    key = rows["isin_code"].to_numpy(np.int64)
    pos = rows["pos"].to_numpy(np.int64)
    _, traded_days = window_sum(key, pos, np.ones(len(rows)), key, pos, w.liquidity_window_days)
    share = traded_days / w.liquidity_window_days
    return np.select([share >= w.liquid_share, share >= w.semi_share], [0, 1], default=2).astype(
        np.int64
    )


def outliers(hist: History, matrix: FloatArray, s: Settings) -> NDArray[np.bool_]:
    """AMFI-style filter: a print is an outlier when it sits further from its grade x tenor
    matrix median than the band for its liquidity class and residual maturity (OQ-17)."""
    rows, w = hist.rows, s.waterfall
    bands = np.array([w.outlier_bp[name] for name in ("liquid", "semi", "illiquid")])
    bucket = np.searchsorted(w.outlier_day_edges, rows["resid_days"].to_numpy(), side="right")
    band = bands[_liquidity_class(hist, s), bucket]
    key = matrix_key(rows["grade"].to_numpy(np.int64), rows["tenor"].to_numpy(np.int64), s)
    reference = lookup(matrix, rows["pos"].to_numpy(np.int64), key)
    gap = np.abs(rows["s_bp"].to_numpy() - reference)
    flagged: NDArray[np.bool_] = np.isfinite(gap) & (gap > band)
    return flagged


def windowed_medians(
    key: IntArray,
    pos: IntArray,
    value: FloatArray,
    q_key: IntArray,
    q_pos: IntArray,
    window: int,
) -> FloatArray:
    """Median of `value` per key over pos in [q_pos - window, q_pos), NaN where there is none."""
    order = np.argsort(pos, kind="stable")
    key, pos, value = key[order], pos[order], value[order]
    out = np.full(len(q_key), np.nan)
    for day in np.unique(q_pos):
        lo = np.searchsorted(pos, max(day - window, 0), side="left")
        hi = np.searchsorted(pos, day, side="left")
        if hi > lo:
            medians = pd.Series(value[lo:hi]).groupby(key[lo:hi]).median()
            chosen = np.flatnonzero(q_pos == day)
            out[chosen] = pd.Series(q_key[chosen]).map(medians).to_numpy()
    out[q_key < 0] = np.nan
    return out


def _latest_in_window(
    key: IntArray, pos: IntArray, value: FloatArray, q_key: IntArray, q_pos: IntArray, window: int
) -> FloatArray:
    """Value of the latest row with the query's key and pos in [q_pos - window, q_pos)."""
    if len(key) == 0:
        return np.full(len(q_key), np.nan)
    span = int(max(pos.max(initial=0), q_pos.max(initial=0))) + 2
    flat = key * span + pos
    order = np.argsort(flat, kind="stable")
    flat, value = flat[order], value[order]
    last = np.searchsorted(flat, q_key * span + q_pos, side="left") - 1
    found = (last >= 0) & (
        flat[np.maximum(last, 0)] >= q_key * span + np.maximum(q_pos - window, 0)
    )
    return np.where(found, value[np.maximum(last, 0)], np.nan)


def baselines(frame: pd.DataFrame, hist: History, matrix: FloatArray, s: Settings) -> pd.DataFrame:
    """B0, B1, B2 and the step B2 used, one row per feature row (same index as `frame`)."""
    uni, rows = hist.uni, hist.rows
    attrs = attributes(frame, uni, s)
    has_anchor = frame["has_anchor"].to_numpy() == 1
    pos = attrs["pos"].to_numpy(np.int64)
    pos_then = positions(
        uni.grid, frame["last_date"].where(frame["last_date"].notna(), frame["date"])
    )
    b0 = np.where(has_anchor, frame["anchor"] - frame["index_move"], frame["anchor"])
    key = matrix_key(attrs["grade"].to_numpy(np.int64), attrs["tenor"].to_numpy(np.int64), s)
    now, then = lookup(matrix, pos, key), lookup(matrix, pos_then, key)
    rolled = np.where(has_anchor, b0 + now - then, now)
    b1 = np.where(np.isfinite(rolled), rolled, b0)

    keep = ~outliers(hist, matrix, s)
    window = s.waterfall.same_isin_days
    n_tenor = len(s.waterfall.maturity_buckets) + 1
    r = rows[keep]
    r_pos, r_s = r["pos"].to_numpy(np.int64), r["s_bp"].to_numpy(np.float64)
    same_isin = _latest_in_window(
        r["isin_code"].to_numpy(np.int64),
        r_pos,
        r_s,
        attrs["isin_code"].to_numpy(np.int64),
        pos,
        window,
    )
    same_issuer = windowed_medians(
        r["issuer_code"].to_numpy(np.int64) * n_tenor + r["tenor"].to_numpy(np.int64),
        r_pos, r_s,
        attrs["issuer_code"].to_numpy(np.int64) * n_tenor + attrs["tenor"].to_numpy(np.int64),
        pos, window,
    )  # fmt: skip
    similar = windowed_medians(
        r["cell"].to_numpy(np.int64), r_pos, r_s, attrs["cell"].to_numpy(np.int64), pos, window
    )
    steps = [np.isfinite(same_isin), np.isfinite(same_issuer), np.isfinite(similar)]
    b2 = np.select(steps, [same_isin, same_issuer, similar], default=b1)
    step = np.select(
        steps, [STEP_SAME_ISIN, STEP_SAME_ISSUER, STEP_SIMILAR_ISSUER], default=STEP_MATRIX
    )
    return pd.DataFrame({"b0": b0, "b1": b1, "b2": b2, "b2_step": step}, index=frame.index)


def matrix_counts(hist: History, s: Settings) -> FloatArray:
    """Eligible trades behind each matrix median: same grid and window as `matrix_table`."""
    rows = hist.rows
    n_tenor = len(s.waterfall.maturity_buckets) + 1
    n_keys = len(s.waterfall.grades) * n_tenor
    key = matrix_key(rows["grade"].to_numpy(np.int64), rows["tenor"].to_numpy(np.int64), s)
    known = key >= 0
    n_days = len(hist.uni.grid)
    q_pos, q_key = np.meshgrid(np.arange(n_days), np.arange(n_keys))
    total, _ = window_sum(
        key[known],
        rows["pos"].to_numpy(np.int64)[known],
        rows["n_trades"].to_numpy(np.float64)[known],
        q_key.ravel().astype(np.int64),
        q_pos.ravel().astype(np.int64),
        s.index.window_days,
    )
    counts: FloatArray = total.reshape(n_keys, n_days).T
    return counts
