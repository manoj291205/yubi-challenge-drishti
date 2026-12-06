"""End-to-end run: load data, fit, backtest, write artifacts, then serve the API."""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import uvicorn
from numpy.typing import NDArray

from valuation import backtest, crisis, log, state
from valuation.baselines import baselines, matrix_table
from valuation.calendar import Calendar
from valuation.config import Settings, config_hash, settings_from_env
from valuation.features import History, build_history, build_rows, make_universe
from valuation.market.generator import generate
from valuation.market.schema import DataContractError, MarketData, check_curve_days, load_dir
from valuation.store import PitStore, daily, eligible, fit_curves, rating_events, trade_spreads

logger = logging.getLogger("valuation.pipeline")

ARTIFACTS_DIR = Path("artifacts")
GENERATED_DIR = Path("data/generated")
PERF_BLOCK = re.compile(r"<!-- perf:start -->.*?<!-- perf:end -->", re.S)
DOCS_DIR = Path("docs")


def write_manifest(
    settings: Settings, pipeline_seconds: float, out_dir: Path, as_of: date | None = None
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "config_hash": config_hash(settings),
        "seed": settings.seed,
        "as_of": (as_of or date.today()).isoformat(),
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
    market = load_dir(directory, settings.data)
    check_curve_days(market.gsec_quotes, settings.curve.min_quotes)
    return market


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
    last = quoted.max().date()
    ahead = cal.working_days(
        quoted.min().date(),
        (quoted.max() + pd.Timedelta(days=settings.live.lookahead_calendar_days)).date(),
    )
    days = ahead[: ahead.index(last) + 1 + settings.live.extra_days]
    uni = make_universe(market.bonds, cal, days)
    store = PitStore(daily_spreads, market.ratings)
    queries = daily_spreads[["isin", "date"]]
    rating_at = store.rating_before(
        queries.assign(issuer_id=queries["isin"].map(uni.bonds["issuer_id"]))[["issuer_id", "date"]]
    )["rating"]
    history = build_history(daily_spreads, rating_at, rating_events(market.ratings), uni, settings)
    targets = queries.assign(rating=rating_at.to_numpy(), s_next=daily_spreads["s_bp"].to_numpy())
    rows = build_rows(targets, store.last_before(queries), history, settings)
    return history, rows, baselines(rows, history, matrix_table(history, settings), settings)


def backtest_stage(
    rows: pd.DataFrame, base: pd.DataFrame, grid: NDArray[np.datetime64], settings: Settings
) -> tuple[backtest.Predictions, backtest.Evaluation, dict[str, object] | None]:
    """Walk-forward predictions, their evaluation and the crisis replay."""
    preds = backtest.walk_forward(rows, base, grid, settings)
    return (
        preds,
        backtest.evaluate(preds, settings),
        crisis.replay(preds, settings, config_hash(settings)),
    )


def write_artifacts(
    preds: backtest.Predictions,
    ev: backtest.Evaluation,
    replay: dict[str, object] | None,
    settings: Settings,
    out_dir: Path,
    docs_dir: Path | None,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    digest = config_hash(settings)
    as_of = pd.Timestamp(preds.frame["date"].max()).date().isoformat()
    (out_dir / "calibration.json").write_text(
        json.dumps(backtest.calibration_artifact(ev, settings, digest, as_of), indent=2) + "\n",
        encoding="utf-8",
    )
    if replay is not None:
        (out_dir / "crisis.json").write_text(json.dumps(replay, indent=2) + "\n", encoding="utf-8")
    if docs_dir is not None:
        docs_dir.mkdir(parents=True, exist_ok=True)
        markdown = backtest.benchmarks_markdown(ev, replay, preds)
        write_benchmarks(docs_dir / "BENCHMARKS.md", markdown)


def write_benchmarks(path: Path, generated: str) -> None:
    """Write the generated calibration part and keep the performance block `make bench` wrote."""
    kept = PERF_BLOCK.search(path.read_text(encoding="utf-8")) if path.exists() else None
    if kept is not None:
        generated = generated.rstrip("\n") + "\n\n" + kept.group(0) + "\n"
    path.write_text(generated, encoding="utf-8")


def _data_dir(settings: Settings) -> Path:
    return GENERATED_DIR if settings.data.source == "synthetic" else settings.data.dir


def run(settings: Settings, out_dir: Path, docs_dir: Path | None = None) -> float:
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
    preds, ev, replay = backtest_stage(rows, base, hist.uni.grid, settings)
    mark = _stage(
        "backtest",
        mark,
        refits=preds.refits,
        skipped_months=preds.skipped_months,
        test_rows=ev.n_rows,
        coverage=round(ev.overall.coverage, 4),
        other_coverage=round(ev.other_overall.coverage, 4),
        mean_width_bp=round(ev.overall.mean_width, 2),
    )
    write_artifacts(preds, ev, replay, settings, out_dir, docs_dir)
    snapshot = state.make_snapshot(
        settings,
        market,
        cal,
        curves,
        priced,
        mask,
        daily_spreads,
        PitStore(daily_spreads, market.ratings),
        hist,
        rows,
        base,
        preds,
        _data_dir(settings),
        time.perf_counter() - started,
    )
    state.set_current(snapshot)
    mark = _stage("snapshot", mark, bonds=len(snapshot.valuations))
    seconds = time.perf_counter() - started
    write_manifest(settings, seconds, out_dir, snapshot.as_of)
    log.event(logger, "pipeline_done", seconds=round(seconds, 3))
    return seconds


def main(argv: list[str]) -> int:
    settings = settings_from_env(os.environ)
    log.setup(settings.logging)
    log.CURRENT_HASH_CTX.set(config_hash(settings))
    try:
        run(settings, ARTIFACTS_DIR, DOCS_DIR if "--docs" in argv else None)
    except (DataContractError, backtest.BacktestRangeError) as error:
        log.event(logger, "pipeline_failed", logging.ERROR, error=str(error))
        return 1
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
