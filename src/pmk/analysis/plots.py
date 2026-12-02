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
