"""Trade z-spreads, eligibility, daily aggregation and the point-in-time store (CLAUDE.md §3.6).

Everything a valuation on date d may read comes from rows dated strictly before d: the store joins
with a strict inequality, so a print never appears in its own features.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import duckdb
import numpy as np
import pandas as pd
from numpy.typing import NDArray

from valuation.calendar import Calendar
from valuation.config import Settings
from valuation.curve import BP, CurveFit, GsecDay, discount_factor, fit_all
from valuation.daycount import accrued_interest
from valuation.market.schema import MarketData
from valuation.pricing import cashflow_arrays, settlement_date, use_payment_dates
from valuation.schedule import BondTerms, CashFlow, build_schedule
from valuation.solver import solve_zspread

FloatArray = NDArray[np.float64]

SPREAD_COLUMNS = ["trade_id", "isin", "date", "ts", "z_bp", "notional_cr", "is_inter_scheme"]
DAILY_COLUMNS = ["isin", "date", "s_bp", "n_trades", "notional"]


@dataclass(frozen=True)
class TradeSpreads:
    spreads: pd.DataFrame
    rejected: pd.DataFrame


def _accrued(flows: Sequence[CashFlow], issue: date, settle: date) -> float:
    return float(accrued_interest([f.pay for f in flows], [f.coupon for f in flows], issue, settle))


def _rows_by_day(days: Sequence[date]) -> dict[date, NDArray[np.int64]]:
    rows: dict[date, list[int]] = {}
    for position, day in enumerate(days):
        rows.setdefault(day, []).append(position)
    return {day: np.array(index, dtype=np.int64) for day, index in rows.items()}


def gsec_inputs(md: MarketData, cal: Calendar, s: Settings) -> dict[date, GsecDay]:
    """Padded cash-flow matrices and dirty prices of each day's G-secs."""
    quotes = md.gsec_quotes
    first_seen = quotes.groupby("gsec_id")["date"].min()
    terms: dict[str, BondTerms] = {}
    flows: dict[str, list[CashFlow]] = {}
    for gsec_id, group in quotes.groupby("gsec_id", sort=True):
        head = group.iloc[0]
        issue = first_seen[gsec_id].date() - timedelta(days=s.curve.gsec_lookback_days)
        terms[str(gsec_id)] = BondTerms(
            issue,
            head["maturity_date"].date(),
            Decimal(head["coupon_rate"]),
            int(head["coupon_freq"]),
        )
        flows[str(gsec_id)] = build_schedule(terms[str(gsec_id)], cal)
    days = [d.date() for d in quotes["date"]]
    settles = [settlement_date(d, cal, s.pricing) for d in days]
    ids = quotes["gsec_id"].tolist()
    t, cf = cashflow_arrays(
        [flows[i] for i in ids], settles, [use_payment_dates(d, s.pricing) for d in days]
    )
    accrued = np.array(
        [_accrued(flows[i], terms[i].issue_date, st) for i, st in zip(ids, settles, strict=True)]
    )
    dirty = quotes["clean_price"].astype(float).to_numpy() + accrued
    by_day: dict[date, GsecDay] = {}
    has_flow = (cf > 0).any(axis=1)
    for day, index in _rows_by_day(days).items():
        index = index[has_flow[index]]
        if index.size:
            width = int((cf[index] > 0).sum(axis=1).max())
            by_day[day] = GsecDay(t[index, :width], cf[index, :width], dirty[index])
    return by_day


def fit_curves(md: MarketData, cal: Calendar, s: Settings) -> dict[date, CurveFit]:
    return fit_all(gsec_inputs(md, cal, s), s.pricing.compounding_per_year, s.solver, s.curve)


