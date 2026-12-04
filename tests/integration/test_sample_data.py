"""The committed data/sample is exactly what the generator writes for the default seed."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest

from valuation.config import DEFAULT_CONFIG, Settings, load_settings
from valuation.market.generator import Simulation, generate, simulate, write
from valuation.market.schema import REQUIRED, load_dir
from valuation.market.stylized import Check, check, check_files, check_truth

SAMPLE = Path("data/sample")
MAX_SAMPLE_BYTES = 10 * 1024 * 1024
GENERATION_BUDGET_SECONDS = 15


@pytest.fixture(scope="module")
def generated(
    tmp_path_factory: pytest.TempPathFactory, cfg: Settings
) -> Iterator[tuple[Path, Simulation]]:
    out = tmp_path_factory.mktemp("generated")
    yield out, generate(cfg, out, with_truth=True)


def test_committed_sample_is_byte_identical_to_a_fresh_run_within_budget(tmp_path: Path) -> None:
    """A separate process (no coverage tracing) regenerates the sample from the default seed."""
    env = {**os.environ, "DATA_DIR": str(tmp_path)}
    started = time.perf_counter()
    subprocess.run(
        [sys.executable, "-m", "valuation.datatools", "sample"],
        env=env,
        check=True,
        capture_output=True,
    )
    assert time.perf_counter() - started <= GENERATION_BUDGET_SECONDS
    for name in REQUIRED:
        assert (SAMPLE / f"{name}.csv").read_bytes() == (tmp_path / f"{name}.csv").read_bytes(), (
            name
        )


def test_truth_is_never_committed() -> None:
    assert not list(SAMPLE.glob("truth*"))


def test_sample_is_small_enough_to_commit() -> None:
    assert sum(p.stat().st_size for p in SAMPLE.iterdir()) <= MAX_SAMPLE_BYTES


def test_sample_passes_the_data_contract(cfg: Settings) -> None:
    md = load_dir(SAMPLE, cfg.data)
    assert len(md.bonds) > 1000
    assert md.trades["trade_id"].is_unique


def test_every_stylized_fact_is_inside_its_band(
    generated: tuple[Path, Simulation], cfg: Settings
) -> None:
    out, sim = generated
    results = check(load_dir(out, cfg.data), cfg, sim.truth)
    assert {r.name for r in results} >= {
        "traded_fraction",
        "dispersion_index",
        "transition_chi2_p_value",
        "sector_correlation",
        "crisis_nbfc_over_psu",
    }
    failed = [r for r in results if not r.ok]
    assert not failed, failed


def test_a_wrong_target_fails_the_traded_fraction_check(
    generated: tuple[Path, Simulation], cfg: Settings
) -> None:
    out, _ = generated
    other = load_settings(DEFAULT_CONFIG, {"YUBI__arrivals__traded_fraction": "0.05"})
    by_name = {r.name: r for r in check(load_dir(out, cfg.data), other)}
    assert not by_name["traded_fraction"].ok


def test_another_seed_gives_another_market(cfg: Settings) -> None:
    small = {"YUBI__market__n_issuers": "40"}
    first = simulate(load_settings(DEFAULT_CONFIG, small)).tables["trades"]
    second = simulate(load_settings(DEFAULT_CONFIG, {**small, "YUBI__seed": str(cfg.seed + 1)}))
    assert not first.equals(second.tables["trades"])


def test_generated_trades_respect_the_calendar_and_bond_life(
    generated: tuple[Path, Simulation], cfg: Settings
) -> None:
    out, _ = generated
    md = load_dir(out, cfg.data)
    cal = md.calendar()
    trade_day = md.trades["trade_ts"].dt.tz_localize(None).dt.normalize()
    assert all(cal.is_working(d.date()) for d in trade_day.unique())
    terms = md.bonds.set_index("isin")
    assert (trade_day >= md.trades["isin"].map(terms["issue_date"])).all()
    assert (trade_day < md.trades["isin"].map(terms["maturity_date"])).all()
    assert (md.trades["price"].astype(float) > 0).all()


def test_print_mix_matches_the_noise_config(
    generated: tuple[Path, Simulation], cfg: Settings
) -> None:
    md = load_dir(generated[0], cfg.data)
    small = (md.trades["notional_cr"] < cfg.noise.reference_lot_cr).mean()
    assert abs(small - cfg.noise.small_lot_share) < 0.03
    assert abs(md.trades["is_inter_scheme"].mean() - cfg.noise.inter_scheme_share) < 0.02


def test_ratings_open_every_issuer_and_default_is_absorbing(
    generated: tuple[Path, Simulation], cfg: Settings
) -> None:
    md = load_dir(generated[0], cfg.data)
    ratings = md.ratings
    assert set(ratings["issuer_id"]) == set(md.bonds["issuer_id"])
    for _, group in ratings.groupby("issuer_id"):
        names = group["rating"].tolist()
        if "D" in names:
            assert names.index("D") == len(names) - 1


def test_the_ilfs_shock_lifts_nbfc_spreads_and_moves_gsecs(
    generated: tuple[Path, Simulation], cfg: Settings
) -> None:
    sim = generated[1]
    truth = sim.truth
    start = str(cfg.scenarios.ilfs.start_date)
    pivot = truth.pivot(index="date", columns="issuer_id", values="fair_bp")
    sectors = truth.drop_duplicates("issuer_id").set_index("issuer_id")["sector"]
    before = pivot[pivot.index < start].iloc[-1]
    after = pivot[pivot.index >= start].iloc[cfg.scenarios.ilfs.ramp_days]
    nbfc = (after / before)[sectors.loc[pivot.columns] == "NBFC"].median()
    psu = (after / before)[sectors.loc[pivot.columns] == "PSU"].median()
    assert nbfc > 1.5 * psu
    quotes = pd.read_csv(generated[0] / "gsec_quotes.csv", dtype={"date": str})
    quotes = quotes[quotes["gsec_id"] == quotes["gsec_id"].iloc[-1]].set_index("date")[
        "clean_price"
    ]
    assert quotes.index.min() < start < quotes.index.max()
    before_price = quotes[quotes.index < start].iloc[-1]
    after_price = quotes[quotes.index >= start].iloc[cfg.scenarios.ilfs.ramp_days]
    assert after_price > before_price + 1.0


def test_datatools_sample_and_validate_run_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from valuation import datatools

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("YUBI__market__n_issuers", "150")
    assert datatools.main(["sample"]) == 0
    assert datatools.main(["validate"]) == 0
    assert datatools.main(["nonsense"]) == 2


def test_datatools_validate_fails_on_a_broken_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from valuation import datatools

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert datatools.main(["validate"]) == 1


def test_a_plain_poisson_market_fails_the_dispersion_check(tmp_path: Path) -> None:
    plain = load_settings(
        DEFAULT_CONFIG,
        {
            "YUBI__market__n_issuers": "80",
            "YUBI__arrivals__alpha": "0",
            "YUBI__arrivals__beta": "0",
            "YUBI__regime__arrival_mult": "1",
        },
    )
    sim = simulate(plain)
    with_data = {r.name: r for r in _check_in_memory(sim, plain, tmp_path)}
    assert not with_data["dispersion_index"].ok
    assert with_data["dispersion_index"].value == pytest.approx(1.0, abs=0.08)


def _check_in_memory(sim: Simulation, settings: Settings, folder: Path) -> list[Check]:
    write(sim, folder)
    return check_files(load_dir(folder, settings.data), settings)


def test_a_wrong_rho_fails_the_sector_correlation_check() -> None:
    weak = load_settings(
        DEFAULT_CONFIG, {"YUBI__market__n_issuers": "80", "YUBI__spreads__sector_rho": "0.2"}
    )
    default = load_settings(DEFAULT_CONFIG, {})
    truth = simulate(weak).truth
    assert next(c for c in check_truth(truth, weak) if c.name == "sector_correlation").ok
    assert not next(c for c in check_truth(truth, default) if c.name == "sector_correlation").ok
