"""End-to-end run: load data, fit, backtest, write artifacts, then serve the API."""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import uvicorn

from valuation import engine, log, model
from valuation.baselines import baselines, matrix_counts, matrix_table
from valuation.calendar import Calendar
from valuation.config import Settings, config_hash, settings_from_env
from valuation.engine import Market
from valuation.features import History, build_history, build_rows, make_universe, positions
from valuation.market.generator import generate
from valuation.market.schema import MarketData, load_dir
from valuation.store import PitStore, daily, eligible, fit_curves, rating_events, trade_spreads

logger = logging.getLogger("valuation.pipeline")

ARTIFACTS_DIR = Path("artifacts")
GENERATED_DIR = Path("data/generated")


def write_manifest(settings: Settings, pipeline_seconds: float, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "config_hash": config_hash(settings),
        "seed": settings.seed,
        "as_of": date.today().isoformat(),
        "pipeline_seconds": round(pipeline_seconds, 3),
    }
    path = out_dir / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def load_market(settings: Settings) -> MarketData:
    """Read data.dir, or generate the synthetic market first when data.source is synthetic."""
    directory = settings.data.dir
    if settings.data.source == "synthetic":
        generate(settings, GENERATED_DIR)
        directory = GENERATED_DIR
    return load_dir(directory, settings.data)


def _stage(name: str, started: float, **fields: int | float) -> float:
    now = time.perf_counter()
    log.event(logger, "stage", logging.INFO, name=name, seconds=round(now - started, 3), **fields)
    return now


def build_features(
    market: MarketData, cal: Calendar, daily_spreads: pd.DataFrame, settings: Settings
) -> tuple[History, pd.DataFrame, pd.DataFrame]:
    """Feature rows for every eligible bond-day, valued with data from earlier dates only,
    and the three baselines for the same rows."""
    quoted = market.gsec_quotes["date"]
    uni = make_universe(
        market.bonds, cal, cal.working_days(quoted.min().date(), quoted.max().date())
    )
    store = PitStore(daily_spreads, market.ratings)
    queries = daily_spreads[["isin", "date"]]
    rating_at = store.rating_before(
        queries.assign(issuer_id=queries["isin"].map(uni.bonds["issuer_id"]))[["issuer_id", "date"]]
    )["rating"]
    history = build_history(daily_spreads, rating_at, rating_events(market.ratings), uni, settings)
    targets = queries.assign(rating=rating_at.to_numpy(), s_next=daily_spreads["s_bp"].to_numpy())
    rows = build_rows(targets, store.last_before(queries), history, settings)
    return history, rows, baselines(rows, history, matrix_table(history, settings), settings)


def _holdout_check(
    rows: pd.DataFrame, base: pd.DataFrame, market: Market, settings: Settings
) -> dict[str, float]:
    """Fit, calibrate and score the first backtest month once: a smoke check of the whole chain
    (model, conformal band, price map, tiers), not the walk-forward backtest."""
    grid = market.uni.grid
    when = positions(grid, rows["date"])
    start = int(np.searchsorted(grid, np.datetime64(settings.backtest.start)))
    embargo = settings.backtest.embargo_days
    cal_end = start - embargo
    cal_start = cal_end - settings.conformal.calibration_days
    first = pd.Timestamp(settings.backtest.start)
    in_test = (
        (rows["date"] >= first) & (rows["date"] < first + pd.offsets.MonthBegin(1))
    ).to_numpy()
    fitted = model.fit(rows[when < cal_start - embargo], settings, settings.seed)
    calibration = engine.calibrate(fitted, rows[(when >= cal_start) & (when < cal_end)], settings)
    test = rows[in_test]
    valued = engine.value_rows(test, calibration, market, settings, explain=False)
    actual = (test["y"] + test["anchor"]).to_numpy()
    median = np.array([v.spread_bp for v in valued])
    banded = [(v, a) for v, a in zip(valued, actual, strict=True) if v.band is not None]
    covered = [v.band.spread_bp[0] <= a <= v.band.spread_bp[1] for v, a in banded if v.band]
    result = {"model": float(np.mean(np.abs(actual - median)))}
    for name in ("b0", "b1", "b2"):
        result[name] = float(np.mean(np.abs(actual - base.loc[in_test, name].to_numpy())))
    result["coverage"] = float(np.mean(covered)) if covered else float("nan")
    widths = [v.band.spread_bp[1] - v.band.spread_bp[0] for v, _ in banded if v.band]
    result["mean_width_bp"] = float(np.mean(widths)) if widths else float("nan")
    return {key: round(value, 3) for key, value in result.items()} | {
        "train_rows": int((when < cal_start - embargo).sum()),
        "calibration_rows": int(((when >= cal_start) & (when < cal_end)).sum()),
        "test_rows": int(in_test.sum()),
        "auto": sum(v.tier == "auto" for v in valued),
        "review": sum(v.tier == "review" for v in valued),
        "challenge": sum(v.tier == "challenge" for v in valued),
    }


def run(settings: Settings, out_dir: Path) -> float:
    started = time.perf_counter()
    log.event(logger, "pipeline_start", seed=settings.seed, data_source=settings.data.source)
    mark = started
    market = load_market(settings)
    mark = _stage("load_data", mark, bonds=len(market.bonds), trades=len(market.trades))
    cal = market.calendar()
    curves = fit_curves(market, cal, settings)
    rmse = np.array([fit.rmse_bp for fit in curves.values()])
    mark = _stage("curves", mark, days=len(curves), median_rmse_bp=round(float(np.median(rmse)), 3))
    priced = trade_spreads(market, curves, cal, settings)
    mask = eligible(priced.spreads, cal, settings)
    daily_spreads = daily(priced.spreads, mask)
    mark = _stage(
        "trade_spreads",
        mark,
        trades=len(priced.spreads),
        rejected=len(priced.rejected),
        eligible=int(mask.sum()),
        bond_days=len(daily_spreads),
    )
    hist, rows, base = build_features(market, cal, daily_spreads, settings)
    mark = _stage(
        "features", mark, rows=len(rows), without_anchor=int((rows["has_anchor"] == 0).sum())
    )
    market_view = Market(
        hist.uni, curves, cal, matrix_table(hist, settings), matrix_counts(hist, settings)
    )
    mark = _stage("holdout_check", mark, **_holdout_check(rows, base, market_view, settings))
    seconds = time.perf_counter() - started
    write_manifest(settings, seconds, out_dir)
    log.event(logger, "pipeline_done", seconds=round(seconds, 3))
    return seconds


def main(argv: list[str]) -> int:
    settings = settings_from_env(os.environ)
    log.setup(settings.logging)
    log.CURRENT_HASH_CTX.set(config_hash(settings))
    run(settings, ARTIFACTS_DIR)
    if settings.runtime.serve and "--no-serve" not in argv:
        uvicorn.run(
            "valuation.api.app:app",
            host=settings.runtime.host,
            port=settings.runtime.port,
            log_level=settings.logging.level.lower(),
            access_log=False,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
