"""Secondary question 2: does accuracy improve from 24 h to 1 h before tip-off,
and does the platform gap change? Uses games included at both cutoffs."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .accuracy import brier
from .bootstrap import bootstrap_ci


def both_cutoffs(table: pd.DataFrame, early: int = 24, late: int = 1) -> pd.DataFrame:
    t = table[table["included"]]
    e = t[t.cutoff_h == early].set_index("game_id")
    l = t[t.cutoff_h == late].set_index("game_id")
    common = e.index.intersection(l.index)
    return pd.DataFrame({
        "y": e.loc[common, "y_home"],
        "pm_early": e.loc[common, "p_pm"], "pm_late": l.loc[common, "p_pm"],
        "k_early": e.loc[common, "p_k"], "k_late": l.loc[common, "p_k"],
    })


def analyze_timing(w: pd.DataFrame, B: int, rng: np.random.Generator) -> dict:
    y = w["y"].to_numpy(float)
    out = {"n": len(w)}
    change = {}
    for plat in ("pm", "k"):
        c = brier(w[f"{plat}_late"], y) - brier(w[f"{plat}_early"], y)  # < 0: improves
        lo, hi, _ = bootstrap_ci(lambda i: c[i].mean(), len(c), B, 0.95, rng)
        change[plat] = c
        out[f"brier_change_{plat}"] = {"mean": float(c.mean()), "ci95": (lo, hi)}
    gap = change["pm"] - change["k"]  # = D_late - D_early
    lo, hi, _ = bootstrap_ci(lambda i: gap[i].mean(), len(gap), B, 0.95, rng)
    out["gap_change"] = {"mean": float(gap.mean()), "ci95": (lo, hi)}
    return out
