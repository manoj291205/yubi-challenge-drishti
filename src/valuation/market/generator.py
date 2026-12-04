"""Seeded synthetic Indian corporate-bond market (CLAUDE.md §3.5, PSEUDOCODE M3).

`simulate` builds every table in memory; `write` puts them on disk in the exact layout
`schema.load_dir` reads. Fair spreads go to a separate truth frame no pipeline code reads.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from valuation.calendar import Calendar
from valuation.config import (
    LIVE_RATINGS,
    RATING_SCALE,
    SECTORS,
    IlfsCfg,
    Settings,
)
from valuation.curve import ns_basis
from valuation.daycount import accrued_interest, add_years
from valuation.pricing import (
    cashflow_arrays,
    dirty_from_z,
    round_price,
    settlement_date,
    use_payment_dates,
)
from valuation.schedule import BondTerms, CashFlow, build_schedule

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

IST = timezone(timedelta(hours=5, minutes=30))
BP = 1e-4
BASE36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DAYS_PER_YEAR = 365
NOTIONAL_DP = 2
STREAMS = ("universe", "rates", "spreads", "regime", "ratings", "arrivals", "prints", "gsec")
FACE = "100"
GSEC_FREQ = 2
BOND_FILES = {
    "bonds": ("isin", "issuer_id", "sector", "issue_date", "maturity_date", "coupon_rate",
              "coupon_freq", "face"),
    "trades": ("trade_id", "isin", "trade_ts", "price", "notional_cr", "is_inter_scheme"),
    "gsec_quotes": ("date", "gsec_id", "maturity_date", "coupon_rate", "coupon_freq",
                    "clean_price"),
    "ratings": ("issuer_id", "rating", "published_ts"),
    "holidays": ("date", "name"),
}  # fmt: skip


@dataclass(frozen=True)
class Simulation:
    tables: dict[str, pd.DataFrame]
    truth: pd.DataFrame


def read_holidays(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    return frame.sort_values("date").reset_index(drop=True)


def working_days(start: date, end: date, cal: Calendar) -> list[date]:
    days = [start + timedelta(days=k) for k in range((end - start).days + 1)]
    return [d for d in days if cal.is_working(d)]


def _base36(value: int, width: int) -> str:
    digits = []
    for _ in range(width):
        value, digit = divmod(value, len(BASE36))
        digits.append(BASE36[digit])
    return "".join(reversed(digits))


def ilfs_profile(n_days: int, first_day: int, ilfs: IlfsCfg) -> FloatArray:
    """0 before the shock, ramp to 1 over ramp_days, flat until persist_days, then decay to 0."""
    k = np.arange(n_days, dtype=np.float64) - first_day
    ramp = np.clip(k / ilfs.ramp_days, 0.0, 1.0)
    decay_start = ilfs.persist_days
    fade = np.clip((k - decay_start) / ilfs.decay_days, 0.0, 1.0)
    profile: FloatArray = ramp * (1.0 - fade)
    return profile


def zero_rates(
    beta: FloatArray, shift: FloatArray, t: FloatArray, tau: float, hump_bp: float, hump_tau: float
) -> FloatArray:
    """Zero rates for one curve per row of `beta` (shape [n,3]) at maturities `t` (shape [n,w])."""
    level = (ns_basis(t, tau) * beta[:, None, :]).sum(axis=-1)
    hump = ns_basis(t, hump_tau)[..., 2]
    zero: FloatArray = level + hump_bp * BP * hump + shift[:, None]
    return zero


def _price_from_spread(
    flows: list[list[CashFlow]],
    terms: list[BondTerms],
    settles: list[date],
    pay_dates: list[bool],
    curve_rows: IntArray,
    spread: FloatArray,
    beta: FloatArray,
    shift: FloatArray,
    s: Settings,
) -> list[str]:
    """Clean prices per 100 for bonds trading at `spread` (decimal) over their row's zero curve."""
    m = s.pricing.compounding_per_year
    t, cf = cashflow_arrays(flows, settles, pay_dates)
    zero = zero_rates(
        beta[curve_rows], shift[curve_rows], t, s.rates.tau_years, s.rates.hump_bp,
        s.rates.hump_tau_years,
    )  # fmt: skip
    df_curve = (1.0 + zero / m) ** (-m * t)
    dirty = dirty_from_z(t, cf, df_curve, spread, m)
    prices: list[str] = []
    for k, flow in enumerate(flows):
        accrued = accrued_interest(
            [f.pay for f in flow], [f.coupon for f in flow], terms[k].issue_date, settles[k]
        )
        clean = Decimal(float(dirty[k])) - accrued
        prices.append(str(round_price(clean, s.pricing)))
    return prices


