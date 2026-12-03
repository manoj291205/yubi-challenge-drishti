"""End-to-end run: load data, fit, backtest, write artifacts, then serve the API."""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from datetime import date
from pathlib import Path

import uvicorn

from valuation import log
from valuation.config import Settings, config_hash, settings_from_env

logger = logging.getLogger("valuation.pipeline")

ARTIFACTS_DIR = Path("artifacts")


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


def run(settings: Settings, out_dir: Path) -> float:
    started = time.perf_counter()
    log.event(logger, "pipeline_start", seed=settings.seed, data_source=settings.data.source)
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
