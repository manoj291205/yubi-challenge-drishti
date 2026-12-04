"""Stylized-facts check of the synthetic market (CLAUDE.md §3.5, PSEUDOCODE M3).

Facts that need only the published files are always checked; the sector correlation and the
crisis widening need the generator's truth frame and are skipped when it is not given.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from scipy.stats import chi2

from valuation.config import DEFAULT_RATING, RATING_SCALE, SECTORS, Settings
from valuation.market.generator import working_days
from valuation.market.schema import MarketData


@dataclass(frozen=True)
class Check:
    name: str
    value: float
    low: float
    high: float
    ok: bool


def _within(name: str, value: float, low: float, high: float) -> Check:
    return Check(name, float(value), float(low), float(high), bool(low <= value <= high))


def _day_grid(md: MarketData) -> NDArray[np.datetime64]:
    """Working days spanned by the G-sec quotes, i.e. the data's own market window."""
    quoted = md.gsec_quotes["date"]
    days = working_days(quoted.min().date(), quoted.max().date(), md.calendar())
    if not days:
        raise ValueError("the G-sec quotes span no working day")
    return np.array(days, dtype="datetime64[D]")


def _alive_and_counts(
    md: MarketData, s: Settings, grid: NDArray[np.datetime64]
) -> tuple[NDArray[np.bool_], NDArray[np.int64]]:
    """Bond-days on which a trade could occur, and the trade count on each."""
    bonds = md.bonds
    issue = bonds["issue_date"].to_numpy("datetime64[D]")
    last = (bonds["maturity_date"] - pd.Timedelta(days=s.market.min_residual_days)).to_numpy(
        "datetime64[D]"
    )
    ratings = md.ratings
    default_day = (
        ratings[ratings["rating"] == DEFAULT_RATING]
        .groupby("issuer_id")["published_ts"]
        .min()
        .dt.tz_localize(None)
        .dt.normalize()
    )
    defaulted_on = {issuer: day.date() for issuer, day in default_day.items()}
    never = np.datetime64("9999-12-31")
    stop = np.array(
        [
            np.datetime64(defaulted_on[i]) if i in defaulted_on else never
            for i in bonds["issuer_id"]
        ],
        dtype="datetime64[D]",
    )
    day = grid[:, None]
    alive = (day >= issue) & (day <= last) & (day < stop)
    position = pd.Series(np.arange(len(bonds)), index=bonds["isin"])
    trade_day = md.trades["trade_ts"].dt.tz_localize(None).dt.normalize()
    traded = trade_day.to_numpy("datetime64[D]")
    inside = (traded >= grid[0]) & (traded <= grid[-1])
    rows = np.searchsorted(grid, traded[inside])
    cols = position.loc[md.trades["isin"][inside]].to_numpy()
    counts = np.zeros(alive.shape, dtype=np.int64)
    np.add.at(counts, (rows, cols), 1)
    return alive, counts


def _traded_fraction(alive: NDArray[np.bool_], counts: NDArray[np.int64], s: Settings) -> Check:
    value = ((counts > 0) & alive).sum() / alive.sum()
    target, tol = s.arrivals.traded_fraction, s.stylized.traded_fraction_tol
    return _within("traded_fraction", value, target - tol, target + tol)


def _dispersion(alive: NDArray[np.bool_], counts: NDArray[np.int64], s: Settings) -> Check:
    """Pearson dispersion of daily counts around each bond's own mean (not across bonds).

    Bonds differ in intensity, which alone would push a pooled variance/mean above 1; centring on
    each bond's mean leaves only clustering. A plain Poisson process scores 1.
    """
    days = alive.sum(axis=0)
    total = (counts * alive).sum(axis=0)
    usable = days >= 2
    mean = np.where(usable, total / np.maximum(days, 1), 0.0)
    squares = (((counts - mean) ** 2) * alive).sum(axis=0)
    expected = ((days - 1) * mean)[usable].sum()
    index = float(squares[usable].sum() / expected) if expected > 0 else float("nan")
    return _within("dispersion_index", index, s.stylized.dispersion_min, np.inf)


def _sector_correlation(truth: pd.DataFrame, s: Settings) -> Check:
    """Mean pairwise correlation of daily fair-spread changes within a sector.

    Days inside the IL&FS window, an issuer's own rating-change days and regime flips are left
    out: scenario ramps, rating steps and the regime multiplier are deliberate jumps rather than
    the one-factor shock.
    """
    ilfs = s.scenarios.ilfs
    fair = truth.pivot(index="date", columns="issuer_id", values="fair_bp").sort_index()
    rating = truth.pivot(index="date", columns="issuer_id", values="rating").sort_index()
    regime = truth.pivot(index="date", columns="issuer_id", values="regime").sort_index()
    change = fair.diff().mask((rating != rating.shift()) | (regime != regime.shift()))
    first = int((fair.index >= ilfs.start_date.isoformat()).argmax())
    window = slice(first, first + ilfs.persist_days + ilfs.decay_days + 1)
    change.iloc[window] = np.nan
    sector = truth.drop_duplicates("issuer_id").set_index("issuer_id")["sector"].loc[fair.columns]
    means = []
    for name in SECTORS:
        corr = change.loc[:, (sector == name).to_numpy()].corr().to_numpy()
        off_diagonal = ~np.eye(corr.shape[0], dtype=np.bool_)
        means.append(float(np.nanmean(corr[off_diagonal])))
    rho, tol = s.spreads.sector_rho, s.stylized.rho_tol
    return _within("sector_correlation", float(np.mean(means)), rho - tol, rho + tol)


