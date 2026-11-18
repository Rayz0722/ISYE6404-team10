"""Paired (game-level) percentile bootstrap."""
from __future__ import annotations

from typing import Callable

import numpy as np


def bootstrap_ci(stat: Callable[[np.ndarray], float], idx_n: int, B: int, level: float,
                 rng: np.random.Generator) -> tuple[float, float, np.ndarray]:
    """Percentile CI for `stat(indices)`, resampling the n games with replacement.

    `stat` receives an index array so several paired arrays (prices, outcome)
    are always resampled together.
    """
    draws = np.empty(B)
    for b in range(B):
        draws[b] = stat(rng.integers(0, idx_n, idx_n))
    a = (1 - level) / 2
    lo, hi = np.quantile(draws, [a, 1 - a])
    return float(lo), float(hi), draws
