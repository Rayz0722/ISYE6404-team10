import pandas as pd

from pmk.results import check_settlements


def _res(rows):
    base = {"espn_id": "x", "espn_start_utc": None, "season_type": 2, "away_raw": "", "home_raw": "",
            "score_away": 0, "score_home": 0}
    return pd.DataFrame([{**base, **r} for r in rows])


def test_date_join_and_makeup_game():
    games = pd.DataFrame([
        {"game_id": "a", "game_date": "2026-01-01", "away": "NYK", "home": "BOS", "pm_y_home": 1, "k_y_home": 1.0, "y_home": 1.0},
        {"game_id": "b", "game_date": "2026-01-25", "away": "DEN", "home": "MEM", "pm_y_home": 1, "k_y_home": None, "y_home": None},
        {"game_id": "c", "game_date": "2026-02-01", "away": "LAL", "home": "GSW", "pm_y_home": 0, "k_y_home": 0.0, "y_home": 0.0},
    ])
    res = _res([
        {"espn_id": "1", "espn_date": "2026-01-01", "away": "NYK", "home": "BOS", "status": "STATUS_FINAL", "espn_y_home": 1.0},
        {"espn_id": "2", "espn_date": "2026-01-25", "away": "DEN", "home": "MEM", "status": "STATUS_POSTPONED", "espn_y_home": None},
        {"espn_id": "3", "espn_date": "2026-03-18", "away": "DEN", "home": "MEM", "status": "STATUS_FINAL", "espn_y_home": 1.0},
        # same pair earlier in the season must not be used as the make-up game
        {"espn_id": "4", "espn_date": "2025-12-01", "away": "DEN", "home": "MEM", "status": "STATUS_FINAL", "espn_y_home": 0.0},
        {"espn_id": "5", "espn_date": "2026-02-01", "away": "LAL", "home": "GSW", "status": "STATUS_FINAL", "espn_y_home": 1.0},
    ])
    out = check_settlements(games, res).set_index("game_id")

    assert out.loc["a", "result_match"] == "date" and out.loc["a", "pm_agree"]
    assert out.loc["b", "espn_id"] == "3"
    assert out.loc["b", "result_match"].startswith("make-up 2026-03-18")
    assert out.loc["b", "pm_agree"]
    assert not out.loc["c", "pm_agree"] and not out.loc["c", "k_agree"]
