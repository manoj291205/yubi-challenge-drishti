"""FastAPI application: request-ID middleware, request logging and the /v1 routes."""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, Response

from valuation import log
from valuation.config import config_hash, settings_from_env

API_VERSION = "1.0.0"
MANIFEST_PATH = Path("artifacts/manifest.json")

logger = logging.getLogger("valuation.api")
settings = settings_from_env(os.environ)
active_hash = config_hash(settings)

app = FastAPI(title="Drishti illiquid bond valuation API", version=API_VERSION)


@app.middleware("http")
async def request_id_and_log(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    log.CURRENT_HASH_CTX.set(active_hash)
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    log.event(
        logger,
        "request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        ms=round((time.perf_counter() - started) * 1000, 3),
        request_id=request_id,
    )
    return response


def _manifest() -> dict[str, Any]:
    if not MANIFEST_PATH.exists():
        return {}
    loaded: dict[str, Any] = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return loaded


@app.get("/v1/health")
def health() -> dict[str, Any]:
    manifest = _manifest()
    today = date.today().isoformat()
    return {
        "meta": {"config_hash": active_hash, "as_of": manifest.get("as_of", today)},
        "status": "ok" if manifest else "degraded",
        "version": API_VERSION,
        "pipeline_seconds": manifest.get("pipeline_seconds", 0.0),
    }
