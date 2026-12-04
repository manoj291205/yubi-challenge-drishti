"""Nelson-Siegel zero curve (CLAUDE.md §3.4)."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


def ns_basis(t: FloatArray, tau: float) -> FloatArray:
    """Columns [1, (1 - e^-x)/x, (1 - e^-x)/x - e^-x], x = t/tau; at x = 0 they are [1, 1, 0]."""
    x = np.asarray(t, dtype=np.float64) / tau
    decay = np.exp(-x)
    slope = np.where(x > 0, -np.expm1(-x) / np.where(x > 0, x, 1.0), 1.0)
    return np.stack([np.ones_like(x), slope, slope - decay], axis=-1)
