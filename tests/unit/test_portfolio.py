from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from valuation import engine, portfolio
from valuation.engine import Interval, PricedLike, Valuation


def _valuation(
    isin: str,
    status: str = "ok",
    clean: str = "98.50",
    band: tuple[str, str] | None = ("97.00", "100.00"),
) -> Valuation:
    edges = None if band is None else (Decimal(band[0]), Decimal(band[1]))
    return Valuation(
        isin=isin,
        date=date(2019, 12, 31),
        status=status,
        spread_bp=10.0,
        yield_pct=8.0,
        clean_price=Decimal(clean),
        dirty_price=Decimal(clean),
        accrued=Decimal(0),
        band=None if edges is None else Interval(0.9, (0.0, 1.0), edges, (7.0, 8.0)),
        fan=(),
        anchor_bp=0.0,
        last_spread_bp=None,
        index_move_bp=0.0,
        has_anchor=False,
        waterfall_step="matrix",
        residual_bp=0.0,
        contributions=(),
        tier="review",
        tier_reason="",
        priced_like=PricedLike("A", "BBB", 1, True),
        own_trades=0,
        days_since_trade=None,
        issuer_trades=0,
        cell_n=0,
        rating_bucket="A",
        staleness_bucket="0-5d",
        merged_into=None,
        half_width_bp=None,
    )


def test_batch_values_each_holding_and_sums_band_edges() -> None:
    valued = {"A": _valuation("A"), "B": _valuation("B", clean="101.00", band=("99.00", "102.00"))}
    rows, nav = portfolio.batch(
        [("A", Decimal("1000000")), ("B", Decimal("500000")), ("A", Decimal("200000"))], valued
    )
    assert [r.value for r in rows] == [
        Decimal("985000.00"),
        Decimal("505000.00"),
        Decimal("197000.00"),
    ]
    assert nav.value == Decimal("1687000.00")
    assert nav.low == Decimal("1000000") * Decimal("0.97") + Decimal("500000") * Decimal(
        "0.99"
    ) + Decimal("200000") * Decimal("0.97")
    assert nav.high == Decimal("1000000") + Decimal("510000") + Decimal("200000")
    assert nav.n_valued == 3 and nav.n_excluded == 0


def test_insufficient_and_unknown_bonds_are_listed_but_leave_the_total_and_range() -> None:
    valued = {"A": _valuation("A"), "X": _valuation("X", status="insufficient_evidence", band=None)}
    rows, nav = portfolio.batch(
        [("A", Decimal(100)), ("X", Decimal(100)), ("Z", Decimal(100))], valued
    )
    assert [r.status for r in rows] == ["ok", "insufficient_evidence", "unknown_isin"]
    assert rows[1].value is None and rows[2].tier is None
    assert nav.value == Decimal("98.50") and nav.n_valued == 1 and nav.n_excluded == 2


def test_money_is_rounded_once_at_the_end() -> None:
    valued = {"A": _valuation("A", clean="33.3333", band=("33.3333", "33.3333"))}
    _, nav = portfolio.batch([("A", Decimal(1))] * 3, valued)
    assert nav.value == Decimal("1.00")  # 3 x 0.333333, not 3 x 0.33


BAND = Interval(0.9, (10.0, 20.0), (Decimal("99.0000"), Decimal("100.0000")), (7.0, 7.1))


@pytest.mark.parametrize(
    ("spread", "price", "expected"),
    [
        (5.0, "100.0500", ("rich", -5.0, None)),
        (30.0, "98.9000", ("cheap", 10.0, None)),
        (20.0, "99.0000", ("inside", 0.0, 1.0)),
    ],
)
def test_verdict_against_the_band_edges(
    spread: float, price: str, expected: tuple[str, float | None, float | None]
) -> None:
    assert portfolio.verdict(spread, Decimal(price), BAND) == expected


def test_verdict_position_inside_and_without_a_band() -> None:
    assert portfolio.verdict(15.0, Decimal("99.5000"), BAND) == ("inside", 0.0, 0.5)
    assert portfolio.verdict(15.0, Decimal("99.5000"), None) == ("no_band", None, None)


def test_a_quote_at_a_shown_band_price_is_inside() -> None:
    # The band shows prices rounded to round_dp, so the exact edge can sit up to half a unit
    # beyond the shown price; a quote typed at the shown edge is still inside the band.
    assert portfolio.verdict(9.9999, Decimal("100.0000"), BAND) == ("inside", 0.0, 0.0)
    assert portfolio.verdict(20.0001, Decimal("99.0000"), BAND) == ("inside", 0.0, 1.0)
    assert portfolio.verdict(9.9999, Decimal("100.0001"), BAND)[0] == "rich"


def test_quote_conversion_needs_exactly_one_input() -> None:
    with pytest.raises(ValueError, match="exactly one"):
        engine.quote_to_spread(None, None, None, None)  # type: ignore[arg-type]
