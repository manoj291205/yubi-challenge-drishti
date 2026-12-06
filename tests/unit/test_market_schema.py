"""I16: the data contract rejects bad input loudly, with file, row and column."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from valuation.config import DEFAULT_CONFIG, load_settings
from valuation.market.schema import REQUIRED, DataContractError, check_curve_days, load_dir

LIMITS = load_settings(DEFAULT_CONFIG, {}).data

BONDS = """isin,issuer_id,sector,issue_date,maturity_date,coupon_rate,coupon_freq,face
INE9AAAE0700,I1,PSU,2018-01-15,2023-01-15,0.0800,1,100
INE9AAAE0701,I1,PSU,2018-06-30,2025-06-30,0.0825,2,100
INE9BBBE0700,I2,NBFC,2018-03-01,2022-03-01,0.1050,2,100
INE9CCCE0700,I3,CORP,2017-11-20,2021-11-20,0.0950,1,100
INE9DDDE0700,I4,HFC,2018-09-10,2028-09-10,0.0990,2,100
"""
TRADES = """trade_id,isin,trade_ts,price,notional_cr,is_inter_scheme
T1,INE9AAAE0700,2019-03-04T11:30:00+05:30,99.5000,10.00,false
T2,INE9BBBE0700,2019-03-04T12:00:00+05:30,101.2500,6.50,true
T3,INE9AAAE0701,2019-03-05T10:15:00+05:30,98.0000,2.00,false
"""
GSEC = """date,gsec_id,maturity_date,coupon_rate,coupon_freq,clean_price
2019-03-04,GS2025,2025-06-15,0.0700,2,101.0000
2019-03-04,GS2030,2030-06-15,0.0700,2,100.2000
"""
RATINGS = """issuer_id,rating,published_ts
I1,AAA,2018-01-01T18:00:00+05:30
I2,A+,2018-01-01T18:00:00+05:30
I3,BBB,2018-01-01T18:00:00+05:30
I4,AA-,2018-01-01T18:00:00+05:30
"""
HOLIDAYS = "date,name\n2019-03-04,Test holiday\n"
FILES = {
    "bonds": BONDS, "trades": TRADES, "gsec_quotes": GSEC, "ratings": RATINGS, "holidays": HOLIDAYS,
}  # fmt: skip


def write_folder(folder: Path, **overrides: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in {**FILES, **overrides}.items():
        (folder / f"{name}.csv").write_text(text, encoding="utf-8", newline="\n")
    return folder


def test_a_hand_made_five_bond_folder_loads(tmp_path: Path) -> None:
    md = load_dir(write_folder(tmp_path), LIMITS)
    assert len(md.bonds) == 5
    assert list(md.trades["trade_id"]) == ["T1", "T2", "T3"]
    assert str(md.trades["trade_ts"].dt.tz) == "Asia/Kolkata"
    assert md.trades["is_inter_scheme"].tolist() == [False, True, False]
    assert md.calendar().is_working(pd.Timestamp("2019-03-04").date()) is False


def test_a_missing_file_names_the_file(tmp_path: Path) -> None:
    folder = write_folder(tmp_path)
    (folder / "ratings.csv").unlink()
    with pytest.raises(DataContractError, match="ratings: missing"):
        load_dir(folder, LIMITS)


def test_I16_a_missing_column_names_file_and_column(tmp_path: Path) -> None:
    bad = BONDS.replace("coupon_freq,", "")
    bad = "\n".join(
        line.rsplit(",", 2)[0] + ",100" if i else line for i, line in enumerate(bad.splitlines())
    )
    with pytest.raises(DataContractError) as caught:
        load_dir(write_folder(tmp_path, bonds=bad + "\n"), LIMITS)
    assert caught.value.file == "bonds"
    assert caught.value.column == "coupon_freq"


def test_I16_a_negative_price_is_rejected_at_its_row(tmp_path: Path) -> None:
    bad = TRADES.replace("98.0000", "-98.0000")
    with pytest.raises(DataContractError) as caught:
        load_dir(write_folder(tmp_path, trades=bad), LIMITS)
    assert (caught.value.file, caught.value.column) == ("trades", "price")
    assert caught.value.row == 3


def test_I16_maturity_before_issue_is_rejected(tmp_path: Path) -> None:
    bad = BONDS.replace("2022-03-01", "2018-02-01")
    with pytest.raises(DataContractError, match="maturity_date is not after issue_date") as caught:
        load_dir(write_folder(tmp_path, bonds=bad), LIMITS)
    assert caught.value.row == 3


def test_I16_a_duplicate_trade_id_is_rejected(tmp_path: Path) -> None:
    bad = TRADES.replace("T3,", "T1,")
    with pytest.raises(DataContractError, match="duplicate trade_id") as caught:
        load_dir(write_folder(tmp_path, trades=bad), LIMITS)
    assert caught.value.row == 3


@pytest.mark.parametrize(
    ("name", "old", "new", "column"),
    [
        ("bonds", "PSU", "GOVT", "sector"),
        ("bonds", ",1,100\nINE9AAAE0701", ",3,100\nINE9AAAE0701", "coupon_freq"),
        ("bonds", "0.0800", "-0.0800", "coupon_rate"),
        ("bonds", "2018-01-15", "15/01/2018", "issue_date"),
        ("trades", "INE9BBBE0700", "INE9ZZZE0700", "isin"),
        ("trades", "10.00", "0", "notional_cr"),
        ("trades", "false\nT2", "maybe\nT2", "is_inter_scheme"),
        ("trades", "2019-03-04T11:30:00+05:30", "2019-03-04 11:30", "trade_ts"),
        ("trades", "2019-03-05T10:15:00+05:30", "2018-01-01T10:15:00+05:30", "trade_ts"),
        ("ratings", "AAA", "AAAA", "rating"),
        ("ratings", "I4,AA-", "I9,AA-", "issuer_id"),
        ("gsec_quotes", "101.0000", "0", "clean_price"),
        ("gsec_quotes", "2025-06-15", "2019-03-01", "maturity_date"),
        ("holidays", "2019-03-04", "not-a-date", "date"),
    ],
)
def test_I16_bad_values_raise_with_the_offending_column(
    tmp_path: Path, name: str, old: str, new: str, column: str
) -> None:
    text = FILES[name]
    assert old in text
    with pytest.raises(DataContractError) as caught:
        load_dir(write_folder(tmp_path, **{name: text.replace(old, new, 1)}), LIMITS)
    assert (caught.value.file, caught.value.column) == (name, column)
    assert caught.value.row is not None


def test_a_duplicate_holiday_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(DataContractError, match="duplicate date"):
        load_dir(write_folder(tmp_path, holidays=HOLIDAYS + "2019-03-04,Again\n"), LIMITS)


def test_parquet_is_read_like_csv(tmp_path: Path) -> None:
    folder = write_folder(tmp_path / "csv")
    target = tmp_path / "parquet"
    target.mkdir()
    for name in REQUIRED:
        pd.read_csv(folder / f"{name}.csv", dtype=str, keep_default_na=False).to_parquet(
            target / f"{name}.parquet", index=False
        )
    from_csv, from_parquet = load_dir(folder, LIMITS), load_dir(target, LIMITS)
    pd.testing.assert_frame_equal(from_csv.trades, from_parquet.trades)
    pd.testing.assert_frame_equal(from_csv.bonds, from_parquet.bonds)


def test_a_csv_and_a_parquet_of_the_same_table_are_ambiguous(tmp_path: Path) -> None:
    folder = write_folder(tmp_path)
    pd.read_csv(folder / "holidays.csv", dtype=str).to_parquet(folder / "holidays.parquet")
    with pytest.raises(DataContractError, match="both a csv and a parquet"):
        load_dir(folder, LIMITS)


def _rejects(tmp_path: Path, name: str, text: str, match: str) -> DataContractError:
    with pytest.raises(DataContractError, match=match) as caught:
        load_dir(write_folder(tmp_path, **{name: text}), LIMITS)
    return caught.value


@pytest.mark.parametrize("name", ["bonds", "trades", "gsec_quotes", "ratings"])
def test_I16_an_empty_table_is_rejected(tmp_path: Path, name: str) -> None:
    header = FILES[name].splitlines()[0] + "\n"
    assert _rejects(tmp_path, name, header, "no rows").file == name


def test_I16_a_percent_coupon_is_rejected(tmp_path: Path) -> None:
    error = _rejects(tmp_path, "bonds", BONDS.replace("0.0800", "8.00"), "decimal fraction")
    assert (error.column, error.row) == ("coupon_rate", 1)


def test_I16_an_absurd_price_or_notional_is_rejected(tmp_path: Path) -> None:
    _rejects(tmp_path, "trades", TRADES.replace("99.5000", "9999"), "price above")
    _rejects(tmp_path, "trades", TRADES.replace("10.00", "1e9"), "not a number|notional above")
    _rejects(tmp_path, "trades", TRADES.replace("10.00", "999999999"), "notional above")


def test_I16_one_issuer_cannot_have_two_sectors(tmp_path: Path) -> None:
    bad = BONDS.replace("INE9AAAE0701,I1,PSU", "INE9AAAE0701,I1,CORP")
    _rejects(tmp_path, "bonds", bad, "more than one sector")


def test_I16_two_ratings_at_one_timestamp_are_rejected(tmp_path: Path) -> None:
    bad = RATINGS + "I1,D,2018-01-01T18:00:00+05:30\n"
    _rejects(tmp_path, "ratings", bad, "same published_ts")


def test_I16_an_unrated_issuer_is_rejected(tmp_path: Path) -> None:
    bad = RATINGS.replace("I4,AA-,2018-01-01T18:00:00+05:30" + chr(10), "")
    assert _rejects(tmp_path, "ratings", bad, "I4 has bonds but no rating").column == "issuer_id"


def test_I16_a_gsec_id_has_one_maturity(tmp_path: Path) -> None:
    bad = GSEC.replace("GS2030,2030-06-15", "GS2025,2030-06-15")
    _rejects(tmp_path, "gsec_quotes", bad, "more than one maturity_date")


def test_stylized_checks_run_on_a_hand_made_folder_without_raising(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from valuation import datatools
    from valuation.market.stylized import check_files

    quoted_on_a_working_day = GSEC.replace("2019-03-04", "2019-03-05")
    md = load_dir(write_folder(tmp_path, gsec_quotes=quoted_on_a_working_day), LIMITS)
    names = {c.name for c in check_files(md, load_settings(DEFAULT_CONFIG, {}))}
    assert names == {"traded_fraction", "dispersion_index", "transition_chi2_p_value"}
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert datatools.main(["validate"]) in {0, 1}


def test_a_gsec_window_without_a_working_day_is_reported_not_crashed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from valuation import datatools

    write_folder(tmp_path)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert datatools.main(["validate"]) == 1


def test_I16_padded_ids_are_rejected(tmp_path: Path) -> None:
    _rejects(tmp_path, "trades", TRADES.replace("T1,", "T1 ,"), "whitespace")


@pytest.mark.parametrize("name", REQUIRED)
def test_I16_a_zero_byte_file_names_the_file(tmp_path: Path, name: str) -> None:
    with pytest.raises(DataContractError, match=f"{name}: the file is empty") as info:
        load_dir(write_folder(tmp_path, **{name: ""}), LIMITS)
    assert info.value.file == name


def test_a_curve_day_with_too_few_quotes_names_the_date(tmp_path: Path) -> None:
    md = load_dir(write_folder(tmp_path), LIMITS)
    check_curve_days(md.gsec_quotes, 2)
    with pytest.raises(DataContractError, match=r"gsec_quotes, column date: date 2019-03-04 has 2"):
        check_curve_days(md.gsec_quotes, 3)
