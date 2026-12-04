"""Validators of the M5 config sections."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from valuation.config import DEFAULT_CONFIG, ConformalCfg, Settings, WaterfallCfg, load_settings


def _reload(path: str, value: object) -> Settings:
    section, key = path.split(".")
    env = {f"YUBI__{section}__{key}": str(value)}
    return load_settings(DEFAULT_CONFIG, env)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("model.quantiles", "[0.5, 0.1, 0.9]"),
        ("model.quantiles", "[0.1, 0.5, 1.0]"),
        ("features.notional_edges_cr", "[10, 5]"),
        ("waterfall.maturity_buckets", "[4, 2]"),
        ("waterfall.outlier_day_edges", "[30, 15]"),
        ("waterfall.outlier_bp", "{liquid: [1, 2], semi: [1, 2], illiquid: [1, 2]}"),
        ("waterfall.outlier_bp", "{liquid: [1, 2, 0], semi: [1, 2, 3], illiquid: [1, 2, 3]}"),
        ("waterfall.semi_share", "0.6"),
        ("issuer.shrink_k", "0"),
        ("index.window_days", "0"),
    ],
)
def test_bad_values_are_rejected(path: str, value: str) -> None:
    with pytest.raises(ValidationError):
        _reload(path, value)


def test_the_default_rating_buckets_cover_the_scale_once(cfg: Settings) -> None:
    listed = [r for names in cfg.conformal.rating_buckets.values() for r in names]
    assert len(listed) == len(set(listed)) == 14


def test_an_outlier_table_missing_a_liquidity_class_is_rejected(cfg: Settings) -> None:
    fields = cfg.waterfall.model_dump()
    fields["outlier_bp"] = {"liquid": (1.0, 2.0, 3.0), "semi": (1.0, 2.0, 3.0)}
    with pytest.raises(ValidationError, match="liquid, semi and illiquid"):
        WaterfallCfg(**fields)


def test_rating_buckets_must_cover_the_scale() -> None:
    with pytest.raises(ValidationError, match="every rating exactly once"):
        ConformalCfg(rating_buckets={"AAA": ("AAA",)})


def test_reload_classes_follow_the_spec() -> None:
    defs = Settings.model_json_schema()["$defs"]
    assert defs["ConformalCfg"]["properties"]["rating_buckets"]["reload"] == "warm"
    assert defs["ModelCfg"]["properties"]["num_threads"]["reload"] == "cold"
