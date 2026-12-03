from __future__ import annotations

import json
from pathlib import Path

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