def _ar1(rng: np.random.Generator, phi: list[float], sigma: list[float], n: int) -> FloatArray:
    """Zero-mean AR(1) paths, one column per factor, started from the stationary distribution."""
    phi_a = np.asarray(phi)
    sd = np.asarray(sigma) * BP
    shocks = rng.standard_normal((n, 3)) * sd
    path = np.empty((n, 3))
    path[0] = shocks[0] / np.sqrt(1.0 - phi_a**2)
    for t in range(1, n):
        path[t] = phi_a * path[t - 1] + shocks[t]
    return path


def _markov_regime(rng: np.random.Generator, n: int, p_enter: float, p_exit: float) -> IntArray:
    draws = rng.random(n)
    state = np.zeros(n, dtype=np.int64)
    for t in range(1, n):
        flip = p_exit if state[t - 1] else p_enter
        state[t] = state[t - 1] ^ int(draws[t] < flip)
    return state


def _rating_paths(
    rng: np.random.Generator, start: IntArray, matrix: list[list[float]], n: int, per_year: int
) -> IntArray:
    """Daily rating indices via P_daily = I + (P - I)/per_year, clipped, row-normalised (D-2)."""
    p = np.asarray(matrix)
    daily = np.clip(np.eye(len(p)) + (p - np.eye(len(p))) / per_year, 0.0, None)
    daily /= daily.sum(axis=1, keepdims=True)
    cumulative = np.cumsum(daily, axis=1)
    draws = rng.random((n, len(start)))
    path = np.empty((n, len(start)), dtype=np.int64)
    path[0] = start
    for t in range(1, n):
        path[t] = np.minimum((draws[t][:, None] >= cumulative[path[t - 1]]).sum(axis=1), len(p) - 1)
    return path


def _poisson_inverse_cdf(u: FloatArray, lam: FloatArray) -> IntArray:
    """Smallest n with P(N <= n) >= u, built term by term; lam is small so few passes are needed."""
    term = np.exp(-lam)
    cdf = term.copy()
    n = np.zeros(len(u), dtype=np.int64)
    pending = (u > cdf) & (term > 0)
    while pending.any():
        n[pending] += 1
        term = np.where(pending, term * lam / np.maximum(n, 1), term)
        cdf = np.where(pending, cdf + term, cdf)
        pending = (u > cdf) & (term > 0)
    return n


def _traded_counts(
    uniforms: FloatArray,
    mu: FloatArray,
    multiplier: FloatArray,
    alive: NDArray[np.bool_],
    alpha: float,
    beta: float,
) -> IntArray:
    """Poisson-INGARCH(1,1) counts by inverse CDF on fixed uniforms, so they rise with mu."""
    n_days, n_bonds = uniforms.shape
    counts = np.zeros((n_days, n_bonds), dtype=np.int64)
    lam = np.zeros(n_bonds)
    previous = np.zeros(n_bonds)
    for t in range(n_days):
        lam = mu * multiplier[t] + beta * lam + alpha * previous
        n_t = _poisson_inverse_cdf(uniforms[t], lam)
        n_t[~alive[t]] = 0
        counts[t] = n_t
        previous = n_t.astype(np.float64)
    return counts


