"""Pair Polymarket and Kalshi markets that settle on the same game.

Matching key: (game date in US local time, away team, home team). The YES
side of every pair is fixed to "home team wins" (config.YES_SIDE), so both
prices refer to the same proposition.

Rows that cannot be matched automatically are written out for manual review
instead of being dropped silently. Settlement-rule checks (overtime,
postponement, cancellation) are flagged here and must be confirmed by a
person for the pilot sample.
"""
from __future__ import annotations

import pandas as pd

RULE_KEYWORDS = ("postpone", "cancel", "overtime", "suspend", "forfeit")


def kalshi_games(k: pd.DataFrame) -> pd.DataFrame:
    """One row per Kalshi event with the home/away market tickers."""
    rows = []
    for event, g in k.groupby("k_event"):
        if len(g) != 2:
            rows.append({"k_event": event, "k_issue": f"{len(g)} markets in event"})
            continue
        code = g["k_matchup_code"].iloc[0]
        a, b = g.iloc[0], g.iloc[1]
        if code == a.team_raw + b.team_raw:
            away, home = a, b
        elif code == b.team_raw + a.team_raw:
            away, home = b, a
        else:
            rows.append({"k_event": event, "k_issue": f"cannot split matchup code {code}"})
            continue
        rows.append({
            "k_event": event,
            "game_date": home.game_date,
            "away": away.team, "home": home.team,
            "k_ticker_home": home.k_ticker, "k_ticker_away": away.k_ticker,
            "k_y_home": {"yes": 1, "no": 0}.get(home.k_result),
            "k_y_away": {"yes": 1, "no": 0}.get(away.k_result),
            "k_occurrence_utc": home.k_occurrence_utc,
            "k_rules": f"{home.k_rules_primary} {home.k_rules_secondary}".strip(),
            "k_issue": None,
        })
    return pd.DataFrame(rows)


def polymarket_games(pm: pd.DataFrame) -> pd.DataFrame:
    """Orient each Polymarket market so token/outcome refer to the home team."""
    rows = []
    for r in pm.itertuples(index=False):
        issue = None
        if r.home is None or r.away is None:
            issue = f"unknown slug team code ({r.away_raw}/{r.home_raw})"
        if r.team_0 == r.home and r.team_1 == r.away:
            tok_home, tok_away, fp_home = r.token_0, r.token_1, r.final_price_0
        elif r.team_1 == r.home and r.team_0 == r.away:
            tok_home, tok_away, fp_home = r.token_1, r.token_0, r.final_price_1
        else:
            tok_home = tok_away = fp_home = None
            issue = issue or f"outcomes {r.outcome_0}/{r.outcome_1} do not match slug teams"
        y = None if fp_home is None else (1 if fp_home >= 0.99 else 0 if fp_home <= 0.01 else None)
        rows.append({
            "pm_slug": r.pm_slug, "pm_condition_id": r.pm_condition_id,
            "game_date": r.game_date, "away": r.away, "home": r.home,
            "pm_token_home": tok_home, "pm_token_away": tok_away,
            "pm_y_home": y, "game_start_utc": r.game_start_utc,
            "pm_uma_status": r.uma_status, "pm_tick_size": r.tick_size,
            "pm_volume": r.volume, "pm_rules": r.description, "pm_issue": issue,
        })
    return pd.DataFrame(rows)


def _keywords(text: str) -> str:
    t = (text or "").lower()
    return ",".join(k for k in RULE_KEYWORDS if k in t)


def match_games(pm: pd.DataFrame, k: pd.DataFrame):
    """Return (games, unmatched_pm, unmatched_kalshi)."""
    pmg = polymarket_games(pm)
    kg = kalshi_games(k)
    pm_ok = pmg[pmg["pm_issue"].isna()].drop_duplicates(["game_date", "away", "home"])
    k_ok = kg[kg["k_issue"].isna()] if "k_issue" in kg else kg

    key = ["game_date", "away", "home"]
    games = pm_ok.merge(k_ok, on=key, how="inner", validate="one_to_one")
    games["game_id"] = games["game_date"] + "_" + games["away"] + "@" + games["home"]
    games["y_home"] = games["pm_y_home"].where(games["pm_y_home"] == games["k_y_home"])
    games["outcome_agree"] = games["pm_y_home"] == games["k_y_home"]
    games["pm_rule_flags"] = games["pm_rules"].map(_keywords)
    games["k_rule_flags"] = games["k_rules"].map(_keywords)
    # Coerce both to tz-aware UTC: an all-empty CSV column parses as float/naive.
    for c in ("k_occurrence_utc", "game_start_utc"):
        games[c] = pd.to_datetime(games[c], utc=True, format="ISO8601", errors="coerce")
    start_gap = (games["k_occurrence_utc"] - games["game_start_utc"]).dt.total_seconds() / 60
    games["start_time_gap_min"] = start_gap
    games["rules_verified"] = False  # set True by hand after reading both rule texts

    matched_pm = set(games["pm_slug"])
    matched_k = set(games["k_event"])
    unmatched_pm = pmg[~pmg["pm_slug"].isin(matched_pm)]
    unmatched_k = kg[~kg["k_event"].isin(matched_k)]
    cols = ["game_id"] + [c for c in games.columns if c != "game_id"]
    return games[cols].sort_values("game_id").reset_index(drop=True), unmatched_pm, unmatched_k
