"""Dynamic workload: concurrent valuation requests while the opposing agent streams trades into
the same service. Reports p50/p95/p99, errors (must be zero) and throughput."""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from benchmarks_report import percentile, record
from valuation import pipeline, state
from valuation.agents.adversary import Adversary, Check, Plan
from valuation.api.app import app
from valuation.config import DEFAULT_CONFIG, load_settings

pytestmark = pytest.mark.bench


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    pipeline.run(load_settings(DEFAULT_CONFIG, {}), tmp_path_factory.mktemp("artifacts"))
    yield
    state._current = None  # noqa: SLF001


async def _reader(
    client: httpx.AsyncClient, isins: list[str], requests: int, offset: int
) -> tuple[list[float], int]:
    latencies, errors = [], 0
    for k in range(requests):
        started = time.perf_counter()
        response = await client.get(f"/v1/bonds/{isins[(offset + k) % len(isins)]}/valuation")
        latencies.append((time.perf_counter() - started) * 1000)
        errors += response.status_code != 200
    return latencies, errors


async def _read_while_streaming(
    isins: list[str], clients: int, requests: int
) -> tuple[list[float], int, float]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://load") as client:
        started = time.perf_counter()
        results = await asyncio.gather(
            *(_reader(client, isins, requests, 7 * k) for k in range(clients))
        )
        elapsed = time.perf_counter() - started
    return [ms for lat, _ in results for ms in lat], sum(err for _, err in results), elapsed


@pytest.mark.usefixtures("served")
def test_valuations_stay_correct_and_fast_while_the_adversary_streams_trades() -> None:
    cfg = state.get().settings.bench
    isins = list(state.get().valuations)[:100]
    attacker = TestClient(app)
    verdict: list[Check] = []

    def send(method: str, path: str, body: dict[str, Any] | None) -> tuple[int, Any]:
        response = attacker.request(method, path, json=body)
        return response.status_code, response.json()

    thread = threading.Thread(
        target=lambda: verdict.extend(
            Adversary(send, Plan.from_settings(state.get().settings)).run()
        )
    )
    thread.start()
    latencies, errors, elapsed = asyncio.run(
        _read_while_streaming(isins, cfg.load_clients, cfg.load_requests_per_client)
    )
    thread.join()
    record(
        "dynamic workload (readers + adversary)",
        {
            "reader clients": cfg.load_clients,
            "requests": len(latencies),
            "errors": errors,
            "throughput req/s": f"{len(latencies) / elapsed:.1f}",
            "p50 ms": f"{percentile(latencies, 50):.1f}",
            "p95 ms": f"{percentile(latencies, 95):.1f}",
            "p99 ms": f"{percentile(latencies, 99):.1f}",
            "adversary checks passed": f"{sum(c.ok for c in verdict)}/{len(verdict)}",
        },
    )
    assert errors == 0
    assert verdict and all(c.ok for c in verdict), [c for c in verdict if not c.ok]
