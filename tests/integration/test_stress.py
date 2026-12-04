"""`make stress`: ten times the bonds (config/stress10x.yaml) through the whole pipeline.
The run must finish and the invariants that need a full snapshot must still hold. The elapsed
seconds go to artifacts/stress.json for the benchmarks page."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from benchmarks_report import record
from valuation import pipeline, state
from valuation.config import DEFAULT_CONFIG, load_settings

STRESS_CONFIG = Path("config/stress10x.yaml")

pytestmark = pytest.mark.stress


def test_ten_times_the_bonds_finish_and_keep_the_invariants(tmp_path: Path) -> None:
    settings = load_settings(DEFAULT_CONFIG, {}, STRESS_CONFIG)
    base = load_settings(DEFAULT_CONFIG, {})
    assert settings.market.n_issuers == 10 * base.market.n_issuers
    started = time.perf_counter()
    pipeline.run(settings, tmp_path)
    seconds = time.perf_counter() - started
    snap = state.get()
    try:
        assert len(snap.catalog) >= 10 * 1000
        ev = snap.evaluation
        assert ev.under_covered == [], ev.under_covered
        assert ev.overall.ci_high >= 1 - ev.alpha
        wide = state.value_at(snap, list(snap.valuations)[:2000], snap.as_of, 0.05, fan=False)[0]
        narrow = {v.isin: v for v in snap.valuations.values()}
        checked = 0
        for v in wide:
            inner = narrow[v.isin]
            if v.band is None or inner.band is None:
                continue
            checked += 1
            assert v.band.spread_bp[0] <= inner.band.spread_bp[0]
            assert inner.band.spread_bp[1] <= v.band.spread_bp[1]
            assert v.band.spread_bp[0] <= v.spread_bp <= v.band.spread_bp[1]
        assert checked > 0
        record(
            "10x stress (config/stress10x.yaml)",
            {
                "bonds": len(snap.catalog),
                "backtest rows": ev.n_rows,
                "shipped coverage": f"{ev.overall.coverage:.3f}",
                "pipeline seconds": round(seconds, 1),
                "bonds checked for band nesting": checked,
            },
        )
    finally:
        state._current = None  # noqa: SLF001
