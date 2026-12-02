"""Check Polymarket's CLOB price series against on-chain trades, and build the
sensitivity analysis tables.

    uv run python scripts/08_onchain_check.py
Needs data/interim/polymarket_v1_trades.parquet (scripts/06) and
data/processed/prices.csv (scripts/03).

Outputs
  data/processed/prices_onchain.csv            Polymarket last on-chain trade per game x cutoff
  reports/tables/onchain_check.csv             per game x cutoff: on-chain trade vs CLOB vs Kalshi
  reports/tables/onchain_check_summary.json    agreement statistics
  reports/figures/onchain_gap_hist.{png,pdf}
  data/processed/analysis_table_sens_ktrade.csv   PM CLOB series   vs Kalshi last trade
  data/processed/analysis_table_sens_trade.csv    PM on-chain trade vs Kalshi last trade (proposal's basis)
  data/processed/analysis_table_sens_pmtrade.csv  PM on-chain trade vs Kalshi mid
Run 05_analyze.py on each sensitivity table with --tag (see the end of this script's output).
"""
import json

import numpy as np
import pandas as pd

from pmk import config, onchain
from pmk.analysis import plots
from pmk.prices import build_analysis_table

games = pd.read_csv(config.PROCESSED / "games.csv", dtype={"pm_token_home": str, "pm_token_away": str})
prices = pd.read_csv(config.PROCESSED / "prices.csv")
trades = pd.read_parquet(config.INTERIM / "polymarket_v1_trades.parquet")

oc = onchain.last_trades_at(trades, games)
oc.to_csv(config.PROCESSED / "prices_onchain.csv", index=False)
allp = pd.concat([prices, oc.drop(columns="n_fills")], ignore_index=True)

# --- 1. Price-definition check -------------------------------------------------
def pick(platform, basis, name):
    p = allp[(allp.platform == platform) & (allp.basis == basis)]
    return p[["game_id", "cutoff_h", "price", "age_s"]].rename(columns={"price": name, "age_s": f"age_{name}"})

chk = (pick("polymarket", "trade", "pm_trade")
       .merge(pick("polymarket", "mid", "pm_clob"), on=["game_id", "cutoff_h"])
       .merge(pick("kalshi", "mid", "k_mid"), on=["game_id", "cutoff_h"])
       .merge(pick("kalshi", "trade", "k_trade"), on=["game_id", "cutoff_h"]))
chk = chk.merge(oc[["game_id", "cutoff_h", "n_fills"]], on=["game_id", "cutoff_h"])
chk.to_csv(config.TABLES / "onchain_check.csv", index=False)


def half_cent_share(x):
    x = x.dropna()
    return float(((np.round(x * 1000) % 10) == 5).mean())


summary = {}
for h in config.CUTOFFS_H:
    c = chk[chk.cutoff_h == h]
    fresh = c[c.age_pm_trade <= config.STALENESS_LIMIT_S[h]]
    s = {"games": int(len(c)), "with_onchain_trade": int(c.pm_trade.notna().sum()),
         "onchain_trade_within_staleness": int(len(fresh)),
         "median_age_onchain_trade_s": float(c.age_pm_trade.median()),
         "half_cent_share": {"pm_clob": half_cent_share(c.pm_clob), "pm_trade": half_cent_share(c.pm_trade)}}
    for other in ("pm_clob", "k_mid", "k_trade"):
        both = fresh.dropna(subset=["pm_trade", other])
        d = both.pm_trade - both[other]
        s[f"trade_minus_{other}"] = {
            "n": int(len(d)), "mean": float(d.mean()), "median_abs": float(d.abs().median()),
            "mean_abs": float(d.abs().mean()),
            "share_exact": float((d.abs() < 1e-9).mean()),
            "share_within_0.5c": float((d.abs() <= 0.005 + 1e-9).mean()),
            "share_within_1c": float((d.abs() <= 0.01 + 1e-9).mean()),
            "share_within_2c": float((d.abs() <= 0.02 + 1e-9).mean()),
            "corr": float(np.corrcoef(both.pm_trade, both[other])[0, 1]),
        }
    b = fresh.dropna(subset=["pm_clob", "k_mid"])
    s["clob_minus_k_mid_median_abs"] = float((b.pm_clob - b.k_mid).abs().median())
    summary[f"{h}h"] = s
(config.TABLES / "onchain_check_summary.json").write_text(json.dumps(summary, indent=2))

c24 = chk[(chk.cutoff_h == 24) & (chk.age_pm_trade <= config.STALENESS_LIMIT_S[24])]
plots.onchain_gap_histogram(
    {"Polymarket CLOB": (c24.pm_trade - c24.pm_clob).to_numpy(),
     "Kalshi mid": (c24.pm_trade - c24.k_mid).to_numpy()},
    config.FIGURES / "onchain_gap_hist", title="24 h before tip-off")

for h, s in summary.items():
    print(f"\n== {h} ==  on-chain trade found {s['with_onchain_trade']}/{s['games']}, "
          f"within staleness {s['onchain_trade_within_staleness']}, median age {s['median_age_onchain_trade_s']/60:.1f} min")
    print(f"  half-cent share: CLOB {s['half_cent_share']['pm_clob']:.0%}, on-chain trades {s['half_cent_share']['pm_trade']:.0%}")
    for other in ("pm_clob", "k_mid", "k_trade"):
        t = s[f"trade_minus_{other}"]
        print(f"  trade − {other:8s} n={t['n']:4d}  mean={t['mean']:+.4f}  median|d|={t['median_abs']:.4f}  "
              f"exact={t['share_exact']:.0%}  ≤0.5c={t['share_within_0.5c']:.0%}  ≤1c={t['share_within_1c']:.0%}  "
              f"≤2c={t['share_within_2c']:.0%}  r={t['corr']:.4f}")
    print(f"  (reference) median |CLOB − Kalshi mid| = {s['clob_minus_k_mid_median_abs']:.4f}")

# --- 2. Sensitivity analysis tables -------------------------------------------
specs = {
    "_sens_ktrade": dict(pm_basis="mid", basis="trade"),
    "_sens_trade": dict(pm_basis="trade", basis="trade"),
    "_sens_pmtrade": dict(pm_basis="trade", basis="mid"),
}
print("\nSensitivity tables (included / games at 24 h):")
for tag, kw in specs.items():
    t = build_analysis_table(games, allp, **kw)
    path = config.PROCESSED / f"analysis_table{tag}.csv"
    t.to_csv(path, index=False)
    t24 = t[t.cutoff_h == 24]
    print(f"  {tag:14s} PM {kw['pm_basis']:5s} vs Kalshi {kw['basis']:5s}: {t24.included.sum()}/{len(t24)}  "
          f"-> uv run python scripts/05_analyze.py --table {path.relative_to(config.ROOT)} --tag {tag}")
