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


def test_rating_buckets_must_cover_the_scale(cfg: Settings) -> None:
    fields = cfg.conformal.model_dump() | {"rating_buckets": {"AAA": ("AAA",)}}
    with pytest.raises(ValidationError, match="every rating exactly once"):
        ConformalCfg(**fields)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("conformal.staleness_edges_days", "[5, 20]"),
        ("conformal.staleness_edges_days", "[0, 20, 10]"),
        ("conformal.alpha", "0.6"),
        ("eval.alphas", "[0.05, 0.1]"),
        ("eval.alphas", "[0.2, 0.7]"),
        ("fan.horizons_days", "[5, 20]"),
        ("tiers.auto_bp", "80"),
        ("tiers.auto_max_step", "5"),
        ("flags.min_matrix_trades", "0"),
    ],
)
def test_bad_conformal_tier_and_fan_values_are_rejected(path: str, value: str) -> None:
    with pytest.raises(ValidationError):
        _reload(path, value)


def test_reload_classes_follow_the_spec() -> None:
    defs = Settings.model_json_schema()["$defs"]
    assert defs["ConformalCfg"]["properties"]["rating_buckets"]["reload"] == "cold"
    assert defs["ModelCfg"]["properties"]["num_threads"]["reload"] == "cold"


def test_move_weight_is_learned_from_training_rows_and_clipped() -> None:
    import numpy as np
    import pandas as pd

    from valuation import model

    rng = np.random.default_rng(3)
    move = rng.normal(0, 20, 500)
    frame = pd.DataFrame(
        {"has_anchor": 1, "index_move": move, "y": 0.4 * move + rng.normal(0, 2, 500) - move}
    )
    assert model.fitted_move_weight(frame) == pytest.approx(0.4, abs=0.05)
    assert model.fitted_move_weight(frame.assign(y=-move * 2)) == 0.0  # change = -move
    assert model.fitted_move_weight(frame.assign(y=move)) == 1.0  # change = 2 * move, clipped
    assert model.fitted_move_weight(frame.assign(has_anchor=0)) == 1.0  # no information
