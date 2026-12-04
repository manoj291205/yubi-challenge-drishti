"""Quantile spread model (CLAUDE.md §3.9): LightGBM residual-to-anchor quantiles.

One booster per quantile. The three raw predictions are sorted per row, so a crossing never
reaches the caller; the share of rows that needed sorting is reported.
"""

from __future__ import annotations

from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import pandas as pd
from numpy.typing import NDArray

from valuation.config import RATING_SCALE, Settings
from valuation.features import FEATURES, MONOTONE_FEATURE

FloatArray = NDArray[np.float64]

CATEGORICAL = "sector"
TOP_CONTRIBUTIONS = 3


@dataclass(frozen=True)
class Models:
    """`move_weight` is the share of the index move the anchor carries (1 = all of it)."""

    boosters: tuple[lgb.Booster, ...]
    move_weight: float = 1.0


@dataclass(frozen=True)
class Prediction:
    """Spread quantiles in bp (anchor + residual), sorted per row."""

    low: FloatArray
    median: FloatArray
    high: FloatArray
    crossing_rate: float


def design_matrix(frame: pd.DataFrame) -> pd.DataFrame:
    matrix = frame[list(FEATURES)].astype(np.float64)
    matrix[CATEGORICAL] = matrix[CATEGORICAL].astype(np.int64)
    return matrix


def _params(alpha: float, s: Settings, seed: int) -> dict[str, object]:
    return {
        **s.model.lgbm.model_dump(exclude={"num_boost_round"}),
        "objective": "quantile",
        "alpha": alpha,
        "deterministic": True,
        "force_col_wise": True,
        "seed": seed,
        "bagging_seed": seed,
        "feature_fraction_seed": seed,
        "num_threads": s.model.num_threads,
        "verbosity": -1,
    }


def _move(frame: pd.DataFrame) -> FloatArray:
    """Index move of each row; zero for a bond with no earlier trade."""
    return np.where(frame["has_anchor"].to_numpy() == 1, frame["index_move"].to_numpy(), 0.0)


def fitted_move_weight(frame: pd.DataFrame) -> float:
    """Least-squares share of the index move that carries to the bond's next spread, from the
    training rows only: the slope of (s_next - s_last) on the move, clipped to [0, 1]. A thin
    index measures composition as well as market moves, so the share is usually below one."""
    move = _move(frame)
    change = frame["y"].to_numpy(np.float64) + move
    energy = float(move @ move)
    return float(np.clip(move @ change / energy, 0.0, 1.0)) if energy > 0 else 1.0


def _anchor(frame: pd.DataFrame, weight: float) -> FloatArray:
    anchor: FloatArray = frame["anchor"].to_numpy(np.float64) - (1 - weight) * _move(frame)
    return anchor


def fit(frame: pd.DataFrame, s: Settings, seed: int) -> Models:
    """Fit one booster per configured quantile on the residual to the anchor."""
    if frame.empty:
        raise ValueError("cannot fit the spread model on zero rows")
    weight = fitted_move_weight(frame) if s.model.learn_move_weight else 1.0
    matrix = design_matrix(frame)
    target = frame["y"].to_numpy(np.float64) + (1 - weight) * _move(frame)
    boosters = []
    for alpha in s.model.quantiles:
        data = lgb.Dataset(matrix, target, categorical_feature=[CATEGORICAL], free_raw_data=False)
        boosters.append(
            lgb.train(_params(alpha, s, seed), data, num_boost_round=s.model.lgbm.num_boost_round)
        )
    return Models(tuple(boosters), weight)


def _raw(models: Models, matrix: pd.DataFrame) -> FloatArray:
    return np.stack([b.predict(matrix) for b in models.boosters], axis=1)


def _monotone_in_notch(models: Models, frame: pd.DataFrame) -> FloatArray:
    """Residual quantiles made non-decreasing in rating notch by a running maximum over notches.

    LightGBM cannot constrain the quantile objective, so each row is predicted at every notch
    with its other features fixed; the value at notch n is the largest raw prediction at
    notches up to n. Rows without a rating keep their raw prediction.
    """
    matrix = design_matrix(frame)
    raw = _raw(models, matrix)
    notch = matrix[MONOTONE_FEATURE].to_numpy()
    known = np.isfinite(notch)
    if not known.any():
        return raw
    own = notch[known].astype(np.int64)
    rows = matrix[known]
    stacked = pd.concat(
        [rows.assign(**{MONOTONE_FEATURE: float(k)}) for k in range(len(RATING_SCALE))],
        ignore_index=True,
    )
    swept = _raw(models, stacked).reshape(len(RATING_SCALE), len(rows), len(models.boosters))
    raw[known] = np.maximum.accumulate(swept, axis=0)[own, np.arange(len(own))]
    return raw


def predict(models: Models, frame: pd.DataFrame) -> Prediction:
    raw = _monotone_in_notch(models, frame)
    ordered = np.sort(raw, axis=1)
    crossing = float(np.mean(np.any(np.diff(raw, axis=1) < 0, axis=1))) if len(raw) else 0.0
    anchor = _anchor(frame, models.move_weight)
    return Prediction(
        low=anchor + ordered[:, 0],
        median=anchor + ordered[:, 1],
        high=anchor + ordered[:, 2],
        crossing_rate=crossing,
    )


def contributions(models: Models, row: pd.DataFrame) -> list[tuple[str, float]]:
    """The largest per-feature contributions to the median residual, in bp, for one row."""
    median = models.boosters[len(models.boosters) // 2]
    values = median.predict(design_matrix(row), pred_contrib=True)[0][:-1]
    order = np.argsort(-np.abs(values), kind="stable")[:TOP_CONTRIBUTIONS]
    return [(FEATURES[k], float(values[k])) for k in order]


def model_text(models: Models) -> str:
    return "\n".join(b.model_to_string() for b in models.boosters)
