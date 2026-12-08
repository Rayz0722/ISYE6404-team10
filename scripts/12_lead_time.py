"""Exploratory: how accuracy and the platform gap change with time to tip-off.

    uv run python scripts/12_lead_time.py
Needs data/processed/analysis_table_lead.csv (step 11). Uses only games that
are included at every cutoff, so each game is its own block.

Outputs
  reports/tables/lead_time.csv     per-cutoff means with bootstrap 95% CIs
  reports/tables/lead_time.json    Friedman and Page tests, step-by-step changes
  reports/figures/lead_time.{png,pdf}
"""
import json

import numpy as np
import pandas as pd
from scipy import stats

from pmk import config
from pmk.analysis import plots

rng = np.random.default_rng(config.SEED + 12)
B = config.BOOTSTRAP_B

t = pd.read_csv(config.PROCESSED / "analysis_table_lead.csv")
t = t[t.included]
cutoffs = sorted(t.cutoff_h.unique(), reverse=True)          # far -> near: 24, 12, 6, 2, 1
ids = set.intersection(*[set(t[t.cutoff_h == h].game_id) for h in cutoffs])
t = t[t.game_id.isin(ids)].sort_values("game_id")


def wide(col):
    return np.column_stack([t[t.cutoff_h == h][col].to_numpy(float) for h in cutoffs])

p_pm, p_k, y = wide("p_pm"), wide("p_k"), wide("y_home")
m = {"brier_pm": (p_pm - y) ** 2, "brier_k": (p_k - y) ** 2, "gap": np.abs(p_pm - p_k), "k_spread": wide("k_spread")}
m["d"] = m["brier_pm"] - m["brier_k"]
n = len(y)
idx = rng.integers(0, n, (B, n))


def ci(v):   # percentile bootstrap over games, all cutoffs resampled together
    return np.quantile(v[idx].mean(axis=1), [0.025, 0.975], axis=0)

rows = []
for j, h in enumerate(cutoffs):
    row = {"cutoff_h": h, "n": n}
    for name, v in m.items():
        lo, hi = ci(v[:, [j]])[:, 0]
        row.update({name: v[:, j].mean(), f"{name}_lo": lo, f"{name}_hi": hi})
    for name in ("brier_pm", "brier_k"):      # paired change since the first (24 h) cutoff
        ch = m[name][:, [j]] - m[name][:, [0]]
        lo, hi = ci(ch)[:, 0]
        row.update({f"{name}_chg": ch.mean(), f"{name}_chg_lo": lo, f"{name}_chg_hi": hi})
    rows.append(row)
tab = pd.DataFrame(rows)
tab.to_csv(config.TABLES / "lead_time.csv", index=False)

out = {"n_games": n, "cutoffs_h": [float(h) for h in cutoffs], "tests": {}, "steps": {}}
for name, v in m.items():
    fr = stats.friedmanchisquare(*v.T)
    # Page's test: ordered alternative that the measure falls as tip-off nears.
    # It expects columns in order of hypothesised *increase*, hence the reversal.
    pg = stats.page_trend_test(v[:, ::-1])
    pg_up = stats.page_trend_test(v)
    out["tests"][name] = {"friedman_chi2": float(fr.statistic), "friedman_p": float(fr.pvalue),
                          "page_L_decreasing": float(pg.statistic), "page_p_decreasing": float(pg.pvalue),
                          "page_p_increasing": float(pg_up.pvalue)}
    out["steps"][name] = {}
    for j in range(len(cutoffs) - 1):
        ch = v[:, j + 1] - v[:, j]
        lo, hi = ci(ch[:, None])[:, 0]
        nz = ch[np.abs(ch) > 1e-12]
        out["steps"][name][f"{cutoffs[j]:g}h->{cutoffs[j + 1]:g}h"] = {
            "mean_change": float(ch.mean()), "ci95": [float(lo), float(hi)],
            "wilcoxon_p": float(stats.wilcoxon(nz).pvalue) if len(nz) >= 10 else float("nan")}

# Does the platform gap in accuracy differ at any cutoff? Equivalence reading per cutoff.
out["d_by_cutoff"] = {}
for j, h in enumerate(cutoffs):
    d = m["d"][:, j]
    draws = d[idx].mean(axis=1)
    lo90, hi90 = np.quantile(draws, [0.05, 0.95])
    out["d_by_cutoff"][f"{h:g}h"] = {
        "mean_d": float(d.mean()), "ci95": [float(q) for q in np.quantile(draws, [0.025, 0.975])],
        "ci90": [float(lo90), float(hi90)],
        "inside_margin": bool(-config.EQUIVALENCE_MARGIN < lo90 and hi90 < config.EQUIVALENCE_MARGIN)}

(config.TABLES / "lead_time.json").write_text(json.dumps(out, indent=2))
plots.lead_time_curves(tab, config.FIGURES / "lead_time")
pd.set_option("display.width", 250)
print(tab.round(5).to_string(index=False))
print(json.dumps(out, indent=1))
