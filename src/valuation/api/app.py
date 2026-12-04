"""FastAPI application: request-ID middleware, request logging and the mounted /v1 API."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

from valuation import log
from valuation.api.routes import active_hash, api

logger = logging.getLogger("valuation.api")

app = FastAPI(title="Drishti", openapi_url=None, docs_url=None, redoc_url=None)
app.mount("/v1", api)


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
