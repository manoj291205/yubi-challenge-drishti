"""End to end over the served product: the built frontend at /, its page routes, the bundle's
own API calls resolving to real contract endpoints, and each screen's data over HTTP."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from valuation import pipeline, state
from valuation.api import schemas
from valuation.api.app import app
from valuation.api.routes import api
from valuation.config import DEFAULT_CONFIG, load_settings

DIST = Path("src/web/dist")
PAGES = ["/", "/bond", "/calibration", "/crisis", "/batch"]
SCREEN_ENDPOINTS = {
    "Home": ["/v1/market/overview", "/v1/model/info", "/v1/health"],
    "Bond Valuation": ["/v1/bonds"],
    "Calibration Lab": ["/v1/calibration/summary"],
    "Crisis Replay": ["/v1/crisis/replay"],
    "Live config panel": ["/v1/config", "/v1/config/history"],
}
BUNDLE_CALLS = {
    "/config", "/config/apply", "/config/history", "/config/preview", "/config/rollback",
    "/calibration/summary", "/crisis/replay", "/health", "/model/info", "/quotes/check",
    "/valuations/batch",
}  # fmt: skip


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    assert (DIST / "index.html").is_file(), "build the frontend first: make web"
    pipeline.run(load_settings(DEFAULT_CONFIG, {}), tmp_path_factory.mktemp("artifacts"))
    yield TestClient(app)
    state._current = None  # noqa: SLF001


def test_every_page_route_returns_the_built_app_shell(served: TestClient) -> None:
    for route in [*PAGES, "/bond/INE905ME0704"]:
        response = served.get(route)
        assert response.status_code == 200, route
        assert '<div id="root">' in response.text, route


def test_every_asset_the_shell_references_is_served(served: TestClient) -> None:
    shell = served.get("/").text
    assets = re.findall(r'(?:src|href)="(/[^"]+\.(?:js|css|woff2?))"', shell)
    assert assets
    for path in assets:
        assert served.get(path).status_code == 200, path


def test_the_bundle_calls_real_contract_endpoints() -> None:
    bundle = "".join(p.read_text(encoding="utf-8") for p in (DIST / "assets").glob("*.js"))
    literals = set(re.findall(r'"(/[a-z][a-z/]*)"', bundle))
    assert literals >= BUNDLE_CALLS, BUNDLE_CALLS - literals
    known = set(api.openapi()["paths"])
    nested = {call for call in literals if call.count("/") > 1}  # one-segment literals are pages
    for call in BUNDLE_CALLS | nested | {"/health"}:
        assert call in known, f"the bundle calls {call}, which the API does not serve"


def test_each_screen_gets_its_data_with_one_consistent_config_hash(served: TestClient) -> None:
    hashes = set()
    for screen, paths in SCREEN_ENDPOINTS.items():
        for path in paths:
            response = served.get(path)
            assert response.status_code == 200, (screen, path, response.text)
            hashes.add(response.json()["meta"]["config_hash"])
    listed = served.get("/v1/bonds?limit=3").json()["items"]
    for item in listed:
        isin = item["isin"]
        for path in (f"/v1/bonds/{isin}/valuation", f"/v1/bonds/{isin}/history"):
            response = served.get(path)
            assert response.status_code == 200, path
            hashes.add(response.json()["meta"]["config_hash"])
    assert len(hashes) == 1


def test_the_batch_flow_values_pasted_holdings_with_a_nav(served: TestClient) -> None:
    items = served.get("/v1/bonds?limit=4").json()["items"]
    holdings = [
        {"isin": item["isin"], "face_inr": str((k + 1) * 1_000_000)} for k, item in enumerate(items)
    ]
    response = served.post("/v1/valuations/batch", json={"holdings": holdings})
    assert response.status_code == 200
    body = schemas.BatchResponse.model_validate(response.json())
    assert [row.isin for row in body.rows] == [h["isin"] for h in holdings]
    assert body.nav.value_inr is not None and float(body.nav.value_inr) > 0


def test_calibration_at_another_alpha_answers_with_that_configs_own_hash(
    served: TestClient,
) -> None:
    here = served.get("/v1/calibration/summary").json()["meta"]["config_hash"]
    other = served.get("/v1/calibration/summary?alpha=0.05").json()["meta"]["config_hash"]
    assert other != here


def test_a_cold_change_from_the_panel_is_refused_with_a_command(served: TestClient) -> None:
    response = served.post("/v1/config/apply", json={"changes": {"scenarios.ilfs.nbfc_mult": 3.0}})
    assert response.status_code == 409
    assert "YUBI__scenarios__ilfs__nbfc_mult=3.0" in response.json()["message"]
