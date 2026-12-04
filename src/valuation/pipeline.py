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
import uvicorn

from valuation import log
from valuation.config import Settings, config_hash, settings_from_env
from valuation.market.generator import generate
from valuation.market.schema import MarketData, load_dir
from valuation.store import daily, eligible, fit_curves, trade_spreads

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
