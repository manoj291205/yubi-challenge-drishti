"""The served state: one immutable Snapshot, swapped atomically (CLAUDE.md §3.12-§3.14).

Readers take `get()` with no lock. Writers (config apply and rollback, live trades) hold one lock,
build a new Snapshot from the current one and swap it in, so a request never sees a half-updated
state. Hot and warm config changes redo only quantiles, cells, trackers and tiers from cached
predictions; a cold change is refused with the command that restarts the service.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from valuation import backtest, crisis, engine, log, model
from valuation.baselines import matrix_counts, matrix_table
from valuation.calendar import Calendar
from valuation.config import SECTORS, Settings, config_hash
from valuation.curve import CurveFit, zero_rate
from valuation.engine import Market, Valuation
from valuation.features import (
    FloatArray,
    History,
    build_history,
    build_rows,
    positions,
)
from valuation.market.schema import MarketData
from valuation.pricing import settlement_date
from valuation.store import PitStore, TradeSpreads, eligible, rating_events, trade_spreads

logger = logging.getLogger("valuation.state")

RELOAD_ORDER = {"hot": 0, "warm": 1, "cold": 2}
PERCENT = 100.0
LIBRARIES = ("lightgbm", "numpy", "pandas", "scipy", "duckdb", "fastapi", "pydantic")
CONFIG_SECTIONS = (
    "conformal", "eval", "tiers", "flags", "fan", "crisis", "backtest", "model", "index",
    "issuer", "events", "eligibility", "pricing", "features", "waterfall",
)  # fmt: skip


class ColdChange(Exception):
    def __init__(self, keys: Sequence[str], command: str) -> None:
        super().__init__(f"{', '.join(keys)} needs a restart: run `{command}`")
        self.command = command


class InvalidChange(ValueError):
    """An unknown key or a value the config rejects."""


class OutOfOrder(Exception):
    pass


class UnknownIsin(KeyError):
    pass


class TradeRejected(ValueError):
    pass


class NoValuation(Exception):
    """The bond is not outstanding on the date, or has no comparable evidence at all."""


@dataclass(frozen=True)
class HistoryEntry:
    ts: datetime
    action: str
    config_hash: str
    changes: Mapping[str, Any]
    settings: Settings


@dataclass(frozen=True)
class Ingested:
    trade_id: str
    duplicate: bool
    eligible: bool
    covered: bool | None
    cell: str
    tracker_q: tuple[float, float]
    valuation: Valuation
    rating: str


@dataclass(frozen=True)
class AsOfCache:
    """Feature rows and model output of every outstanding bond at as_of. They depend only on
    the history tables, the residual rows and the models, so a hot or warm config change reuses
    them and re-reads the bands from the calibration."""

    hist: History
    rows: pd.DataFrame
    models: model.Models
    frame: pd.DataFrame
    predicted: model.Prediction


@dataclass(frozen=True)
class Snapshot:
    settings: Settings
    hash: str
    market: MarketData
    cal: Calendar
    spreads: pd.DataFrame
    mask: pd.Series
    daily: pd.DataFrame
    store: PitStore
    hist: History
    rows: pd.DataFrame
    base: pd.DataFrame
    mkt: Market
    calibration: engine.Calibration
    cal_frame: pd.DataFrame
    cal_predicted: model.Prediction
    cal_y: FloatArray
    preds: backtest.Predictions
    evaluation: backtest.Evaluation
    crisis: dict[str, Any] | None
    valuations: Mapping[str, Valuation]
    catalog: pd.DataFrame
    live: pd.DataFrame
    as_of: date
    train_end: date
    data_sha256: str
    pipeline_seconds: float
    seen: Mapping[str, Ingested]
    last_ts: datetime
    history: tuple[HistoryEntry, ...]
    as_of_cache: AsOfCache | None = None


_current: Snapshot | None = None
_lock = threading.RLock()
_alpha_cache: dict[tuple[str, float], tuple[backtest.Predictions, backtest.Evaluation]] = {}


def get() -> Snapshot:
    if _current is None:
        raise RuntimeError("no snapshot: run the pipeline first")
    return _current


def is_ready() -> bool:
    return _current is not None


def set_current(snapshot: Snapshot) -> None:
    global _current
    with _lock:
        _current = snapshot
        log.CURRENT_HASH_CTX.set(snapshot.hash)


# ---------------------------------------------------------------------------------- build


def _data_digest(directory: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(directory.glob("*")):
        if path.suffix in (".csv", ".parquet"):
            digest.update(path.name.encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def make_snapshot(
    settings: Settings,
    market: MarketData,
    cal: Calendar,
    curves: dict[date, CurveFit],
    priced: TradeSpreads,
    mask: pd.Series,
    daily_spreads: pd.DataFrame,
    store: PitStore,
    hist: History,
    rows: pd.DataFrame,
    base: pd.DataFrame,
    preds: backtest.Predictions,
    data_dir: Path,
    pipeline_seconds: float,
) -> Snapshot:
    grid = hist.uni.grid
    as_of = pd.Timestamp(market.gsec_quotes["date"].max()).date()
    extended = dict(curves)
    for day in grid[grid > np.datetime64(as_of)]:
        extended[pd.Timestamp(day).date()] = curves[as_of]
    mkt = Market(
        hist.uni, extended, cal, matrix_table(hist, settings), matrix_counts(hist, settings)
    )
    when = positions(grid, rows["date"])
    cal_end = int(when.max()) + 1
    cal_start = cal_end - settings.conformal.calibration_days
    embargo = settings.backtest.embargo_days
    train = rows[when < cal_start - embargo]
    cal_frame = rows[when >= cal_start].reset_index(drop=True)
    models = model.fit(train, settings, settings.seed)
    cal_predicted = model.predict(models, cal_frame)
    cal_y = (cal_frame["y"] + cal_frame["anchor"]).to_numpy(np.float64)
    calibration = engine.calibrate_cached(models, cal_predicted, cal_y, cal_frame, settings)
    digest = config_hash(settings)
    evaluation = backtest.evaluate(preds, settings)
    train_end = pd.Timestamp(grid[max(cal_start - embargo - 1, 0)]).date()
    snap = Snapshot(
        settings=settings,
        hash=digest,
        market=market,
        cal=cal,
        spreads=priced.spreads,
        mask=mask,
        daily=daily_spreads,
        store=store,
        hist=hist,
        rows=rows,
        base=base,
        mkt=mkt,
        calibration=calibration,
        cal_frame=cal_frame,
        cal_predicted=cal_predicted,
        cal_y=cal_y,
        preds=preds,
        evaluation=evaluation,
        crisis=crisis.replay(preds, settings, digest),
        valuations={},
        catalog=pd.DataFrame(),
        live=pd.DataFrame(),
        as_of=as_of,
        train_end=train_end,
        data_sha256=_data_digest(data_dir),
        pipeline_seconds=pipeline_seconds,
        seen={},
        last_ts=market.trades["trade_ts"].max().to_pydatetime(),
        history=(HistoryEntry(datetime.now().astimezone(), "initial", digest, {}, settings),),
    )
    return _with_valuations(snap)


# ------------------------------------------------------------------------------ valuation


def resolve_day(snap: Snapshot, requested: date | None) -> date:
    """The working day a valuation is for: the latest grid day on or before the request."""
    if requested is None:
        return snap.as_of
    grid = snap.hist.uni.grid
    position = int(np.searchsorted(grid, np.datetime64(requested), side="right")) - 1
    if position < 1:
        raise NoValuation(f"no data before {requested}")
    chosen: date = min(pd.Timestamp(grid[position]).date(), pd.Timestamp(grid[-1]).date())
    return chosen


def alive(snap: Snapshot, day: date) -> list[str]:
    """Bonds issued by `day` that still have a cash flow after the settlement of a trade on it."""
    bonds = snap.hist.uni.bonds
    settles = pd.Timestamp(settlement_date(day, snap.cal, snap.settings.pricing))
    ok = (bonds["maturity_date"] > settles) & (bonds["issue_date"] <= pd.Timestamp(day))
    return [str(i) for i in bonds.index[ok]]


def features_for(snap: Snapshot, isins: Sequence[str], day: date) -> pd.DataFrame:
    """Feature rows for `isins` valued on `day` from data dated before it."""
    queries = pd.DataFrame({"isin": list(isins), "date": pd.Timestamp(day)})
    issuer = queries["isin"].map(snap.hist.uni.bonds["issuer_id"])
    rating = snap.store.rating_before(pd.DataFrame({"issuer_id": issuer, "date": queries["date"]}))
    targets = queries.assign(rating=rating["rating"].to_numpy(), s_next=np.nan)
    return build_rows(
        targets, snap.store.last_before(queries), snap.hist, snap.settings, residuals=snap.rows
    )


def value_at(
    snap: Snapshot,
    isins: Sequence[str],
    day: date,
    alpha: float | None = None,
    explain: bool = True,
    fan: bool = True,
) -> tuple[list[Valuation], pd.DataFrame]:
    """Valuations of the bonds outstanding on `day`, with their feature rows (same order).
    Bonds that are not outstanding or have no evidence at all are left out."""
    open_ids = set(alive(snap, day))
    wanted = [i for i in isins if i in open_ids]
    if not wanted:
        return [], pd.DataFrame()
    frame = features_for(snap, wanted, day)
    if frame.empty:
        return [], frame
    valued = engine.value_rows(
        frame, snap.calibration, snap.mkt, snap.settings, alpha, explain=explain, fan=fan
    )
    return valued, frame


def _with_valuations(snap: Snapshot) -> Snapshot:
    """Cache every outstanding bond's valuation at as_of (no fan, no explanation) for the bond
    list, tier counts and the market overview."""
    cache = snap.as_of_cache
    if (
        cache is not None
        and cache.hist is snap.hist
        and cache.rows is snap.rows
        and cache.models is snap.calibration.models
    ):
        frame, predicted = cache.frame, cache.predicted
    else:
        frame = features_for(snap, alive(snap, snap.as_of), snap.as_of)
        predicted = model.predict(snap.calibration.models, frame)
    valued = engine.value_rows(
        frame,
        snap.calibration,
        snap.mkt,
        snap.settings,
        explain=False,
        fan=False,
        predicted=predicted,
    )
    catalog = pd.DataFrame(
        {
            "isin": [v.isin for v in valued],
            "issuer": frame["issuer_id"].to_numpy(),
            "sector": snap.hist.uni.bonds.loc[frame["isin"], "sector"].to_numpy(),
            "rating": frame["rating"].to_numpy(),
            "maturity_date": snap.hist.uni.bonds.loc[frame["isin"], "maturity_date"].to_numpy(),
            "coupon_pct": snap.hist.uni.bonds.loc[frame["isin"], "coupon_rate"]
            .astype(float)
            .to_numpy()
            * PERCENT,
            "days_since_trade": [v.days_since_trade for v in valued],
            "tier": [v.tier for v in valued],
            "rating_bucket": [v.rating_bucket for v in valued],
        }
    )
    return replace(
        snap,
        valuations={v.isin: v for v in valued},
        catalog=catalog,
        as_of_cache=AsOfCache(snap.hist, snap.rows, snap.calibration.models, frame, predicted),
    )


def _refresh(snap: Snapshot, isin: str) -> Snapshot:
    """Re-value one bond at as_of in the cached valuations and catalog."""
    valued, frame = value_at(snap, [isin], snap.as_of, explain=False, fan=False)
    if not valued:
        return snap
    v = valued[0]
    catalog = snap.catalog.copy()
    at = catalog["isin"] == isin
    catalog.loc[at, ["days_since_trade", "tier", "rating_bucket"]] = [
        v.days_since_trade,
        v.tier,
        v.rating_bucket,
    ]
    catalog.loc[at, "rating"] = str(frame["rating"].iloc[0])
    return replace(snap, valuations={**snap.valuations, isin: v}, catalog=catalog)


def tier_counts(snap: Snapshot) -> dict[str, int]:
    counts = Counter(v.tier for v in snap.valuations.values())
    return {tier: counts.get(tier, 0) for tier in ("auto", "review", "challenge")}


def calibration_for(snap: Snapshot, alpha: float | None) -> tuple[backtest.Evaluation, str]:
    """The backtest evaluation at another alpha without applying it (hot recompute)."""
    if alpha is None or alpha == snap.settings.conformal.alpha:
        return snap.evaluation, snap.hash
    key = (snap.hash, alpha)
    with _lock:
        cached = _alpha_cache.get(key)
    if cached is None:
        other = with_changes(snap.settings, {"conformal.alpha": alpha})
        preds = backtest.rebucket(snap.preds, other)
        _require_bands(preds, other)
        cached = (preds, backtest.evaluate(preds, other))
        with _lock:
            _alpha_cache[key] = cached
            if len(_alpha_cache) > snap.settings.api.alpha_cache_size:
                _alpha_cache.pop(next(iter(_alpha_cache)))
    return cached[1], config_hash(with_changes(snap.settings, {"conformal.alpha": alpha}))


# --------------------------------------------------------------------------------- config


def _leaf_class(key: str) -> str:
    node: Any = Settings
    for part in key.split("."):
        fields = getattr(node, "model_fields", None)
        if fields is None or part not in fields:
            raise InvalidChange(f"unknown config key {key}")
        field = fields[part]
        extra = field.json_schema_extra
        if isinstance(extra, dict) and "reload" in extra:
            return str(extra["reload"])
        node = field.annotation
    raise InvalidChange(f"{key} is a section, not a setting")


def reload_class(changes: Mapping[str, Any]) -> str:
    if not changes:
        raise InvalidChange("no changes given")
    return max((_leaf_class(k) for k in changes), key=lambda c: RELOAD_ORDER[c])


def with_changes(settings: Settings, changes: Mapping[str, Any]) -> Settings:
    tree = settings.model_dump(mode="json")
    for key, value in changes.items():
        node = tree
        parts = key.split(".")
        for part in parts[:-1]:
            if not isinstance(node.get(part), dict):
                raise InvalidChange(f"unknown config key {key}")
            node = node[part]
        if parts[-1] not in node:
            raise InvalidChange(f"unknown config key {key}")
        node[parts[-1]] = value
    try:
        return Settings.model_validate(tree)
    except ValueError as err:
        raise InvalidChange(str(err)) from err


def _observe_live(
    calibration: engine.Calibration, live: pd.DataFrame, s: Settings
) -> engine.Calibration:
    if live.empty:
        return calibration
    live = live.sort_values(["date", "isin"], kind="stable")
    rating, stale = engine.cells(live, s)
    return calibration.observe(
        live["low"].to_numpy(np.float64),
        live["high"].to_numpy(np.float64),
        live["y_true"].to_numpy(np.float64),
        rating,
        stale,
    )


def _require_bands(preds: backtest.Predictions, s: Settings) -> None:
    if backtest.banded_rows(preds, s) == 0:
        raise InvalidChange(
            f"conformal.alpha {s.conformal.alpha} is too small: no cell has enough "
            "calibration scores to issue a band"
        )


def recompute(snap: Snapshot, new: Settings) -> Snapshot:
    """The same data and models under new hot or warm settings, from cached predictions."""
    digest = config_hash(new)
    preds = backtest.rebucket(snap.preds, new)
    _require_bands(preds, new)
    calibration = engine.calibrate_cached(
        snap.calibration.models, snap.cal_predicted, snap.cal_y, snap.cal_frame, new
    )
    next_snap = replace(
        snap,
        settings=new,
        hash=digest,
        preds=preds,
        evaluation=backtest.evaluate(preds, new),
        crisis=crisis.replay(preds, new, digest),
        calibration=_observe_live(calibration, snap.live, new),
        mkt=snap.mkt,
    )
    return _with_valuations(next_snap)


@dataclass(frozen=True)
class Preview:
    new_hash: str
    reload: str
    coverage_before: float
    coverage_after: float
    width_before: float
    width_after: float
    tiers_before: dict[str, int]
    tiers_after: dict[str, int]
    elapsed_ms: float


GENERATOR_SECTIONS = frozenset(
    {"market", "rates", "spreads", "regime", "scenarios", "ratings", "arrivals", "noise"}
)


def _command(changes: Mapping[str, Any]) -> str:
    """The `make run` line that applies cold changes. Generator settings only take effect when
    the market is generated rather than read from the committed sample."""
    pairs = {f"YUBI__{k.replace('.', '__')}": v for k, v in changes.items()}
    if any(k.split(".")[0] in GENERATOR_SECTIONS for k in changes):
        pairs.setdefault("YUBI__data__source", "synthetic")
    return "make run " + " ".join(f"{k}={v}" for k, v in pairs.items())


def _checked(snap: Snapshot, changes: Mapping[str, Any]) -> tuple[str, Settings]:
    cls = reload_class(changes)
    if cls == "cold":
        cold = [k for k in changes if _leaf_class(k) == "cold"]
        raise ColdChange(cold, _command({k: changes[k] for k in cold}))
    return cls, with_changes(snap.settings, changes)


def preview(snap: Snapshot, changes: Mapping[str, Any]) -> Preview:
    started = time.perf_counter()
    cls, new = _checked(snap, changes)
    after = recompute(snap, new)
    return Preview(
        after.hash,
        cls,
        snap.evaluation.overall.coverage,
        after.evaluation.overall.coverage,
        snap.evaluation.overall.mean_width,
        after.evaluation.overall.mean_width,
        tier_counts(snap),
        tier_counts(after),
        (time.perf_counter() - started) * 1000,
    )


def apply(changes: Mapping[str, Any]) -> tuple[Snapshot, str, float]:
    """Apply hot or warm changes; returns the new snapshot, the previous hash, elapsed ms."""
    started = time.perf_counter()
    with _lock:
        snap = get()
        _, new = _checked(snap, changes)
        after = recompute(snap, new)
        entry = HistoryEntry(datetime.now().astimezone(), "apply", after.hash, dict(changes), new)
        after = replace(after, history=(*snap.history, entry))
        set_current(after)
    log.event(
        logger,
        "config_apply",
        logging.INFO,
        old=snap.hash,
        new=after.hash,
        keys=sorted(changes),
    )
    return after, snap.hash, (time.perf_counter() - started) * 1000


def rollback() -> tuple[Snapshot, str, float]:
    """Return to the settings in force before the last apply, keeping every ingested trade."""
    started = time.perf_counter()
    with _lock:
        snap = get()
        undo: list[Settings] = []
        current = snap.history[0].settings
        for entry in snap.history[1:]:
            if entry.action == "apply":
                undo.append(current)
            elif undo:
                undo.pop()
            current = entry.settings
        if not undo:
            raise InvalidChange("nothing to roll back")
        previous = undo[-1]
        after = recompute(snap, previous)
        entry = HistoryEntry(datetime.now().astimezone(), "rollback", after.hash, {}, previous)
        after = replace(after, history=(*snap.history, entry))
        set_current(after)
    log.event(logger, "config_rollback", logging.INFO, old=snap.hash, new=after.hash)
    return after, snap.hash, (time.perf_counter() - started) * 1000


def config_fields(settings: Settings) -> list[dict[str, Any]]:
    """Every scalar or list setting of the shown sections, with its reload class and bounds."""
    out: list[dict[str, Any]] = []
    dumped = settings.model_dump(mode="json")
    for section in CONFIG_SECTIONS:
        node = Settings.model_fields[section].annotation
        _walk(node, dumped[section], section, out)
    return out


def _walk(node: Any, value: Any, prefix: str, out: list[dict[str, Any]]) -> None:
    for name, field in node.model_fields.items():
        path = f"{prefix}.{name}"
        child = value[name]
        if hasattr(field.annotation, "model_fields"):
            _walk(field.annotation, child, path, out)
            continue
        extra = field.json_schema_extra
        reload = str(extra["reload"]) if isinstance(extra, dict) and "reload" in extra else "cold"
        low = high = None
        for item in field.metadata:
            low = getattr(item, "ge", getattr(item, "gt", low))
            high = getattr(item, "le", getattr(item, "lt", high))
        if isinstance(child, bool):
            kind = "boolean"
        elif isinstance(child, int):
            kind = "integer"
        elif isinstance(child, float):
            kind = "number"
        elif isinstance(child, list):
            kind = "array"
        elif isinstance(child, str):
            kind = "string"
        else:
            continue
        out.append(
            {
                "key": path,
                "value": child,
                "type": kind,
                "reload": reload,
                "min": float(low) if low is not None else None,
                "max": float(high) if high is not None else None,
                "description": path.replace(".", " ").replace("_", " "),
            }
        )


# ------------------------------------------------------------------------------- overview


def curve_points(curve: CurveFit, tenors: Sequence[float]) -> list[tuple[float, float]]:
    zero = zero_rate(curve, np.asarray(tenors, dtype=np.float64)) * PERCENT
    return [(float(t), float(z)) for t, z in zip(tenors, zero, strict=True)]


def library_versions() -> dict[str, str]:
    return {name: metadata.version(name) for name in LIBRARIES}


# ---------------------------------------------------------------------------- live ingest


def _spread_of(snap: Snapshot, isin: str, trade_ts: datetime, price: str, notional: float) -> float:
    """z-spread of one live print over the latest curve on or before its date."""
    day = trade_ts.date()
    curves = snap.mkt.curves
    usable = [d for d in curves if d <= day]
    if not usable:
        raise TradeRejected("no curve on or before the trade date")
    bond = snap.market.bonds[snap.market.bonds["isin"] == isin]
    one = pd.DataFrame(
        {
            "trade_id": ["live"],
            "isin": [isin],
            "trade_ts": [pd.Timestamp(trade_ts)],
            "price": [price],
            "notional_cr": [notional],
            "is_inter_scheme": [False],
        }
    )
    md = MarketData(
        bond, one, snap.market.gsec_quotes.iloc[:0], snap.market.ratings, snap.market.holidays
    )
    priced = trade_spreads(md, {day: curves[max(usable)]}, snap.cal, snap.settings)
    if priced.spreads.empty:
        raise TradeRejected(str(priced.rejected["reason"].iloc[0]))
    return float(priced.spreads["z_bp"].iloc[0])


def _is_eligible(
    snap: Snapshot, isin: str, day: date, z: float, notional: float, inter_scheme: bool
) -> bool:
    """The §3.5 filter on one print, with the bond's eligible daily spreads as its history."""
    history = snap.daily[snap.daily["isin"] == isin]
    frame = pd.DataFrame(
        {
            "trade_id": [f"h{k}" for k in range(len(history))] + ["live"],
            "isin": isin,
            "date": [*history["date"], pd.Timestamp(day)],
            "ts": [*history["date"], pd.Timestamp(day)],
            "z_bp": [*history["s_bp"], z],
            "notional_cr": [*history["notional"], notional],
            "is_inter_scheme": [False] * len(history) + [inter_scheme],
        }
    )
    return bool(eligible(frame, snap.cal, snap.settings).iloc[-1])


