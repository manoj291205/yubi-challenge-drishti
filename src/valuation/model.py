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

from valuation.config import Settings
from valuation.features import FEATURES, MONOTONE_FEATURE

FloatArray = NDArray[np.float64]

CATEGORICAL = "sector"
TOP_CONTRIBUTIONS = 3


@dataclass(frozen=True)
class Models:
    boosters: tuple[lgb.Booster, ...]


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
        "monotone_constraints": [1 if name == MONOTONE_FEATURE else 0 for name in FEATURES],
        "monotone_constraints_method": "intermediate",
        "verbosity": -1,
    }


def fit(frame: pd.DataFrame, s: Settings, seed: int) -> Models:
    """Fit one booster per configured quantile on the residual target `y`."""
    if frame.empty:
        raise ValueError("cannot fit the spread model on zero rows")
    matrix = design_matrix(frame)
    target = frame["y"].to_numpy(np.float64)
    boosters = []
    for alpha in s.model.quantiles:
        data = lgb.Dataset(matrix, target, categorical_feature=[CATEGORICAL], free_raw_data=False)
        boosters.append(
            lgb.train(_params(alpha, s, seed), data, num_boost_round=s.model.lgbm.num_boost_round)
        )
    return Models(tuple(boosters))


def predict(models: Models, frame: pd.DataFrame) -> Prediction:
    matrix = design_matrix(frame)
    raw = np.stack([b.predict(matrix) for b in models.boosters], axis=1)
    ordered = np.sort(raw, axis=1)
    crossing = float(np.mean(np.any(np.diff(raw, axis=1) < 0, axis=1))) if len(raw) else 0.0
    anchor = frame["anchor"].to_numpy(np.float64)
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
