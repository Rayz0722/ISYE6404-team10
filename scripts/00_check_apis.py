"""Smoke test: can this machine reach all three APIs, and do they return the
shapes the pipeline expects? Uses one known game (NYK at SAS, 2026-06-13).

    uv run python scripts/00_check_apis.py
"""
from pmk import config, kalshi, polymarket
from pmk.http import get_json

TIP = 1781397000  # 2026-06-14 00:30 UTC
CUT = TIP - 24 * 3600

print("Kalshi historical cutoff:", kalshi.historical_cutoff())

m = get_json(f"{config.GAMMA_BASE}/markets", {"slug": "nba-nyk-sas-2026-06-13", "closed": "true"}, use_cache=False)
print("Polymarket market:", m[0]["question"], "| gameStartTime:", m[0]["gameStartTime"])

tok = polymarket._as_list(m[0]["clobTokenIds"])[0]
h = polymarket.price_history(tok, CUT - 1800, CUT)
print(f"Polymarket prices-history: {len(h)} points, last p = {h['p'].iloc[-1] if len(h) else None}")

c = kalshi.candlesticks("KXNBAGAME-26JUN13NYKSAS-NYK", CUT - 1800, CUT)
last = c.iloc[-1] if len(c) else None
print(f"Kalshi candlesticks: {len(c)} rows, last bid/ask/trade = "
      f"{None if last is None else (last.bid_close, last.ask_close, last.trade_close)}")
print("All three APIs reachable.")
