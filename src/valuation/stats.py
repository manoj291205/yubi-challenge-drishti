"""Coverage statistics and tests for the backtest (CLAUDE.md §3.13).

Every function takes plain arrays, so the same code scores the backtest, the crisis replay and
the seeded size test (I19). Misses are 1 where the realised value fell outside its band.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy import stats as sp

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]


@dataclass(frozen=True)
class Test:
    __test__ = False

    statistic: float
    p_value: float


def coverage(hits: BoolArray) -> float:
    return float(np.mean(hits)) if len(hits) else float("nan")


def clopper_pearson(k: int, n: int, significance: float) -> tuple[float, float]:
    """Exact two-sided binomial interval at level 1 - significance (beta quantiles)."""
    if n == 0:
        return 0.0, 1.0
    low = 0.0 if k == 0 else float(sp.beta.ppf(significance / 2, k, n - k + 1))
    high = 1.0 if k == n else float(sp.beta.ppf(1 - significance / 2, k + 1, n - k))
    return low, high


def _xlogy(x: float, y: float) -> float:
    """x ln y with 0 ln 0 = 0."""
    return 0.0 if x == 0 else x * math.log(y)


def kupiec(miss: BoolArray, alpha: float) -> Test:
    """Proportion-of-failures likelihood ratio against miss rate `alpha`, chi-square(1)."""
    n = len(miss)
    x = int(np.sum(miss))
    if n == 0:
        return Test(0.0, 1.0)
    p_hat = x / n
    ll_null = _xlogy(n - x, 1 - alpha) + _xlogy(x, alpha)
    ll_alt = _xlogy(n - x, 1 - p_hat) + _xlogy(x, p_hat)
    lr = max(-2.0 * (ll_null - ll_alt), 0.0)
    return Test(lr, float(sp.chi2.sf(lr, 1)))


def _independence_lr(miss: BoolArray) -> float:
    previous, current = miss[:-1], miss[1:]
    n00 = int(np.sum(~previous & ~current))
    n01 = int(np.sum(~previous & current))
    n10 = int(np.sum(previous & ~current))
    n11 = int(np.sum(previous & current))
    total = n00 + n01 + n10 + n11
    if total == 0:
        return 0.0
    pi = (n01 + n11) / total
    pi01 = n01 / (n00 + n01) if n00 + n01 else 0.0
    pi11 = n11 / (n10 + n11) if n10 + n11 else 0.0
    ll_null = _xlogy(n00 + n10, 1 - pi) + _xlogy(n01 + n11, pi)
    ll_alt = _xlogy(n00, 1 - pi01) + _xlogy(n01, pi01) + _xlogy(n10, 1 - pi11) + _xlogy(n11, pi11)
    return max(-2.0 * (ll_null - ll_alt), 0.0)


def christoffersen(miss: BoolArray, alpha: float) -> tuple[Test, Test]:
    """Independence (chi-square 1) and conditional coverage LR_uc + LR_ind (chi-square 2) on
    the miss sequence in time order."""
    lr_ind = _independence_lr(np.asarray(miss, dtype=bool))
    lr_cc = kupiec(miss, alpha).statistic + lr_ind
    return Test(lr_ind, float(sp.chi2.sf(lr_ind, 1))), Test(lr_cc, float(sp.chi2.sf(lr_cc, 2)))


def diebold_mariano(error_model: FloatArray, error_base: FloatArray, lag: int) -> Test:
    """Two-sided test of equal mean absolute error. d = |e_model| - |e_base|, so a negative
    statistic means the model is more accurate. Newey-West variance with Bartlett weights."""
    d = np.abs(error_model) - np.abs(error_base)
    n = len(d)
    if n < 2:
        return Test(0.0, 1.0)
    centred = d - d.mean()
    lag = min(lag, n - 1)
    long_run = float(centred @ centred) / n
    for k in range(1, lag + 1):
        weight = 1.0 - k / (lag + 1)
        long_run += 2.0 * weight * float(centred[k:] @ centred[:-k]) / n
    if long_run <= 0:
        return Test(0.0, 1.0)
    stat = float(d.mean() / math.sqrt(long_run / n))
    return Test(stat, float(2 * sp.norm.sf(abs(stat))))


def winkler(low: FloatArray, high: FloatArray, y: FloatArray, alpha: float) -> FloatArray:
    """Interval score per row: width plus 2/alpha times the distance outside."""
    return (
        (high - low) + (2 / alpha) * (low - y) * (y < low) + (2 / alpha) * (y - high) * (y > high)
    )


@dataclass(frozen=True)
class Group:
    n: int
    covered: int
    coverage: float
    ci_low: float
    ci_high: float
    mean_width: float


def group_stats(
    hits: BoolArray, width: FloatArray, labels: Sequence[str], significance: float
) -> dict[str, Group]:
    """Coverage with a Clopper-Pearson interval for every distinct label."""
    names = np.asarray(labels)
    out: dict[str, Group] = {}
    for name in sorted(set(labels)):
        chosen = names == name
        n, k = int(chosen.sum()), int(hits[chosen].sum())
        low, high = clopper_pearson(k, n, significance)
        out[name] = Group(n, k, k / n, low, high, float(width[chosen].mean()))
    return out


def worst_gap(groups: Mapping[str, Group], target: float, min_n: int) -> float:
    """Largest shortfall of coverage below `target` among groups with at least `min_n` rows."""
    gaps = [target - g.coverage for g in groups.values() if g.n >= min_n]
    return max(gaps) if gaps else 0.0


def under_covered(groups: Mapping[str, Group], target: float, min_n: int) -> list[str]:
    """Groups whose Clopper-Pearson upper limit is below `target`: significantly too narrow."""
    return [name for name, g in groups.items() if g.n >= min_n and g.ci_high < target]
