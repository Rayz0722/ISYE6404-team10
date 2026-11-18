"""Kalshi: NBA game-winner markets and 1-minute candlesticks.

Verified response shapes (Nov 2026):
- /historical/cutoff -> market_settled_ts etc. Markets settled before
  `market_settled_ts` (2026-09-16 when checked) live under /historical/*,
  which covers the whole 2025-26 season.
- /historical/markets?series_ticker=KXNBAGAME -> {"markets": [...], "cursor"}.
  Each game is an event (e.g. KXNBAGAME-26JUN13NYKSAS = NYK at SAS) with two
  markets, one per team; the ticker suffix is the team whose win pays YES.
  `result` is "yes"/"no".
- /historical/markets/{ticker}/candlesticks -> {"candlesticks": [...]}, each
  with end_period_ts, price{open,high,low,close,mean,previous} (null when no
  trades), yes_bid{...}, yes_ask{...}, volume; numbers are strings.
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from . import config
from .http import get_json
from .teams import normalize_abbr


def historical_cutoff() -> dict:
    return get_json(f"{config.KALSHI_BASE}/historical/cutoff", use_cache=False)


GAME_TO_EXPIRATION = pd.Timedelta(hours=3)

def list_historical_markets(series: str = config.KALSHI_SERIES, page_size: int = 1000) -> pd.DataFrame:
    rows, cursor = [], None
    while True:
        params = {"series_ticker": series, "limit": page_size}
        if cursor:
            params["cursor"] = cursor
        body = get_json(f"{config.KALSHI_BASE}/historical/markets", params)
        rows.extend(body.get("markets", []))
        cursor = body.get("cursor")
        if not cursor or not body.get("markets"):
            break

    out = []
    for m in rows:
        ticker, event = m["ticker"], m["event_ticker"]
        team_raw = ticker.rsplit("-", 1)[-1]
        code = event.split("-", 1)[1] if "-" in event else ""
        try:
            game_date = datetime.strptime(code[:7].title(), "%y%b%d").strftime("%Y-%m-%d")
        except ValueError:
            game_date = None
        out.append({
            "k_ticker": ticker,
            "k_event": event,
            "k_matchup_code": code[7:],  # e.g. "NYKSAS" = away + home
            "game_date": game_date,
            "team_raw": team_raw,
            "team": normalize_abbr(team_raw),
            "k_title": m.get("title"),
            "k_yes_sub_title": m.get("yes_sub_title"),
            "k_result": m.get("result"),
            "k_status": m.get("status"),
            "k_open_time": pd.to_datetime(m.get("open_time"), utc=True, errors="coerce"),
            "k_close_time": pd.to_datetime(m.get("close_time"), utc=True, errors="coerce"),
            # Kalshi's implied scheduled tip-off. The historical endpoint has no start
            # time: `occurrence_datetime` is mostly absent and, when present, equals
            # `expected_expiration_time`, which Kalshi sets to scheduled start + 3h.
            "k_occurrence_utc": pd.to_datetime(m.get("expected_expiration_time"), utc=True, errors="coerce")
                                - GAME_TO_EXPIRATION,
            "k_rules_primary": m.get("rules_primary", ""),
            "k_rules_secondary": m.get("rules_secondary", ""),
        })
    df = pd.DataFrame(out)
    if not df.empty:
        in_season = (df["game_date"] >= config.SEASON_START) & (df["game_date"] <= config.SEASON_END)
        df = df[in_season].reset_index(drop=True)
    return df


def _f(x):
    return None if x is None else float(x)


def candlesticks(ticker: str, start_ts: int, end_ts: int, period_min: int = 1) -> pd.DataFrame:
    """1-minute candles (period end timestamps in [start_ts, end_ts])."""
    body = get_json(
        f"{config.KALSHI_BASE}/historical/markets/{ticker}/candlesticks",
        {"start_ts": int(start_ts), "end_ts": int(end_ts), "period_interval": period_min},
    )
    rows = []
    for c in body.get("candlesticks", []):
        price, bid, ask = c.get("price") or {}, c.get("yes_bid") or {}, c.get("yes_ask") or {}
        rows.append({
            "t": int(c["end_period_ts"]),
            "trade_close": _f(price.get("close")),
            "trade_mean": _f(price.get("mean")),
            "bid_close": _f(bid.get("close")),
            "ask_close": _f(ask.get("close")),
            "volume": _f(c.get("volume")) or 0.0,
        })
    return pd.DataFrame(rows, columns=["t", "trade_close", "trade_mean", "bid_close", "ask_close", "volume"])
