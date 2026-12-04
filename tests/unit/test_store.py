from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_market_schema import LIMITS, write_folder

from valuation.calendar import Calendar
from valuation.config import DEFAULT_CONFIG, Settings, load_settings
from valuation.curve import fit_all
from valuation.daycount import yearfrac_actact
from valuation.market.schema import load_dir
from valuation.store import (
    PitStore,
    daily,
    eligible,
    fit_curves,
    gsec_inputs,
    rating_events,
    trade_spreads,
)

CAL = Calendar(frozenset())
FLAT = 0.07
Z_BP = 150.0
TRADE_DAY = date(2019, 3, 5)
SETTLE = date(2019, 3, 6)
CORPORATE_MATURITY = date(2022, 3, 6)


def _gsec_rows(day: date) -> str:
    rows = []
    for k, years in enumerate((1, 2, 3, 5, 7, 10)):
        maturity = date(2019 + years, 3, 6)
        paid = CAL.prev_working(maturity)
        price = 100.0 * (1.0 + FLAT) ** (-float(yearfrac_actact(SETTLE, paid)))
        rows.append(f"{day},GS{k},{maturity},0.0000,2,{price:.6f}")
    return (
        "date,gsec_id,maturity_date,coupon_rate,coupon_freq,clean_price\n" + "\n".join(rows) + "\n"
    )


def _flat_market(tmp_path: Path, trade_day: date = TRADE_DAY) -> Path:
    years = float(yearfrac_actact(SETTLE, CAL.prev_working(CORPORATE_MATURITY)))
    price = 100.0 * (1.0 + FLAT) ** (-years) * (1.0 + Z_BP / 1e4) ** (-years)
    bonds = (
        "isin,issuer_id,sector,issue_date,maturity_date,coupon_rate,coupon_freq,face\n"
        f"INE9ZZZE0700,I1,CORP,2018-03-06,{CORPORATE_MATURITY},0.0000,1,100\n"
    )
    trades = (
        "trade_id,isin,trade_ts,price,notional_cr,is_inter_scheme\n"
        f"T1,INE9ZZZE0700,{trade_day}T11:00:00+05:30,{price:.6f},10.00,false\n"
    )
    ratings = "issuer_id,rating,published_ts\nI1,AA,2018-03-01T18:00:00+05:30\n"
    return write_folder(
        tmp_path,
        bonds=bonds,
        trades=trades,
        ratings=ratings,
        gsec_quotes=_gsec_rows(TRADE_DAY),
        holidays="date,name\n2019-01-26,Republic Day\n",
    )


def test_a_trade_on_a_flat_curve_recovers_its_z_spread(tmp_path: Path, cfg: Settings) -> None:
    md = load_dir(_flat_market(tmp_path), LIMITS)
    curves = fit_curves(md, md.calendar(), cfg)
    priced = trade_spreads(md, curves, md.calendar(), cfg)
    assert priced.rejected.empty
    assert priced.spreads["z_bp"].iloc[0] == pytest.approx(Z_BP, abs=0.1)
    assert list(priced.spreads.columns) == [
        "trade_id", "isin", "date", "ts", "z_bp", "notional_cr", "is_inter_scheme",
    ]  # fmt: skip


def test_a_trade_without_a_curve_is_logged_not_dropped_silently(
    tmp_path: Path, cfg: Settings
) -> None:
    folder = _flat_market(tmp_path, trade_day=date(2019, 3, 7))
    md = load_dir(folder, LIMITS)
    curves = fit_curves(md, md.calendar(), cfg)
    priced = trade_spreads(md, curves, md.calendar(), cfg)
    assert priced.spreads.empty
    assert priced.rejected["reason"].tolist() == ["no curve for the trade date"]
    assert priced.rejected["trade_id"].tolist() == ["T1"]


def test_gsec_inputs_have_dirty_price_equal_to_clean_for_zero_coupons(
    tmp_path: Path, cfg: Settings
) -> None:
    md = load_dir(_flat_market(tmp_path), LIMITS)
    day = gsec_inputs(md, md.calendar(), cfg)[TRADE_DAY]
    np.testing.assert_allclose(
        day.dirty, md.gsec_quotes["clean_price"].astype(float).to_numpy(), rtol=1e-12
    )
    assert fit_all({TRADE_DAY: day}, 1, cfg.solver, cfg.curve)[TRADE_DAY].rmse_bp < 0.01


