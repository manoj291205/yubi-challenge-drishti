"""The API app serves a built frontend at / without shadowing /v1, and deep links reload."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from valuation.api.web import mount_web


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<div id=root>drishti</div>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    app = FastAPI()

    @app.get("/v1/ping")
    def ping() -> dict[str, str]:
        return {"ok": "yes"}

    assert mount_web(app, tmp_path)
    return TestClient(app)


@pytest.mark.parametrize(
    "path", ["/", "/bond", "/bond/INE123A01012", "/calibration", "/crisis", "/batch"]
)
def test_page_routes_return_the_app_shell(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200 and "drishti" in response.text


def test_assets_are_served_and_a_missing_asset_is_a_404(client: TestClient) -> None:
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/assets/missing.js").status_code == 404


def test_the_api_is_not_shadowed(client: TestClient) -> None:
    assert client.get("/v1/ping").json() == {"ok": "yes"}


def test_nothing_is_mounted_without_a_built_frontend(tmp_path: Path) -> None:
    assert not mount_web(FastAPI(), tmp_path)
