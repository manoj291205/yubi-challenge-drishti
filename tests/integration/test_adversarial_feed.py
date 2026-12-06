"""The opposing agent against the real API over the committed sample (PDF mandate 4)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from valuation import state
from valuation.agents.adversary import Adversary, Plan, http_transport
from valuation.api.app import app
from valuation.config import DEFAULT_CONFIG, load_settings


@pytest.fixture(scope="module")
def served(built_snapshot: state.Snapshot) -> Iterator[TestClient]:
    state.set_current(built_snapshot)
    state._alpha_cache.clear()  # noqa: SLF001
    yield TestClient(app)
    state._current = None  # noqa: SLF001


def test_every_attack_is_answered_as_the_spec_requires(served: TestClient) -> None:
    def send(method: str, path: str, body: dict[str, Any] | None) -> tuple[int, Any]:
        response = served.request(method, path, json=body)
        return response.status_code, response.json()

    checks = Adversary(send, Plan.from_settings(load_settings(DEFAULT_CONFIG, {}))).run()
    failed = [f"{c.name}: {c.detail}" for c in checks if not c.ok]
    assert not failed, failed
    names = {c.name for c in checks}
    assert {
        "sub-minimum lot is ineligible",
        "inter-scheme transfer is ineligible",
        "off-market print is ineligible",
        "ineligible prints leave the bond's valuation unchanged",
        "ineligible prints leave the whole bond list unchanged",
        "an eligible burst moves both band edges",
        "a second burst on the same bond-day moves the median spread with its price",
        "the tracker moves once per bond-day, however many prints land",
        "a replayed trade_id is flagged duplicate, answered as before and changes nothing",
        "an out-of-order timestamp is refused with 409",
    } <= names
    assert state.get().seen, "the burst should have been absorbed"


def test_localhost_is_sent_to_the_ipv4_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    requested: list[str] = []

    class Reply:
        status = 200

        def __enter__(self) -> Reply:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

        def read(self) -> bytes:
            return b"{}"

    def fake_urlopen(request: Any, timeout: int) -> Reply:  # noqa: ARG001
        requested.append(request.full_url)
        return Reply()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    http_transport("http://localhost:8000/", 5)("GET", "/v1/health", None)
    http_transport("http://example.com:8000", 5)("GET", "/v1/health", None)
    assert requested == ["http://127.0.0.1:8000/v1/health", "http://example.com:8000/v1/health"]
