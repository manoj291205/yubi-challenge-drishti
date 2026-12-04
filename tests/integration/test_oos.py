"""Out-of-sample: a market the model has never seen (new seed, a milder and later shock, a
different size), run through the same pipeline with nothing retuned. The claim is that the
shipped band covers within its statistical bound and the median beats the baselines it must
beat; if it does not, this test fails rather than the generator being adjusted."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from valuation import pipeline, state
from valuation.config import DEFAULT_CONFIG, load_settings

OOS = {
    "YUBI__seed": "7",
    "YUBI__data__source": "synthetic",
    "YUBI__market__n_issuers": "250",
    "YUBI__scenarios__ilfs__start_date": "2018-11-12",
    "YUBI__scenarios__ilfs__nbfc_mult": "1.6",
    "YUBI__scenarios__ilfs__ramp_days": "25",
}


@pytest.fixture(scope="module")
def oos(tmp_path_factory: pytest.TempPathFactory) -> Iterator[state.Snapshot]:
    settings = load_settings(DEFAULT_CONFIG, OOS)
    pipeline.run(settings, tmp_path_factory.mktemp("oos"))
    yield state.get()
    state._current = None  # noqa: SLF001


def test_the_shipped_band_covers_a_market_it_was_never_tuned_on(oos: state.Snapshot) -> None:
    ev = oos.evaluation
    assert ev.n_rows > 1000
    assert ev.overall.ci_high >= 1 - ev.alpha, (ev.overall.coverage, ev.alpha)
    assert ev.under_covered == [], ev.under_covered


def test_the_median_beats_the_carried_forward_spread_out_of_sample(oos: state.Snapshot) -> None:
    mae = {name: pair[0] for name, pair in oos.evaluation.scores.items()}
    assert mae["model"] < mae["B0"], mae


def test_the_crisis_replay_runs_on_the_new_shock(oos: state.Snapshot) -> None:
    assert oos.crisis is not None
    assert oos.crisis["shock_date"] == "2018-11-12"
    summary = oos.crisis["summary"]
    assert 0 <= summary["split_min_coverage"] <= 1 and 0 <= summary["tracker_min_coverage"] <= 1
