"""Polymarket: NBA moneyline market list (Gamma API) and price history (CLOB).

Verified response shapes (Oct-Nov 2026):
- Gamma /markets: list of market objects. For NBA game markets
  `sportsMarketType == "moneyline"`, slug `nba-<away>-<home>-<YYYY-MM-DD>`,
  `outcomes` / `outcomePrices` / `clobTokenIds` are JSON-encoded strings in
  the same order (one token per team), `gameStartTime` like
  "2026-06-14 00:30:00+00".
- CLOB /prices-history: {"history": [{"t": unix_seconds, "p": float}, ...]}.
"""
from __future__ import annotations

import json
import re

import pandas as pd

from . import config
from .http import get_json
from .teams import abbr_from_nickname, normalize_abbr

# Tag 745 returned NBA markets when checked; slugs are filtered regardless.
NBA_TAG_ID = 745
SLUG_RE = re.compile(r"^nba-([a-z]{2,4})-([a-z]{2,4})-(\d{4}-\d{2}-\d{2})$")


def _as_list(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            return [v]
    return v or []


def list_nba_moneyline_markets(start: str = config.SEASON_START,
                               end: str = config.SEASON_END,
                               page_size: int = 500) -> pd.DataFrame:
    """All closed NBA game-winner markets whose game date falls in [start, end]."""
    end_plus = (pd.Timestamp(end) + pd.Timedelta(days=2)).strftime("%Y-%m-%d")
    rows, offset, seen = [], 0, set()
    while True:
        params = {
            "closed": "true",
            "tag_id": NBA_TAG_ID,
            "sports_market_types": config.POLYMARKET_MARKET_TYPE,
            "end_date_min": f"{start}T00:00:00Z",
            "end_date_max": f"{end_plus}T00:00:00Z",
            "limit": page_size,
            "offset": offset,
        }
        page = get_json(f"{config.GAMMA_BASE}/markets", params)
        if not page:
            break
        # The API caps `limit` below what we ask for (100 when checked), so a
        # short page does not mean the last page: advance by what came back and
        # stop only on an empty page or one that adds nothing new.
        new = [m for m in page if m.get("id") not in seen]
        if not new:
            break
        seen.update(m.get("id") for m in new)
        rows.extend(new)
        offset += len(page)

    out = []
    for m in rows:
        slug = m.get("slug", "")
        match = SLUG_RE.match(slug)
        if not match or m.get("sportsMarketType") != config.POLYMARKET_MARKET_TYPE:
            continue
        away_raw, home_raw, date = match.groups()
        outcomes = _as_list(m.get("outcomes"))
        tokens = _as_list(m.get("clobTokenIds"))
        prices = _as_list(m.get("outcomePrices"))
        if len(outcomes) != 2 or len(tokens) != 2:
            continue
        team_of_outcome = [abbr_from_nickname(o) for o in outcomes]
        out.append({
            "pm_market_id": m.get("id"),
            "pm_slug": slug,
            "pm_condition_id": m.get("conditionId"),
            "game_date": date,
            "away_raw": away_raw,
            "home_raw": home_raw,
            "away": normalize_abbr(away_raw),
            "home": normalize_abbr(home_raw),
            "outcome_0": outcomes[0], "outcome_1": outcomes[1],
            "team_0": team_of_outcome[0], "team_1": team_of_outcome[1],
            "token_0": tokens[0], "token_1": tokens[1],
            "final_price_0": float(prices[0]) if prices else None,
            "final_price_1": float(prices[1]) if prices else None,
            "game_start_utc": pd.to_datetime(m.get("gameStartTime"), utc=True, errors="coerce"),
            "closed_time_utc": pd.to_datetime(m.get("closedTime"), utc=True, errors="coerce"),
            "uma_status": m.get("umaResolutionStatus"),
            "tick_size": m.get("orderPriceMinTickSize"),
            "volume": pd.to_numeric(m.get("volume"), errors="coerce"),
            "description": m.get("description", ""),
        })
    df = pd.DataFrame(out)
    if not df.empty:
        # Early-season slugs (late Oct to mid Nov 2025) carry the UTC date of
        # tip-off, one day after the US date Kalshi uses. Where the slug date is
        # exactly US-Eastern date + 1, use the US date. Anything else (e.g. a
        # postponed game whose gameStartTime moved) keeps the slug date.
        local = df["game_start_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        slug_date = pd.to_datetime(df["game_date"])
        utc_dated = (slug_date - pd.to_datetime(local, errors="coerce")).dt.days == 1
        df["pm_slug_date"] = df["game_date"]
        df.loc[utc_dated, "game_date"] = local[utc_dated]
        in_season = (df["game_date"] >= start) & (df["game_date"] <= end)
        df = df[in_season].drop_duplicates("pm_slug").reset_index(drop=True)
    return df


def price_history(token_id: str, start_ts: int, end_ts: int, fidelity_min: int = 1) -> pd.DataFrame:
    """Price series for one outcome token between two unix timestamps."""
    body = get_json(
        f"{config.CLOB_BASE}/prices-history",
        {"market": token_id, "startTs": int(start_ts), "endTs": int(end_ts), "fidelity": fidelity_min},
    )
    hist = body.get("history", []) if isinstance(body, dict) else []
    return pd.DataFrame(hist, columns=["t", "p"])
