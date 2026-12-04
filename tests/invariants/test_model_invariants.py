"""I6, I7 and I13 on the spread model."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

from conftest import Panel
from valuation import model
from valuation.config import RATING_SCALE, Settings
from valuation.features import FEATURES


@pytest.fixture(scope="module")
def fitted(panel: Panel, cfg: Settings) -> model.Models:
    train = panel.rows[panel.rows["date"] < pd.Timestamp("2019-01-01")]
    return model.fit(train, cfg, cfg.seed)


def test_I13_two_fits_give_byte_identical_models(panel: Panel, cfg: Settings) -> None:
    train = panel.rows[panel.rows["date"] < pd.Timestamp("2018-09-01")]
    first = model.model_text(model.fit(train, cfg, cfg.seed))
    second = model.model_text(model.fit(train, cfg, cfg.seed))
    assert first == second


def test_a_different_seed_still_gives_a_valid_model(panel: Panel, cfg: Settings) -> None:
    train = panel.rows[panel.rows["date"] < pd.Timestamp("2018-09-01")]
    other = model.fit(train, cfg, cfg.seed + 1)
    assert len(model.predict(other, panel.rows.head(5)).median) == 5


def test_I6_predicted_quantiles_are_ordered_on_every_sample_row(
    panel: Panel, fitted: model.Models
) -> None:
    out = model.predict(fitted, panel.rows)
    assert (out.low <= out.median).all()
    assert (out.median <= out.high).all()
    assert 0 <= out.crossing_rate <= 1


@given(
    delta=st.floats(1, 700),
    notch=st.integers(0, 12),
    sector=st.integers(0, 3),
    maturity=st.floats(0.1, 10),
    move=st.floats(-300, 300),
    effect=st.floats(-50, 50),
)
def test_I6_quantiles_are_ordered_for_arbitrary_features(
    fitted: model.Models,
    delta: float,
    notch: int,
    sector: int,
    maturity: float,
    move: float,
    effect: float,
) -> None:
    row = pd.DataFrame(
        [
            {
                "delta_days": delta,
                "log_delta_days": np.log1p(delta),
                "rating_notch": float(notch),
                "sector": sector,
                "resid_maturity": maturity,
                "mod_duration": maturity * 0.8,
                "coupon": 0.09,
                "has_anchor": 1.0,
                "index_move": move,
                "notional_bucket": 1.0,
                "rating_action": 0.0,
                "issuer_effect": effect,
                "anchor": 300.0,
            }
        ]
    )
    out = model.predict(fitted, row)
    assert out.low[0] <= out.median[0] <= out.high[0]


def test_I7_a_one_notch_downgrade_never_lowers_a_quantile(
    panel: Panel, fitted: model.Models
) -> None:
    rows = panel.rows[panel.rows["rating_notch"] < 12].sample(600, random_state=3)
    worse = rows.assign(rating_notch=rows["rating_notch"] + 1)
    before, after = model.predict(fitted, rows), model.predict(fitted, worse)
    assert (after.median >= before.median - 1e-9).all()
    assert (after.low >= before.low - 1e-9).all()
    assert (after.high >= before.high - 1e-9).all()


def test_I7_holds_across_the_whole_scale_for_each_row(panel: Panel, fitted: model.Models) -> None:
    row = panel.rows.sample(1, random_state=11)
    medians = [
        model.predict(fitted, row.assign(rating_notch=float(k))).median[0]
        for k in range(len(RATING_SCALE))
    ]
    assert medians == sorted(medians)


def test_rows_without_a_rating_still_get_a_prediction(panel: Panel, fitted: model.Models) -> None:
    rows = panel.rows.head(6).assign(rating_notch=np.nan)
    assert np.isfinite(model.predict(fitted, rows).median).all()


def test_contributions_name_three_known_features(panel: Panel, fitted: model.Models) -> None:
    top = model.contributions(fitted, panel.rows.head(1), 3)
    assert len(top) == 3
    assert {name for name, _ in top} <= set(FEATURES)
    assert [abs(v) for _, v in top] == sorted((abs(v) for _, v in top), reverse=True)


def test_fitting_on_no_rows_fails_loudly(panel: Panel, cfg: Settings) -> None:
    with pytest.raises(ValueError, match="zero rows"):
        model.fit(panel.rows.head(0), cfg, cfg.seed)


def test_I5_rewriting_later_data_leaves_an_earlier_model_bit_identical(
    panel: Panel, cfg: Settings
) -> None:
    from valuation.pipeline import build_features

    cut = pd.Timestamp("2018-06-01")
    later = panel.daily["date"] >= cut
    rewritten = panel.daily.assign(
        s_bp=np.where(later, panel.daily["s_bp"] * 3 + 50, panel.daily["s_bp"]),
        n_trades=np.where(later, panel.daily["n_trades"] + 5, panel.daily["n_trades"]),
    )
    _, changed, _ = build_features(panel.market, panel.cal, rewritten, cfg)
    train = lambda f: f[f["date"] < cut - pd.Timedelta(days=5)]  # noqa: E731
    assert model.model_text(model.fit(train(panel.rows), cfg, cfg.seed)) == model.model_text(
        model.fit(train(changed), cfg, cfg.seed)
    )


def test_I13_shuffled_daily_input_gives_a_bit_identical_model(panel: Panel, cfg: Settings) -> None:
    from valuation.pipeline import build_features

    _, shuffled, _ = build_features(
        panel.market, panel.cal, panel.daily.sample(frac=1, random_state=5), cfg
    )
    order = ["isin", "date"]
    first = panel.rows.sort_values(order).reset_index(drop=True)
    second = shuffled.sort_values(order).reset_index(drop=True)
    pd.testing.assert_frame_equal(first, second, check_exact=True)
    train = lambda f: f[f["date"] < pd.Timestamp("2018-09-01")]  # noqa: E731
    assert model.model_text(model.fit(train(first), cfg, cfg.seed)) == model.model_text(
        model.fit(train(second), cfg, cfg.seed)
    )
