"""Pilot go/no-go report: matching, coverage, price definition, precision.

    uv run python scripts/04_pilot_report.py
Reads the *_pilot.csv files written by 03_fetch_prices.py --pilot N.
"""
import numpy as np
import pandas as pd

from pmk import config
from pmk.analysis.accuracy import games_needed, paired_diff

P = config.PROCESSED
games_all = pd.read_csv(P / "games.csv")
un_pm = pd.read_csv(P / "unmatched_polymarket.csv")
un_k = pd.read_csv(P / "unmatched_kalshi.csv")
prices = pd.read_csv(P / "prices_pilot.csv")
t = pd.read_csv(P / "analysis_table_pilot.csv")

print("== 1. Matching ==")
n_pm = len(games_all) + len(un_pm)
n_k = len(games_all) + len(un_k)
print(f"matched {len(games_all)} games | match rate: {len(games_all)/n_pm:.1%} of Polymarket, "
      f"{len(games_all)/n_k:.1%} of Kalshi events")

print("\n== 2. Coverage at each cutoff (pilot sample) ==")
print(t.groupby("cutoff_h")["included"].agg(included="sum", games="count"))
print(t.loc[~t.included, ["cutoff_h", "exclude_reason"]].value_counts())

print("\n== 3. Staleness (minutes) ==")
for (h, plat, basis), g in prices.groupby(["cutoff_h", "platform", "basis"]):
    q = (g["age_s"] / 60).quantile([0.5, 0.9, 1.0]).round(1).tolist()
    print(f"  {h:>2}h {plat:<10} {basis:<5} median/p90/max = {q}  missing = {g['price'].isna().sum()}")

print("\n== 4. Price definition check ==")
pm = prices[prices.platform == "polymarket"].set_index(["game_id", "cutoff_h"])["price"]
kmid = prices[(prices.platform == "kalshi") & (prices.basis == "mid")].set_index(["game_id", "cutoff_h"])["price"]
ktr = prices[(prices.platform == "kalshi") & (prices.basis == "trade")].set_index(["game_id", "cutoff_h"])["price"]
cent = (pm.dropna() * 1000).round().astype(int)
half_cent_share = ((cent % 10) == 5).mean()
print(f"  Polymarket values on a half-cent (x.xx5): {half_cent_share:.1%}  "
      "(many half-cents suggest bid/ask midpoints rather than trades)")
print(f"  |PM - Kalshi mid|   median = {(pm - kmid).abs().median():.4f}")
print(f"  |PM - Kalshi trade| median = {(pm - ktr).abs().median():.4f}")
cs = prices.loc[prices.platform == "polymarket", "complement_sum"].dropna()
print(f"  Polymarket p(home) + p(away): median {cs.median():.4f}, range [{cs.min():.3f}, {cs.max():.3f}]")
print("  Next: compare a few games against on-chain trades (Polymarket-v1) by hand.")

print("\n== 5. Precision for planning ==")
inc = t[t.included & (t.cutoff_h == config.PRIMARY_CUTOFF_H)]
d = paired_diff(inc.p_pm, inc.p_k, inc.y_home)
m = (inc.p_pm + inc.p_k) / 2
sd = np.std(d, ddof=1)
print(f"  n = {len(d)}, mean D = {d.mean():.5f}, SD(D) = {sd:.5f}, E|m - y| = {np.abs(m - inc.y_home).mean():.3f}")
for eps in (0.002, 0.005, 0.01):
    print(f"  margin {eps}: about {games_needed(sd, eps)} games for 90% CI half-width <= margin/2")
print("Fix EQUIVALENCE_MARGIN, STALENESS_LIMIT_S and PRICE_BASIS in src/pmk/config.py before the main run.")
