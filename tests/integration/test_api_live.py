"""The real API over a snapshot built from the committed sample: every endpoint, config
preview/apply/rollback (I18), batch (I14), quote checks (I21) and live trades (I17)."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta, timezone
from decimal import Decimal
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from valuation import engine, state
from valuation.api import schemas
from valuation.api.app import app
from valuation.pricing import settlement_date

IST = timezone(timedelta(hours=5, minutes=30))


@pytest.fixture(scope="module")
def original(built_snapshot: state.Snapshot) -> Iterator[state.Snapshot]:
    yield built_snapshot
    state._current = None  # noqa: SLF001


@pytest.fixture(autouse=True)
def fresh(original: state.Snapshot) -> Iterator[None]:
    """Every test starts from the freshly built snapshot, whatever the previous one did."""
    state.set_current(original)
    state._alpha_cache.clear()  # noqa: SLF001
    yield
    state.set_current(original)


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def liquid(original: state.Snapshot) -> str:
    """A bond with many eligible days, so its history gives a real band and an anchor."""
    counts = original.daily.groupby("isin").size().sort_values(ascending=False)
    for isin in counts.index:
        if isin in original.valuations and original.valuations[isin].status == "ok":
            return str(isin)
    raise AssertionError("no liquid bond with a band")


def _trade(snapshot: state.Snapshot, isin: str, k: int, **extra: Any) -> dict[str, Any]:
    """A print at the bond's own valued price, `k` minutes after the latest print in the data."""
    price = snapshot.valuations[isin].clean_price
    stamp = snapshot.last_ts + timedelta(minutes=k)
    return {
        "trade_id": f"LIVE-{isin}-{k}",
        "isin": isin,
        "trade_ts": stamp.isoformat(),
        "clean_price": format(price, "f"),
        "notional_cr": 25.0,
        "is_inter_scheme": False,
        **extra,
    }


def test_every_endpoint_answers_live_with_its_contract_model(
    client: TestClient, liquid: str, original: state.Snapshot
) -> None:
    models: dict[str, type[Any]] = {
        "/v1/health": schemas.Health,
        "/v1/model/info": schemas.ModelInfo,
        "/v1/market/overview": schemas.MarketOverview,
        "/v1/bonds": schemas.BondList,
        f"/v1/bonds/{liquid}/valuation": schemas.Valuation,
        f"/v1/bonds/{liquid}/history": schemas.BondHistory,
        "/v1/calibration/summary": schemas.CalibrationSummary,
        "/v1/crisis/replay": schemas.CrisisReplay,
        "/v1/config": schemas.ConfigView,
        "/v1/config/history": schemas.ConfigHistory,
    }
    for path, model in models.items():
        response = client.get(path)
        assert response.status_code == 200, (path, response.text)
        body = model.model_validate(response.json())
        assert body.meta.config_hash == original.hash
        assert body.meta.as_of == original.as_of
    listed = schemas.BondList.model_validate(client.get("/v1/bonds").json())
    assert listed.total == len(original.valuations) and len(listed.items) == 50


def test_bond_list_filters_and_pages(client: TestClient, original: state.Snapshot) -> None:
    rated = original.catalog["rating"].iloc[0]
    body = client.get("/v1/bonds", params={"rating": rated, "limit": 5}).json()
    assert body["total"] == int((original.catalog["rating"] == rated).sum())
    assert {item["rating"] for item in body["items"]} == {rated}
    first = client.get("/v1/bonds", params={"limit": 3}).json()["items"]
    second = client.get("/v1/bonds", params={"limit": 3, "offset": 3}).json()["items"]
    assert not {i["isin"] for i in first} & {i["isin"] for i in second}
    part = original.catalog["isin"].iloc[7][4:9]
    found = client.get("/v1/bonds", params={"q": part}).json()
    assert found["total"] >= 1


def test_valuation_is_consistent_with_its_own_band_and_evidence(
    client: TestClient, liquid: str
) -> None:
    body = schemas.Valuation.model_validate(client.get(f"/v1/bonds/{liquid}/valuation").json())
    assert body.band is not None
    low, high = body.band.spread_bp
    assert low <= body.point.spread_bp <= high
    assert Decimal(body.band.clean_price[0]) <= Decimal(body.point.clean_price)
    assert Decimal(body.point.clean_price) <= Decimal(body.band.clean_price[1])
    assert [f.horizon_days for f in body.fan] == [0, 5, 20, 60]
    assert body.fan[0].band == body.band
    wide = client.get(f"/v1/bonds/{liquid}/valuation", params={"alpha": 0.05}).json()
    assert wide["band"]["spread_bp"][0] <= low and wide["band"]["spread_bp"][1] >= high