def _prints(rows: list[tuple[str, int, float, float, bool]]) -> pd.DataFrame:
    """(isin, day offset, z_bp, notional_cr, inter_scheme) -> a spreads frame."""
    days = pd.bdate_range("2019-01-07", periods=max(r[1] for r in rows) + 1)
    return pd.DataFrame(
        {
            "trade_id": [f"T{k:05d}" for k in range(len(rows))],
            "isin": [r[0] for r in rows],
            "date": [days[r[1]] for r in rows],
            "ts": [days[r[1]] + pd.Timedelta(hours=11, minutes=k) for k, r in enumerate(rows)],
            "z_bp": [r[2] for r in rows],
            "notional_cr": [r[3] for r in rows],
            "is_inter_scheme": [r[4] for r in rows],
        }
    )


def test_small_lots_and_inter_scheme_prints_are_never_eligible(cfg: Settings) -> None:
    spreads = _prints([("A", 0, 100.0, 4.99, False), ("A", 1, 100.0, 5.0, False),
                       ("A", 2, 100.0, 50.0, True)])  # fmt: skip
    assert eligible(spreads, CAL, cfg).tolist() == [False, True, False]


def test_an_outlier_against_its_trailing_window_is_not_eligible(cfg: Settings) -> None:
    history = [("A", d, 200.0 + (-1) ** d, 10.0, False) for d in range(10)]
    spreads = _prints([*history, ("A", 12, 260.0, 10.0, False), ("A", 13, 201.0, 10.0, False)])
    mask = eligible(spreads, CAL, cfg)
    assert mask.iloc[:10].all()
    assert not mask.iloc[10]
    assert mask.iloc[11]


def test_fewer_than_three_history_days_never_make_an_outlier(cfg: Settings) -> None:
    spreads = _prints([("A", 0, 100.0, 10.0, False), ("A", 1, 105.0, 10.0, False),
                       ("A", 2, 900.0, 10.0, False)])  # fmt: skip
    assert eligible(spreads, CAL, cfg).tolist() == [True, True, True]


def test_history_older_than_the_window_is_ignored(cfg: Settings) -> None:
    short = load_settings(DEFAULT_CONFIG, {"YUBI__eligibility__outlier_window_days": "5"})
    old = [("A", d, 100.0 + d % 2, 10.0, False) for d in range(6)]
    spreads = _prints([*old, ("A", 40, 300.0, 10.0, False)])
    assert eligible(spreads, CAL, short).iloc[-1]
    assert not eligible(spreads, CAL, cfg).iloc[-1]


def _naive_eligible(spreads: pd.DataFrame, cal: Calendar, s: Settings) -> list[bool]:
    el = s.eligibility
    base = (spreads["notional_cr"] >= el.min_lot_cr) & ~spreads["is_inter_scheme"]
    days = cal.working_days(spreads["date"].min().date(), spreads["date"].max().date())
    position = {pd.Timestamp(d): k for k, d in enumerate(days)}
    history = daily(spreads, base)
    out = []
    for row, ok in zip(spreads.itertuples(), base, strict=True):
        if not ok:
            out.append(False)
            continue
        here = position[row.date]
        window = history[
            (history["isin"] == row.isin)
            & (history["date"].map(position) >= max(here - el.outlier_window_days, 0))
            & (history["date"].map(position) < here)
        ]["s_bp"].to_numpy()
        outlier = False
        if len(window) >= el.outlier_min_points:
            sd = window.std(ddof=1)
            outlier = sd > 0 and abs(row.z_bp - window.mean()) > el.outlier_sd * sd
        out.append(not outlier)
    return out


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_vectorised_eligibility_matches_a_naive_loop(seed: int, cfg: Settings) -> None:
    rng = np.random.default_rng(seed)
    rows = [
        (
            f"B{int(rng.integers(0, 4))}",
            int(rng.integers(0, 120)),
            float(rng.normal(300, 25) + (150 if rng.random() < 0.05 else 0)),
            float(rng.choice([2.0, 6.0, 9.0, 20.0])),
            bool(rng.random() < 0.1),
        )
        for _ in range(250)
    ]
    spreads = _prints(rows)
    assert eligible(spreads, CAL, cfg).tolist() == _naive_eligible(spreads, CAL, cfg)


