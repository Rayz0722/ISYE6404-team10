"""Supplementary nonparametric analyses (step 10).

These add breadth around the three pre-planned analyses: a second and third
way to test the mean paired difference, rank correlations, a smoothed
calibration curve, stratified comparisons and a season trend. Nothing here
changes the primary analysis or its pre-set margin.
"""
from __future__ import annotations

import numpy as np
from scipy import stats


# --- Inference on the mean paired difference ---------------------------------
def sign_flip_test(d: np.ndarray, B: int, rng: np.random.Generator) -> float:
    """Two-sided permutation p-value for H0: E[D] = 0.

    Under H0 with D symmetric about 0, each D_i is as likely as -D_i, so the
    null distribution of the mean comes from random sign flips.
    """
    d = np.asarray(d, float)
    obs = abs(d.mean())
    signs = rng.choice((-1.0, 1.0), size=(B, len(d)))
    null = np.abs((signs * d).mean(axis=1))
    return float((1 + (null >= obs - 1e-15).sum()) / (B + 1))


def hodges_lehmann(d: np.ndarray) -> float:
    """Median of the Walsh averages (the location estimate behind Wilcoxon)."""
    d = np.asarray(d, float)
    i, j = np.triu_indices(len(d))
    return float(np.median((d[i] + d[j]) / 2))


def normality_checks(d: np.ndarray) -> dict:
    d = np.asarray(d, float)
    sw = stats.shapiro(d)
    try:  # SciPy >= 1.17; the p-value is interpolated and clipped to [0.01, 0.15]
        ad = stats.anderson(d, dist="norm", method="interpolate")
        ad_p = float(ad.pvalue)
    except TypeError:
        ad = stats.anderson(d, dist="norm")
        ad_p = float("nan")
    return {
        "n": len(d), "mean": float(d.mean()), "median": float(np.median(d)),
        "sd": float(d.std(ddof=1)), "skew": float(stats.skew(d)),
        "excess_kurtosis": float(stats.kurtosis(d)),
        "shapiro_W": float(sw.statistic), "shapiro_p": float(sw.pvalue),
        "anderson_A2": float(ad.statistic), "anderson_p_clipped": ad_p,
    }


def mean_inference(d: np.ndarray, B: int, rng: np.random.Generator) -> dict:
    """The same question (is E[D] = 0?) answered six ways."""
    d = np.asarray(d, float)
    n = len(d)
    t = stats.ttest_1samp(d, 0.0)
    t_ci = t.confidence_interval(0.95)
    idx = rng.integers(0, n, (B, n))
    pct = np.quantile(d[idx].mean(axis=1), [0.025, 0.975])
    bca = stats.bootstrap((d,), np.mean, n_resamples=B, method="BCa",
                          confidence_level=0.95, random_state=rng).confidence_interval
    nz = d[np.abs(d) > 1e-12]
    pm, k = int((nz < 0).sum()), int((nz > 0).sum())
    return {
        "t_test": {"p": float(t.pvalue), "ci95": (float(t_ci.low), float(t_ci.high))},
        "bootstrap_percentile": {"ci95": (float(pct[0]), float(pct[1]))},
        "bootstrap_bca": {"ci95": (float(bca.low), float(bca.high))},
        "sign_flip_permutation": {"p": sign_flip_test(d, B, rng)},
        "wilcoxon_signed_rank": {"p": float(stats.wilcoxon(nz).pvalue),
                                 "hodges_lehmann": hodges_lehmann(d)},
        "sign_test": {"p": float(stats.binomtest(pm, pm + k, 0.5).pvalue),
                      "n_negative": pm, "n_positive": k, "n_ties": n - pm - k},
    }


# --- Rank correlation ----------------------------------------------------------
def rank_correlations(x, y) -> dict:
    x, y = np.asarray(x, float), np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    s, k = stats.spearmanr(x[m], y[m]), stats.kendalltau(x[m], y[m])
    return {"n": int(m.sum()), "pearson": float(stats.pearsonr(x[m], y[m]).statistic),
            "spearman": float(s.statistic), "spearman_p": float(s.pvalue),
            "kendall": float(k.statistic), "kendall_p": float(k.pvalue)}


# --- Nonparametric calibration curve -------------------------------------------
def _kernel(u: np.ndarray) -> np.ndarray:
    return np.exp(-0.5 * u * u)


def nw_curve(p: np.ndarray, y: np.ndarray, grid: np.ndarray, h: float) -> np.ndarray:
    """Nadaraya-Watson estimate of P(y = 1 | quoted price = grid)."""
    w = _kernel((grid[:, None] - p[None, :]) / h)
    return (w @ y) / w.sum(axis=1)


def loo_bandwidth(p: np.ndarray, y: np.ndarray, candidates) -> tuple[float, dict]:
    """Bandwidth that minimises leave-one-out squared error."""
    scores = {}
    for h in candidates:
        w = _kernel((p[:, None] - p[None, :]) / h)
        np.fill_diagonal(w, 0.0)
        scores[float(h)] = float(np.mean((y - (w @ y) / w.sum(axis=1)) ** 2))
    return min(scores, key=scores.get), scores


def nw_band(p, y, grid, h: float, B: int, rng: np.random.Generator, level: float = 0.95):
    """Pointwise percentile bootstrap band for the calibration curve."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    n = len(p)
    draws = np.empty((B, len(grid)))
    for b in range(B):
        i = rng.integers(0, n, n)
        draws[b] = nw_curve(p[i], y[i], grid, h)
    a = (1 - level) / 2
    lo, hi = np.quantile(draws, [a, 1 - a], axis=0)
    return nw_curve(p, y, grid, h), lo, hi


# --- Paired binary comparison ---------------------------------------------------
def mcnemar_picks(p_a, p_b, y) -> dict:
    """Exact McNemar test: does platform A pick the winner more often than B?

    A pick is the side priced above 0.5. Games where either price is exactly
    0.5 carry no pick and are dropped.
    """
    p_a, p_b, y = (np.asarray(v, float) for v in (p_a, p_b, y))
    m = (p_a != 0.5) & (p_b != 0.5)
    ca, cb = (p_a[m] > 0.5) == (y[m] == 1), (p_b[m] > 0.5) == (y[m] == 1)
    only_a, only_b = int((ca & ~cb).sum()), int((~ca & cb).sum())
    p = stats.binomtest(only_a, only_a + only_b, 0.5).pvalue if only_a + only_b else float("nan")
    return {"n": int(m.sum()), "dropped_no_pick": int((~m).sum()),
            "both_right": int((ca & cb).sum()), "both_wrong": int((~ca & ~cb).sum()),
            "only_a_right": only_a, "only_b_right": only_b,
            "acc_a": float(ca.mean()), "acc_b": float(cb.mean()), "p": float(p)}


# --- Trend ------------------------------------------------------------------------
def monotone_trend(t, x) -> dict:
    """Theil-Sen slope with 95% CI and the Mann-Kendall test (Kendall's tau vs time)."""
    t, x = np.asarray(t, float), np.asarray(x, float)
    ts = stats.theilslopes(x, t, 0.95)
    mk = stats.kendalltau(t, x)
    return {"n": len(t), "theil_sen_slope": float(ts.slope), "intercept": float(ts.intercept),
            "slope_ci95": (float(ts.low_slope), float(ts.high_slope)),
            "mann_kendall_tau": float(mk.statistic), "mann_kendall_p": float(mk.pvalue)}