def trade_spreads(
    md: MarketData, curves: dict[date, CurveFit], cal: Calendar, s: Settings
) -> TradeSpreads:
    """z-spread over the trade-date curve for every trade; rows that cannot be solved are logged."""
    trades = md.trades.sort_values(["trade_ts", "trade_id"], kind="stable").reset_index(drop=True)
    bonds = md.bonds.set_index("isin")
    terms = {
        isin: BondTerms(
            row["issue_date"].date(),
            row["maturity_date"].date(),
            Decimal(row["coupon_rate"]),
            int(row["coupon_freq"]),
        )
        for isin, row in bonds.iterrows()
    }
    flows = {isin: build_schedule(term, cal) for isin, term in terms.items()}
    days = [ts.date() for ts in trades["trade_ts"]]
    isins = trades["isin"].tolist()
    settles = [settlement_date(d, cal, s.pricing) for d in days]
    t, cf = cashflow_arrays(
        [flows[i] for i in isins], settles, [use_payment_dates(d, s.pricing) for d in days]
    )
    accrued = np.array(
        [_accrued(flows[i], terms[i].issue_date, st) for i, st in zip(isins, settles, strict=True)]
    )
    dirty = trades["price"].astype(float).to_numpy() + accrued
    m = s.pricing.compounding_per_year
    df_curve = np.ones_like(t)
    has_curve = np.array([d in curves for d in days])
    for day, index in _rows_by_day(days).items():
        if day in curves:
            df_curve[index] = discount_factor(curves[day], t[index], m)
    has_flow = (cf > 0).any(axis=1)
    solvable = has_curve & has_flow & (dirty > 0)
    z = np.full(len(trades), np.nan)
    converged = np.zeros(len(trades), dtype=bool)
    if solvable.any():
        solution = solve_zspread(
            t[solvable], cf[solvable], df_curve[solvable], dirty[solvable], m, s.solver
        )
        z[solvable] = solution.x
        converged[solvable] = solution.converged
    reason = np.where(
        ~has_curve,
        "no curve for the trade date",
        np.where(
            ~has_flow,
            "no cash flow after settlement",
            np.where(~solvable, "non-positive dirty price", ""),
        ),
    )
    reason = np.where(solvable & ~converged, "z-spread solver did not converge", reason)
    good = reason == ""
    spreads = pd.DataFrame(
        {
            "trade_id": trades["trade_id"],
            "isin": trades["isin"],
            "date": pd.to_datetime(days),
            "ts": trades["trade_ts"],
            "z_bp": z * BP,
            "notional_cr": trades["notional_cr"],
            "is_inter_scheme": trades["is_inter_scheme"],
        }
    )
    return TradeSpreads(
        spreads=spreads[good].reset_index(drop=True)[SPREAD_COLUMNS],
        rejected=pd.DataFrame(
            {"trade_id": trades["trade_id"][~good], "reason": reason[~good]}
        ).reset_index(drop=True),
    )


def _daily_means(frame: pd.DataFrame) -> pd.DataFrame:
    """One row per (isin, date): notional-weighted mean spread, in a fixed row order."""
    ordered = frame.sort_values(["ts", "trade_id"], kind="stable")
    weighted = ordered.assign(weighted=ordered["z_bp"] * ordered["notional_cr"])
    grouped = weighted.groupby(["isin", "date"], sort=True)
    out = grouped.agg(
        weighted=("weighted", "sum"), n_trades=("trade_id", "size"), notional=("notional_cr", "sum")
    ).reset_index()
    out["s_bp"] = out["weighted"] / out["notional"]
    return out[DAILY_COLUMNS]


def eligible(spreads: pd.DataFrame, cal: Calendar, s: Settings) -> pd.Series:
    """Lot-size and inter-scheme filter, then a trailing-window outlier test per bond.

    The window holds the bond's base-eligible daily spreads from the previous
    `outlier_window_days` working days, strictly before the print's own date. A print is an
    outlier when it lies more than `outlier_sd` sample standard deviations from the window mean;
    with fewer than `outlier_min_points` days, or zero spread in the window, it never is.
    """
    el = s.eligibility
    base = (spreads["notional_cr"] >= el.min_lot_cr) & ~spreads["is_inter_scheme"]
    if not base.any():
        return base
    history = _daily_means(spreads[base])
    grid = pd.DatetimeIndex(
        cal.working_days(spreads["date"].min().date(), spreads["date"].max().date())
    )

    def position(dates: pd.Series) -> NDArray[np.int64]:
        return np.searchsorted(grid.to_numpy(), dates.to_numpy(), side="left").astype(np.int64)

    codes = {isin: k for k, isin in enumerate(sorted(spreads["isin"].unique()))}
    stride = len(grid) + el.outlier_window_days + 2
    h_key = history["isin"].map(codes).to_numpy() * stride + position(history["date"])
    order = np.argsort(h_key, kind="stable")
    h_key, h_s = h_key[order], history["s_bp"].to_numpy()[order]
    cum = np.concatenate([[0.0], np.cumsum(h_s)])
    cum2 = np.concatenate([[0.0], np.cumsum(h_s**2)])
    p_pos = position(spreads["date"])
    p_code = spreads["isin"].map(codes).to_numpy() * stride
    lo = np.searchsorted(h_key, p_code + np.maximum(p_pos - el.outlier_window_days, 0), "left")
    hi = np.searchsorted(h_key, p_code + p_pos, "left")
    count = hi - lo
    total = cum[hi] - cum[lo]
    mean = np.divide(total, count, out=np.zeros(len(count)), where=count > 0)
    sum_sq = cum2[hi] - cum2[lo]
    variance = np.divide(
        sum_sq - count * mean**2,
        count - 1,
        out=np.zeros(len(count)),
        where=count > 1,
    )
    sd = np.sqrt(np.maximum(variance, 0.0))
    testable = (count >= el.outlier_min_points) & (sd > 0)
    outlier = testable & (np.abs(spreads["z_bp"].to_numpy() - mean) > el.outlier_sd * sd)
    return base & ~pd.Series(outlier, index=spreads.index)