def ingest(trade: Mapping[str, Any]) -> Ingested:
    """Value, judge and (if eligible) absorb one live print. Idempotent per trade_id."""
    with _lock:
        snap = get()
        trade_id = str(trade["trade_id"])
        if trade_id in snap.seen:
            return replace(snap.seen[trade_id], duplicate=True)
        isin, ts = str(trade["isin"]), trade["trade_ts"]
        if isin not in snap.hist.uni.isin_code:
            log.event(
                logger, "trade_rejected", logging.WARNING, trade_id=trade_id, reason="unknown_isin"
            )
            raise UnknownIsin(isin)
        if ts.tzinfo is None:
            log.event(
                logger, "trade_rejected", logging.WARNING, trade_id=trade_id, reason="no_timezone"
            )
            raise TradeRejected(f"trade {trade_id} needs a time zone on trade_ts")
        if ts < snap.last_ts:
            log.event(
                logger, "trade_rejected", logging.WARNING, trade_id=trade_id, reason="out_of_order"
            )
            raise OutOfOrder(f"trade {trade_id} is older than the latest trade at {snap.last_ts}")
        if ts.date() > pd.Timestamp(snap.hist.uni.grid[-1]).date():
            log.event(
                logger,
                "trade_rejected",
                logging.WARNING,
                trade_id=trade_id,
                reason="outside_window",
            )
            raise TradeRejected(f"trade {trade_id} is dated after the live window")
        try:
            result, after = _absorb(snap, trade_id, isin, ts, str(trade["clean_price"]), trade)
        except TradeRejected as err:
            log.event(logger, "trade_rejected", logging.WARNING, trade_id=trade_id, reason=str(err))
            raise
        set_current(after)
        return result


