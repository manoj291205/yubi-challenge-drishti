from __future__ import annotations

import json
from pathlib import Path

import pytest

from valuation import pipeline
from valuation.config import DEFAULT_CONFIG, config_hash, load_settings


def test_run_writes_manifest_with_hash_and_seed(tmp_path: Path) -> None:
    settings = load_settings(DEFAULT_CONFIG, {})
    pipeline.run(settings, tmp_path)
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["config_hash"] == config_hash(settings)
    assert manifest["seed"] == settings.seed
    assert manifest["pipeline_seconds"] >= 0


def test_main_without_serve_returns_zero(monkeypatch: object, tmp_path: Path) -> None:
    monkeypatch.setattr(pipeline, "ARTIFACTS_DIR", tmp_path)  # type: ignore[attr-defined]
    assert pipeline.main(["--no-serve"]) == 0
    assert (tmp_path / "manifest.json").exists()


def test_load_market_reads_the_committed_sample() -> None:
    market = pipeline.load_market(load_settings(DEFAULT_CONFIG, {}))
    assert len(market.bonds) > 1000
    assert len(market.trades) > 10000


def test_load_market_generates_when_source_is_synthetic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pipeline, "GENERATED_DIR", tmp_path / "generated")
    settings = load_settings(
        DEFAULT_CONFIG,
        {"YUBI__data__source": "synthetic", "YUBI__market__n_issuers": "30", "DATA_DIR": "nowhere"},
    )
    market = pipeline.load_market(settings)
    assert (tmp_path / "generated" / "trades.csv").exists()
    assert len(market.bonds) >= 30


def test_run_logs_every_stage_with_its_counts(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO", logger="valuation")
    pipeline.run(load_settings(DEFAULT_CONFIG, {}), tmp_path)
    stages = {
        record.fields["name"]: record.fields
        for record in caplog.records
        if record.getMessage() == "stage"
    }
    assert list(stages) == ["load_data", "curves", "trade_spreads", "features", "holdout_check"]
    assert stages["features"]["rows"] > 7000
    assert stages["holdout_check"]["test_rows"] > 50


def test_the_holdout_check_runs_model_band_and_tiers_on_the_first_backtest_month(
    panel: object,
) -> None:
    from conftest import Panel
    from valuation.engine import Market

    assert isinstance(panel, Panel)
    settings = load_settings(DEFAULT_CONFIG, {})
    book = Market(panel.hist.uni, panel.curves, panel.cal, panel.matrix, panel.counts)
    scores = pipeline._holdout_check(panel.rows, panel.base, book, settings)
    assert set(scores) >= {"model", "b0", "b1", "b2", "coverage", "mean_width_bp", "auto", "review"}
    assert scores["test_rows"] > 50 and scores["calibration_rows"] > 500
    assert scores["auto"] + scores["review"] + scores["challenge"] == scores["test_rows"]
    assert 0.5 < scores["coverage"] <= 1.0
