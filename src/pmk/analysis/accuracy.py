"""Primary question: which platform has the lower mean Brier score?

D_i = (p_pm,i - y_i)^2 - (p_k,i - y_i)^2 ; D_i < 0 means Polymarket was more
accurate on game i. Estimand: mu_D = E[D_i].
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from scipy import stats

from .bootstrap import bootstrap_ci


def brier(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def paired_diff(p_pm, p_k, y) -> np.ndarray:
    return brier(p_pm, y) - brier(p_k, y)


@dataclass
class SignTest:
    n_pm_better: int
    n_k_better: int
    n_ties: int
    tie_share: float
    p_value: float


def sign_test(d: np.ndarray, tol: float = 1e-12) -> SignTest:
    """Exact two-sided sign test on non-tied games; ties reported separately."""
    d = np.asarray(d, float)
    pm, k = int((d < -tol).sum()), int((d > tol).sum())
    ties = len(d) - pm - k
    p = stats.binomtest(pm, pm + k, 0.5).pvalue if pm + k > 0 else float("nan")
    return SignTest(pm, k, ties, ties / len(d) if len(d) else float("nan"), float(p))


def classify_equivalence(ci_lo: float, ci_hi: float, ci90_lo: float, ci90_hi: float,
                         margin: float | None) -> str:
    """Four-way reading of the result (pre-registered margin required).

    - 95% CI excludes 0 and 90% CI inside (-margin, margin): detectable but negligible
    - 95% CI excludes 0 otherwise: difference
    - 95% CI includes 0 and 90% CI inside the margin (TOST at 5%): equivalent
    - otherwise: inconclusive
    """
    excludes0 = ci_lo > 0 or ci_hi < 0
    if margin is None:
        return "difference" if excludes0 else "no margin set"
    inside = -margin < ci90_lo and ci90_hi < margin
    if excludes0:
        return "detectable but negligible" if inside else "difference"
    return "equivalent" if inside else "inconclusive"


@dataclass
class AccuracyResult:
    n: int
    mean_brier_pm: float
    mean_brier_k: float
    mean_d: float
    ci95: tuple[float, float]
    ci90: tuple[float, float]
    sd_d: float
    sign: dict
    wilcoxon_p: float
    margin: float | None
    verdict: str


def analyze_accuracy(p_pm, p_k, y, B: int, rng: np.random.Generator,
                     margin: float | None) -> AccuracyResult:
    p_pm, p_k, y = (np.asarray(a, float) for a in (p_pm, p_k, y))
    d = paired_diff(p_pm, p_k, y)
    n = len(d)
    lo95, hi95, draws = bootstrap_ci(lambda i: d[i].mean(), n, B, 0.95, rng)
    lo90, hi90 = (float(x) for x in np.quantile(draws, [0.05, 0.95]))
    nz = d[np.abs(d) > 1e-12]
    # Supplementary only: assumes D is symmetric about its median - check the histogram.
    wil = float(stats.wilcoxon(nz).pvalue) if len(nz) >= 10 else float("nan")
    return AccuracyResult(
        n=n,
        mean_brier_pm=float(brier(p_pm, y).mean()),
        mean_brier_k=float(brier(p_k, y).mean()),
        mean_d=float(d.mean()),
        ci95=(lo95, hi95),
        ci90=(lo90, hi90),
        sd_d=float(d.std(ddof=1)) if n > 1 else float("nan"),
        sign=asdict(sign_test(d)),
        wilcoxon_p=wil,
        margin=margin,
        verdict=classify_equivalence(lo95, hi95, lo90, hi90, margin),
    )


def games_needed(sd_d: float, margin: float, z: float = 1.645) -> int:
    """Rough n so that the 90% CI half-width is <= margin / 2 (pilot planning)."""
    return int(np.ceil((z * sd_d / (margin / 2)) ** 2))
