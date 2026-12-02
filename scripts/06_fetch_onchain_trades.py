"""Download Polymarket on-chain fills (Polymarket-v1 archive) for every matched game.

    uv run python scripts/06_fetch_onchain_trades.py
Outputs data/interim/polymarket_v1_trades.parquet. Day files are fetched,
filtered to our markets and deleted; filtered parts are kept under
data/raw/polymarket_v1/parts/ so an interrupted run resumes where it stopped.
"""
import pandas as pd

from pmk import config, onchain

games = pd.read_csv(config.PROCESSED / "games.csv")
cids = set(games.pm_condition_id.dropna().astype(str))

# Two extra days each side: the 24 h cutoff is a day before the game, and the
# archive's day boundaries are not US dates.
start = (pd.Timestamp(games.game_date.min()) - pd.Timedelta(days=2)).strftime("%Y-%m-%d")
end = (pd.Timestamp(games.game_date.max()) + pd.Timedelta(days=2)).strftime("%Y-%m-%d")
print(f"{len(cids)} markets, days {start} .. {end}")

trades = onchain.fetch_trades(cids, start, end)
out = config.INTERIM / "polymarket_v1_trades.parquet"
trades.to_parquet(out, index=False)

covered = trades.condition_id.nunique()
print(f"{len(trades)} fills on {covered}/{len(cids)} markets -> {out}")
