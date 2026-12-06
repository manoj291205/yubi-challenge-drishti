"""Command line for the synthetic market: `sample` regenerates data/sample, `validate` checks it."""

from __future__ import annotations

import logging
import math
import os
import sys
import time

from valuation import log
from valuation.config import Settings, config_hash, settings_from_env
from valuation.market.generator import generate, simulate
from valuation.market.schema import DataContractError, check_curve_days, load_dir
from valuation.market.stylized import check_files, check_truth

logger = logging.getLogger("valuation.datatools")

COMMANDS = ("sample", "validate")


def sample(settings: Settings) -> int:
    started = time.perf_counter()
    sim = generate(settings, settings.data.dir)
    log.event(
        logger,
        "sample_written",
        directory=settings.data.dir.as_posix(),
        trades=len(sim.tables["trades"]),
        bonds=len(sim.tables["bonds"]),
        seconds=round(time.perf_counter() - started, 3),
    )
    return 0


def validate(settings: Settings) -> int:
    """Contract-check data.dir and run the file facts on it; truth facts need a fresh simulation."""
    try:
        market = load_dir(settings.data.dir, settings.data)
        check_curve_days(market.gsec_quotes, settings.curve.min_quotes)
    except DataContractError as error:
        log.event(logger, "data_contract_error", logging.ERROR, error=str(error))
        return 1
    log.event(logger, "data_contract_ok", directory=settings.data.dir.as_posix())
    try:
        reference = check_truth(simulate(settings).truth, settings)
        results = check_files(market, settings) + reference
    except ValueError as error:
        log.event(logger, "stylized_check_error", logging.ERROR, error=str(error))
        return 1
    for result in results:
        log.event(
            logger,
            "synthetic_reference_fact" if result in reference else "stylized_fact",
            logging.INFO if result.ok else logging.ERROR,
            name=result.name,
            value=round(result.value, 6),
            low=result.low,
            high=None if math.isinf(result.high) else result.high,
            ok=result.ok,
        )
    return 0 if all(result.ok for result in results) else 1


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in COMMANDS:
        sys.stderr.write(f"usage: python -m valuation.datatools {'|'.join(COMMANDS)}\n")
        return 2
    settings = settings_from_env(os.environ)
    log.setup(settings.logging)
    log.CURRENT_HASH_CTX.set(config_hash(settings))
    return sample(settings) if argv[0] == "sample" else validate(settings)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