def _scale_to_traded_fraction(
    uniforms: FloatArray,
    mu: FloatArray,
    multiplier: FloatArray,
    alive: NDArray[np.bool_],
    s: Settings,
) -> IntArray:
    """Bisect the log intensity scale until the share of bond-days with a trade hits the target."""
    arrivals = s.arrivals
    low, high = np.log(arrivals.scale_low), np.log(arrivals.scale_high)
    target = arrivals.traded_fraction
    for _ in range(arrivals.bisect_iters):
        mid = 0.5 * (low + high)
        counts = _traded_counts(uniforms, mu * np.exp(mid), multiplier, alive, arrivals.alpha,
                                arrivals.beta)  # fmt: skip
        if (counts > 0).sum() / alive.sum() < target:
            low = mid
        else:
            high = mid
    return _traded_counts(uniforms, mu * np.exp(0.5 * (low + high)), multiplier, alive,
                          arrivals.alpha, arrivals.beta)  # fmt: skip


def _timestamp(day: date, second_of_day: int) -> str:
    stamp = datetime(day.year, day.month, day.day, tzinfo=IST) + timedelta(seconds=second_of_day)
    return stamp.isoformat()


def simulate(s: Settings) -> Simulation:
    mk, rates, sp = s.market, s.rates, s.spreads
    seeds = np.random.SeedSequence(s.seed).spawn(len(STREAMS))
    streams = {name: np.random.default_rng(seq) for name, seq in zip(STREAMS, seeds, strict=True)}
    holidays = read_holidays(mk.holidays_file)
    cal = Calendar(frozenset(date.fromisoformat(d) for d in holidays["date"]))
    days = working_days(mk.start, mk.end, cal)
    n_days = len(days)
    day_index = {d: i for i, d in enumerate(days)}
    pay_dates = [use_payment_dates(d, s.pricing) for d in days]
    ilfs = s.scenarios.ilfs
    shock_start = next(i for i, d in enumerate(days) if d >= ilfs.start_date)
    profile = ilfs_profile(n_days, shock_start, ilfs)

    # rates: dynamic Nelson-Siegel with a Svensson hump added at evaluation time
    beta = np.asarray(rates.beta_mean) + _ar1(
        streams["rates"], rates.ar_phi, rates.sigma_bp, n_days
    )
    gsec_shift = ilfs.gsec_shift_bp * BP * profile

    # issuers
    uni = streams["universe"]
    sector_idx = uni.choice(
        len(SECTORS), size=mk.n_issuers, p=[mk.sector_shares[x] for x in SECTORS]
    )
    rating0 = uni.choice(len(LIVE_RATINGS), size=mk.n_issuers,
                         p=[mk.rating_shares[r] for r in LIVE_RATINGS])  # fmt: skip
    issuer_re = uni.normal(0.0, sp.issuer_re_bp, mk.n_issuers)
    bonds_per_issuer = np.maximum(1, uni.poisson(mk.bonds_per_issuer_mean, mk.n_issuers))
    issuer_of_bond = np.repeat(np.arange(mk.n_issuers), bonds_per_issuer)
    n_bonds = len(issuer_of_bond)
    first_issue = mk.start - timedelta(days=mk.issue_lookback_days)
    last_issue = mk.end - timedelta(days=mk.min_life_days)
    issue_offsets = uni.integers(0, (last_issue - first_issue).days + 1, n_bonds)
    tenors = uni.integers(mk.tenor_min_years, mk.tenor_max_years + 1, n_bonds)
    semiannual = uni.random(n_bonds) < mk.semiannual_share
    bond_re = uni.normal(0.0, sp.bond_sd_bp, n_bonds)
    coupon_noise = uni.normal(0.0, mk.coupon_noise_bp * BP, n_bonds)

    issue_dates: list[date] = []
    maturities: list[date] = []
    for k in range(n_bonds):
        issue = first_issue + timedelta(days=int(issue_offsets[k]))
        tenor = int(tenors[k])
        while add_years(issue, tenor) < mk.start + timedelta(days=mk.min_life_days):
            tenor += 1
        issue_dates.append(issue)
        maturities.append(add_years(issue, tenor))
    tenor_years = np.array(
        [(m - i).days / DAYS_PER_YEAR for i, m in zip(issue_dates, maturities, strict=True)]
    )

    base_level = np.array([sp.base_bp[r] for r in LIVE_RATINGS]) * BP
    issue_row = np.array(
        [day_index.get(cal.next_working(max(i, mk.start)), 0) for i in issue_dates]
    )
    curve_zero = zero_rates(beta[issue_row], gsec_shift[issue_row], tenor_years[:, None],
                            rates.tau_years, rates.hump_bp, rates.hump_tau_years)[:, 0]  # fmt: skip
    raw_coupon = curve_zero + base_level[rating0[issuer_of_bond]] + coupon_noise
    coupon = np.round(raw_coupon / mk.coupon_step) * mk.coupon_step

    seq = np.zeros(n_bonds, dtype=np.int64)
    counter: dict[int, int] = {}
    for k, i in enumerate(issuer_of_bond):
        counter[int(i)] = counter.get(int(i), 0) + 1
        seq[k] = counter[int(i)] - 1
    isin = [f"INE9{_base36(int(i), 3)}E07{_base36(int(q), 2)}" for i, q in
            zip(issuer_of_bond, seq, strict=True)]  # fmt: skip
    issuer_ids = [f"ISS{i + 1:05d}" for i in range(mk.n_issuers)]
    bonds = (
        pd.DataFrame(
            {
                "isin": isin,
                "issuer_id": [issuer_ids[i] for i in issuer_of_bond],
                "sector": [SECTORS[sector_idx[i]] for i in issuer_of_bond],
                "issue_date": [d.isoformat() for d in issue_dates],
                "maturity_date": [d.isoformat() for d in maturities],
                "coupon_rate": [f"{c:.4f}" for c in coupon],
                "coupon_freq": np.where(semiannual, 2, 1),
                "face": FACE,
            }
        )
        .sort_values("isin", kind="stable")
        .reset_index(drop=True)
    )

    # regime and per-day sector multipliers
    regime = _markov_regime(streams["regime"], n_days, s.regime.p_enter, s.regime.p_exit)
    crisis_day = np.maximum(regime, (profile > 0).astype(np.int64))
    ilfs_mult = {
        "PSU": ilfs.psu_mult,
        "NBFC": ilfs.nbfc_mult,
        "HFC": ilfs.nbfc_mult,
        "CORP": ilfs.corp_mult,
    }
    sector_mult = 1.0 + np.outer(profile, np.array([ilfs_mult[x] - 1.0 for x in SECTORS]))
    spread_regime = 1.0 + (s.regime.spread_mult - 1.0) * regime

    # ratings
    rating_path = _rating_paths(streams["ratings"], rating0, s.ratings.transition_matrix,
                                n_days, s.ratings.working_days_per_year)  # fmt: skip

    # issuer fair spreads: rating level + issuer effect + OU, with a one-factor sector shock
    sprd = streams["spreads"]
    factor = sprd.standard_normal((n_days, len(SECTORS)))
    idio = sprd.standard_normal((n_days, mk.n_issuers))
    rho = sp.sector_rho
    innovation = np.sqrt(rho) * factor[:, sector_idx] + np.sqrt(1.0 - rho) * idio
    kappa = sp.ou_kappa
    ou = np.empty((n_days, mk.n_issuers))
    ou[0] = innovation[0] * sp.ou_sigma_bp / np.sqrt(1.0 - (1.0 - kappa) ** 2)
    for t in range(1, n_days):
        ou[t] = (1.0 - kappa) * ou[t - 1] + sp.ou_sigma_bp * innovation[t]
    live_rating = np.minimum(rating_path, len(LIVE_RATINGS) - 1)
    fair_bp = np.maximum(
        (base_level[live_rating] / BP + issuer_re + ou)
        * sector_mult[:, sector_idx] * spread_regime[:, None],
        sp.floor_bp,
    )  # fmt: skip

    # trade arrivals
    arr = streams["arrivals"]
    maturity_day = np.array([(m - mk.start).days for m in maturities])
    issue_day = np.array([(i - mk.start).days for i in issue_dates])
    calendar_day = np.array([(d - mk.start).days for d in days])
    alive_bond = (calendar_day[:, None] >= issue_day[None, :]) & (
        calendar_day[:, None] <= maturity_day[None, :] - mk.min_residual_days
    )
    defaulted = rating_path[:, issuer_of_bond] == len(RATING_SCALE) - 1
    alive = alive_bond & ~defaulted
    mu = np.exp(
        arr.normal(0.0, s.arrivals.mu_sigma, n_bonds)
        - s.arrivals.notch_decay * rating0[issuer_of_bond]
    )
    multiplier = 1.0 + (s.regime.arrival_mult - 1.0) * crisis_day
    uniforms = arr.random((n_days, n_bonds))
    counts = _scale_to_traded_fraction(uniforms, mu, multiplier, alive, s)

    # prints
    pr = streams["prints"]
    day_of, bond_of = np.nonzero(counts)
    reps = counts[day_of, bond_of]
    day_of = np.repeat(day_of, reps)
    bond_of = np.repeat(bond_of, reps)
    n_trades = len(day_of)
    noise = s.noise
    small = pr.random(n_trades) < noise.small_lot_share
    ref = noise.reference_lot_cr
    size = np.where(
        small,
        ref * pr.uniform(noise.small_lot_min_fraction, 1.0, n_trades),
        ref * np.exp(np.abs(pr.normal(0.0, noise.size_sigma, n_trades))),
    )
    size = np.round(size, NOTIONAL_DP)
    sigma_bp = noise.sigma_bp_at_5cr * (size / ref) ** (-noise.size_exponent)
    wild = pr.random(n_trades) < noise.outlier_share
    sigma_bp = np.where(wild, sigma_bp * noise.outlier_mult, sigma_bp)
    residual_years = (
        np.array(maturities, dtype=object)[bond_of] - np.array(days, dtype=object)[day_of]
    )
    residual_years = np.array([r.days / DAYS_PER_YEAR for r in residual_years])
    bond_fair = (
        fair_bp[day_of, issuer_of_bond[bond_of]]
        + bond_re[bond_of]
        + sp.tenor_slope_bp * (residual_years - sp.tenor_ref_years)
    )
    spread_bp = np.maximum(bond_fair + pr.normal(0.0, 1.0, n_trades) * sigma_bp, sp.floor_bp)
    inter_scheme = pr.random(n_trades) < noise.inter_scheme_share
    second = pr.integers(mk.session_open_minute * 60, mk.session_close_minute * 60, n_trades)

    terms = [
        BondTerms(
            issue_dates[k],
            maturities[k],
            Decimal(f"{coupon[k]:.4f}"),
            2 if semiannual[k] else 1,
        )
        for k in range(n_bonds)
    ]
    schedules = [build_schedule(term, cal) for term in terms]
    trade_days = [days[i] for i in day_of]
    settles = [settlement_date(d, cal, s.pricing) for d in trade_days]
    prices = _price_from_spread(
        [schedules[b] for b in bond_of], [terms[b] for b in bond_of], settles,
        [pay_dates[i] for i in day_of], day_of, spread_bp * BP, beta, gsec_shift, s,
    )  # fmt: skip
    trades = (
        pd.DataFrame(
            {
                "isin": [isin[b] for b in bond_of],
                "trade_ts": [
                    _timestamp(d, int(x)) for d, x in zip(trade_days, second, strict=True)
                ],
                "price": prices,
                "notional_cr": [f"{x:.{NOTIONAL_DP}f}" for x in size],
                "is_inter_scheme": np.where(inter_scheme, "true", "false"),
            }
        )
        .sort_values(["trade_ts", "isin"], kind="stable")
        .reset_index(drop=True)
    )
    trades.insert(0, "trade_id", [f"T{k + 1:07d}" for k in range(len(trades))])

    # government securities quoted every working day
    gs = streams["gsec"]
    gsec_terms = [
        BondTerms(first_issue, m, Decimal(f"{mk.gsec_coupon_rate:.4f}"),
                  GSEC_FREQ) for m in mk.gsec_maturities
    ]  # fmt: skip
    gsec_flows = [build_schedule(t, cal) for t in gsec_terms]
    q_day: list[int] = []
    q_gsec: list[int] = []
    for day_no, quote_day in enumerate(days):
        for gsec_no, maturity in enumerate(mk.gsec_maturities):
            if (maturity - quote_day).days > mk.min_residual_days:
                q_day.append(day_no)
                q_gsec.append(gsec_no)
    q_noise = gs.normal(0.0, rates.gsec_noise_bp * BP, len(q_day))
    q_days = np.array(q_day)
    q_settles = [settlement_date(days[i], cal, s.pricing) for i in q_day]
    q_prices = _price_from_spread(
        [gsec_flows[g] for g in q_gsec], [gsec_terms[g] for g in q_gsec], q_settles,
        [pay_dates[i] for i in q_day], q_days, q_noise, beta, gsec_shift, s,
    )  # fmt: skip
    gsec_quotes = pd.DataFrame(
        {
            "date": [days[i].isoformat() for i in q_day],
            "gsec_id": [f"GS{mk.gsec_maturities[g].strftime('%Y%m%d')}" for g in q_gsec],
            "maturity_date": [mk.gsec_maturities[g].isoformat() for g in q_gsec],
            "coupon_rate": f"{mk.gsec_coupon_rate:.4f}",
            "coupon_freq": GSEC_FREQ,
            "clean_price": q_prices,
        }
    )

    # ratings: the opening rating of every issuer, then each change
    lag = s.ratings.publication_lag_days
    minute = s.ratings.publication_minute
    open_ts = _timestamp(mk.start - timedelta(days=1), minute * 60)
    events = [(issuer_ids[i], RATING_SCALE[rating0[i]], open_ts) for i in range(mk.n_issuers)]
    change_day, change_issuer = np.nonzero(rating_path[1:] != rating_path[:-1])
    for t, i in zip(change_day + 1, change_issuer, strict=True):
        published = cal.add_working(days[t], lag)
        events.append(
            (issuer_ids[i], RATING_SCALE[rating_path[t, i]], _timestamp(published, minute * 60))
        )
    ratings = (
        pd.DataFrame(events, columns=["issuer_id", "rating", "published_ts"])
        .sort_values(["published_ts", "issuer_id"], kind="stable")
        .reset_index(drop=True)
    )

    truth = pd.DataFrame(
        {
            "date": np.repeat([d.isoformat() for d in days], mk.n_issuers),
            "issuer_id": np.tile(issuer_ids, n_days),
            "sector": np.tile([SECTORS[i] for i in sector_idx], n_days),
            "fair_bp": fair_bp.ravel(),
            "rating": np.array(RATING_SCALE)[rating_path].ravel(),
            "regime": np.repeat(regime, mk.n_issuers),
        }
    )
    return Simulation(
        tables={"bonds": bonds, "trades": trades, "gsec_quotes": gsec_quotes,
                "ratings": ratings, "holidays": holidays},
        truth=truth,
    )  # fmt: skip


def write(sim: Simulation, out_dir: Path, with_truth: bool = False) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, columns in BOND_FILES.items():
        frame = sim.tables[name]
        with (out_dir / f"{name}.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(columns)
            writer.writerows(frame[list(columns)].astype(str).itertuples(index=False, name=None))
    if with_truth:
        sim.truth.to_parquet(out_dir / "truth.parquet", index=False)


def generate(s: Settings, out_dir: Path, with_truth: bool = False) -> Simulation:
    sim = simulate(s)
    write(sim, out_dir, with_truth)
    return sim
