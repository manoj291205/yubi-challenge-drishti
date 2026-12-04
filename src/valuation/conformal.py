"""Fixed-band conformalised quantile regression with Mondrian cells and a quantile tracker
(CLAUDE.md §3.10).

Calibration scores are kept per tail, E_lo = q10 - y and E_hi = y - q90. Each tail gets alpha / 2.
Cells are rating bucket x staleness bucket; a thin cell is pooled with neighbouring staleness
buckets of the same rating, then with its whole rating bucket, then with every bond. Changing
alpha only re-reads the sorted scores, so it needs no refit.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

PoolKey = tuple[int, int, int]  # (rating bucket, first staleness bucket, last staleness bucket)
ALL_KEY: PoolKey = (-1, -1, -1)
UNKNOWN = -1


@dataclass(frozen=True)
class Pool:
    """Sorted calibration scores of a union of cells."""

    e_lo: FloatArray
    e_hi: FloatArray
    max_abs: float

    @property
    def n(self) -> int:
        return len(self.e_lo)


@dataclass(frozen=True)
class Scores:
    pools: Mapping[PoolKey, Pool]
    n_rating: int
    n_stale: int


def staleness_bucket(delta_days: FloatArray, edges: Sequence[int]) -> IntArray:
    """Bucket of each staleness in working days; a bond with no earlier trade is the stalest."""
    if (delta_days < 0).any():
        raise ValueError("staleness cannot be negative")
    bucket = np.searchsorted(np.asarray(edges, dtype=np.float64), delta_days, side="right") - 1
    return np.where(np.isfinite(delta_days), bucket, len(edges) - 1).astype(np.int64)


def _pool(e_lo: FloatArray, e_hi: FloatArray) -> Pool:
    both = np.concatenate([np.abs(e_lo), np.abs(e_hi)])
    return Pool(np.sort(e_lo), np.sort(e_hi), float(both.max()) if both.size else 0.0)


def calibrate(
    low: FloatArray,
    high: FloatArray,
    y: FloatArray,
    rating: IntArray,
    stale: IntArray,
    n_rating: int,
    n_stale: int,
) -> Scores:
    """Scores of calibration rows in every cell union that `resolve` can ask for."""
    e_lo, e_hi = low - y, y - high
    pools: dict[PoolKey, Pool] = {ALL_KEY: _pool(e_lo, e_hi)}
    for r in range(n_rating):
        in_rating = rating == r
        for first in range(n_stale):
            for last in range(first, n_stale):
                chosen = in_rating & (stale >= first) & (stale <= last)
                pools[(r, first, last)] = _pool(e_lo[chosen], e_hi[chosen])
    return Scores(pools, n_rating, n_stale)


def resolve(scores: Scores, rating: int, stale: int, min_cell: int) -> PoolKey:
    """The cell itself if it has `min_cell` scores, else the nearest union that does."""
    if rating >= 0:
        seen: PoolKey | None = None
        for radius in range(scores.n_stale):
            key = (rating, max(stale - radius, 0), min(stale + radius, scores.n_stale - 1))
            if key != seen and scores.pools[key].n >= min_cell:
                return key
            seen = key
    return ALL_KEY


def quantile(sorted_scores: FloatArray, alpha: float) -> float | None:
    """The k-th smallest score, k = ceil((n + 1)(1 - alpha / 2)); None when k exceeds n."""
    n = len(sorted_scores)
    k = math.ceil((n + 1) * (1 - Fraction(str(alpha)) / 2))
    return None if k > n else float(sorted_scores[k - 1])


@dataclass(frozen=True)
class CellTable:
    """Conformal quantiles of every (rating bucket, staleness bucket) cell at one alpha.

    The last row is for bonds with no rating bucket. NaN quantiles mean insufficient evidence.
    """

    alpha: float
    q_lo: FloatArray
    q_hi: FloatArray
    n: IntArray
    keys: tuple[tuple[PoolKey, ...], ...]

    def rows(self, rating: IntArray, stale: IntArray) -> tuple[IntArray, IntArray]:
        last = self.q_lo.shape[0] - 1
        return np.where(rating >= 0, rating, last).astype(np.int64), stale

    def lookup(self, rating: IntArray, stale: IntArray) -> tuple[FloatArray, FloatArray, IntArray]:
        r, s = self.rows(rating, stale)
        return self.q_lo[r, s], self.q_hi[r, s], self.n[r, s]

    def key(self, rating: int, stale: int) -> PoolKey:
        return self.keys[rating if rating >= 0 else len(self.keys) - 1][stale]


def cell_table(scores: Scores, alpha: float, min_cell: int) -> CellTable:
    shape = (scores.n_rating + 1, scores.n_stale)
    q_lo, q_hi = np.full(shape, np.nan), np.full(shape, np.nan)
    n = np.zeros(shape, dtype=np.int64)
    keys: list[tuple[PoolKey, ...]] = []
    for r in range(scores.n_rating + 1):
        row: list[PoolKey] = []
        for s in range(scores.n_stale):
            key = resolve(scores, r if r < scores.n_rating else UNKNOWN, s, min_cell)
            pool = scores.pools[key]
            lo, hi = quantile(pool.e_lo, alpha), quantile(pool.e_hi, alpha)
            n[r, s] = pool.n
            if lo is not None and hi is not None:
                q_lo[r, s], q_hi[r, s] = lo, hi
            row.append(key)
        keys.append(tuple(row))
    return CellTable(alpha, q_lo, q_hi, n, tuple(keys))


def nested_tables(scores: Scores, alphas: Sequence[float], min_cell: int) -> dict[float, CellTable]:
    """Tables for several alphas with each tail's quantile non-decreasing as alpha falls, so a
    narrower alpha always gives a band that contains the wider-alpha band (PSEUDOCODE D-6)."""
    tables: dict[float, CellTable] = {}
    previous: CellTable | None = None
    for alpha in sorted(set(alphas), reverse=True):
        table = cell_table(scores, alpha, min_cell)
        if previous is not None:
            table = CellTable(
                alpha,
                _widen(table.q_lo, previous.q_lo),
                _widen(table.q_hi, previous.q_hi),
                table.n,
                table.keys,
            )
        tables[alpha] = previous = table
    return tables


def _widen(current: FloatArray, wider_alpha: FloatArray) -> FloatArray:
    both = np.isfinite(current) & np.isfinite(wider_alpha)
    return np.where(both, np.maximum(current, wider_alpha), current)


def interval(
    low: FloatArray, median: FloatArray, high: FloatArray, q_lo: FloatArray, q_hi: FloatArray
) -> tuple[FloatArray, FloatArray]:
    """[q10 - Q_lo, q90 + Q_hi], clamped to contain the median; clamping only widens."""
    return np.minimum(low - q_lo, median), np.maximum(high + q_hi, median)


@dataclass(frozen=True)
class Tracker:
    """One online quantile per cell union and tail: q <- q + eta (err - alpha / 2).

    Starts at the conformal quantile. The sum of updates telescopes, so the long-run miss rate
    of each tail is within (B + eta) / (eta T) of alpha / 2 for any sequence of outcomes.
    """

    alpha: float
    q: Mapping[PoolKey, tuple[float, float]]
    eta: Mapping[PoolKey, float]
    base: Mapping[PoolKey, tuple[float, float]]

    @staticmethod
    def start(scores: Scores, table: CellTable, eta_factor: float) -> Tracker:
        q: dict[PoolKey, tuple[float, float]] = {}
        for r, row in enumerate(table.keys):
            for s, key in enumerate(row):
                if np.isfinite(table.q_lo[r, s]):
                    q[key] = (float(table.q_lo[r, s]), float(table.q_hi[r, s]))
        eta = {key: eta_factor * scores.pools[key].max_abs for key in q}
        return Tracker(table.alpha, q, eta, q)

    def carried(self, prior: Tracker) -> Tracker:
        """Start from this tracker's conformal quantiles plus the correction the prior tracker had
        learned on each pool (its quantile minus its own conformal starting point), so an
        adaptation made before a refit is not thrown away."""
        q = {
            key: (
                lo + prior.q[key][0] - prior.base[key][0],
                hi + prior.q[key][1] - prior.base[key][1],
            )
            if key in prior.q
            else (lo, hi)
            for key, (lo, hi) in self.q.items()
        }
        return Tracker(self.alpha, q, self.eta, self.base)

    def update(self, key: PoolKey, low: float, high: float, y: float) -> Tracker:
        if key not in self.q:
            return self
        q_lo, q_hi = self.q[key]
        step = self.eta[key]
        half = self.alpha / 2
        q_lo += step * (float(y < low - q_lo) - half)
        q_hi += step * (float(y > high + q_hi) - half)
        return Tracker(self.alpha, {**self.q, key: (q_lo, q_hi)}, self.eta, self.base)


def replay(
    tracker: Tracker,
    keys: Sequence[PoolKey],
    low: FloatArray,
    high: FloatArray,
    y: FloatArray,
) -> tuple[FloatArray, FloatArray, Tracker]:
    """Run the tracker over rows in trade-time order. Returns the quantiles in force before
    each row (the ones that row's band would have used) and the final state."""
    q_lo = np.full(len(keys), np.nan)
    q_hi = np.full(len(keys), np.nan)
    for i, key in enumerate(keys):
        if key in tracker.q:
            q_lo[i], q_hi[i] = tracker.q[key]
        tracker = tracker.update(key, float(low[i]), float(high[i]), float(y[i]))
    return q_lo, q_hi, tracker
