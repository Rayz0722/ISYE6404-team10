"""NBA team identifiers and the aliases each platform may use.

Canonical keys are the standard three-letter abbreviations. Anything that
fails to normalise is reported by the matching step for manual review, so
add new aliases here rather than patching data by hand.
"""
from __future__ import annotations

TEAMS = {
    "ATL": "Hawks", "BOS": "Celtics", "BKN": "Nets", "CHA": "Hornets",
    "CHI": "Bulls", "CLE": "Cavaliers", "DAL": "Mavericks", "DEN": "Nuggets",
    "DET": "Pistons", "GSW": "Warriors", "HOU": "Rockets", "IND": "Pacers",
    "LAC": "Clippers", "LAL": "Lakers", "MEM": "Grizzlies", "MIA": "Heat",
    "MIL": "Bucks", "MIN": "Timberwolves", "NOP": "Pelicans", "NYK": "Knicks",
    "OKC": "Thunder", "ORL": "Magic", "PHI": "76ers", "PHX": "Suns",
    "POR": "Trail Blazers", "SAC": "Kings", "SAS": "Spurs", "TOR": "Raptors",
    "UTA": "Jazz", "WAS": "Wizards",
}

ALIASES = {
    "BRK": "BKN", "BKLYN": "BKN", "CHO": "CHA", "GS": "GSW", "NO": "NOP",
    "NOR": "NOP", "NY": "NYK", "SA": "SAS", "PHO": "PHX", "UTAH": "UTA",
    "UTH": "UTA", "WSH": "WAS", "LA": None,  # ambiguous: never auto-map
}

_NICK_TO_ABBR = {nick.lower(): abbr for abbr, nick in TEAMS.items()}
_NICK_TO_ABBR["sixers"] = "PHI"
_NICK_TO_ABBR["blazers"] = "POR"


def normalize_abbr(code: str) -> str | None:
    """Map a platform abbreviation to the canonical one (None if unknown)."""
    c = code.strip().upper()
    if c in TEAMS:
        return c
    return ALIASES.get(c)


def abbr_from_nickname(name: str) -> str | None:
    """Map a Polymarket outcome label such as 'Knicks' to 'NYK'."""
    return _NICK_TO_ABBR.get(name.strip().lower())