def _absorb(
    snap: Snapshot, trade_id: str, isin: str, ts: datetime, price: str, trade: Mapping[str, Any]
) -> tuple[Ingested, Snapshot]:
    notional, inter = float(trade["notional_cr"]), bool(trade["is_inter_scheme"])
    day = resolve_day(snap, ts.date())
    z = _spread_of(snap, isin, ts, price, notional)
    ok = _is_eligible(snap, isin, day, z, notional, inter)
    before, frame_before = value_at(snap, [isin], day, explain=False, fan=False)
    band = before[0].band if before else None
    covered = None if band is None or not ok else band.spread_bp[0] <= z <= band.spread_bp[1]
    new = snap
    cell, q = "ineligible", (float("nan"), float("nan"))
    rating = str(frame_before["rating"].iloc[0]) if len(frame_before) else ""
    if ok:
        new, cell, q = _add_eligible(snap, isin, day, z, notional)
    nxt = resolve_day(new, _next_working(new, day))
    valuation, frame = value_at(new, [isin], nxt)
    if not valuation:
        raise TradeRejected("the bond has no valuation after this trade")
    result = Ingested(
        trade_id,
        False,
        ok,
        covered,
        cell,
        q if ok else _tracker_q(new, isin, nxt),
        valuation[0],
        str(frame["rating"].iloc[0]) if len(frame) else rating,
    )
    seen = {**snap.seen, trade_id: result}
    log.event(
        logger,
        "trade_ingested",
        logging.INFO,
        trade_id=trade_id,
        isin=isin,
        eligible=ok,
        covered=covered,
        spread_bp=round(z, 3),
    )
    return result, replace(new, seen=seen, last_ts=ts)


