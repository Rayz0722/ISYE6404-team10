import pandas as pd

from pmk.matching import match_games
from pmk.teams import abbr_from_nickname, normalize_abbr


def _pm():
    return pd.DataFrame([{
        "pm_market_id": "1", "pm_slug": "nba-nyk-sas-2026-01-10", "pm_condition_id": "0xabc",
        "game_date": "2026-01-10", "away_raw": "nyk", "home_raw": "sas", "away": "NYK", "home": "SAS",
        "outcome_0": "Knicks", "outcome_1": "Spurs", "team_0": "NYK", "team_1": "SAS",
        "token_0": "tokNYK", "token_1": "tokSAS", "final_price_0": 0.0, "final_price_1": 1.0,
        "game_start_utc": pd.Timestamp("2026-01-11 00:30", tz="UTC"), "closed_time_utc": pd.NaT,
        "uma_status": "resolved", "tick_size": 0.01, "volume": 1e6,
        "description": "If the game is postponed, this market will remain open",
    }])


def _k():
    common = {"k_event": "KXNBAGAME-26JAN10NYKSAS", "k_matchup_code": "NYKSAS", "game_date": "2026-01-10",
              "k_title": "New York at San Antonio Winner?", "k_status": "finalized",
              "k_open_time": pd.NaT, "k_close_time": pd.NaT,
              "k_occurrence_utc": pd.Timestamp("2026-01-11 00:30", tz="UTC"),
              "k_rules_primary": "If San Antonio wins", "k_rules_secondary": ""}
    return pd.DataFrame([
        {**common, "k_ticker": "KXNBAGAME-26JAN10NYKSAS-SAS", "team_raw": "SAS", "team": "SAS",
         "k_yes_sub_title": "San Antonio", "k_result": "yes"},
        {**common, "k_ticker": "KXNBAGAME-26JAN10NYKSAS-NYK", "team_raw": "NYK", "team": "NYK",
         "k_yes_sub_title": "New York", "k_result": "no"},
    ])


def test_team_normalisation():
    assert normalize_abbr("brk") == "BKN" and normalize_abbr("LA") is None
    assert abbr_from_nickname("Trail Blazers") == "POR"


def test_match_orients_to_home_team():
    games, un_pm, un_k = match_games(_pm(), _k())
    assert len(games) == 1 and un_pm.empty and un_k.empty
    g = games.iloc[0]
    assert g.game_id == "2026-01-10_NYK@SAS"
    assert g.pm_token_home == "tokSAS" and g.k_ticker_home.endswith("-SAS")
    assert g.y_home == 1 and g.outcome_agree
    assert "postpone" in g.pm_rule_flags