def daily(spreads: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:
    """Eligible prints aggregated to one row per bond and day."""
    return _daily_means(spreads[mask])


def rating_events(ratings: pd.DataFrame) -> pd.DataFrame:
    """Rating changes keyed by publication date; the last change of a day wins."""
    events = ratings.assign(
        published_date=ratings["published_ts"].dt.tz_localize(None).dt.normalize()
    ).sort_values(["published_ts", "issuer_id"], kind="stable")
    events = events.drop_duplicates(["issuer_id", "published_date"], keep="last")
    return events[["issuer_id", "rating", "published_date"]].reset_index(drop=True)


class PitStore:
    """DuckDB ASOF joins with a strict `<`: the latest row dated before each query date."""

    def __init__(self, daily_spreads: pd.DataFrame, ratings: pd.DataFrame) -> None:
        self._db = duckdb.connect(":memory:")
        for name, table in (
            (
                "daily",
                daily_spreads.sort_values(["isin", "date"], kind="stable").reset_index(drop=True),
            ),
            (
                "ratings",
                rating_events(ratings).sort_values(["issuer_id", "published_date"], kind="stable"),
            ),
        ):
            self._db.register("source", table)
            self._db.execute(f"CREATE TABLE {name} AS SELECT * FROM source")  # noqa: S608
            self._db.unregister("source")

    def last_before(self, queries: pd.DataFrame) -> pd.DataFrame:
        """For each (isin, date) query, the latest daily row dated strictly before `date`."""
        frame = queries[["isin", "date"]].reset_index(drop=True).assign(qid=lambda f: f.index)
        found = self._ask(
            "q_daily",
            frame,
            """
            SELECT q.qid, d.date AS last_date, d.s_bp, d.n_trades, d.notional
            FROM q_daily q ASOF LEFT JOIN daily d ON q.isin = d.isin AND q.date > d.date
            ORDER BY q.qid
            """,
        )
        merged = frame.merge(found, on="qid", how="left").drop(columns="qid")
        merged.index = queries.index
        return merged

    def rating_before(self, queries: pd.DataFrame) -> pd.DataFrame:
        """For each (issuer_id, date) query, the rating published strictly before `date`."""
        frame = queries[["issuer_id", "date"]].reset_index(drop=True).assign(qid=lambda f: f.index)
        found = self._ask(
            "q_rating",
            frame,
            """
            SELECT q.qid, r.rating, r.published_date
            FROM q_rating q ASOF LEFT JOIN ratings r
              ON q.issuer_id = r.issuer_id AND q.date > r.published_date
            ORDER BY q.qid
            """,
        )
        merged = frame.merge(found, on="qid", how="left").drop(columns="qid")
        merged.index = queries.index
        return merged

    def _ask(self, name: str, queries: pd.DataFrame, sql: str) -> pd.DataFrame:
        """Run `sql` on a private cursor so concurrent readers never share a connection."""
        cursor = self._db.cursor()
        try:
            cursor.register(name, queries)
            return cursor.execute(sql).df()
        finally:
            cursor.close()
