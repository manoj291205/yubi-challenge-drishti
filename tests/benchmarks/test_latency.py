"""Single-valuation latency percentiles, batch throughput and the alpha-switch time, each over
`bench.repeats` repeats with a Student-t interval. The p99 guard is an invariant of the service:
no single valuation may take longer than `bench.p99_guard_ms` (SUBMISSION section 5)."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from benchmarks_report import mean_ci, percentile, record
from valuation import pipeline, state
from valuation.api.app import app
from valuation.config import DEFAULT_CONFIG, load_settings

pytestmark = pytest.mark.bench


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    pipeline.run(load_settings(DEFAULT_CONFIG, {}), tmp_path_factory.mktemp("artifacts"))
    yield TestClient(app)
    state._current = None  # noqa: SLF001


def _ms(call: Callable[[], httpx.Response]) -> float:
    started = time.perf_counter()
    response = call()
    elapsed = (time.perf_counter() - started) * 1000
    assert response.status_code == 200, response.text
    return elapsed


def test_single_valuation_latency_percentiles_and_the_p99_guard(served: TestClient) -> None:
    cfg = state.get().settings.bench
    isins = list(state.get().valuations)[: cfg.requests_per_repeat]
    served.get(f"/v1/bonds/{isins[0]}/valuation")
    per_repeat: dict[str, list[float]] = {"p50": [], "p95": [], "p99": []}
    pooled: list[float] = []
    for _ in range(cfg.repeats):
        times = [_ms(lambda i=i: served.get(f"/v1/bonds/{i}/valuation")) for i in isins]
        pooled += times
        for name, q in (("p50", 50), ("p95", 95), ("p99", 99)):
            per_repeat[name].append(percentile(times, q))
    report: dict[str, object] = {
        "requests": len(pooled),
        "p99 basis": f"{cfg.requests_per_repeat} requests per repeat",
    }
    for name, values in per_repeat.items():
        mean, low, high = mean_ci(values, cfg.confidence)
        report[f"{name} ms ({cfg.confidence:.0%} CI over repeats)"] = (
            f"{mean:.1f} [{low:.1f}, {high:.1f}]"
        )
    report["max ms"] = f"{max(pooled):.1f}"
    report["guard ms"] = cfg.p99_guard_ms
    record("single valuation latency", report)
    assert percentile(pooled, 99) < cfg.p99_guard_ms


def test_batch_throughput_in_bonds_per_second(served: TestClient) -> None:
    cfg = state.get().settings.bench
    isins = list(state.get().valuations)[: cfg.batch_bonds]
    holdings = [{"isin": i, "face_inr": "1000000"} for i in isins]
    rates = []
    for _ in range(cfg.repeats):
        seconds = (
            _ms(lambda: served.post("/v1/valuations/batch", json={"holdings": holdings})) / 1000
        )
        rates.append(len(holdings) / seconds)
    mean, low, high = mean_ci(rates, cfg.confidence)
    record(
        "batch valuation",
        {
            "bonds per request": len(holdings),
            f"bonds/s ({cfg.confidence:.0%} CI)": f"{mean:.0f} [{low:.0f}, {high:.0f}]",
        },
    )
    body = served.post("/v1/valuations/batch", json={"holdings": holdings}).json()
    assert len(body["rows"]) == len(holdings)
    assert mean > 1


def test_alpha_switch_latency_without_a_refit(served: TestClient) -> None:
    cfg = state.get().settings.bench
    original = state.get()
    previews, applies = [], []
    for k in range(cfg.repeats):
        alpha = 0.05 + 0.01 * k
        previews.append(
            _ms(
                lambda a=alpha: served.post(
                    "/v1/config/preview", json={"changes": {"conformal.alpha": a}}
                )
            )
        )
        applies.append(
            _ms(
                lambda a=alpha: served.post(
                    "/v1/config/apply", json={"changes": {"conformal.alpha": a}}
                )
            )
        )
        state.set_current(original)
    p_mean, p_low, p_high = mean_ci(previews, cfg.confidence)
    a_mean, a_low, a_high = mean_ci(applies, cfg.confidence)
    record(
        "alpha switch (no retrain)",
        {
            f"preview ms ({cfg.confidence:.0%} CI)": f"{p_mean:.0f} [{p_low:.0f}, {p_high:.0f}]",
            f"apply ms ({cfg.confidence:.0%} CI)": f"{a_mean:.0f} [{a_low:.0f}, {a_high:.0f}]",
        },
    )
    after = served.post("/v1/config/preview", json={"changes": {"conformal.alpha": 0.2}}).json()
    assert after["reload"] == "hot" and state.get().hash == original.hash
