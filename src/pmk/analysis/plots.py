"""Report figures (matplotlib, saved as PNG and PDF)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

PM_COLOR, K_COLOR = "#2E5EAA", "#C8553D"


def _save(fig, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path.with_suffix(".png"), dpi=200, bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def reliability_diagram(rel_pm: pd.DataFrame, rel_k: pd.DataFrame, path: Path, title: str = ""):
    fig, ax = plt.subplots(figsize=(4.8, 4.6))
    ax.plot([0, 1], [0, 1], color="0.6", lw=1, ls="--", label="perfect calibration")
    for rel, color, name, dx in ((rel_pm, PM_COLOR, "Polymarket", -0.006), (rel_k, K_COLOR, "Kalshi", 0.006)):
        ax.errorbar(rel["mean_p"] + dx, rel["obs_freq"],
                    yerr=[rel["obs_freq"] - rel["ci_lo"], rel["ci_hi"] - rel["obs_freq"]],
                    fmt="o", color=color, ms=5, capsize=2, label=name)
    ax.set(xlim=(0, 1), ylim=(0, 1), xlabel="Mean quoted probability (home win)",
           ylabel="Observed home-win frequency", title=title)
    ax.legend(frameon=False, loc="upper left")
    _save(fig, path)


def diff_histogram(d: np.ndarray, path: Path, title: str = ""):
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    ax.hist(d, bins=40, color="0.35")
    ax.axvline(0, color="k", lw=0.8)
    ax.axvline(np.mean(d), color=PM_COLOR, lw=1.2, label=f"mean = {np.mean(d):.4f}")
    ax.set(xlabel="Paired Brier difference D (Polymarket − Kalshi)", ylabel="Games", title=title)
    ax.legend(frameon=False)
    _save(fig, path)


def onchain_gap_histogram(gaps: dict[str, np.ndarray], path: Path, title: str = ""):
    """Histograms of (on-chain last trade − comparison price), one panel per label."""
    fig, axes = plt.subplots(1, len(gaps), figsize=(4.2 * len(gaps), 3.2), sharey=True)
    for ax, (label, d) in zip(np.atleast_1d(axes), gaps.items()):
        d = d[np.isfinite(d)]
        ax.hist(np.clip(d, -0.1, 0.1), bins=np.arange(-0.1025, 0.1026, 0.005), color="0.35")
        ax.axvline(0, color="k", lw=0.8)
        ax.set(xlabel=f"On-chain trade − {label}", title=f"median |gap| = {np.median(np.abs(d)):.4f}")
    np.atleast_1d(axes)[0].set_ylabel("Game × cutoff")
    if title:
        fig.suptitle(title, y=1.04)
    _save(fig, path)


def price_scatter(p_pm: np.ndarray, p_k: np.ndarray, path: Path, title: str = ""):
    fig, ax = plt.subplots(figsize=(4.6, 4.6))
    ax.plot([0, 1], [0, 1], color="0.6", lw=1, ls="--")
    ax.scatter(p_k, p_pm, s=8, alpha=0.5, color="0.2")
    ax.set(xlim=(0, 1), ylim=(0, 1), xlabel="Kalshi price (home win)",
           ylabel="Polymarket price (home win)", title=title)
    _save(fig, path)


# --- Supplementary figures (step 10) -------------------------------------------
def price_density(p_pm: np.ndarray, p_k: np.ndarray, path: Path):
    """Histogram of both platforms' prices with Gaussian kernel density estimates."""
    from scipy.stats import gaussian_kde
    fig, ax = plt.subplots(figsize=(5.4, 3.4))
    bins, grid = np.linspace(0, 1, 21), np.linspace(0, 1, 201)
    ax.hist([p_pm, p_k], bins=bins, density=True, color=[PM_COLOR, K_COLOR], alpha=0.35,
            label=["Polymarket", "Kalshi"])
    for p, c in ((p_pm, PM_COLOR), (p_k, K_COLOR)):
        ax.plot(grid, gaussian_kde(p)(grid), color=c, lw=1.4)
    ax.set(xlim=(0, 1), xlabel="Quoted probability that the home team wins", ylabel="Density")
    ax.legend(frameon=False)
    _save(fig, path)


def qq_normal(d: np.ndarray, path: Path):
    from scipy import stats
    (osm, osr), (slope, intercept, _) = stats.probplot(d, dist="norm")
    fig, ax = plt.subplots(figsize=(4.4, 4.2))
    ax.scatter(osm, osr, s=6, color="0.25")
    ax.plot(osm, slope * osm + intercept, color=K_COLOR, lw=1)
    ax.set(xlabel="Normal quantiles", ylabel="Sample quantiles of D")
    _save(fig, path)


