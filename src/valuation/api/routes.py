"""The /v1 sub-application: every contract endpoint is declared here.

Only /health is served in M2. The rest answer 501 `not_implemented` until M8 puts them on the
state snapshot; they exist now so the OpenAPI document is exported from code, not hand-written.
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from valuation.api import schemas
from valuation.config import config_hash, settings_from_env

API_VERSION = "1.0.0"
MANIFEST_PATH = Path("artifacts/manifest.json")

settings = settings_from_env(os.environ)
active_hash = config_hash(settings)

router = APIRouter(responses={422: {"model": schemas.Error}})
Responses = dict[int | str, dict[str, Any]]
NOT_FOUND: Responses = {404: {"model": schemas.Error}}
CONFLICT: Responses = {409: {"model": schemas.Error}}
Alpha = Query(default=None, gt=0, lt=0.5)


def _manifest() -> dict[str, Any]:
    if not MANIFEST_PATH.exists():
        return {}
    loaded: dict[str, Any] = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return loaded


def _not_built(*_received: object) -> Any:
    raise HTTPException(status_code=501, detail="This endpoint is served from M8.")


@router.get("/health", operation_id="health", response_model=schemas.Health)
def health() -> schemas.Health:
    manifest = _manifest()
    return schemas.Health(
        meta=schemas.Meta(
            config_hash=active_hash, as_of=manifest.get("as_of", date.today().isoformat())
        ),
        status="ok" if manifest else "degraded",
        version=API_VERSION,
        pipeline_seconds=manifest.get("pipeline_seconds", 0.0),
    )


@router.get("/model/info", operation_id="modelInfo", response_model=schemas.ModelInfo)
def model_info() -> Any:
    return _not_built()


@router.get(
    "/market/overview", operation_id="marketOverview", response_model=schemas.MarketOverview
)
def market_overview(date: date | None = None) -> Any:
    return _not_built(date)


@router.get("/bonds", operation_id="listBonds", response_model=schemas.BondList)
def list_bonds(
    q: str | None = None,
    rating: schemas.Rating | None = None,
    sector: schemas.Sector | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> Any:
    return _not_built(q, rating, sector, limit, offset)


@router.get(
    "/bonds/{isin}/valuation",
    operation_id="bondValuation",
    response_model=schemas.Valuation,
    responses=NOT_FOUND,
)
def bond_valuation(isin: str, date: date | None = None, alpha: float | None = Alpha) -> Any:
    return _not_built(isin, date, alpha)


@router.get(
    "/bonds/{isin}/history",
    operation_id="bondHistory",
    response_model=schemas.BondHistory,
    responses=NOT_FOUND,
)
def bond_history(isin: str) -> Any:
    return _not_built(isin)


@router.get(
    "/calibration/summary",
    operation_id="calibrationSummary",
    response_model=schemas.CalibrationSummary,
)
def calibration_summary(alpha: float | None = Alpha) -> Any:
    return _not_built(alpha)


@router.get("/crisis/replay", operation_id="crisisReplay", response_model=schemas.CrisisReplay)
def crisis_replay() -> Any:
    return _not_built()


@router.post(
    "/valuations/batch",
    operation_id="batchValuation",
    response_model=schemas.BatchResponse,
)
def batch_valuation(request: schemas.BatchRequest) -> Any:
    return _not_built(request)


@router.get("/config", operation_id="getConfig", response_model=schemas.ConfigView)
def get_config() -> Any:
    return _not_built()


@router.post(
    "/config/preview",
    operation_id="previewConfig",
    response_model=schemas.ConfigPreview,
    responses=CONFLICT,
)
def preview_config(request: schemas.ConfigChange) -> Any:
    return _not_built(request)


@router.post(
    "/config/apply",
    operation_id="applyConfig",
    response_model=schemas.ConfigApplied,
    responses=CONFLICT,
)
def apply_config(request: schemas.ConfigChange) -> Any:
    return _not_built(request)


@router.post(
    "/config/rollback",
    operation_id="rollbackConfig",
    response_model=schemas.ConfigApplied,
    responses=CONFLICT,
)
def rollback_config() -> Any:
    return _not_built()


@router.get("/config/history", operation_id="configHistory", response_model=schemas.ConfigHistory)
def config_history() -> Any:
    return _not_built()


@router.post(
    "/trades",
    operation_id="ingestTrade",
    response_model=schemas.TradeIngested,
    responses=CONFLICT,
)
def ingest_trade(request: schemas.TradeIn) -> Any:
    return _not_built(request)


@router.post(
    "/quotes/check",
    operation_id="checkQuote",
    response_model=schemas.QuoteCheck,
    responses=NOT_FOUND,
    description=(
        "Is a platform's quoted price or YTM fair? Exactly one of clean_price or yield_pct."
    ),
)
def check_quote(request: schemas.QuoteCheckIn) -> Any:
    return _not_built(request)


ERROR_CODES = {404: "not_found", 409: "conflict", 501: "not_implemented"}


def _error(status: int, code: str, message: str, detail: Any = None) -> JSONResponse:
    body = schemas.Error(code=code, message=message, detail=detail)
    return JSONResponse(status_code=status, content=body.model_dump(mode="json"))


def _invalid_input(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    fields = [
        {"field": ".".join(str(part) for part in err["loc"][1:]), "reason": err["msg"]}
        for err in exc.errors()
    ]
    return _error(422, "invalid_input", "Request failed validation.", {"fields": fields})


def _http_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code = ERROR_CODES.get(exc.status_code, "http_error")
    return _error(exc.status_code, code, str(exc.detail))


api = FastAPI(
    title="Drishti illiquid bond valuation API",
    version=API_VERSION,
    servers=[{"url": "/v1"}],
    description=(
        "Every response carries `meta` (config_hash, as_of). Units: spreads in bp, yields in "
        "percent, prices clean per 100 face, money in INR as decimal strings."
    ),
)
api.include_router(router)
api.add_exception_handler(RequestValidationError, _invalid_input)
api.add_exception_handler(StarletteHTTPException, _http_error)
