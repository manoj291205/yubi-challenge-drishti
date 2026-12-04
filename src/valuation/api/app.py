"""FastAPI application: request-ID middleware, request logging and the mounted /v1 API."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response

from valuation import log, pipeline, state
from valuation.api.routes import active_hash, api, settings
from valuation.api.web import mount_web

logger = logging.getLogger("valuation.api")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Serving without the pipeline command (e.g. `uvicorn valuation.api.app:app`) builds the
    state first, so a request never meets an empty snapshot."""
    if not state.is_ready():
        pipeline.run(settings, pipeline.ARTIFACTS_DIR)
    yield


app = FastAPI(title="Drishti", openapi_url=None, docs_url=None, redoc_url=None, lifespan=lifespan)
app.mount("/v1", api)
if settings.runtime.serve:
    mount_web(app, settings.runtime.web_dir)


@app.middleware("http")
async def request_id_and_log(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    log.CURRENT_HASH_CTX.set(state.get().hash if state.is_ready() else active_hash)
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
