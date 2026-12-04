"""The opposing agent against the real API over the committed sample (PDF mandate 4)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from valuation import pipeline, state
from valuation.agents.adversary import Adversary, Plan
from valuation.api.app import app
from valuation.config import DEFAULT_CONFIG, load_settings


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    pipeline.run(load_settings(DEFAULT_CONFIG, {}), tmp_path_factory.mktemp("artifacts"))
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
        "an eligible burst at a lower price raises the median spread",
        "an eligible burst moves both band edges",
        "the tracker moves once per bond-day, however many prints land",
        "a replayed trade_id is flagged duplicate, answered as before and changes nothing",
        "an out-of-order timestamp is refused with 409",
    } <= names
    assert state.get().seen, "the burst should have been absorbed"