def _next_working(snap: Snapshot, day: date) -> date:
    grid = snap.hist.uni.grid
    position = int(np.searchsorted(grid, np.datetime64(day), side="right"))
    nxt: date = pd.Timestamp(grid[min(position, len(grid) - 1)]).date()
    return nxt


def _tracker_q(snap: Snapshot, isin: str, day: date) -> tuple[float, float]:
    frame = features_for(snap, [isin], day)
    if frame.empty:
        return float("nan"), float("nan")
    rating, stale = engine.cells(frame, snap.settings)
    alpha = snap.settings.conformal.alpha
    table = snap.calibration.tables[alpha]
    key = table.key(int(rating[0]), int(stale[0]))
    pair = snap.calibration.trackers[alpha].q.get(key, (float("nan"), float("nan")))
    return float(pair[0]), float(pair[1])


def _add_eligible(
    snap: Snapshot, isin: str, day: date, z: float, notional: float
) -> tuple[Snapshot, str, tuple[float, float]]:
    """Fold an eligible print into the day's row, rebuild the history tables, and feed the
    trackers the outcome against the band that was in force before the print."""
    s, stamp = snap.settings, pd.Timestamp(day)
    frame = features_for(snap, [isin], day)
    same = (snap.daily["isin"] == isin) & (snap.daily["date"] == stamp)
    if same.any():
        old = snap.daily[same].iloc[0]
        total = float(old["notional"]) + notional
        mean = (float(old["s_bp"]) * float(old["notional"]) + z * notional) / total
        count = int(old["n_trades"]) + 1
        rest = snap.daily[~same]
    else:
        total, mean, count, rest = notional, z, 1, snap.daily
    row = pd.DataFrame(
        {"isin": [isin], "date": [stamp], "weighted": [mean * total], "n_trades": [count],
         "notional": [total], "s_bp": [mean]}
    )  # fmt: skip
    new_daily = pd.concat([rest, row], ignore_index=True)[list(snap.daily.columns)]
    new_daily = new_daily.sort_values(["isin", "date"], kind="stable").reset_index(drop=True)
    store = PitStore(new_daily, snap.market.ratings)
    queries = new_daily[["isin", "date"]]
    rating_at = store.rating_before(
        queries.assign(issuer_id=queries["isin"].map(snap.hist.uni.bonds["issuer_id"]))[
            ["issuer_id", "date"]
        ]
    )["rating"]
    hist = build_history(new_daily, rating_at, rating_events(snap.market.ratings), snap.hist.uni, s)
    mkt = Market(hist.uni, snap.mkt.curves, snap.cal, matrix_table(hist, s), matrix_counts(hist, s))
    own = build_rows(
        pd.DataFrame({"isin": [isin], "date": [stamp], "rating": frame["rating"].to_numpy()[:1],
                      "s_next": [mean]}),
        snap.store.last_before(pd.DataFrame({"isin": [isin], "date": [stamp]})),
        snap.hist,
        s,
        residuals=snap.rows,
    )  # fmt: skip
    rows = snap.rows
    live = snap.live
    calibration = snap.calibration
    cell, q = "n/a", (float("nan"), float("nan"))
    if len(own):
        predicted = model.predict(calibration.models, own)
        low, high = predicted.low, predicted.high
        y = np.array([mean])
        rating, stale = engine.cells(own, s)
        alpha = s.conformal.alpha
        table = calibration.tables[alpha]
        key = table.key(int(rating[0]), int(stale[0]))
        labels = engine.labels_of(s)
        cell = labels.span(key)
        kept = rows[~((rows["isin"] == isin) & (rows["date"] == stamp))]
        rows = pd.concat([kept, own], ignore_index=True)
        same_day = (live["isin"] == isin) & (live["date"] == stamp) if len(live) else live.index < 0
        live = pd.concat(
            [live[~same_day], own.assign(low=low, high=high, y_true=y)], ignore_index=True
        )
        calibration = _observe_live(
            engine.calibrate_cached(
                calibration.models, snap.cal_predicted, snap.cal_y, snap.cal_frame, s
            ),
            live,
            s,
        )
        pair = calibration.trackers[alpha].q.get(key, (float("nan"), float("nan")))
        q = (float(pair[0]), float(pair[1]))
    moved = replace(
        snap, daily=new_daily, store=store, hist=hist, mkt=mkt, rows=rows, live=live,
        calibration=calibration,
    )  # fmt: skip
    return _refresh(moved, isin), cell, q


