"""I11 (coverage per cell and union on the backtest) and I19 (size of the coverage tests)."""

from __future__ import annotations

import numpy as np

from valuation import backtest, stats
from valuation.config import Settings

I19_SERIES = 1000
I19_LENGTH = 1000


def test_I11_every_cell_and_union_covers_within_its_clopper_pearson_bound(
    walk: backtest.Predictions, cfg: Settings
) -> None:
    """Judged on the band the product ships (tracker on). The static split band is reported next
    to it: it under-covers a few cells in the crisis months, which the tracker repairs."""
    evaluation = backtest.evaluate(walk, cfg)
    assert evaluation.kind == "track"
    assert evaluation.under_covered == []
    target = 1 - cfg.conformal.alpha
    assert evaluation.overall.ci_high >= target
    assert min(g.n for g in evaluation.cells.values()) > 0
    assert len([g for g in evaluation.cells.values() if g.n >= cfg.eval.min_cell_trades]) >= 10


def test_I11_the_static_band_is_reported_honestly(
    walk: backtest.Predictions, cfg: Settings
) -> None:
    static = backtest.evaluate(walk, cfg, kind="split")
    shipped = backtest.evaluate(walk, cfg)
    assert static.other_overall.coverage == shipped.overall.coverage
    assert static.overall.coverage <= shipped.overall.coverage


def test_I19_kupiec_and_christoffersen_reject_about_five_percent_of_calibrated_series() -> None:
    rng = np.random.default_rng(20261204)
    alpha = 0.1
    rejects = np.zeros(3)
    for _ in range(I19_SERIES):
        miss = rng.random(I19_LENGTH) < alpha
        ind, cc = stats.christoffersen(miss, alpha)
        rejects += [
            stats.kupiec(miss, alpha).p_value < 0.05,
            ind.p_value < 0.05,
            cc.p_value < 0.05,
        ]
    rate = rejects / I19_SERIES
    tolerance = 3 * np.sqrt(0.05 * 0.95 / I19_SERIES)
    assert np.all(np.abs(rate - 0.05) <= tolerance + 0.01), rate
