"""Crisis replay (CLAUDE.md §3.13): rolling coverage of the static split-conformal band against
the online tracker around the shock, with observed and predicted recovery in trades.

The replay reads the walk-forward predictions, which record both bands for every row, so nothing
is refitted and the two methods see exactly the same trades. If the split band does no worse than
the tracker the numbers say so; the generator is never tuned to change that.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from valuation.backtest import Predictions
from valuation.config import Settings

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
TAIL_PERCENTILE = 95.0


def rolling_coverage(hits: BoolArray, window: int) -> FloatArray:
    """Mean of the last `window` hits; NaN until a full window exists."""
    total = np.concatenate([[0.0], np.cumsum(hits, dtype=np.float64)])
    out = np.full(len(hits), np.nan)
    if len(hits) >= window:
        out[window - 1 :] = (total[window:] - total[:-window]) / window
    return out


def _rolling_mean(values: FloatArray, window: int) -> FloatArray:
    total = np.concatenate([[0.0], np.cumsum(np.nan_to_num(values))])
    out = np.full(len(values), np.nan)
    if len(values) >= window:
        out[window - 1 :] = (total[window:] - total[:-window]) / window
    return out


def trades_to_recover(rolling: FloatArray, shock: int, floor: float) -> int | None:
    """Trades after the shock until rolling coverage is back at `floor`, counted from the first
    window that fell below it. None if it never fell below, or never came back."""
    after = rolling[shock:]
    below = np.flatnonzero(after < floor)
    if len(below) == 0:
        return None
    back = np.flatnonzero(after[below[0] :] >= floor)
    return int(below[0] + back[0]) if len(back) else None


def replay(preds: Predictions, s: Settings, config_hash: str) -> dict[str, Any] | None:
    """The CrisisReplay artifact, or None when the backtest does not span the shock."""
    alpha, window = s.conformal.alpha, s.crisis.window_trades
    target = 1 - alpha
    frame, band = preds.frame, preds.bands[alpha]
    y = frame["y_true"].to_numpy(np.float64)
    columns = {name: band[name].to_numpy(np.float64) for name in band.columns}
    usable = np.isfinite(columns["split_lo"]) & np.isfinite(columns["track_lo"])
    rows = frame[usable].reset_index(drop=True)
    y = y[usable]
    split_lo, split_hi = columns["split_lo"][usable], columns["split_hi"][usable]
    track_lo, track_hi = columns["track_lo"][usable], columns["track_hi"][usable]
    shock_date = pd.Timestamp(s.scenarios.ilfs.start_date)
    after = np.flatnonzero((rows["date"] >= shock_date).to_numpy())
    if len(after) < window or after[0] == 0:
        return None
    shock = int(after[0])
    split_roll = rolling_coverage((y >= split_lo) & (y <= split_hi), window)
    track_roll = rolling_coverage((y >= track_lo) & (y <= track_hi), window)
    floor = target - s.crisis.recovery_tol
    first = slice(shock, shock + window)
    before = slice(max(shock - window, 0), shock)
    needed = float(np.percentile(np.abs(rows["score"].to_numpy()[first]), TAIL_PERCENTILE))
    at_shock = float(np.nanmean(rows["trk_q"].to_numpy()[before]))
    delta_q = needed - at_shock
    eta = float(np.nanmean(rows["eta"].to_numpy()[first]))
    # One miss moves one cell's quantile by eta (1 - alpha/2). A trade lands in a given cell with
    # probability `share`, the chance two random trades of the window share a cell, so the same
    # adaptation takes 1 / share times as many pooled trades.
    cells = rows["cell"].to_numpy()[first]
    share = float(np.sum((np.unique(cells, return_counts=True)[1] / len(cells)) ** 2))
    predicted = max(delta_q, 0.0) / (eta * (1 - alpha / 2)) / share if eta > 0 else 0.0
    adapted = _rolling_mean(rows["trk_q"].to_numpy(np.float64), window)
    reached = np.flatnonzero(adapted[shock:] >= needed)
    adaptation = int(reached[0]) + 1 if len(reached) and delta_q > 0 else None
    series: list[dict[str, Any]] = []
    dates = rows["date"].dt.date.to_numpy()
    for day in sorted(set(dates)):
        chosen = np.flatnonzero(dates == day)
        last = int(chosen[-1])
        series.append(
            {
                "date": day.isoformat(),
                "split_coverage": _nan_none(split_roll[last]),
                "tracker_coverage": _nan_none(track_roll[last]),
                "split_width_bp": float(np.mean((split_hi - split_lo)[chosen])),
                "tracker_width_bp": float(np.mean((track_hi - track_lo)[chosen])),
            }
        )
    return {
        "meta": {"config_hash": config_hash, "as_of": rows["date"].max().date().isoformat()},
        "target": target,
        "window_trades": window,
        "shock_date": shock_date.date().isoformat(),
        "series": series,
        "summary": {
            "split_min_coverage": float(np.nanmin(split_roll[shock:])),
            "tracker_min_coverage": float(np.nanmin(track_roll[shock:])),
            "recovery_trades_observed": adaptation,
            "recovery_trades_predicted": predicted,
            "recovery_trades_split_observed": trades_to_recover(split_roll, shock, floor),
        },
    }


def _nan_none(value: float) -> float | None:
    return None if np.isnan(value) else float(value)
