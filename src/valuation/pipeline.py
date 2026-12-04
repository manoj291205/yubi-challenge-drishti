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

from valuation import log, model
from valuation.baselines import baselines, matrix_table
from valuation.calendar import Calendar
from valuation.config import Settings, config_hash, settings_from_env
from valuation.features import History, build_history, build_rows, make_universe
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


def _holdout_check(rows: pd.DataFrame, base: pd.DataFrame, settings: Settings) -> dict[str, float]:
    """Fit before the first backtest month and score that month; a smoke number, not the
    walk-forward backtest."""
    start = pd.Timestamp(settings.backtest.start)
    end = start + pd.offsets.MonthBegin(1)
    train = rows[rows["date"] < start - pd.Timedelta(days=settings.backtest.embargo_days)]
    test = (rows["date"] >= start) & (rows["date"] < end)
    fitted = model.fit(train, settings, settings.seed)
    predicted = model.predict(fitted, rows[test])
    actual = (rows["y"] + rows["anchor"])[test].to_numpy()
    result = {"model": float(np.mean(np.abs(actual - predicted.median)))}
    for name in ("b0", "b1", "b2"):
        result[name] = float(np.mean(np.abs(actual - base.loc[test, name].to_numpy())))
    result["crossing_rate"] = predicted.crossing_rate
    return {key: round(value, 3) for key, value in result.items()} | {
        "train_rows": len(train),
        "test_rows": int(test.sum()),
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
    _, rows, base = build_features(market, cal, daily_spreads, settings)
    mark = _stage(
        "features", mark, rows=len(rows), without_anchor=int((rows["has_anchor"] == 0).sum())
    )
    mark = _stage("holdout_check", mark, **_holdout_check(rows, base, settings))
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
