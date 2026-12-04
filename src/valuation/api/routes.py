"""The /v1 sub-application. Handlers are thin: read the snapshot, call the engine or state, shape
the contract model. Errors map to one envelope: {code, message, detail}.
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import date, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from valuation import backtest, engine, log, portfolio, pricing, state
from valuation.api import schemas
from valuation.config import config_hash, settings_from_env
from valuation.features import attributes
from valuation.market.schema import DataContractError

API_VERSION = "1.0.0"
MANIFEST_PATH = Path("artifacts/manifest.json")
IST = timezone(timedelta(hours=5, minutes=30))
PERCENT = 100.0

settings = settings_from_env(os.environ)
active_hash = config_hash(settings)
logger = logging.getLogger("valuation.api")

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


def _snap() -> state.Snapshot:
    if not state.is_ready():
        raise HTTPException(status_code=503, detail="The service is still starting.")
    return state.get()


def _meta(snap: state.Snapshot, day: date | None = None) -> schemas.Meta:
    return schemas.Meta(config_hash=snap.hash, as_of=day or snap.as_of)


def _money(value: Decimal) -> str:
    return format(value, "f")


def _band(interval: engine.Interval | None) -> schemas.Band | None:
    if interval is None:
        return None
    return schemas.Band(
        level=interval.level,
        spread_bp=interval.spread_bp,
        yield_pct=interval.yield_pct,
        clean_price=(_money(interval.clean_price[0]), _money(interval.clean_price[1])),
    )


def _like(like: engine.PricedLike | None) -> schemas.PricedLike | None:
    if like is None:
        return None
    return schemas.PricedLike(
        actual_grade=like.actual_grade,  # type: ignore[arg-type]
        implied_grade=like.implied_grade,  # type: ignore[arg-type]
        gap_grades=like.gap_grades,
        flag=like.flag,
    )


def _summary(snap: state.Snapshot, v: engine.Valuation, rating: str) -> schemas.BondSummary:
    bond: Any = snap.hist.uni.bonds.loc[v.isin]
    return schemas.BondSummary(
        isin=v.isin,
        issuer=str(bond["issuer_id"]),
        sector=bond["sector"],
        rating=rating,  # type: ignore[arg-type]
        maturity_date=bond["maturity_date"].date(),
        coupon_pct=float(bond["coupon_rate"]) * PERCENT,
        days_since_trade=v.days_since_trade,
        tier=v.tier,  # type: ignore[arg-type]
    )


def _valuation(snap: state.Snapshot, v: engine.Valuation, rating: str) -> schemas.Valuation:
    return schemas.Valuation(
        meta=_meta(snap, v.date),
        bond=_summary(snap, v, rating),
        status=v.status,  # type: ignore[arg-type]
        point=schemas.Point(
            spread_bp=v.spread_bp,
            yield_pct=v.yield_pct,
            clean_price=_money(v.clean_price),
            dirty_price=_money(v.dirty_price),
            accrued=_money(v.accrued),
        ),
        band=_band(v.band),
        fan=[schemas.FanPoint(horizon_days=h, band=_band(b)) for h, b in v.fan],
        explanation=schemas.Explanation(
            anchor_bp=v.anchor_bp,
            last_spread_bp=v.last_spread_bp,
            index_move_bp=v.index_move_bp,
            has_anchor=v.has_anchor,
            waterfall_step=v.waterfall_step,  # type: ignore[arg-type]
            residual_bp=v.residual_bp,
            contributions=[schemas.Contribution(feature=f, value_bp=x) for f, x in v.contributions],
        ),
        tier=v.tier,  # type: ignore[arg-type]
        tier_reason=v.tier_reason,
        priced_like=_like(v.priced_like),
        evidence=schemas.Evidence(
            own_trades=v.own_trades,
            days_since_trade=v.days_since_trade,
            issuer_trades=v.issuer_trades,
            cell_n=v.cell_n,
        ),
        cell=schemas.CellInfo(
            rating_bucket=v.rating_bucket,
            staleness_bucket=v.staleness_bucket,
            merged_into=v.merged_into,
            n_calibration=v.cell_n,
        ),
    )


def _value(
    snap: state.Snapshot, isin: str, day: date | None, alpha: float | None, fan: bool = True
) -> tuple[engine.Valuation, str, date]:
    if isin not in snap.hist.uni.isin_code:
        raise state.UnknownIsin(isin)
    chosen = state.resolve_day(snap, day)
    valued, frame = state.value_at(snap, [isin], chosen, alpha, fan=fan)
    if not valued:
        raise state.NoValuation(f"{isin} is not outstanding on {chosen} or has no evidence")
    return valued[0], str(frame["rating"].iloc[0]), chosen


@router.get("/health", operation_id="health", response_model=schemas.Health)
def health() -> schemas.Health:
    if not state.is_ready():
        manifest = _manifest()
        return schemas.Health(
            meta=schemas.Meta(
                config_hash=active_hash, as_of=manifest.get("as_of", date.today().isoformat())
            ),
            status="ok" if manifest else "degraded",
            version=API_VERSION,
            pipeline_seconds=manifest.get("pipeline_seconds", 0.0),
        )
    snap = state.get()
    return schemas.Health(
        meta=_meta(snap), status="ok", version=API_VERSION, pipeline_seconds=snap.pipeline_seconds
    )


@router.get("/model/info", operation_id="modelInfo", response_model=schemas.ModelInfo)
def model_info() -> schemas.ModelInfo:
    snap = _snap()
    ev = snap.evaluation
    metrics = {
        "coverage": ev.overall.coverage,
        "mean_width_bp": ev.overall.mean_width,
        "interval_score": ev.interval_score,
        "mae_model_bp": ev.scores["model"][0],
        "mae_b0_bp": ev.scores["B0"][0],
        "mae_b1_bp": ev.scores["B1"][0],
        "mae_b2_bp": ev.scores["B2"][0],
        "backtest_rows": float(ev.n_rows),
        "move_weight": snap.calibration.models.move_weight,
    }
    return schemas.ModelInfo(
        meta=_meta(snap),
        seed=snap.settings.seed,
        data_sha256=snap.data_sha256,
        library_versions=state.library_versions(),
        n_bonds=len(snap.market.bonds),
        n_trades=len(snap.market.trades),
        n_eligible_trades=int(snap.mask.sum()),
        train_end=snap.train_end,
        metrics=metrics,
    )


@router.get(
    "/market/overview", operation_id="marketOverview", response_model=schemas.MarketOverview
)
def market_overview(date: date | None = None) -> schemas.MarketOverview:
    snap = _snap()
    day = state.resolve_day(snap, date)
    body = state.overview(snap, day)
    return schemas.MarketOverview.model_validate({"meta": _meta(snap, day), **body})


@router.get("/bonds", operation_id="listBonds", response_model=schemas.BondList)
def list_bonds(
    q: str | None = None,
    rating: schemas.Rating | None = None,
    sector: schemas.Sector | None = None,
    limit: int = Query(default=settings.api.default_page, ge=1, le=settings.api.max_page),
    offset: int = Query(default=0, ge=0),
) -> schemas.BondList:
    snap = _snap()
    book = snap.catalog
    keep = pd.Series(True, index=book.index)
    if q:
        needle = q.lower()
        keep &= book["isin"].str.lower().str.contains(needle, regex=False) | book[
            "issuer"
        ].str.lower().str.contains(needle, regex=False)
    if rating:
        keep &= book["rating"] == rating
    if sector:
        keep &= book["sector"] == sector
    chosen = book[keep].sort_values("isin", kind="stable")
    page = chosen.iloc[offset : offset + limit]
    records: Any = page.to_dict("records")
    items = [
        schemas.BondSummary.model_validate(
            {
                **{k: r[k] for k in ("isin", "issuer", "sector", "rating", "coupon_pct", "tier")},
                "maturity_date": r["maturity_date"].date(),
                "days_since_trade": None
                if pd.isna(r["days_since_trade"])
                else int(r["days_since_trade"]),
            }
        )
        for r in records
    ]
    return schemas.BondList(meta=_meta(snap), total=len(chosen), items=items)


@router.get(
    "/bonds/{isin}/valuation",
    operation_id="bondValuation",
    response_model=schemas.Valuation,
    responses=NOT_FOUND,
)
def bond_valuation(isin: str, date: date | None = None, alpha: float | None = Alpha) -> Any:
    snap = _snap()
    v, rating, day = _value(snap, isin, date, alpha)
    return _valuation(snap, v, rating)


@router.get(
    "/bonds/{isin}/history",
    operation_id="bondHistory",
    response_model=schemas.BondHistory,
    responses=NOT_FOUND,
)
def bond_history(isin: str) -> Any:
    snap = _snap()
    if isin not in snap.hist.uni.isin_code:
        raise state.UnknownIsin(isin)
    body = state.bond_history(snap, isin)
    return schemas.BondHistory.model_validate({"meta": _meta(snap), "isin": isin, **body})


@router.get(
    "/calibration/summary",
    operation_id="calibrationSummary",
    response_model=schemas.CalibrationSummary,
)
def calibration_summary(alpha: float | None = Alpha) -> Any:
    snap = _snap()
    evaluation, digest = state.calibration_for(snap, alpha)
    artifact = backtest.calibration_artifact(
        evaluation, snap.settings, digest, snap.as_of.isoformat()
    )
    return schemas.CalibrationSummary.model_validate(artifact)


@router.get(
    "/crisis/replay",
    operation_id="crisisReplay",
    response_model=schemas.CrisisReplay,
)
def crisis_replay() -> Any:
    snap = _snap()
    if snap.crisis is None:
        raise state.NoValuation("the backtest does not span the shock scenario")
    return schemas.CrisisReplay.model_validate(snap.crisis)


@router.post(
    "/valuations/batch",
    operation_id="batchValuation",
    response_model=schemas.BatchResponse,
)
def batch_valuation(request: schemas.BatchRequest) -> Any:
    started = time.perf_counter()
    snap = _snap()
    day = state.resolve_day(snap, request.date)
    known = [h.isin for h in request.holdings if h.isin in snap.hist.uni.isin_code]
    valued, _ = state.value_at(
        snap, sorted(set(known)), day, request.alpha, explain=False, fan=False
    )
    rows, nav = portfolio.batch(
        [(h.isin, Decimal(h.face_inr)) for h in request.holdings], {v.isin: v for v in valued}
    )
    return schemas.BatchResponse(
        meta=_meta(snap, day),
        rows=[
            schemas.BatchRow(
                isin=r.isin,
                face_inr=_money(r.face),
                status=r.status,  # type: ignore[arg-type]
                value_inr=None if r.value is None else _money(r.value),
                value_band_inr=None if r.band is None else (_money(r.band[0]), _money(r.band[1])),
                tier=r.tier,  # type: ignore[arg-type]
                priced_like_flag=r.priced_like_flag,
            )
            for r in rows
        ],
        nav=schemas.Nav(
            value_inr=_money(nav.value),
            range_inr=(_money(nav.low), _money(nav.high)),
            n_valued=nav.n_valued,
            n_excluded=nav.n_excluded,
        ),
        elapsed_ms=(time.perf_counter() - started) * 1000,
    )


@router.get("/config", operation_id="getConfig", response_model=schemas.ConfigView)
def get_config() -> Any:
    snap = _snap()
    return schemas.ConfigView(
        meta=_meta(snap),
        fields=[schemas.ConfigField.model_validate(f) for f in state.config_fields(snap.settings)],
    )


@router.post(
    "/config/preview",
    operation_id="previewConfig",
    response_model=schemas.ConfigPreview,
    responses=CONFLICT,
)
def preview_config(request: schemas.ConfigChange) -> Any:
    snap = _snap()
    p = state.preview(snap, request.changes)
    return schemas.ConfigPreview(
        meta=_meta(snap),
        new_config_hash=p.new_hash,
        reload=p.reload,  # type: ignore[arg-type]
        coverage_before=p.coverage_before,
        coverage_after=p.coverage_after,
        width_bp_before=p.width_before,
        width_bp_after=p.width_after,
        tier_counts_before=p.tiers_before,
        tier_counts_after=p.tiers_after,
        elapsed_ms=p.elapsed_ms,
    )


@router.post(
    "/config/apply",
    operation_id="applyConfig",
    response_model=schemas.ConfigApplied,
    responses=CONFLICT,
)
def apply_config(request: schemas.ConfigChange) -> Any:
    _snap()
    after, previous, elapsed = state.apply(request.changes)
    return schemas.ConfigApplied(meta=_meta(after), previous_hash=previous, elapsed_ms=elapsed)


@router.post(
    "/config/rollback",
    operation_id="rollbackConfig",
    response_model=schemas.ConfigApplied,
    responses=CONFLICT,
)
def rollback_config() -> Any:
    _snap()
    after, previous, elapsed = state.rollback()
    return schemas.ConfigApplied(meta=_meta(after), previous_hash=previous, elapsed_ms=elapsed)


@router.get("/config/history", operation_id="configHistory", response_model=schemas.ConfigHistory)
def config_history() -> Any:
    snap = _snap()
    return schemas.ConfigHistory(
        meta=_meta(snap),
        entries=[
            schemas.ConfigHistoryEntry(
                ts=e.ts,
                action=e.action,  # type: ignore[arg-type]
                config_hash=e.config_hash,
                changes=dict(e.changes),
            )
            for e in snap.history
        ],
    )


@router.post(
    "/trades",
    operation_id="ingestTrade",
    response_model=schemas.TradeIngested,
    responses=CONFLICT,
)
def ingest_trade(request: schemas.TradeIn) -> Any:
    _snap()
    stamp = request.trade_ts if request.trade_ts.tzinfo else request.trade_ts.replace(tzinfo=IST)
    result = state.ingest(
        {
            "trade_id": request.trade_id,
            "isin": request.isin,
            "trade_ts": stamp.astimezone(IST),
            "clean_price": request.clean_price,
            "notional_cr": request.notional_cr,
            "is_inter_scheme": request.is_inter_scheme,
        }
    )
    snap = state.get()
    return schemas.TradeIngested(
        meta=_meta(snap, result.valuation.date),
        trade_id=result.trade_id,
        duplicate=result.duplicate,
        eligible=result.eligible,
        covered=result.covered,
        cell=result.cell,
        tracker_q_lo=result.tracker_q[0],
        tracker_q_hi=result.tracker_q[1],
        valuation=_valuation(snap, result.valuation, result.rating),
    )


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
    snap = _snap()
    if request.isin not in snap.hist.uni.isin_code:
        raise state.UnknownIsin(request.isin)
    day = state.resolve_day(snap, request.date)
    valued, frame = state.value_at(snap, [request.isin], day, request.alpha, fan=False)
    if not valued:
        raise state.NoValuation(f"{request.isin} is not outstanding on {day} or has no evidence")
    v, s = valued[0], snap.settings
    book = engine.make_book(frame, snap.mkt, s)
    try:
        z, clean, yld = engine.quote_to_spread(
            book,
            s,
            None if request.clean_price is None else float(request.clean_price),
            request.yield_pct,
        )
    except ValueError as err:
        raise state.InvalidChange(str(err)) from err
    band = v.band
    kind, gap, position = portfolio.verdict(float(z[0]), None if band is None else band.spread_bp)
    implied, delta, judged = engine.priced_like(z, frame, snap.mkt, s)
    grades = s.waterfall.grades
    actual = attributes(frame, snap.mkt.uni, s)["grade"].to_numpy(np.int64)
    like = (
        schemas.PricedLike(
            actual_grade=grades[actual[0]],  # type: ignore[arg-type,unused-ignore]
            implied_grade=grades[implied[0]],  # type: ignore[arg-type,unused-ignore]
            gap_grades=int(delta[0]),
            flag=bool(delta[0] >= s.flags.priced_like_min_grades),
        )
        if judged[0]
        else None
    )
    return schemas.QuoteCheck(
        meta=_meta(snap, day),
        isin=request.isin,
        status=v.status,  # type: ignore[arg-type]
        quote=schemas.QuoteInput(
            input="clean_price" if request.clean_price is not None else "yield_pct",
            clean_price=_money(
                pricing.round_price(Decimal(repr(float(clean[0]))), snap.settings.pricing)
            ),
            yield_pct=float(yld[0]),
            spread_bp=float(z[0]),
        ),
        point=schemas.QuotePoint(
            clean_price=_money(v.clean_price), yield_pct=v.yield_pct, spread_bp=v.spread_bp
        ),
        band=_band(band),
        verdict=kind,  # type: ignore[arg-type]
        gap_bp=gap,
        band_position=position,
        priced_like=like,
        tier=v.tier,  # type: ignore[arg-type]
        tier_reason=v.tier_reason,
    )


ERROR_CODES = {
    404: "not_found",
    409: "conflict",
    501: "not_implemented",
    503: "not_ready",
}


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


def _cold_change(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, state.ColdChange)
    return _error(409, "cold_change", str(exc), {"command": exc.command})


def _out_of_order(_request: Request, exc: Exception) -> JSONResponse:
    return _error(409, "out_of_order", str(exc))


def _not_found(_request: Request, exc: Exception) -> JSONResponse:
    return _error(404, "not_found", f"Unknown or unavailable: {exc}")


def _invalid_change(_request: Request, exc: Exception) -> JSONResponse:
    return _error(422, "invalid_input", str(exc))


def _data_contract(_request: Request, exc: Exception) -> JSONResponse:
    return _error(422, "data_contract", str(exc))


def _unexpected(_request: Request, exc: Exception) -> JSONResponse:
    log.event(logger, "unhandled_error", logging.ERROR, error=repr(exc))
    return _error(500, "internal_error", "Unexpected error; it was logged once.")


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
api.add_exception_handler(state.ColdChange, _cold_change)
api.add_exception_handler(state.OutOfOrder, _out_of_order)
api.add_exception_handler(state.UnknownIsin, _not_found)
api.add_exception_handler(state.NoValuation, _not_found)
api.add_exception_handler(state.InvalidChange, _invalid_change)
api.add_exception_handler(state.TradeRejected, _data_contract)
api.add_exception_handler(DataContractError, _data_contract)
api.add_exception_handler(Exception, _unexpected)