def test_eligibility_is_invariant_to_row_order(cfg: Settings) -> None:
    rng = np.random.default_rng(5)
    rows = [("A", int(d), float(rng.normal(300, 20)), 8.0, False) for d in rng.integers(0, 80, 60)]
    spreads = _prints(rows)
    shuffled = spreads.sample(frac=1.0, random_state=0)
    first = eligible(spreads, CAL, cfg)
    second = eligible(shuffled, CAL, cfg).sort_index()
    pd.testing.assert_series_equal(first, second)


def test_daily_rows_are_notional_weighted_and_ordered() -> None:
    spreads = _prints([("B", 0, 100.0, 10.0, False), ("B", 0, 200.0, 30.0, False),
                       ("A", 1, 50.0, 5.0, False)])  # fmt: skip
    out = daily(spreads, pd.Series(True, index=spreads.index))
    assert out["isin"].tolist() == ["A", "B"]
    assert out["s_bp"].tolist() == [50.0, pytest.approx(175.0)]
    assert out["n_trades"].tolist() == [1, 2]
    assert out["notional"].tolist() == [5.0, 40.0]


def test_daily_is_invariant_to_row_order() -> None:
    spreads = _prints([("B", 0, 100.0, 10.0, False), ("B", 0, 200.0, 30.0, False),
                       ("A", 1, 50.0, 5.0, False), ("A", 1, 70.0, 3.0, False)])  # fmt: skip
    mask = pd.Series(True, index=spreads.index)
    shuffled = spreads.sample(frac=1.0, random_state=2)
    pd.testing.assert_frame_equal(
        daily(spreads, mask), daily(shuffled, pd.Series(True, index=shuffled.index))
    )


# ---- point-in-time store (I5) ---------------------------------------------------------------


def _daily_table(entries: list[tuple[str, int]]) -> pd.DataFrame:
    base = pd.Timestamp("2019-01-01")
    return pd.DataFrame(
        {
            "isin": [e[0] for e in entries],
            "date": [base + pd.Timedelta(days=e[1]) for e in entries],
            "s_bp": [100.0 + 7 * k for k in range(len(entries))],
            "n_trades": [1 + k % 3 for k in range(len(entries))],
            "notional": [5.0 + k for k in range(len(entries))],
        }
    )


EMPTY_RATINGS = pd.DataFrame(
    {
        "issuer_id": ["I1"],
        "rating": ["AA"],
        "published_ts": [pd.Timestamp("2018-01-01 18:00", tz="Asia/Kolkata")],
    }
)


def _oracle(daily_rows: pd.DataFrame, queries: pd.DataFrame) -> pd.DataFrame:
    left = queries.reset_index().sort_values("date", kind="stable")
    right = daily_rows.rename(columns={"date": "last_date"}).assign(date=daily_rows["date"])
    merged = pd.merge_asof(
        left, right.sort_values("date", kind="stable"), on="date", by="isin",
        allow_exact_matches=False,
    )  # fmt: skip
    return (
        merged.set_index("index")
        .sort_index()
        .rename_axis(None)[["last_date", "s_bp", "n_trades", "notional"]]
    )


def test_I5_strict_asof_matches_the_pandas_oracle_and_excludes_the_query_day() -> None:
    entries = [("A", 0), ("A", 3), ("A", 10), ("B", 3), ("B", 4)]
    table = _daily_table(entries)
    queries = pd.DataFrame(
        {
            "isin": ["A", "A", "A", "A", "B", "B", "C"],
            "date": pd.to_datetime(
                ["2019-01-01", "2019-01-02", "2019-01-04", "2019-01-11", "2019-01-04", "2019-01-05",
                 "2019-01-05"]
            ),
        }
    )  # fmt: skip
    found = PitStore(table, EMPTY_RATINGS).last_before(queries)
    expected = _oracle(table, queries)
    pd.testing.assert_frame_equal(
        found[["last_date", "s_bp", "n_trades", "notional"]], expected, check_dtype=False
    )
    assert pd.isna(found["last_date"].iloc[0])  # nothing before the first print
    assert found["last_date"].iloc[2] == pd.Timestamp("2019-01-01")
    assert (found["last_date"].dropna() < queries.loc[found["last_date"].notna(), "date"]).all()


