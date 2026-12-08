"""Prices at the exploratory cutoffs (12 h, 6 h, 2 h before tip-off).

    uv run python scripts/11_fetch_extra_cutoffs.py
Needs data/processed/games.csv (step 02) and prices.csv (step 03).

12 h and 6 h: one Kalshi and two Polymarket requests per game, about 7,400 in
all (20-40 minutes from scratch, seconds from cache). 2 h: no requests; it is
read from the window step 03 cached for the 1 h cutoff.

Outputs
  data/processed/prices_extra.csv          same layout as prices.csv
  data/processed/analysis_table_lead.csv   all five cutoffs (24, 12, 6, 2, 1 h)
These cutoffs were added after the main results were seen: exploratory only.
"""
import pandas as pd

from pmk import config
from pmk.prices import build_analysis_table, kalshi_prices_at, pm_price_at
from pmk import kalshi, polymarket

LB = config.EXPLORATORY_LOOKBACK_S
games = pd.read_csv(config.PROCESSED / "games.csv", dtype={"pm_token_home": str, "pm_token_away": str})
games = games[games.game_start_utc.notna()]


def at_or_before(pm_hist, k_candles, cut):
    """Latest values at or before `cut` from already-downloaded series."""
    pm = pm_hist[pm_hist.t <= cut]
    k = k_candles[k_candles.t <= cut]
    q = k.dropna(subset=["bid_close", "ask_close"])
    tr = k[(k.volume > 0) & k.trade_close.notna()]
    return (
        (float(pm.p.iloc[-1]), int(pm.t.iloc[-1])) if len(pm) else (None, None),
        ((q.bid_close.iloc[-1] + q.ask_close.iloc[-1]) / 2, int(q.t.iloc[-1]),
         q.ask_close.iloc[-1] - q.bid_close.iloc[-1]) if len(q) else (None, None, None),
        (float(tr.trade_close.iloc[-1]), int(tr.t.iloc[-1])) if len(tr) else (None, None),
    )


rows, n = [], len(games)
for i, g in enumerate(games.itertuples(index=False), 1):
    tip = int(pd.Timestamp(g.game_start_utc).timestamp())
    for h in config.EXPLORATORY_CUTOFFS_H:
        cut = tip - h * 3600
        base = {"game_id": g.game_id, "cutoff_h": h, "cutoff_ts": cut}
        if 1 < h <= 2.5:
            # Inside the window step 03 cached for the 1 h cutoff (tip - 3 h to
            # tip - 1 h), so repeat exactly that request and cut it earlier.
            c1 = tip - 3600
            lb1 = max(3 * config.STALENESS_LIMIT_S[1], 2 * 3600)
            candles = kalshi.candlesticks(g.k_ticker_home, c1 - lb1, c1)
            (ph, pht), (km, kmt, ks), (kt, ktt) = at_or_before(
                polymarket.price_history(g.pm_token_home, c1 - lb1, c1), candles, cut)
            (pa, _), _, _ = at_or_before(
                polymarket.price_history(g.pm_token_away, c1 - lb1, c1), candles, cut)
        else:
            home, away = pm_price_at(g.pm_token_home, cut, LB), pm_price_at(g.pm_token_away, cut, LB)
            k = kalshi_prices_at(g.k_ticker_home, cut, LB)
            ph, pht, pa = home["price"], home["obs_ts"], away["price"]
            km, kmt, ks, kt, ktt = k["mid"], k["mid_ts"], k["spread"], k["trade"], k["trade_ts"]
        rows.append({**base, "platform": "polymarket", "basis": "mid", "price": ph, "obs_ts": pht,
                     "complement_sum": None if ph is None or pa is None else ph + pa})
        rows.append({**base, "platform": "kalshi", "basis": "mid", "price": km, "obs_ts": kmt, "spread": ks})
        rows.append({**base, "platform": "kalshi", "basis": "trade", "price": kt, "obs_ts": ktt})
    if i % 50 == 0 or i == n:
        print(f"  prices: {i}/{n} games", flush=True)

extra = pd.DataFrame(rows)
extra["age_s"] = extra.cutoff_ts - extra.obs_ts
extra.to_csv(config.PROCESSED / "prices_extra.csv", index=False)

allp = pd.concat([pd.read_csv(config.PROCESSED / "prices.csv"), extra], ignore_index=True)
limits = {**config.STALENESS_LIMIT_S, **{h: config.EXPLORATORY_STALENESS_S for h in config.EXPLORATORY_CUTOFFS_H}}
lead = build_analysis_table(games, allp, staleness=limits)
lead.to_csv(config.PROCESSED / "analysis_table_lead.csv", index=False)
print(lead.groupby("cutoff_h").included.agg(["size", "sum"]).sort_index(ascending=False))
print(lead[~lead.included].groupby(["cutoff_h", "exclude_reason"]).size())
