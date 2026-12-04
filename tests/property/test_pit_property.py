"""I5 as a property: the strict ASOF join equals pandas.merge_asof(allow_exact_matches=False)
and never returns a row dated on or after the query date."""

from __future__ import annotations

import pandas as pd
from hypothesis import given
from hypothesis import strategies as st

from valuation.store import PitStore

BASE = pd.Timestamp("2019-01-01")
RATINGS = pd.DataFrame(
    {
        "issuer_id": ["I1"],
        "rating": ["AA"],
        "published_ts": [pd.Timestamp("2018-01-01 18:00", tz="Asia/Kolkata")],
    }
)

rows = st.sets(st.tuples(st.sampled_from("ABC"), st.integers(0, 60)), min_size=1, max_size=40)
queries = st.lists(st.tuples(st.sampled_from("ABCD"), st.integers(0, 70)), min_size=1, max_size=40)


@given(entries=rows, asks=queries)
def test_I5_strict_asof_equals_the_oracle_for_any_table(
    entries: set[tuple[str, int]], asks: list[tuple[str, int]]
) -> None:
    ordered = sorted(entries)
    table = pd.DataFrame(
        {
            "isin": [e[0] for e in ordered],
            "date": [BASE + pd.Timedelta(days=e[1]) for e in ordered],
            "s_bp": [100.0 + k for k in range(len(ordered))],
            "n_trades": [1] * len(ordered),
            "notional": [5.0] * len(ordered),
        }
    )
    asked = pd.DataFrame(
        {"isin": [a[0] for a in asks], "date": [BASE + pd.Timedelta(days=a[1]) for a in asks]}
    )
    found = PitStore(table, RATINGS).last_before(asked)

    left = asked.reset_index().sort_values("date", kind="stable")
    right = table.rename(columns={"date": "last_date"}).assign(date=table["date"])
    oracle = pd.merge_asof(
        left, right.sort_values("date", kind="stable"), on="date", by="isin",
        allow_exact_matches=False,
    ).set_index("index").sort_index().rename_axis(None)  # fmt: skip
    pd.testing.assert_series_equal(found["s_bp"], oracle["s_bp"], check_names=False)
    known = found["last_date"].notna()
    assert (found.loc[known, "last_date"] < asked.loc[known, "date"]).all()