def test_errors_use_the_contract_envelope(client: TestClient) -> None:
    missing = client.get("/v1/bonds/NOPE/valuation")
    assert missing.status_code == 404 and missing.json()["code"] == "not_found"
    cold = client.post("/v1/config/preview", json={"changes": {"market.n_issuers": 5}})
    assert cold.status_code == 409 and cold.json()["code"] == "cold_change"
    assert (
        "make run YUBI__market__n_issuers=5 YUBI__data__source=synthetic" in cold.json()["message"]
    )
    lot = client.post("/v1/config/apply", json={"changes": {"eligibility.min_lot_cr": 50}}).json()
    assert (
        "data__source" not in lot["message"]
        and "YUBI__eligibility__min_lot_cr=50" in lot["message"]
    )
    unknown = client.post("/v1/config/apply", json={"changes": {"conformal.nope": 1}})
    assert unknown.status_code == 422 and unknown.json()["code"] == "invalid_input"
    bad = client.post("/v1/config/apply", json={"changes": {"conformal.alpha": 0.9}})
    assert bad.status_code == 422
    assert client.post("/v1/config/rollback").status_code == 422


def test_I18_apply_then_rollback_restores_the_hash_and_the_valuation(
    client: TestClient,
    liquid: str,
    original: state.Snapshot,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(logging.getLogger("valuation"), "propagate", True)
    before = client.get(f"/v1/bonds/{liquid}/valuation").json()
    preview = schemas.ConfigPreview.model_validate(
        client.post("/v1/config/preview", json={"changes": {"conformal.alpha": 0.05}}).json()
    )
    assert preview.reload == "hot" and preview.new_config_hash != original.hash
    assert preview.coverage_after > preview.coverage_before
    assert preview.width_bp_after > preview.width_bp_before
    assert sum(preview.tier_counts_after.values()) == sum(preview.tier_counts_before.values())
    assert state.get().hash == original.hash  # a preview changes nothing
    with caplog.at_level(logging.INFO, logger="valuation.state"):
        applied = client.post("/v1/config/apply", json={"changes": {"conformal.alpha": 0.05}})
        assert applied.status_code == 200 and applied.json()["previous_hash"] == original.hash
        assert applied.json()["meta"]["config_hash"] == preview.new_config_hash
        during = client.get(f"/v1/bonds/{liquid}/valuation").json()
        assert during["band"]["level"] == pytest.approx(0.95)
        rolled = client.post("/v1/config/rollback")
    assert rolled.json()["meta"]["config_hash"] == original.hash
    assert client.get(f"/v1/bonds/{liquid}/valuation").json() == before
    history = client.get("/v1/config/history").json()["entries"]
    assert [e["action"] for e in history] == ["initial", "apply", "rollback"]
    messages = [r.getMessage() for r in caplog.records]
    assert "config_apply" in messages and "config_rollback" in messages
    apply_fields = next(r for r in caplog.records if r.getMessage() == "config_apply").fields  # type: ignore[attr-defined]
    assert apply_fields["keys"] == ["conformal.alpha"] and apply_fields["old"] == original.hash


def test_a_warm_change_rebuckets_without_a_refit(
    client: TestClient, original: state.Snapshot
) -> None:
    changes = {"conformal.staleness_edges_days": [0, 10, 40]}
    preview = client.post("/v1/config/preview", json={"changes": changes}).json()
    assert preview["reload"] == "warm" and preview["new_config_hash"] != original.hash
    assert client.post("/v1/config/apply", json={"changes": changes}).status_code == 200
    cell = client.get("/v1/calibration/summary").json()["cells"][0]["group"]
    assert cell.split(" | ")[1] in {"0-10d", "10-40d", "40d+"}


def test_I14_batch_rows_equal_single_valuations_in_any_order(
    client: TestClient, original: state.Snapshot
) -> None:
    isins = list(original.catalog["isin"].iloc[:6]) + ["INE0UNKNOWN0"]
    holdings = [{"isin": i, "face_inr": str(1_000_000 * (k + 1))} for k, i in enumerate(isins)]
    forward = schemas.BatchResponse.model_validate(
        client.post("/v1/valuations/batch", json={"holdings": holdings}).json()
    )
    backward = schemas.BatchResponse.model_validate(
        client.post("/v1/valuations/batch", json={"holdings": holdings[::-1]}).json()
    )
    assert forward.nav == backward.nav
    assert {r.isin: r for r in forward.rows} == {r.isin: r for r in backward.rows}
    total = Decimal(0)
    for row in forward.rows:
        if row.status == "unknown_isin":
            assert row.value_inr is None
            continue
        single = client.get(f"/v1/bonds/{row.isin}/valuation").json()
        units = Decimal(row.face_inr) / 100
        if single["status"] == "ok":
            assert row.value_inr == format(
                (units * Decimal(single["point"]["clean_price"])).quantize(Decimal("0.01")), "f"
            )
            total += units * Decimal(single["point"]["clean_price"])
        else:
            assert row.value_inr is None
    assert Decimal(forward.nav.value_inr) == total.quantize(Decimal("0.01"))
    assert forward.nav.n_excluded >= 1
    assert forward.elapsed_ms > 0


def test_I21_a_price_and_its_equivalent_yield_give_one_verdict(
    client: TestClient, liquid: str
) -> None:
    valuation = client.get(f"/v1/bonds/{liquid}/valuation").json()
    low_price, high_price = (Decimal(p) for p in valuation["band"]["clean_price"])
    cases = [
        low_price - Decimal("3"),  # priced below the band: wide spread, cheap
        (low_price + high_price) / 2,  # inside
        high_price + Decimal("3"),  # priced above the band: tight spread, rich
    ]
    verdicts = []
    for price in cases:
        by_price = client.post(
            "/v1/quotes/check", json={"isin": liquid, "clean_price": format(price, "f")}
        ).json()
        by_yield = client.post(
            "/v1/quotes/check",
            json={"isin": liquid, "yield_pct": by_price["quote"]["yield_pct"]},
        ).json()
        assert by_price["verdict"] == by_yield["verdict"]
        assert abs(by_price["quote"]["spread_bp"] - by_yield["quote"]["spread_bp"]) < 1e-6
        gaps = (by_price["gap_bp"], by_yield["gap_bp"])
        assert abs(gaps[0] - gaps[1]) < 1e-6
        verdicts.append(by_price)
    assert [v["verdict"] for v in verdicts] == ["cheap", "inside", "rich"]
    assert verdicts[2]["gap_bp"] < 0 < verdicts[0]["gap_bp"]
    assert verdicts[1]["gap_bp"] == 0 and 0 <= verdicts[1]["band_position"] <= 1
    assert verdicts[0]["band_position"] is None
    for item in verdicts:
        schemas.QuoteCheck.model_validate(item)


def test_I21_a_quote_at_either_shown_band_price_is_inside(client: TestClient, liquid: str) -> None:
    valuation = client.get(f"/v1/bonds/{liquid}/valuation").json()
    for edge in valuation["band"]["clean_price"]:
        by_price = client.post(
            "/v1/quotes/check", json={"isin": liquid, "clean_price": edge}
        ).json()
        by_yield = client.post(
            "/v1/quotes/check", json={"isin": liquid, "yield_pct": by_price["quote"]["yield_pct"]}
        ).json()
        assert by_price["verdict"] == by_yield["verdict"] == "inside"
        assert by_price["gap_bp"] == by_yield["gap_bp"] == 0
        assert 0 <= by_price["band_position"] <= 1


def test_a_backtest_without_the_shock_names_the_setting_to_change(
    client: TestClient, original: state.Snapshot
) -> None:
    state.set_current(replace(original, crisis=None))
    body = client.get("/v1/crisis/replay").json()
    assert body["code"] == "not_found" and "YUBI__scenarios__ilfs__start_date" in body["message"]


def test_quote_on_a_bond_without_a_band_is_no_band(
    client: TestClient, liquid: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = state.value_at

    def without_band(*args: Any, **kwargs: Any) -> Any:
        valued, frame = real(*args, **kwargs)
        return [
            replace(v, status="insufficient_evidence", band=None, fan=(), tier="challenge")
            for v in valued
        ], frame

    monkeypatch.setattr(state, "value_at", without_band)
    body = client.post("/v1/quotes/check", json={"isin": liquid, "yield_pct": 8}).json()
    assert body["verdict"] == "no_band" and body["gap_bp"] is None
    assert body["band_position"] is None and body["tier"] == "challenge"


def test_a_bad_quote_is_rejected_and_too_small_an_alpha_is_refused(
    client: TestClient, liquid: str, original: state.Snapshot
) -> None:
    assert client.post("/v1/quotes/check", json={"isin": "NOPE", "yield_pct": 8}).status_code == 404
    both = client.post(
        "/v1/quotes/check", json={"isin": liquid, "yield_pct": 8, "clean_price": "99"}
    )
    assert both.status_code == 422
    refused = client.post("/v1/config/apply", json={"changes": {"conformal.alpha": 0.0005}})
    assert refused.status_code == 422 and "too small" in refused.json()["message"]
    assert state.get().hash == original.hash
    assert client.get("/v1/calibration/summary", params={"alpha": 0.0005}).status_code == 422
    assert (
        client.post("/v1/config/apply", json={"changes": {"logging.level": "DEBUG"}}).status_code
        == 409
    )


def test_an_eligible_trade_moves_the_tracker_and_is_idempotent(
    client: TestClient,
    liquid: str,
    original: state.Snapshot,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(logging.getLogger("valuation"), "propagate", True)
    trade = _trade(original, liquid, 1)
    with caplog.at_level(logging.INFO, logger="valuation.state"):
        first = client.post("/v1/trades", json=trade)
        again = client.post("/v1/trades", json=trade)
    assert first.status_code == 200, first.text
    body = schemas.TradeIngested.model_validate(first.json())
    assert body.eligible and not body.duplicate and body.covered is True
    assert body.valuation.meta.as_of > original.as_of  # valued on the next working day
    twin = schemas.TradeIngested.model_validate(again.json())
    assert twin.duplicate and twin.model_dump(exclude={"duplicate"}) == body.model_dump(
        exclude={"duplicate"}
    )
    assert len(state.get().seen) == 1
    assert any(r.getMessage() == "trade_ingested" for r in caplog.records)


def test_ineligible_prints_never_move_a_band(
    client: TestClient, liquid: str, original: state.Snapshot
) -> None:
    before = client.get(f"/v1/bonds/{liquid}/valuation").json()
    small = client.post(
        "/v1/trades", json=_trade(original, liquid, 2, notional_cr=1.0, trade_id="S1")
    )
    inter = client.post(
        "/v1/trades", json=_trade(original, liquid, 3, is_inter_scheme=True, trade_id="S2")
    )
    for response in (small, inter):
        assert response.status_code == 200 and response.json()["eligible"] is False
        assert response.json()["covered"] is None
    after = client.get(f"/v1/bonds/{liquid}/valuation").json()
    assert after["band"] == before["band"] and after["point"] == before["point"]
    assert state.get().daily.equals(original.daily)


def test_out_of_order_and_unknown_trades_are_refused_and_logged(
    client: TestClient,
    liquid: str,
    original: state.Snapshot,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(logging.getLogger("valuation"), "propagate", True)
    assert (
        client.post("/v1/trades", json=_trade(original, liquid, 30, trade_id="LATE")).status_code
        == 200
    )
    with caplog.at_level(logging.INFO, logger="valuation.state"):
        old = client.post("/v1/trades", json=_trade(original, liquid, 5, trade_id="EARLY"))
        ghost = client.post("/v1/trades", json={**_trade(original, liquid, 31), "isin": "NOPE"})
    assert old.status_code == 409 and old.json()["code"] == "out_of_order"
    assert ghost.status_code == 404
    rejected = [r for r in caplog.records if r.getMessage() == "trade_rejected"]
    assert rejected and rejected[0].fields["reason"] == "out_of_order"  # type: ignore[attr-defined]


def test_I17_concurrent_ingests_equal_the_same_trades_ingested_one_by_one(
    liquid: str, original: state.Snapshot
) -> None:
    others = [
        i for i in original.valuations if i != liquid and original.valuations[i].status == "ok"
    ][:3]
    trades = [_trade(original, i, k + 1) for k, i in enumerate([liquid, *others])]

    def post(trade: dict[str, Any]) -> int:
        return TestClient(app).post("/v1/trades", json=trade).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(post, trades))
    assert set(codes) <= {200, 409}
    concurrent = state.get()
    accepted = list(concurrent.seen)  # acceptance order = the serial order the lock enforced
    assert accepted and len(accepted) == codes.count(200)
    state.set_current(original)
    by_id = {t["trade_id"]: t for t in trades}
    client = TestClient(app)
    for trade_id in accepted:
        assert client.post("/v1/trades", json=by_id[trade_id]).status_code == 200
    sequential = state.get()
    alpha = original.settings.conformal.alpha
    assert concurrent.calibration.trackers[alpha].q == sequential.calibration.trackers[alpha].q
    assert concurrent.daily.equals(sequential.daily)
    assert concurrent.valuations == sequential.valuations
    assert list(concurrent.seen) == list(sequential.seen)


@pytest.mark.parametrize(
    "key,value",
    [
        ("eligibility.min_lot_cr", 50),
        ("eligibility.outlier_sd", 3),
        ("conformal.calibration_days", 60),
        ("conformal.rating_buckets", {"AAA": ["AAA"], "rest": ["AA+"]}),
    ],
)
def test_settings_that_need_a_refit_are_refused_not_silently_ignored(
    client: TestClient, key: str, value: Any
) -> None:
    response = client.post("/v1/config/apply", json={"changes": {key: value}})
    assert response.status_code == 409 and response.json()["code"] == "cold_change"


def test_I18_two_rollbacks_walk_back_through_two_applies(
    client: TestClient, original: state.Snapshot
) -> None:
    first = client.post("/v1/config/apply", json={"changes": {"conformal.alpha": 0.05}}).json()
    second = client.post("/v1/config/apply", json={"changes": {"conformal.alpha": 0.2}}).json()
    hashes = [first["meta"]["config_hash"], second["meta"]["config_hash"]]
    assert len({original.hash, *hashes}) == 3
    assert client.post("/v1/config/rollback").json()["meta"]["config_hash"] == hashes[0]
    assert client.post("/v1/config/rollback").json()["meta"]["config_hash"] == original.hash
    assert client.post("/v1/config/rollback").status_code == 422


def test_historic_and_future_prints_are_refused(
    client: TestClient, liquid: str, original: state.Snapshot
) -> None:
    old = _trade(original, liquid, 1, trade_id="OLD")
    old["trade_ts"] = "2018-06-01T10:00:00+05:30"
    future = _trade(original, liquid, 1, trade_id="FUT")
    future["trade_ts"] = "2026-06-01T10:00:00+05:30"
    assert client.post("/v1/trades", json=old).status_code == 409
    assert client.post("/v1/trades", json=future).status_code == 422
    assert state.get().daily.equals(original.daily) and not state.get().seen


def test_a_burst_on_one_bond_day_moves_the_tracker_once_per_day(
    client: TestClient, liquid: str, original: state.Snapshot
) -> None:
    for k in (1, 2, 3):
        assert client.post("/v1/trades", json=_trade(original, liquid, k)).status_code == 200
    snap = state.get()
    assert len(snap.live) == 1
    fresh = state._observe_live(  # noqa: SLF001
        engine.calibrate_cached(
            original.calibration.models,
            original.cal_predicted,
            original.cal_y,
            original.cal_frame,
            original.settings,
        ),
        snap.live,
        original.settings,
    )
    alpha = original.settings.conformal.alpha
    assert snap.calibration.trackers[alpha].q == fresh.trackers[alpha].q


def test_unknown_isin_is_logged_as_rejected(
    client: TestClient,
    liquid: str,
    original: state.Snapshot,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(logging.getLogger("valuation"), "propagate", True)
    with caplog.at_level(logging.INFO, logger="valuation.state"):
        client.post("/v1/trades", json={**_trade(original, liquid, 1), "isin": "NOPE"})
    reasons = [r.fields["reason"] for r in caplog.records if r.getMessage() == "trade_rejected"]  # type: ignore[attr-defined]
    assert reasons == ["unknown_isin"]


@settings(
    max_examples=25, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(offset=st.floats(min_value=-0.03, max_value=0.03, allow_nan=False))
def test_I21_property_inside_means_the_quote_lies_between_the_band_prices(
    client: TestClient, liquid: str, offset: float
) -> None:
    valuation = client.get(f"/v1/bonds/{liquid}/valuation").json()
    low_price, high_price = (Decimal(p) for p in valuation["band"]["clean_price"])
    quote = Decimal(valuation["point"]["clean_price"]) * Decimal(repr(1 + offset))
    by_price = client.post(
        "/v1/quotes/check", json={"isin": liquid, "clean_price": format(quote, "f")}
    ).json()
    by_yield = client.post(
        "/v1/quotes/check", json={"isin": liquid, "yield_pct": by_price["quote"]["yield_pct"]}
    ).json()
    assert by_price["verdict"] == by_yield["verdict"]
    assert abs(by_price["gap_bp"] - by_yield["gap_bp"]) < 1e-6
    slack = Decimal("0.0002")
    if low_price + slack < quote < high_price - slack:
        assert by_price["verdict"] == "inside"
    if quote < low_price - slack:
        assert by_price["verdict"] == "cheap"
    if quote > high_price + slack:
        assert by_price["verdict"] == "rich"


def test_I17_concurrent_prints_with_one_timestamp_all_land_and_equal_the_serial_run(
    liquid: str, original: state.Snapshot
) -> None:
    stamp = original.last_ts + timedelta(minutes=5)
    trades = [
        {**_trade(original, liquid, 5, trade_id=f"SAME-{k}"), "trade_ts": stamp.isoformat()}
        for k in range(4)
    ]

    def post(trade: dict[str, Any]) -> int:
        return TestClient(app).post("/v1/trades", json=trade).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(post, trades)) == [200] * 4
    concurrent = state.get()
    assert len(concurrent.seen) == 4
    state.set_current(original)
    client = TestClient(app)
    for trade_id in concurrent.seen:
        assert (
            client.post(
                "/v1/trades", json=next(t for t in trades if t["trade_id"] == trade_id)
            ).status_code
            == 200
        )
    serial = state.get()
    assert concurrent.daily.equals(serial.daily) and concurrent.valuations == serial.valuations
    alpha = original.settings.conformal.alpha
    assert concurrent.calibration.trackers[alpha].q == serial.calibration.trackers[alpha].q


def test_I17_concurrent_duplicates_of_one_trade_id_are_absorbed_once(
    liquid: str, original: state.Snapshot
) -> None:
    trade = _trade(original, liquid, 1, trade_id="DUP")

    def post(_: int) -> dict[str, Any]:
        response = TestClient(app).post("/v1/trades", json=trade)
        assert response.status_code == 200
        body: dict[str, Any] = response.json()
        return body

    with ThreadPoolExecutor(max_workers=4) as pool:
        bodies = list(pool.map(post, range(4)))
    assert sorted(b["duplicate"] for b in bodies) == [False, True, True, True]
    assert list(state.get().seen) == ["DUP"]


def _maturing_inside_the_lag(snap: state.Snapshot) -> tuple[str, Any]:
    """A bond and the working day just before its maturity: the next settlement is on or past
    maturity, so no cash flow is left to price."""
    grid = snap.hist.uni.grid
    bonds = snap.hist.uni.bonds
    for isin, bond in bonds.iterrows():
        maturity = bond["maturity_date"].date()
        day = maturity - timedelta(days=1)
        while not snap.cal.is_working(day):
            day -= timedelta(days=1)
        if (
            pd.Timestamp(grid[1]).date() < day < pd.Timestamp(grid[-1]).date()
            and bond["issue_date"].date() <= day
            and settlement_date(day, snap.cal, snap.settings.pricing) >= maturity
        ):
            return str(isin), day
    raise AssertionError("the sample has no bond maturing on a working day inside the grid")


def test_a_bond_maturing_inside_the_settlement_lag_is_not_valued(original: state.Snapshot) -> None:
    isin, day = _maturing_inside_the_lag(original)
    assert isin not in state.alive(original, day)
    before = day - timedelta(days=original.settings.pricing.settlement_lag_days + 10)
    assert isin in state.alive(original, before)


def test_as_of_cache_never_serves_stale_valuations_after_ingest_apply_and_rollback(
    client: TestClient, liquid: str, original: state.Snapshot
) -> None:
    assert client.post("/v1/trades", json=_trade(original, liquid, 1)).status_code == 200
    for changes in ({"conformal.alpha": 0.05}, {"tiers.auto_bp": 10.0}):
        assert client.post("/v1/config/apply", json={"changes": changes}).status_code == 200
    assert client.post("/v1/config/rollback").status_code == 200
    snap = state.get()
    assert snap.as_of_cache is not None
    cold = state.recompute(replace(snap, as_of_cache=None), snap.settings)
    assert snap.valuations == cold.valuations


def test_every_setting_the_feature_rows_read_is_cold() -> None:
    """The as_of cache is keyed by the history tables, residual rows and models, not by
    settings, which is only sound while no setting those depend on can change warm or hot."""
    from valuation.config import Settings

    for section in ("index", "issuer", "events", "features", "waterfall", "pricing"):
        fields = Settings.model_fields[section].annotation.model_fields  # type: ignore[union-attr]
        for name in fields:
            assert state.reload_class({f"{section}.{name}": None}) == "cold", f"{section}.{name}"
    assert state.reload_class({"conformal.rating_buckets": None}) == "cold"
