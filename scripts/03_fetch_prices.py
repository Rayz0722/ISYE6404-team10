"""Collect prices at 24 h and 1 h before tip-off and build the analysis table.

    uv run python scripts/03_fetch_prices.py --pilot 30   # random pilot sample
    uv run python scripts/03_fetch_prices.py              # all matched games
"""
import argparse

import pandas as pd

from pmk import config
from pmk.prices import build_analysis_table, collect_prices

ap = argparse.ArgumentParser()
ap.add_argument("--pilot", type=int, default=0, help="sample this many games at random")
args = ap.parse_args()

games = pd.read_csv(config.PROCESSED / "games.csv",
                    dtype={"pm_token_home": str, "pm_token_away": str},
                    parse_dates=["game_start_utc", "k_occurrence_utc"])
suffix = ""
if args.pilot:
    games = games.sample(n=min(args.pilot, len(games)), random_state=config.SEED)
    games.to_csv(config.PROCESSED / "games_pilot.csv", index=False)
    suffix = "_pilot"

prices = collect_prices(games)
prices.to_csv(config.PROCESSED / f"prices{suffix}.csv", index=False)
table = build_analysis_table(games, prices)
table.to_csv(config.PROCESSED / f"analysis_table{suffix}.csv", index=False)

print(table.groupby("cutoff_h")["included"].agg(["sum", "count"]).rename(columns={"sum": "included", "count": "games"}))
print(table.loc[~table.included, "exclude_reason"].value_counts())