def calibration_smooth(curves: dict, path: Path):
    """curves: name -> (grid, fit, lo, hi, prices). One panel per platform."""
    fig, axes = plt.subplots(1, len(curves), figsize=(4.4 * len(curves), 4.3), sharey=True)
    for ax, (name, (grid, fit, lo, hi, p)), color in zip(np.atleast_1d(axes), curves.items(), (PM_COLOR, K_COLOR)):
        ax.plot([0, 1], [0, 1], color="0.6", lw=1, ls="--")
        ax.fill_between(grid, lo, hi, color=color, alpha=0.2, lw=0)
        ax.plot(grid, fit, color=color, lw=1.6)
        ax.plot(p, np.full(len(p), -0.03), "|", color="0.4", ms=5, alpha=0.3)
        ax.set(xlim=(0, 1), ylim=(-0.06, 1), xlabel=f"{name} price (home win)", title=name)
    np.atleast_1d(axes)[0].set_ylabel("Estimated home-win probability")
    _save(fig, path)


def gap_by_group(groups: dict[str, np.ndarray], path: Path, xlabel: str):
    fig, ax = plt.subplots(figsize=(5.6, 3.4))
    ax.boxplot([100 * g for g in groups.values()], tick_labels=list(groups), showfliers=True,
               flierprops={"ms": 2, "alpha": 0.4}, medianprops={"color": K_COLOR})
    ax.set(xlabel=xlabel, ylabel="|Polymarket − Kalshi| (cents)")
    _save(fig, path)


def weekly_trend(week: np.ndarray, value: np.ndarray, slope: float, intercept: float, path: Path):
    fig, ax = plt.subplots(figsize=(5.6, 3.2))
    ax.plot(week, 100 * value, "o-", color="0.25", ms=3.5, lw=0.8)
    ax.plot(week, 100 * (intercept + slope * week), color=K_COLOR, lw=1.3, label="Theil–Sen line")
    ax.set(xlabel="Week of the season", ylabel="Mean |Polymarket − Kalshi| (cents)")
    ax.legend(frameon=False)
    _save(fig, path)


def gap_vs_volume(volume: np.ndarray, gap: np.ndarray, path: Path):
    fig, ax = plt.subplots(figsize=(5.0, 3.6))
    ax.scatter(volume, 100 * gap, s=7, alpha=0.4, color="0.2")
    ax.set(xscale="log", xlabel="Polymarket volume before the 24 h cutoff (USDC)",
           ylabel="|Polymarket − Kalshi| (cents)")
    _save(fig, path)


def lead_time_curves(tab: pd.DataFrame, path: Path):
    """tab: one row per cutoff with brier_pm/k, d and gap means and 95% CIs."""
    x = np.arange(len(tab))
    labels = [f"{h:g} h" for h in tab.cutoff_h]
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.3))
    # Paired change since 24 h: the between-game spread of Brier scores (about
    # 0.18) would hide a within-game change of 0.004 if levels were plotted.
    axes[0].axhline(0, color="k", lw=0.8)
    for col, color, name, dx in (("brier_pm_chg", PM_COLOR, "Polymarket", -0.06), ("brier_k_chg", K_COLOR, "Kalshi", 0.06)):
        axes[0].errorbar(x[1:] + dx, tab[col][1:], yerr=[(tab[col] - tab[col + "_lo"])[1:], (tab[col + "_hi"] - tab[col])[1:]],
                         fmt="o-", color=color, ms=4, lw=1, capsize=2, label=name)
    axes[0].plot([x[0]], [0], "o", color="0.25", ms=4)
    axes[0].set(ylabel="Change in mean Brier since 24 h")
    axes[0].legend(frameon=False)
    axes[1].axhline(0, color="k", lw=0.8)
    axes[1].errorbar(x, tab.d, yerr=[tab.d - tab.d_lo, tab.d_hi - tab.d], fmt="o-", color="0.25", ms=4, lw=1, capsize=2)
    axes[1].set(ylabel="Mean D (Polymarket − Kalshi)")
    axes[2].errorbar(x, 100 * tab.gap, yerr=[100 * (tab.gap - tab.gap_lo), 100 * (tab.gap_hi - tab.gap)],
                     fmt="o-", color="0.25", ms=4, lw=1, capsize=2)
    axes[2].set(ylabel="Mean |Polymarket − Kalshi| (cents)")
    for ax in axes:
        ax.set_xticks(x, labels)
        ax.set_xlabel("Time before tip-off")
    fig.tight_layout()
    _save(fig, path)
