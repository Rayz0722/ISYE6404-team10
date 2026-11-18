"""Pair the two platforms' markets game by game.

    uv run python scripts/02_match_games.py
Outputs data/processed/games.csv plus unmatched_*.csv for manual review.
After this step, read both rule texts for the pilot games and set
`rules_verified` to True in games.csv for those that settle identically.
"""
import pandas as pd

from pmk import config
from pmk.matching import match_games

config.PROCESSED.mkdir(parents=True, exist_ok=True)
pm = pd.read_csv(config.INTERIM / "polymarket_markets.csv", dtype={"token_0": str, "token_1": str},
                 parse_dates=["game_start_utc", "closed_time_utc"])
k = pd.read_csv(config.INTERIM / "kalshi_markets.csv",
                parse_dates=["k_open_time", "k_close_time", "k_occurrence_utc"])

games, un_pm, un_k = match_games(pm, k)
games.to_csv(config.PROCESSED / "games.csv", index=False)
un_pm.to_csv(config.PROCESSED / "unmatched_polymarket.csv", index=False)
un_k.to_csv(config.PROCESSED / "unmatched_kalshi.csv", index=False)

print(f"Matched games: {len(games)}")
print(f"Unmatched: {len(un_pm)} Polymarket, {len(un_k)} Kalshi (see data/processed/unmatched_*.csv)")
print(f"Outcome disagreements: {(~games['outcome_agree']).sum()}")
print(f"Games with rule keywords to check: "
      f"{((games['pm_rule_flags'].fillna('') != '') | (games['k_rule_flags'].fillna('') != '')).sum()}")
gap = games["start_time_gap_min"].abs()
print(f"Tip-off time gap PM vs Kalshi (min): median {gap.median():.0f}, max {gap.max():.0f}")
