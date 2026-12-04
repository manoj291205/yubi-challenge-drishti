from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from hypothesis import HealthCheck, settings

from valuation import backtest, pipeline, state
from valuation.baselines import matrix_counts, matrix_table
from valuation.calendar import Calendar
from valuation.config import DEFAULT_CONFIG, Settings, load_settings
from valuation.curve import CurveFit
from valuation.features import FloatArray, History
from valuation.market.schema import MarketData, load_dir
from valuation.pipeline import build_features
from valuation.store import daily, eligible, fit_curves, trade_spreads

settings.register_profile("ci", max_examples=50, deadline=None, derandomize=True)
settings.register_profile(
    "deep", max_examples=1000, deadline=None, suppress_health_check=[HealthCheck.too_slow]
)
settings.load_profile("ci")


@pytest.fixture(scope="session")
def cfg() -> Settings:
    return load_settings(DEFAULT_CONFIG, {})


@pytest.fixture(scope="session")
def built_snapshot(tmp_path_factory: pytest.TempPathFactory, cfg: Settings) -> state.Snapshot:
    """The default pipeline run once per session; modules publish it with `state.set_current`."""
    before = state._current  # noqa: SLF001
    pipeline.run(cfg, tmp_path_factory.mktemp("artifacts"))
    snapshot = state.get()
    state._current = before  # noqa: SLF001
    return snapshot


@pytest.fixture(autouse=True)
def isolated_valuation_logger() -> Iterator[None]:
    """log.setup mutates the shared "valuation" logger; restore it after every test."""
    logger = logging.getLogger("valuation")
    saved = (list(logger.handlers), logger.level, logger.propagate)
    yield
    logger.handlers, logger.level, logger.propagate = saved


@dataclass(frozen=True)
class Panel:
    market: MarketData
    cal: Calendar
    daily: pd.DataFrame
    hist: History
    rows: pd.DataFrame
    base: pd.DataFrame
    curves: dict[date, CurveFit]
    matrix: FloatArray
    counts: FloatArray


@pytest.fixture(scope="session")
def panel(cfg: Settings) -> Panel:
    """The committed sample market taken through curves, spreads and feature rows once."""
    market = load_dir(Path("data/sample"), cfg.data)
    cal = market.calendar()
    curves = fit_curves(market, cal, cfg)
    priced = trade_spreads(market, curves, cal, cfg)
    spreads = daily(priced.spreads, eligible(priced.spreads, cal, cfg))
    hist, rows, base = build_features(market, cal, spreads, cfg)
    matrix = matrix_table(hist, cfg)
    counts = matrix_counts(hist, cfg)
    return Panel(market, cal, spreads, hist, rows, base, curves, matrix, counts)


@pytest.fixture(scope="session")
def walk(panel: Panel, cfg: Settings) -> backtest.Predictions:
    """The walk-forward backtest of the sample market, run once."""
    return backtest.walk_forward(panel.rows, panel.base, panel.hist.uni.grid, cfg)
