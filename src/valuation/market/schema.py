"""Input data contract (CLAUDE.md §3.1): the same loader reads generated and judge-supplied data.

Decimal columns stay as strings so no float ever touches a price or coupon on the way in.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from valuation.calendar import Calendar
from valuation.config import RATING_SCALE, SECTORS, DataCfg

TIMEZONE = "Asia/Kolkata"
IST = timezone(timedelta(hours=5, minutes=30))
COUPON_FREQUENCIES = (1, 2)
DECIMAL_PATTERN = re.compile(r"^-?[0-9]+(?:\.[0-9]+)?$")
OFFSET_PATTERN = re.compile(r"(?:Z|[+-][0-9]{2}:?[0-9]{2})$")
TRUE_TOKENS = frozenset({"true", "1"})
FALSE_TOKENS = frozenset({"false", "0"})

REQUIRED: dict[str, dict[str, str]] = {
    "bonds": {
        "isin": "text",
        "issuer_id": "text",
        "sector": "text",
        "issue_date": "date",
        "maturity_date": "date",
        "coupon_rate": "decimal",
        "coupon_freq": "int",
        "face": "decimal",
    },
    "trades": {
        "trade_id": "text",
        "isin": "text",
        "trade_ts": "timestamp",
        "price": "decimal",
        "notional_cr": "float",
        "is_inter_scheme": "bool",
    },
    "gsec_quotes": {
        "date": "date",
        "gsec_id": "text",
        "maturity_date": "date",
        "coupon_rate": "decimal",
        "coupon_freq": "int",
        "clean_price": "decimal",
    },
    "ratings": {"issuer_id": "text", "rating": "text", "published_ts": "timestamp"},
    "holidays": {"date": "date", "name": "text"},
}


class DataContractError(ValueError):
    def __init__(self, file: str, reason: str, row: int | None = None, column: str | None = None):
        self.file = file
        self.row = row
        self.column = column
        self.reason = reason
        where = file
        if row is not None:
            where += f", row {row}"
        if column is not None:
            where += f", column {column}"
        super().__init__(f"{where}: {reason}")


@dataclass(frozen=True)
class MarketData:
    bonds: pd.DataFrame
    trades: pd.DataFrame
    gsec_quotes: pd.DataFrame
    ratings: pd.DataFrame
    holidays: pd.DataFrame

    def calendar(self) -> Calendar:
        return Calendar(frozenset(day.date() for day in self.holidays["date"]))


def _first_bad(file: str, column: str, bad: pd.Series, reason: str) -> None:
    flagged = np.flatnonzero(bad.to_numpy())
    if flagged.size:
        raise DataContractError(file, reason, row=int(flagged[0]) + 1, column=column)


def _find(directory: Path, name: str) -> Path:
    found = [p for p in (directory / f"{name}.csv", directory / f"{name}.parquet") if p.exists()]
    if not found:
        raise DataContractError(name, f"missing {name}.csv or {name}.parquet in {directory}")
    if len(found) > 1:
        raise DataContractError(name, "both a csv and a parquet file exist; keep one")
    return found[0]


def _read(name: str, path: Path) -> pd.DataFrame:
    if path.suffix == ".csv":
        try:
            return pd.read_csv(path, dtype=str, keep_default_na=False)
        except pd.errors.EmptyDataError:
            raise DataContractError(name, "the file is empty; it needs a header row") from None
    frame = pd.read_parquet(path)
    return frame.astype({col: str for col in frame.columns})


def _convert(name: str, frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty and name != "holidays":
        raise DataContractError(name, "the table has no rows")
    frame = frame.copy()
    for column, kind in REQUIRED[name].items():
        if column not in frame.columns:
            raise DataContractError(name, "required column is missing", column=column)
        text = frame[column]
        if kind == "text":
            _first_bad(name, column, text.str.strip() == "", "empty value")
            _first_bad(name, column, text != text.str.strip(), "leading or trailing whitespace")
        elif kind == "date":
            parsed = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
            _first_bad(name, column, parsed.isna(), "not an ISO date (YYYY-MM-DD)")
            frame[column] = parsed
        elif kind == "timestamp":
            parsed = pd.to_datetime(text, format="ISO8601", errors="coerce", utc=True)
            no_offset = ~text.str.contains(OFFSET_PATTERN)
            _first_bad(
                name, column, parsed.isna() | no_offset, "not an ISO timestamp with an offset"
            )
            frame[column] = parsed.dt.tz_convert(TIMEZONE)
        elif kind == "decimal":
            _first_bad(
                name, column, ~text.str.match(DECIMAL_PATTERN), "not a decimal string like 99.5"
            )
        elif kind == "int":
            number = pd.to_numeric(text, errors="coerce")
            _first_bad(name, column, number.isna() | (number % 1 != 0), "not an integer")
            frame[column] = number.astype("int64")
        elif kind == "float":
            number = pd.to_numeric(text, errors="coerce")
            _first_bad(name, column, ~np.isfinite(number), "not a number")
            frame[column] = number.astype("float64")
        else:
            token = text.str.strip().str.lower()
            _first_bad(name, column, ~token.isin(TRUE_TOKENS | FALSE_TOKENS), "not a boolean")
            frame[column] = token.isin(TRUE_TOKENS)
    return frame


def _decimal(frame: pd.DataFrame, column: str) -> pd.Series:
    return frame[column].astype(float)


def _check_bonds(bonds: pd.DataFrame, limits: DataCfg) -> None:
    _first_bad("bonds", "isin", bonds["isin"].duplicated(), "duplicate isin")
    _first_bad(
        "bonds",
        "sector",
        bonds.groupby("issuer_id")["sector"].transform("nunique") > 1,
        "issuer_id appears with more than one sector",
    )
    _first_bad("bonds", "sector", ~bonds["sector"].isin(SECTORS), f"sector not in {SECTORS}")
    _first_bad(
        "bonds",
        "coupon_freq",
        ~bonds["coupon_freq"].isin(COUPON_FREQUENCIES),
        f"coupon_freq not in {COUPON_FREQUENCIES}",
    )
    coupon = _decimal(bonds, "coupon_rate")
    _first_bad("bonds", "coupon_rate", coupon < 0, "negative coupon")
    _first_bad(
        "bonds",
        "coupon_rate",
        coupon > limits.max_coupon_rate,
        f"coupon above {limits.max_coupon_rate}; give it as a decimal fraction (0.08 for 8%)",
    )
    _first_bad("bonds", "face", _decimal(bonds, "face") <= 0, "face must be positive")
    _first_bad(
        "bonds",
        "maturity_date",
        bonds["maturity_date"] <= bonds["issue_date"],
        "maturity_date is not after issue_date",
    )


def _check_trades(trades: pd.DataFrame, bonds: pd.DataFrame, limits: DataCfg) -> None:
    _first_bad("trades", "trade_id", trades["trade_id"].duplicated(), "duplicate trade_id")
    _first_bad("trades", "isin", ~trades["isin"].isin(bonds["isin"]), "isin is not in bonds")
    price = _decimal(trades, "price")
    _first_bad("trades", "price", price <= 0, "price must be positive")
    _first_bad("trades", "price", price > limits.max_price, f"price above {limits.max_price}")
    _first_bad("trades", "notional_cr", trades["notional_cr"] <= 0, "notional must be positive")
    _first_bad(
        "trades",
        "notional_cr",
        trades["notional_cr"] > limits.max_notional_cr,
        f"notional above {limits.max_notional_cr} crore",
    )
    terms = bonds.set_index("isin")
    day = trades["trade_ts"].dt.tz_localize(None).dt.normalize()
    _first_bad(
        "trades",
        "trade_ts",
        day < trades["isin"].map(terms["issue_date"]),
        "trade is dated before the bond's issue_date",
    )
    _first_bad(
        "trades",
        "trade_ts",
        day >= trades["isin"].map(terms["maturity_date"]),
        "trade is dated on or after the bond's maturity_date",
    )


def _check_gsec(quotes: pd.DataFrame, limits: DataCfg) -> None:
    price = _decimal(quotes, "clean_price")
    _first_bad("gsec_quotes", "clean_price", price <= 0, "price <= 0")
    _first_bad("gsec_quotes", "clean_price", price > limits.max_price, "price too high")
    _first_bad(
        "gsec_quotes",
        "maturity_date",
        quotes.groupby("gsec_id")["maturity_date"].transform("nunique") > 1,
        "gsec_id appears with more than one maturity_date",
    )
    _first_bad("gsec_quotes", "maturity_date", quotes["maturity_date"] <= quotes["date"], "matured")
    _first_bad(
        "gsec_quotes",
        "gsec_id",
        quotes.duplicated(["date", "gsec_id"]),
        "duplicate (date, gsec_id)",
    )
    _first_bad("gsec_quotes", "coupon_rate", _decimal(quotes, "coupon_rate") < 0, "negative coupon")
    _first_bad(
        "gsec_quotes",
        "coupon_freq",
        ~quotes["coupon_freq"].isin(COUPON_FREQUENCIES),
        f"coupon_freq not in {COUPON_FREQUENCIES}",
    )


def check_curve_days(quotes: pd.DataFrame, min_quotes: int) -> None:
    """Every quote date must give the curve fit at least curve.min_quotes points."""
    counts = quotes.groupby("date")["gsec_id"].size()
    thin = counts[counts < min_quotes]
    if not thin.empty:
        raise DataContractError(
            "gsec_quotes",
            f"date {pd.Timestamp(thin.index[0]).date()} has {int(thin.iloc[0])} quotes; "
            f"the curve needs at least curve.min_quotes = {min_quotes}",
            column="date",
        )


def _check_ratings(ratings: pd.DataFrame, bonds: pd.DataFrame) -> None:
    _first_bad(
        "ratings", "rating", ~ratings["rating"].isin(RATING_SCALE), f"rating not in {RATING_SCALE}"
    )
    _first_bad(
        "ratings",
        "issuer_id",
        ~ratings["issuer_id"].isin(bonds["issuer_id"]),
        "issuer_id is not in bonds",
    )
    _first_bad(
        "ratings",
        "published_ts",
        ratings.duplicated(["issuer_id", "published_ts"]),
        "two ratings for one issuer at the same published_ts",
    )
    unrated = bonds[~bonds["issuer_id"].isin(ratings["issuer_id"])]
    if not unrated.empty:
        raise DataContractError(
            "ratings",
            f"issuer {unrated['issuer_id'].iloc[0]} has bonds but no rating",
            column="issuer_id",
        )


def load_dir(directory: Path, limits: DataCfg) -> MarketData:
    """Read and check the five input files; DataContractError names the first problem."""
    tables = {name: _convert(name, _read(name, _find(directory, name))) for name in REQUIRED}
    bonds = tables["bonds"]
    _check_bonds(bonds, limits)
    _check_trades(tables["trades"], bonds, limits)
    _check_gsec(tables["gsec_quotes"], limits)
    _check_ratings(tables["ratings"], bonds)
    holidays = tables["holidays"]
    _first_bad("holidays", "date", holidays["date"].duplicated(), "duplicate date")
    return MarketData(
        bonds=bonds.reset_index(drop=True),
        trades=tables["trades"]
        .sort_values(["trade_ts", "trade_id"], kind="stable")
        .reset_index(drop=True),
        gsec_quotes=tables["gsec_quotes"]
        .sort_values(["date", "gsec_id"], kind="stable")
        .reset_index(drop=True),
        ratings=tables["ratings"]
        .sort_values(["published_ts", "issuer_id"], kind="stable")
        .reset_index(drop=True),
        holidays=holidays.sort_values("date").reset_index(drop=True),
    )
