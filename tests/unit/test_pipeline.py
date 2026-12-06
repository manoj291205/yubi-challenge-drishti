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
    assert list(stages) == [
        "load_data",
        "curves",
        "trade_spreads",
        "features",
        "backtest",
        "snapshot",
    ]
    assert stages["features"]["rows"] > 7000
    assert stages["backtest"]["test_rows"] > 1000
    assert stages["backtest"]["refits"] > 10


def test_main_reports_bad_data_in_one_log_line_and_exits_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(pipeline, "ARTIFACTS_DIR", tmp_path)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert pipeline.main(["--no-serve"]) == 1
    printed = capsys.readouterr()
    output = printed.out + printed.err
    failed = [line for line in output.splitlines() if '"event": "pipeline_failed"' in line]
    assert len(failed) == 1 and "missing bonds.csv" in json.loads(failed[0])["error"]
    assert "Traceback" not in output


def test_regenerating_benchmarks_keeps_the_performance_block(tmp_path: Path) -> None:
    path = tmp_path / "BENCHMARKS.md"
    perf = "<!-- perf:start -->\n\n## Performance\n\n| bonds/s | 1494 |\n<!-- perf:end -->"
    path.write_text("# old calibration\n\n" + perf + "\n", encoding="utf-8")
    pipeline.write_benchmarks(path, "# new calibration\n")
    assert path.read_text(encoding="utf-8") == "# new calibration\n\n" + perf + "\n"
    fresh = tmp_path / "NEW.md"
    pipeline.write_benchmarks(fresh, "# new calibration\n")
    assert fresh.read_text(encoding="utf-8") == "# new calibration\n"
