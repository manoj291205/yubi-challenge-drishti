from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from valuation.api import routes as routes_module
from valuation.api.app import app

client = TestClient(app)


def test_health_returns_contract_fields() -> None:
    body = client.get("/v1/health").json()
    assert body["status"] in {"ok", "degraded"}
    assert body["version"] == "1.0.0"
    assert len(body["meta"]["config_hash"]) == 12
    assert "as_of" in body["meta"]


def test_request_id_is_generated_and_echoed() -> None:
    assert client.get("/v1/health").headers["X-Request-ID"]
    echoed = client.get("/v1/health", headers={"X-Request-ID": "req-42"})
    assert echoed.headers["X-Request-ID"] == "req-42"


def test_one_request_log_line_per_call(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(logging.getLogger("valuation"), "propagate", True)
    with caplog.at_level(logging.INFO, logger="valuation.api"):
        client.get("/v1/health", headers={"X-Request-ID": "req-7"})
    records = [r for r in caplog.records if r.getMessage() == "request"]
    assert len(records) == 1
    fields = records[0].fields  # type: ignore[attr-defined]
    assert fields["request_id"] == "req-7"
    assert fields["path"] == "/v1/health"
    assert fields["status"] == 200
    json.dumps(fields)


def test_health_is_ok_when_a_manifest_exists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"as_of": "2019-06-28", "pipeline_seconds": 12.5}', encoding="utf-8")
    monkeypatch.setattr(routes_module, "MANIFEST_PATH", manifest)
    body = client.get("/v1/health").json()
    assert body["status"] == "ok"
    assert body["meta"]["as_of"] == "2019-06-28"
    assert body["pipeline_seconds"] == 12.5


def test_health_is_degraded_without_a_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(routes_module, "MANIFEST_PATH", tmp_path / "missing.json")
    assert client.get("/v1/health").json()["status"] == "degraded"