# ------------------------------------------------------------------------------ read models


def overview(snap: Snapshot, day: date) -> dict[str, Any]:
    """Curve, sector x rating heatmap, activity and top movers on `day`, as the API shapes them."""
    s = snap.settings
    grid = snap.hist.uni.grid
    pos = int(np.searchsorted(grid, np.datetime64(day), side="left"))
    earlier = max(pos - s.api.overview_lookback_days, 0)
    curves = snap.mkt.curves
    prev_day = pd.Timestamp(grid[earlier]).date()

    def curve(on: date) -> dict[str, Any]:
        fit = curves[on]
        return {
            "date": on,
            "model": "NS",
            "rmse_bp": fit.rmse_bp,
            "points": [
                {"tenor_years": t, "zero_pct": z}
                for t, z in curve_points(fit, s.api.curve_tenors_years)
            ],
        }

    buckets = list(s.conformal.rating_buckets)
    counts = snap.catalog.groupby(["sector", "rating_bucket"]).size()
    heat = []
    for si, sector in enumerate(SECTORS):
        for bi, bucket in enumerate(buckets):
            now = snap.hist.cell_index[min(pos, len(grid) - 1), si * len(buckets) + bi]
            then = snap.hist.cell_index[earlier, si * len(buckets) + bi]
            if np.isfinite(now):
                heat.append(
                    {
                        "sector": sector,
                        "rating_bucket": bucket,
                        "spread_bp": float(now),
                        "change_bp": float(now - then) if np.isfinite(then) else 0.0,
                        "n_bonds": int(counts.get((sector, bucket), 0)),
                    }
                )
    today = snap.daily[snap.daily["date"] == pd.Timestamp(day)]
    last = snap.store.last_before(today[["isin", "date"]])
    moves = (today["s_bp"].to_numpy() - last["s_bp"].to_numpy()) if len(today) else np.zeros(0)
    order = np.argsort(-np.nan_to_num(np.abs(moves)), kind="stable")[: s.api.top_movers]
    book = snap.catalog.set_index("isin")
    movers = []
    for k in order:
        isin = str(today["isin"].iloc[k])
        if isin not in book.index or not np.isfinite(moves[k]):
            continue
        info = book.loc[isin]
        movers.append(
            {
                "isin": isin,
                "issuer": str(info["issuer"]),
                "rating": str(info["rating"]),
                "sector": str(info["sector"]),
                "spread_bp": float(today["s_bp"].iloc[k]),
                "change_bp": float(moves[k]),
                "tier": str(info["tier"]),
            }
        )
    return {
        "curve": curve(day),
        "curve_prev": curve(prev_day),
        "spread_heatmap": heat,
        "traded_today": int(len(today)),
        "universe_size": len(snap.catalog),
        "top_movers": movers,
    }


