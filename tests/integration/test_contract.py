"""M2 contract: fixtures parse into their models and the OpenAPI file is the code export."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from valuation.api import schemas
from valuation.api.openapi_export import CONTRACT_PATH, render
from valuation.api.routes import api

FIXTURES = Path("contracts/fixtures")
AS_OF = "2019-06-28"

MODEL_OF: dict[str, type[BaseModel]] = {
    "health": schemas.Health,
    "model_info": schemas.ModelInfo,
    "market_overview": schemas.MarketOverview,
    "bonds_list": schemas.BondList,
    "valuation_liquid_aaa": schemas.Valuation,
    "valuation_stale_bbb_nbfc": schemas.Valuation,
    "valuation_insufficient": schemas.Valuation,
    "bond_history": schemas.BondHistory,
    "calibration_summary": schemas.CalibrationSummary,
    "crisis_replay": schemas.CrisisReplay,
    "batch_request": schemas.BatchRequest,
    "batch_response": schemas.BatchResponse,
    "config": schemas.ConfigView,
    "config_preview": schemas.ConfigPreview,
    "config_applied": schemas.ConfigApplied,
    "config_history": schemas.ConfigHistory,
    "error_cold_change": schemas.Error,
    "error_not_found": schemas.Error,
    "error_invalid": schemas.Error,
    "trade_in": schemas.TradeIn,
    "trade_ingested": schemas.TradeIngested,
    "quote_check_in": schemas.QuoteCheckIn,
    "quote_check_rich": schemas.QuoteCheck,
    "quote_check_no_band": schemas.QuoteCheck,
    "quote_check_inside": schemas.QuoteCheck,
    "quote_check_cheap": schemas.QuoteCheck,
}


def _load(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def test_every_fixture_file_has_a_model() -> None:
    assert {p.stem for p in FIXTURES.glob("*.json")} == set(MODEL_OF)


@pytest.mark.parametrize("name", sorted(MODEL_OF))
def test_fixture_parses_into_its_model(name: str) -> None:
    MODEL_OF[name].model_validate(_load(name))


def test_committed_openapi_equals_the_export() -> None:
    assert CONTRACT_PATH.read_text(encoding="utf-8") == render()


def test_openapi_version_is_1_0_0() -> None:
    assert "version: 1.0.0" in render()


def test_fixtures_share_one_hash_and_as_of_except_config_changes() -> None:
    changed = {"config_applied", "trade_ingested"}
    for name in MODEL_OF:
        meta = _load(name).get("meta")
        if meta is None or name in changed:
            continue
        assert meta == {"config_hash": "3f9c1a7be204", "as_of": "2019-06-28"}, name


VALUATIONS = ("valuation_liquid_aaa", "valuation_stale_bbb_nbfc", "valuation_insufficient")


def _half_width_bp(valuation: dict[str, Any]) -> float:
    low, high = map(float, valuation["band"]["clean_price"])
    return (high - low) / 2 / float(valuation["point"]["clean_price"]) * 1e4


def test_bands_contain_the_point_and_fan_starts_at_the_headline_band() -> None:
    for name in ("valuation_liquid_aaa", "valuation_stale_bbb_nbfc"):
        v = _load(name)
        lo, hi = v["band"]["spread_bp"]
        assert lo < v["point"]["spread_bp"] < hi
        price_lo, price_hi = map(float, v["band"]["clean_price"])
        assert price_lo < float(v["point"]["clean_price"]) < price_hi
        assert v["fan"][0]["horizon_days"] == 0
        assert v["fan"][0]["band"] == v["band"]
        widths = [f["band"]["spread_bp"][1] - f["band"]["spread_bp"][0] for f in v["fan"]]
        assert widths == sorted(widths) and len(set(widths)) == len(widths)
        for earlier, later in zip(v["fan"], v["fan"][1:], strict=False):
            assert later["band"]["spread_bp"][0] <= earlier["band"]["spread_bp"][0]
            assert later["band"]["spread_bp"][1] >= earlier["band"]["spread_bp"][1]


def test_tier_matches_the_price_half_width_thresholds() -> None:
    liquid = _load("valuation_liquid_aaa")
    stale = _load("valuation_stale_bbb_nbfc")
    assert liquid["tier"] == "auto" and _half_width_bp(liquid) <= 20
    assert stale["tier"] == "challenge" and _half_width_bp(stale) > 75
    assert f"±{round(_half_width_bp(liquid))} bp" in liquid["tier_reason"]
    assert f"±{round(_half_width_bp(stale))} bp" in stale["tier_reason"]


def test_trade_history_agrees_with_the_stale_valuation_evidence() -> None:
    history = _load("bond_history")
    evidence = _load("valuation_stale_bbb_nbfc")["evidence"]
    eligible = [t["trade_ts"][:10] for t in history["trades"] if t["eligible"]]
    last = max(eligible)
    days = (date.fromisoformat(AS_OF) - date.fromisoformat(last)).days
    assert days == evidence["days_since_trade"]
    assert any(not t["eligible"] for t in history["trades"])


def test_ingested_trade_flag_matches_the_band_and_valuation_is_next_day() -> None:
    ingested = _load("trade_ingested")
    trade = _load("trade_in")
    before = _load("valuation_liquid_aaa")
    price_lo, price_hi = map(float, before["band"]["clean_price"])
    inside = price_lo <= float(trade["clean_price"]) <= price_hi
    assert ingested["covered"] is inside
    assert ingested["valuation"]["meta"]["as_of"] == "2019-07-01"
    assert ingested["meta"]["as_of"] == "2019-07-01"


def test_crisis_series_never_runs_past_as_of() -> None:
    series = _load("crisis_replay")["series"]
    assert max(point["date"] for point in series) <= AS_OF
    assert all(point["split_coverage"] is None for point in series[:5])


def test_insufficient_cell_is_merged_all_the_way_and_named_consistently() -> None:
    v = _load("valuation_insufficient")
    assert v["cell"]["merged_into"] == "all"
    assert v["cell"]["n_calibration"] == v["evidence"]["cell_n"] < 20
    assert f"cell all (n={v['cell']['n_calibration']})" in v["tier_reason"]


def test_stale_explanation_agrees_with_trade_history_and_point() -> None:
    v = _load("valuation_stale_bbb_nbfc")
    history = _load("bond_history")
    last_eligible = max(
        (t for t in history["trades"] if t["eligible"]), key=lambda t: t["trade_ts"]
    )
    explanation = v["explanation"]
    assert explanation["last_spread_bp"] == last_eligible["spread_bp"]
    assert explanation["anchor_bp"] == explanation["last_spread_bp"] + explanation["index_move_bp"]
    assert v["point"]["spread_bp"] == explanation["anchor_bp"] + explanation["residual_bp"]


def test_crisis_recovery_numbers_come_from_the_series() -> None:
    crisis = _load("crisis_replay")
    series, summary = crisis["series"], crisis["summary"]
    shock = next(i for i, p in enumerate(series) if p["date"] >= crisis["shock_date"])
    for key, field in (
        ("tracker_coverage", "recovery_trades_observed"),
        ("split_coverage", "recovery_trades_split_observed"),
    ):
        values = [p[key] for p in series]
        low = min(range(shock, len(values)), key=lambda i: values[i])
        back = next(i for i in range(low, len(values)) if values[i] >= crisis["target"] - 0.02)
        assert summary[field] == back - shock
    assert summary["split_min_coverage"] == min(p["split_coverage"] for p in series[5:])
    assert summary["tracker_min_coverage"] > summary["split_min_coverage"]


def test_cold_change_message_names_a_command_with_the_config_key_path() -> None:
    error = _load("error_cold_change")
    assert error["detail"]["command"] in error["message"]
    assert "YUBI__scenarios__ilfs__nbfc_mult" in error["message"]


def test_overall_coverage_is_the_same_number_everywhere() -> None:
    coverage = _load("calibration_summary")["overall"]["coverage"]
    assert _load("model_info")["metrics"]["coverage_90"] == coverage
    assert _load("config_preview")["coverage_before"] == coverage


def test_bad_requests_return_the_contract_error_shape() -> None:
    client = TestClient(api)
    empty_batch = client.post("/valuations/batch", json={"holdings": []})
    assert empty_batch.status_code == 422
    assert schemas.Error.model_validate(empty_batch.json()).code == "invalid_input"
    no_quote = client.post("/quotes/check", json={"isin": "INE9Q1A07NN2"})
    assert no_quote.status_code == 422
    bad_alpha = client.get("/bonds/INE9Q1A07NN2/valuation", params={"alpha": 0.9})
    assert schemas.Error.model_validate(bad_alpha.json()).code == "invalid_input"
    not_ready = client.get("/crisis/replay")
    assert not_ready.status_code == 503
    assert schemas.Error.model_validate(not_ready.json()).code == "not_ready"
    assert schemas.Error.model_validate(client.get("/nowhere").json()).code == "not_found"


def test_insufficient_valuation_has_no_band_anywhere() -> None:
    v = _load("valuation_insufficient")
    assert v["status"] == "insufficient_evidence" and v["band"] is None
    assert all(f["band"] is None for f in v["fan"])
    assert v["tier"] == "challenge"


def test_rich_quote_matches_the_valuation_of_the_same_bond() -> None:
    valuation = _load("valuation_stale_bbb_nbfc")
    quote = _load("quote_check_rich")
    assert quote["isin"] == valuation["bond"]["isin"]
    assert quote["tier"] == valuation["tier"] == "challenge"
    assert quote["tier_reason"] == valuation["tier_reason"]
    assert quote["priced_like"]["flag"] is False
    assert quote["verdict"] == "rich" and quote["gap_bp"] < 0 and quote["band_position"] is None
    assert quote["quote"]["spread_bp"] < valuation["band"]["spread_bp"][0]


def test_inside_and_cheap_quotes_match_the_band_of_the_same_bond() -> None:
    valuation = _load("valuation_stale_bbb_nbfc")
    low, high = valuation["band"]["spread_bp"]
    inside = _load("quote_check_inside")
    cheap = _load("quote_check_cheap")
    for quote in (inside, cheap):
        assert quote["isin"] == valuation["bond"]["isin"]
        assert quote["tier"] == valuation["tier"]
        assert quote["tier_reason"] == valuation["tier_reason"]
    spread = inside["quote"]["spread_bp"]
    assert inside["verdict"] == "inside" and inside["gap_bp"] == 0
    assert low <= spread <= high
    assert inside["band_position"] == pytest.approx((spread - low) / (high - low), abs=1e-3)
    assert cheap["verdict"] == "cheap" and cheap["band_position"] is None
    assert cheap["gap_bp"] == pytest.approx(cheap["quote"]["spread_bp"] - high)
    assert cheap["priced_like"]["flag"] is True


def test_batch_nav_range_is_the_sum_of_band_edges() -> None:
    response = _load("batch_response")
    valued = [r for r in response["rows"] if r["status"] == "ok"]
    assert response["nav"]["n_valued"] == len(valued)
    assert response["nav"]["n_excluded"] == len(response["rows"]) - len(valued) >= 1
    for edge in (0, 1):
        total = sum(float(r["value_band_inr"][edge]) for r in valued)
        assert float(response["nav"]["range_inr"][edge]) == pytest.approx(
            total, abs=0.02 * len(valued)
        )


def test_one_calibration_cell_is_below_target() -> None:
    summary = _load("calibration_summary")
    assert [c["within_target"] for c in summary["cells"]].count(False) == 1
    assert len(summary["cells"]) == 16 and len(summary["unions"]) == 8
