"""Independent game results, used to check both platforms' settlements.

The proposal names official NBA records. NBA's own JSON endpoints
(stats.nba.com, cdn.nba.com) refused scripted requests when checked on
2026-11-18, so final scores come from ESPN's public scoreboard API, an
independent third-party record. One request per US date:

    site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=YYYYMMDD

Verified shape: events[].competitions[0].competitors[] with homeAway, team.
abbreviation (ESPN codes such as GS, NY, WSH; normalised via teams.py), score
(string), winner (bool); events[].season.type == 2 for the regular season;
competitions[0].status.type.name == "STATUS_FINAL" when finished.
"""
from __future__ import annotations

import pandas as pd

from . import config
from .http import get_json
from .teams import normalize_abbr

ESPN_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"


def scoreboard(date: str) -> list[dict]:
    """All games ESPN lists for one US date (YYYY-MM-DD)."""
    body = get_json(ESPN_SCOREBOARD, {"dates": date.replace("-", ""), "limit": 50})
    rows = []
    for e in body.get("events", []):
        comp = e["competitions"][0]
        side = {c["homeAway"]: c for c in comp["competitors"]}
        if set(side) != {"home", "away"}:
            continue
        h, a = side["home"], side["away"]
        hs, as_ = pd.to_numeric(h.get("score"), errors="coerce"), pd.to_numeric(a.get("score"), errors="coerce")
        final = comp["status"]["type"]["name"] == "STATUS_FINAL"
        rows.append({
            "espn_id": e["id"],
            "espn_date": date,
            "espn_start_utc": pd.to_datetime(e.get("date"), utc=True),
            "season_type": e.get("season", {}).get("type"),
            "away": normalize_abbr(a["team"]["abbreviation"]),
            "home": normalize_abbr(h["team"]["abbreviation"]),
            "away_raw": a["team"]["abbreviation"], "home_raw": h["team"]["abbreviation"],
            "score_away": as_, "score_home": hs,
            "status": comp["status"]["type"]["name"],
            "espn_y_home": (1.0 if hs > as_ else 0.0) if final and pd.notna(hs) and pd.notna(as_) else None,
        })
    return rows


def season_results(start: str = config.SEASON_START, end: str = config.SEASON_END,
                   log=print) -> pd.DataFrame:
    rows = []
    dates = pd.date_range(start, end, freq="D").strftime("%Y-%m-%d")
    for i, d in enumerate(dates, 1):
        rows.extend(scoreboard(d))
        if i % 30 == 0:
            log(f"  {i}/{len(dates)} dates")
    return pd.DataFrame(rows)


def check_settlements(games: pd.DataFrame, res: pd.DataFrame) -> pd.DataFrame:
    """Attach the independent result to each matched game and flag disagreements.

    Joined on (US date, away, home) among finished games. A game not finished on
    its scheduled date (ESPN lists it as postponed) is matched to the next
    finished game between the same away/home pair within 90 days, i.e. the
    make-up game; `result_match` records which rule was used.
    """
    reg = res[res.season_type == 2].rename(columns={"espn_date": "game_date"})
    final = reg[reg.status == "STATUS_FINAL"].copy()
    key = ["game_date", "away", "home"]
    out = games.merge(final.drop_duplicates(key), on=key, how="left")
    out["result_match"] = "date"

    sched = reg.drop_duplicates(key).set_index(key)["status"]
    for i in out.index[out.espn_id.isna()]:
        g = out.loc[i]
        status_on_date = sched.get((g.game_date, g.away, g.home))
        cand = final[(final.away == g.away) & (final.home == g.home)].copy()
        cand["gap"] = (pd.to_datetime(cand.game_date) - pd.Timestamp(g.game_date)).dt.days
        cand = cand[(cand.gap > 0) & (cand.gap <= 90)].sort_values("gap")
        if len(cand):
            c = cand.iloc[0]
            for col in ["espn_id", "espn_start_utc", "season_type", "away_raw", "home_raw",
                        "score_away", "score_home", "status", "espn_y_home"]:
                out.at[i, col] = c[col]
            out.at[i, "result_match"] = f"make-up {c.game_date} ({status_on_date} on date)"
        else:
            out.at[i, "result_match"] = f"not found ({status_on_date} on date)"

    out["pm_agree"] = out.pm_y_home == out.espn_y_home
    out["k_agree"] = out.k_y_home == out.espn_y_home
    out["y_agree"] = out.y_home == out.espn_y_home
    return out
