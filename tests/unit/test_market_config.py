from __future__ import annotations

import pytest
from pydantic import ValidationError

from valuation.config import DEFAULT_CONFIG, Settings, load_settings


def settings_with(**env: str) -> Settings:
    return load_settings(DEFAULT_CONFIG, env)


def test_ingarch_parameters_must_be_stationary() -> None:
    with pytest.raises(ValidationError, match="alpha \\+ arrivals.beta"):
        settings_with(YUBI__arrivals__alpha="0.6", YUBI__arrivals__beta="0.4")
    assert settings_with(YUBI__arrivals__alpha="0.4", YUBI__arrivals__beta="0.5")


def test_ar_coefficients_must_be_stationary() -> None:
    with pytest.raises(ValidationError, match="ar_phi"):
        settings_with(YUBI__rates__ar_phi="[0.995, 1.0, 0.98]")


def test_rating_shares_must_cover_the_scale_and_sum_to_one() -> None:
    with pytest.raises(ValidationError, match="rating_shares"):
        settings_with(YUBI__market__rating_shares="{AAA: 1.0}")


def test_sector_shares_must_sum_to_one() -> None:
    with pytest.raises(ValidationError, match="sector_shares"):
        settings_with(YUBI__market__sector_shares="{PSU: 0.5, NBFC: 0.5, HFC: 0.5, CORP: 0.5}")


def test_default_must_be_absorbing() -> None:
    rows = [[0.0] * 13 + [1.0] for _ in range(13)] + [[0.0] * 12 + [0.5, 0.5]]
    with pytest.raises(ValidationError, match="absorbing"):
        settings_with(YUBI__ratings__transition_matrix=str(rows))


def test_transition_rows_must_sum_to_one() -> None:
    cfg = settings_with()
    rows = [list(row) for row in cfg.ratings.transition_matrix]
    rows[0][0] = 0.5
    with pytest.raises(ValidationError, match="sum to 1"):
        settings_with(YUBI__ratings__transition_matrix=str(rows))


def test_the_ramp_must_fit_inside_the_plateau() -> None:
    with pytest.raises(ValidationError, match="ramp_days"):
        settings_with(YUBI__scenarios__ilfs__ramp_days="300")


def test_the_market_window_must_be_ordered() -> None:
    with pytest.raises(ValidationError, match="market.start"):
        settings_with(YUBI__market__start="2020-01-01")
