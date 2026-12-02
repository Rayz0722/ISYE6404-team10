"""Download independent final scores and check both platforms' settlements.

    uv run python scripts/07_fetch_results.py
Outputs data/interim/espn_results.csv (every game ESPN lists in the season
window) and data/processed/results_check.csv (one row per matched game).
"""
import pandas as pd

from pmk import config, results

res = results.season_results()
res.to_csv(config.INTERIM / "espn_results.csv", index=False)
reg = res[res.season_type == 2]
print(f"ESPN: {len(res)} games in window, {len(reg)} regular season, "
      f"{(reg.status == 'STATUS_FINAL').sum()} final")
unk = res[res.away.isna() | res.home.isna()]
if len(unk):
    # All-Star weekend teams (e.g. STARS, WORLD) land here; they never match a game.
    print("Unrecognised team codes:", sorted(set(unk.away_raw) | set(unk.home_raw)))

games = pd.read_csv(config.PROCESSED / "games.csv")
chk = results.check_settlements(games, res)
chk.to_csv(config.PROCESSED / "results_check.csv", index=False)

print(f"\nMatched games: {len(games)}")
print(chk.result_match.str.split(" ").str[0].value_counts().to_string())
for col, name in (("pm_agree", "Polymarket"), ("k_agree", "Kalshi"), ("y_agree", "y_home used")):
    known = chk.espn_y_home.notna() & chk[col.replace("_agree", "_y_home") if col != "y_agree" else "y_home"].notna()
    print(f"{name:12s} agrees with ESPN: {chk.loc[known, col].sum()}/{known.sum()}")
known = chk.espn_y_home.notna()
bad = chk[known & ((chk.pm_y_home.notna() & ~chk.pm_agree) | (chk.k_y_home.notna() & ~chk.k_agree))]
print(f"\nNot played on the scheduled date: {(chk.result_match != 'date').sum()} "
      "(see result_match in results_check.csv)")
cols = ["game_id", "game_date", "away", "home", "score_away", "score_home", "pm_y_home", "k_y_home",
        "espn_y_home", "result_match"]
if len(bad):
    print("\nDisagreements:\n" + bad[cols].to_string(index=False))
