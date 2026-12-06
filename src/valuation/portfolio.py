"""Batch valuation, NAV range and the quote verdict (CLAUDE.md §3.14).

Money is Decimal throughout and rounded once, at the end. The NAV range is the sum of each valued
bond's price-band edges: "the range if every bond sat at its band edge". It carries no coverage
claim; a bond without enough evidence is listed and left out of both the total and the range.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from valuation.engine import Valuation
from valuation.schedule import PER_100

CENT = Decimal("0.01")


@dataclass(frozen=True)
class Row:
    isin: str
    face: Decimal
    status: str
    value: Decimal | None
    band: tuple[Decimal, Decimal] | None
    tier: str | None
    priced_like_flag: bool | None


@dataclass(frozen=True)
class Nav:
    value: Decimal
    low: Decimal
    high: Decimal
    n_valued: int
    n_excluded: int


def batch(
    holdings: Sequence[tuple[str, Decimal]], valued: Mapping[str, Valuation]
) -> tuple[list[Row], Nav]:
    """One row per holding in the order given, and the NAV of the valued ones. A holding whose
    ISIN is not in `valued` is `unknown_isin`."""
    rows: list[Row] = []
    total = low = high = Decimal(0)
    n_valued = n_excluded = 0
    for isin, face in holdings:
        v = valued.get(isin)
        if v is None:
            rows.append(Row(isin, face, "unknown_isin", None, None, None, None))
            n_excluded += 1
            continue
        units = face / PER_100
        flag = None if v.priced_like is None else v.priced_like.flag
        if v.status != "ok" or v.band is None:
            rows.append(Row(isin, face, v.status, None, None, v.tier, flag))
            n_excluded += 1
            continue
        value = units * v.clean_price
        edges = (units * v.band.clean_price[0], units * v.band.clean_price[1])
        total, low, high = total + value, low + edges[0], high + edges[1]
        n_valued += 1
        rows.append(
            Row(
                isin,
                face,
                "ok",
                value.quantize(CENT),
                (edges[0].quantize(CENT), edges[1].quantize(CENT)),
                v.tier,
                flag,
            )
        )
    return rows, Nav(
        total.quantize(CENT), low.quantize(CENT), high.quantize(CENT), n_valued, n_excluded
    )


def verdict(
    spread_bp: float, band: tuple[float, float] | None
) -> tuple[str, float | None, float | None]:
    """(verdict, signed gap to the nearest band edge, position inside the band).

    A quote below the band's lower spread edge is rich (the buyer overpays), above the upper edge
    cheap, otherwise inside. No band means `no_band`.
    """
    if band is None:
        return "no_band", None, None
    low, high = band
    if spread_bp < low:
        return "rich", spread_bp - low, None
    if spread_bp > high:
        return "cheap", spread_bp - high, None
    position = 1 / 2 if high == low else (spread_bp - low) / (high - low)
    return "inside", 0.0, position