def bond_history(snap: Snapshot, isin: str) -> dict[str, Any]:
    """The bond's prints (with ineligible ones marked) and the bands issued on its trading days."""
    trades = snap.market.trades[snap.market.trades["isin"] == isin]
    spread = snap.spreads.set_index("trade_id")["z_bp"]
    kept = set(snap.spreads.loc[snap.mask.to_numpy(), "trade_id"])
    out = []
    for _, t in trades.sort_values(["trade_ts", "trade_id"], kind="stable").iterrows():
        if t["trade_id"] not in spread.index:
            continue
        out.append(
            {
                "trade_ts": t["trade_ts"],
                "clean_price": str(t["price"]),
                "spread_bp": float(spread[t["trade_id"]]),
                "notional_cr": float(t["notional_cr"]),
                "eligible": t["trade_id"] in kept,
            }
        )
    frame = snap.preds.frame
    band = snap.preds.bands[snap.settings.conformal.alpha]
    kind = backtest.shipped_kind(snap.settings)
    lower, upper = band[f"{kind}_lo"].to_numpy(), band[f"{kind}_hi"].to_numpy()
    dates, median = frame["date"].to_numpy(), frame["median"].to_numpy()
    bands = [
        {
            "date": pd.Timestamp(dates[i]).date(),
            "median_bp": float(median[i]),
            "lower_bp": float(lower[i]),
            "upper_bp": float(upper[i]),
        }
        for i in np.flatnonzero((frame["isin"] == isin).to_numpy())
        if np.isfinite(lower[i])
    ]
    return {"trades": out[-snap.settings.api.max_page :], "bands": bands}
