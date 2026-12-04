from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from valuation import backtest, crisis
from valuation.api import schemas
from valuation.config import Settings, config_hash


def test_rolling_coverage_is_nan_until_a_full_window() -> None:
    hits = np.array([1, 0, 1, 1, 0, 1], dtype=bool)
    out = crisis.rolling_coverage(hits, 3)
    assert np.isnan(out[:2]).all()
    np.testing.assert_allclose(out[2:], [2 / 3, 2 / 3, 2 / 3, 2 / 3])
    assert np.isnan(crisis.rolling_coverage(hits, 10)).all()


def test_trades_to_recover_counts_from_the_shock() -> None:
    rolling = np.array([0.9, 0.9, 0.9, 0.7, 0.8, 0.88, 0.9, 0.9])
    assert crisis.trades_to_recover(rolling, 2, 0.88) == 3
    assert crisis.trades_to_recover(np.array([0.9, 0.9, 0.95]), 1, 0.88) is None
    assert crisis.trades_to_recover(np.array([0.9, 0.5, 0.6, 0.7]), 1, 0.88) is None


def test_replay_matches_the_schema_and_reports_both_minima(
    walk: backtest.Predictions, cfg: Settings
) -> None:
    artifact = crisis.replay(walk, cfg, config_hash(cfg))
    assert artifact is not None
    replay = schemas.CrisisReplay.model_validate(artifact)
    assert replay.shock_date == cfg.scenarios.ilfs.start_date
    assert replay.window_trades == cfg.crisis.window_trades
    assert replay.target == pytest.approx(1 - cfg.conformal.alpha)
    series_min = min(
        p.split_coverage
        for p in replay.series
        if p.split_coverage is not None and p.date >= replay.shock_date
    )
    assert replay.summary.split_min_coverage <= series_min + 1e-12
    # The acceptance criterion of M7; if it ever fails it is reported, never tuned away.
    assert replay.summary.split_min_coverage < replay.summary.tracker_min_coverage
    assert replay.summary.recovery_trades_predicted >= 0
    json.dumps(artifact)


def test_replay_returns_none_when_the_backtest_never_reaches_the_shock(
    walk: backtest.Predictions, cfg: Settings
) -> None:
    late = cfg.model_copy(
        update={
            "scenarios": cfg.scenarios.model_copy(
                update={
                    "ilfs": cfg.scenarios.ilfs.model_copy(
                        update={"start_date": pd.Timestamp("2030-01-01").date()}
                    )
                }
            )
        }
    )
    assert crisis.replay(walk, late, "0" * 12) is None


def test_calibration_artifact_matches_the_schema(walk: backtest.Predictions, cfg: Settings) -> None:
    ev = backtest.evaluate(walk, cfg)
    artifact = backtest.calibration_artifact(ev, cfg, config_hash(cfg), "2019-12-31")
    summary = schemas.CalibrationSummary.model_validate(artifact)
    assert summary.alpha == cfg.conformal.alpha
    assert {s.method for s in summary.scores} == {"model", "B0", "B1", "B2"}
    assert summary.overall.n == ev.overall.n
    assert len(summary.reliability) == len(cfg.eval.alphas)
    text = backtest.benchmarks_markdown(ev, crisis.replay(walk, cfg, config_hash(cfg)), walk)
    assert "Crisis replay" in text and "Diebold" in text