def test_I5_a_prints_own_row_is_never_in_its_own_features() -> None:
    table = _daily_table([("A", d) for d in range(0, 30, 2)])
    queries = table[["isin", "date"]]
    found = PitStore(table, EMPTY_RATINGS).last_before(queries)
    assert (found["last_date"].dropna() < queries.loc[found["last_date"].notna(), "date"]).all()
    assert found["last_date"].iloc[1:].tolist() == table["date"].iloc[:-1].tolist()


def test_I5_shuffled_inputs_give_identical_output() -> None:
    entries = [("A", d) for d in range(0, 40, 3)] + [("B", d) for d in range(1, 40, 4)]
    table = _daily_table(entries)
    queries = pd.DataFrame(
        {
            "isin": ["A", "B"] * 10,
            "date": pd.to_datetime("2019-01-01") + pd.to_timedelta(range(10, 50, 2), "D"),
        }
    )
    first = PitStore(table, EMPTY_RATINGS).last_before(queries)
    second = PitStore(table.sample(frac=1.0, random_state=3), EMPTY_RATINGS).last_before(queries)
    pd.testing.assert_frame_equal(first, second)


def test_I5_ratings_join_on_publication_date_strictly_before() -> None:
    ratings = pd.DataFrame(
        {
            "issuer_id": ["I1", "I1", "I2"],
            "rating": ["AA", "A", "BBB"],
            "published_ts": pd.to_datetime(
                ["2019-01-01 18:00", "2019-02-01 18:00", "2019-01-15 18:00"]
            ).tz_localize("Asia/Kolkata"),
        }
    )
    queries = pd.DataFrame(
        {
            "issuer_id": ["I1", "I1", "I1", "I2", "I3"],
            "date": pd.to_datetime(
                ["2019-01-01", "2019-01-02", "2019-02-01", "2019-03-01", "2019-03-01"]
            ),
        }
    )
    found = PitStore(_daily_table([("A", 0)]), ratings).rating_before(queries)
    assert [None if pd.isna(r) else r for r in found["rating"][:4]] == [None, "AA", "AA", "BBB"]
    assert pd.isna(found["rating"].iloc[4])


def test_two_ratings_on_one_day_keep_the_later_one() -> None:
    ratings = pd.DataFrame(
        {
            "issuer_id": ["I1", "I1"],
            "rating": ["AA", "A"],
            "published_ts": pd.to_datetime(["2019-01-01 09:00", "2019-01-01 18:00"]).tz_localize(
                "Asia/Kolkata"
            ),
        }
    )
    assert rating_events(ratings)["rating"].tolist() == ["A"]


def test_a_trade_settling_on_the_last_cash_flow_is_rejected_not_fatal(
    tmp_path: Path, cfg: Settings
) -> None:
    md = load_dir(_flat_market(tmp_path), LIMITS)
    last_day = CAL.prev_working(CORPORATE_MATURITY)
    trades = md.trades.copy()
    late = trades.iloc[[0]].assign(
        trade_id="T2", trade_ts=pd.Timestamp(last_day, tz="Asia/Kolkata") + pd.Timedelta(hours=11)
    )
    md = md.__class__(
        md.bonds,
        pd.concat([trades, late], ignore_index=True),
        md.gsec_quotes,
        md.ratings,
        md.holidays,
    )
    priced = trade_spreads(
        md,
        {TRADE_DAY: fit_curves(md, md.calendar(), cfg)[TRADE_DAY]}
        | {last_day: fit_curves(md, md.calendar(), cfg)[TRADE_DAY]},
        md.calendar(),
        cfg,
    )
    assert priced.spreads["trade_id"].tolist() == ["T1"]
    assert priced.rejected["reason"].tolist() == ["no cash flow after settlement"]


def test_a_gsec_quoted_on_its_last_cash_flow_is_left_out_of_the_curve_inputs(
    tmp_path: Path, cfg: Settings
) -> None:
    md = load_dir(_flat_market(tmp_path), LIMITS)
    day = TRADE_DAY
    expiring = md.gsec_quotes.iloc[[0]].assign(
        gsec_id="GSX", maturity_date=pd.Timestamp(day + timedelta(days=1)), date=pd.Timestamp(day)
    )
    quotes = pd.concat([md.gsec_quotes, expiring], ignore_index=True)
    md = md.__class__(md.bonds, md.trades, quotes, md.ratings, md.holidays)
    assert len(gsec_inputs(md, md.calendar(), cfg)[day].dirty) == 6
