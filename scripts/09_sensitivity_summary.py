"""Put the main result and every price-basis sensitivity run side by side.

    uv run python scripts/09_sensitivity_summary.py
Reads reports/tables/results{,_sens_*}.json (from 05_analyze.py) and writes
reports/tables/sensitivity_summary.csv. Also reports, per run, how often
Kalshi beats Polymarket when the home team won vs lost: with a systematic
price offset the sign test tracks the home-win rate, not accuracy.
"""
import json

import pandas as pd

from pmk import config

SPECS = {
    "": "main: PM CLOB (mid) vs Kalshi mid",
    "_sens_ktrade": "PM CLOB (mid) vs Kalshi last trade",
    "_sens_trade": "PM on-chain last trade vs Kalshi last trade (proposal)",
    "_sens_pmtrade": "PM on-chain last trade vs Kalshi mid",
}

rows = []
for tag, label in SPECS.items():
    path = config.TABLES / f"results{tag}.json"
    if not path.exists():
        print(f"skip {label}: {path.name} missing")
        continue
    r = json.loads(path.read_text())
    a, c, t = r["accuracy"], r["calibration"], r["timing"]

    tab = pd.read_csv(config.PROCESSED / f"analysis_table{tag}.csv")
    tab = tab[tab.included & (tab.cutoff_h == config.PRIMARY_CUTOFF_H)]
    d = (tab.p_pm - tab.y_home) ** 2 - (tab.p_k - tab.y_home) ** 2
    untied = d.abs() > 1e-12      # same tie tolerance as the sign test
    nz = tab[untied]
    k_better = d[untied] > 0

    rows.append({
        "spec": label, "n": a["n"], "mean_D": a["mean_d"],
        "ci95_lo": a["ci95"][0], "ci95_hi": a["ci95"][1], "ci90_lo": a["ci90"][0], "ci90_hi": a["ci90"][1],
        "verdict": a["verdict"], "pm_better": a["sign"]["n_pm_better"], "k_better": a["sign"]["n_k_better"],
        "ties": a["sign"]["n_ties"], "sign_p": a["sign"]["p_value"],
        "mean_pk_minus_ppm": float((tab.p_k - tab.p_pm).mean()),
        "k_better_given_home_won": float(k_better[nz.y_home == 1].mean()),
        "k_better_given_away_won": float(k_better[nz.y_home == 0].mean()),
        "calib_p_pm": c["polymarket"]["p_value"], "calib_p_k": c["kalshi"]["p_value"],
        "rel_diff_ci_lo": c["paired_reliability"]["ci95"][0], "rel_diff_ci_hi": c["paired_reliability"]["ci95"][1],
        "brier_change_pm": t["brier_change_pm"]["mean"], "brier_change_k": t["brier_change_k"]["mean"],
        "gap_change": t["gap_change"]["mean"],
        "gap_change_ci_lo": t["gap_change"]["ci95"][0], "gap_change_ci_hi": t["gap_change"]["ci95"][1],
    })

df = pd.DataFrame(rows)
df.to_csv(config.TABLES / "sensitivity_summary.csv", index=False)
pd.set_option("display.width", 250)
print(df.set_index("spec").T.to_string())
