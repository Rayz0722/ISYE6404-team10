"""Download the season's NBA game-winner market lists from both platforms.

    uv run python scripts/01_fetch_markets.py
Outputs data/interim/polymarket_markets.csv and data/interim/kalshi_markets.csv
"""
from pmk import config, kalshi, polymarket

config.INTERIM.mkdir(parents=True, exist_ok=True)

print("Kalshi historical cutoff:", kalshi.historical_cutoff())

pm = polymarket.list_nba_moneyline_markets()
pm.to_csv(config.INTERIM / "polymarket_markets.csv", index=False)
print(f"Polymarket: {len(pm)} NBA moneyline markets "
      f"({pm['away'].isna().sum() + pm['home'].isna().sum()} unknown team codes)")

k = kalshi.list_historical_markets()
k.to_csv(config.INTERIM / "kalshi_markets.csv", index=False)
print(f"Kalshi: {len(k)} markets in {k['k_event'].nunique()} events "
      f"({k['team'].isna().sum()} unknown team codes)")