def _crisis_ratio(truth: pd.DataFrame, s: Settings) -> Check:
    """NBFC/HFC widening over PSU widening from the day before the shock to the end of the ramp.

    Read from the generator's fair spreads, so it confirms the scenario was applied as configured;
    the same widening on observed trade spreads is checked once the store exists (M4).
    """
    ilfs = s.scenarios.ilfs
    fair = truth.pivot(index="date", columns="issuer_id", values="fair_bp").sort_index()
    first = int((fair.index >= ilfs.start_date.isoformat()).argmax())
    sector = truth.drop_duplicates("issuer_id").set_index("issuer_id")["sector"].loc[fair.columns]
    change = fair.iloc[first + ilfs.ramp_days] / fair.iloc[first - 1]

    def widening(names: tuple[str, ...]) -> float:
        return float(change[sector.isin(names).to_numpy()].median())

    ratio = widening(("NBFC", "HFC")) / widening(("PSU",))
    expected = ilfs.nbfc_mult / ilfs.psu_mult
    tol = s.stylized.crisis_ratio_rel_tol
    return _within("crisis_nbfc_over_psu", ratio, expected * (1 - tol), expected * (1 + tol))


def _transition_fit(md: MarketData, s: Settings, grid: NDArray[np.datetime64]) -> Check:
    """Pearson chi-square of daily rating moves against I + (P - I)/252, pooled over rows."""
    n_states = len(RATING_SCALE)
    matrix = np.asarray(s.ratings.transition_matrix)
    identity = np.eye(n_states)
    daily = np.clip(identity + (matrix - identity) / s.ratings.working_days_per_year, 0.0, None)
    daily /= daily.sum(axis=1, keepdims=True)
    state = {name: k for k, name in enumerate(RATING_SCALE)}
    moves = np.zeros((n_states, n_states))
    trials = np.zeros(n_states)
    published = (
        md.ratings["published_ts"].dt.tz_localize(None).dt.normalize().to_numpy("datetime64[D]")
    )
    last_day = len(grid) - 1
    shifted = np.searchsorted(grid, published) - s.ratings.publication_lag_days
    event_day = np.clip(shifted, 0, last_day)
    for _, group in md.ratings.assign(day=event_day).groupby("issuer_id", sort=True):
        days = group["day"].to_numpy()
        names = [state[r] for r in group["rating"]]
        for k, current in enumerate(names):
            end = days[k + 1] if k + 1 < len(names) else last_day
            trials[current] += end - days[k]
            if k + 1 < len(names):
                moves[current, names[k + 1]] += 1
    statistic, dof = 0.0, 0
    for row in range(n_states - 1):
        if trials[row] == 0:
            continue
        expected = trials[row] * daily[row]
        observed = moves[row].copy()
        observed[row] = trials[row] - observed.sum()
        small = expected < s.stylized.chi2_min_expected
        small[row] = False
        pooled_e, pooled_o = expected[small].sum(), observed[small].sum()
        stay = int((~small)[:row].sum())
        e, o = expected[~small], observed[~small]
        if pooled_e >= s.stylized.chi2_min_expected:
            e, o = np.append(e, pooled_e), np.append(o, pooled_o)
        else:
            e[stay] += pooled_e
            o[stay] += pooled_o
        statistic += float(((o - e) ** 2 / e).sum())
        dof += len(e) - 1
    p_value = float(chi2.sf(statistic, dof))
    return _within("transition_chi2_p_value", p_value, s.stylized.chi2_level, 1.0)


def check_files(md: MarketData, s: Settings) -> list[Check]:
    """Facts that need only the published files."""
    grid = _day_grid(md)
    alive, counts = _alive_and_counts(md, s, grid)
    return [
        _traded_fraction(alive, counts, s),
        _dispersion(alive, counts, s),
        _transition_fit(md, s, grid),
    ]


def check_truth(truth: pd.DataFrame, s: Settings) -> list[Check]:
    """Facts that need the generator's fair spreads."""
    return [_sector_correlation(truth, s), _crisis_ratio(truth, s)]


def check(md: MarketData, s: Settings, truth: pd.DataFrame | None = None) -> list[Check]:
    return check_files(md, s) + ([] if truth is None else check_truth(truth, s))
