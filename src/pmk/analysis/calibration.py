"""Secondary question 1: are quoted probabilities calibrated?

Test statistic: grouped squared standardized residuals over fixed probability
groups, T = sum_g (O_g - E_g)^2 / V_g, where O_g = sum y, E_g = sum p,
V_g = sum p(1-p) within group g. Its null distribution under
H0: y_i ~ Bernoulli(p_i) is obtained by simulation, so no chi-square
approximation is needed. Grouping by p keeps miscalibration in different
regions from cancelling (a pooled Brier/Spiegelhalter statistic can miss it,
e.g. when every p = 0.5).

Platforms are compared directly with a paired bootstrap of the reliability
term REL = sum_g n_g (pbar_g - ybar_g)^2 / n, not by contrasting p-values.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .bootstrap import bootstrap_ci


def _groups(p: np.ndarray, edges) -> np.ndarray:
    g = np.digitize(p, edges[1:-1], right=False)
    return g


def grouped_residual_stat(p: np.ndarray, y: np.ndarray, edges) -> float:
    g = _groups(p, edges)
    t = 0.0
    for k in range(len(edges) - 1):
        m = g == k
        if not m.any():
            continue
        v = (p[m] * (1 - p[m])).sum()
        if v <= 0:
            continue
        t += (y[m].sum() - p[m].sum()) ** 2 / v
    return float(t)


def calibration_test(p, y, edges, sims: int, rng: np.random.Generator) -> dict:
    p, y = np.asarray(p, float), np.asarray(y, float)
    t_obs = grouped_residual_stat(p, y, edges)
    t_null = np.array([grouped_residual_stat(p, (rng.random(len(p)) < p).astype(float), edges)
                       for _ in range(sims)])
    p_value = (1 + (t_null >= t_obs).sum()) / (sims + 1)
    return {"T": t_obs, "p_value": float(p_value), "n": len(p), "sims": sims}


def reliability_table(p, y, edges) -> pd.DataFrame:
    """Per-group mean forecast, observed frequency and a Wilson 95% interval."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    g = _groups(p, edges)
    rows = []
    for k in range(len(edges) - 1):
        m = g == k
        n = int(m.sum())
        if n == 0:
            continue
        ci = stats.binomtest(int(y[m].sum()), n).proportion_ci(0.95, method="wilson")
        rows.append({"group": f"[{edges[k]:.1f}, {edges[k+1]:.1f})", "n": n,
                     "mean_p": p[m].mean(), "obs_freq": y[m].mean(),
                     "ci_lo": ci.low, "ci_hi": ci.high})
    return pd.DataFrame(rows)


def reliability_term(p: np.ndarray, y: np.ndarray, edges) -> float:
    g = _groups(p, edges)
    rel = 0.0
    for k in range(len(edges) - 1):
        m = g == k
        if m.any():
            rel += m.sum() * (p[m].mean() - y[m].mean()) ** 2
    return rel / len(p)


def compare_reliability(p_pm, p_k, y, edges, B: int, rng: np.random.Generator) -> dict:
    p_pm, p_k, y = (np.asarray(a, float) for a in (p_pm, p_k, y))
    diff = lambda i: reliability_term(p_pm[i], y[i], edges) - reliability_term(p_k[i], y[i], edges)
    lo, hi, _ = bootstrap_ci(diff, len(y), B, 0.95, rng)
    return {"rel_pm": reliability_term(p_pm, y, edges), "rel_k": reliability_term(p_k, y, edges),
            "rel_diff": diff(np.arange(len(y))), "ci95": (lo, hi)}
