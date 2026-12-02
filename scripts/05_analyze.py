"""Run all three analyses on the analysis table and write tables + figures.

    uv run python scripts/05_analyze.py            # main sample
    uv run python scripts/05_analyze.py --pilot    # pilot sample (no margin needed)
    uv run python scripts/05_analyze.py --table data/processed/analysis_table_sens_ktrade.csv --tag _sens_ktrade
"""
import argparse
import json
from dataclasses import asdict

import numpy as np
import pandas as pd

from pmk import config
from pmk.analysis import plots
from pmk.analysis.accuracy import analyze_accuracy, paired_diff
from pmk.analysis.calibration import calibration_test, compare_reliability, reliability_table
from pmk.analysis.timing import analyze_timing, both_cutoffs

ap = argparse.ArgumentParser()
ap.add_argument("--pilot", action="store_true")
ap.add_argument("--table", default=None, help="path to an analysis table CSV (overrides --pilot)")
ap.add_argument("--tag", default=None, help="suffix for output files, so a sensitivity run never overwrites the main results")
args = ap.parse_args()

if args.table and not args.tag:
    raise SystemExit("--table needs --tag so the main results are not overwritten.")
suffix = args.tag if args.tag else ("_pilot" if args.pilot else "")
path = args.table or config.PROCESSED / f"analysis_table{suffix}.csv"
if not args.pilot and args.table is None and config.EQUIVALENCE_MARGIN is None:
    raise SystemExit("Set EQUIVALENCE_MARGIN in config.py (with its justification) before the main analysis.")
table = pd.read_csv(path)

rng = np.random.default_rng(config.SEED)
edges = config.CALIBRATION_EDGES
config.TABLES.mkdir(parents=True, exist_ok=True)
results = {}

prim = table[table.included & (table.cutoff_h == config.PRIMARY_CUTOFF_H)]
acc = analyze_accuracy(prim.p_pm, prim.p_k, prim.y_home, config.BOOTSTRAP_B, rng, config.EQUIVALENCE_MARGIN)
results["accuracy"] = asdict(acc)

results["calibration"] = {}
rel = {}
for name, col in (("polymarket", "p_pm"), ("kalshi", "p_k")):
    results["calibration"][name] = calibration_test(prim[col], prim.y_home, edges, config.CALIBRATION_SIMS, rng)
    rel[name] = reliability_table(prim[col], prim.y_home, edges)
    rel[name].to_csv(config.TABLES / f"reliability_{name}{suffix}.csv", index=False)
results["calibration"]["paired_reliability"] = compare_reliability(
    prim.p_pm, prim.p_k, prim.y_home, edges, config.BOOTSTRAP_B, rng)

w = both_cutoffs(table)
results["timing"] = analyze_timing(w, config.BOOTSTRAP_B, rng) if len(w) > 1 else {"n": len(w)}

(config.TABLES / f"results{suffix}.json").write_text(json.dumps(results, indent=2, default=float))

f = config.FIGURES
plots.reliability_diagram(rel["polymarket"], rel["kalshi"], f / f"reliability{suffix}")
plots.diff_histogram(paired_diff(prim.p_pm, prim.p_k, prim.y_home), f / f"paired_diff_hist{suffix}")
plots.price_scatter(prim.p_pm.to_numpy(), prim.p_k.to_numpy(), f / f"price_scatter{suffix}")

a = results["accuracy"]
print(f"n = {a['n']}  mean D = {a['mean_d']:.5f}  95% CI = ({a['ci95'][0]:.5f}, {a['ci95'][1]:.5f})")
print(f"sign test: PM better {a['sign']['n_pm_better']}, Kalshi better {a['sign']['n_k_better']}, "
      f"ties {a['sign']['n_ties']}, p = {a['sign']['p_value']:.3f}")
print(f"verdict: {a['verdict']}")
for name in ("polymarket", "kalshi"):
    c = results["calibration"][name]
    print(f"calibration {name}: T = {c['T']:.2f}, simulated p = {c['p_value']:.3f}")
print(f"Wrote {config.TABLES} and {config.FIGURES}")
