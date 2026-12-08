"""Prices at the common prediction clocks (24 h and 1 h before tip-off).

For each matched game and cutoff we record, per platform, the latest
observation at or before the cutoff and how old it is. Both price bases are
kept so the primary basis (config.PRICE_BASIS) and the sensitivity check can
be computed from the same table.

  Polymarket  "mid"   : /prices-history value (appears to be a per-minute
                        midpoint-like series; to be confirmed in the pilot)
  Kalshi      "mid"   : (yes_bid.close + yes_ask.close) / 2 of the last candle
  Kalshi      "trade" : price.close of the last candle with volume > 0
"""
from __future__ import annotations

import pandas as pd

from . import config, kalshi, polymarket


def _lookback_s(cutoff_h: int) -> int:
    # Fetch a window wider than the staleness limit so the pilot can see
    # how stale prices actually are, not just whether they pass.
    return max(3 * config.STALENESS_LIMIT_S[cutoff_h], 2 * 3600)


def pm_price_at(token: str, cutoff_ts: int, lookback_s: int) -> dict:
    hist = polymarket.price_history(token, cutoff_ts - lookback_s, cutoff_ts)
    hist = hist[hist["t"] <= cutoff_ts]
    if hist.empty:
        return {"price": None, "obs_ts": None}
    last = hist.iloc[-1]
    return {"price": float(last["p"]), "obs_ts": int(last["t"])}


def kalshi_prices_at(ticker: str, cutoff_ts: int, lookback_s: int) -> dict:
    c = kalshi.candlesticks(ticker, cutoff_ts - lookback_s, cutoff_ts)
    c = c[c["t"] <= cutoff_ts]
    out = {"mid": None, "mid_ts": None, "spread": None, "trade": None, "trade_ts": None}
    quoted = c.dropna(subset=["bid_close", "ask_close"])
    if not quoted.empty:
        q = quoted.iloc[-1]
        out.update(mid=(q.bid_close + q.ask_close) / 2, mid_ts=int(q.t), spread=q.ask_close - q.bid_close)
    traded = c[(c["volume"] > 0) & c["trade_close"].notna()]
    if not traded.empty:
        tr = traded.iloc[-1]
        out.update(trade=float(tr.trade_close), trade_ts=int(tr.t))
    return out


def collect_prices(games: pd.DataFrame, cutoffs=config.CUTOFFS_H, progress: bool = True) -> pd.DataFrame:
    """Long table: one row per game x cutoff x platform x basis."""
    rows = []
    n = len(games)
    for i, g in enumerate(games.itertuples(index=False), 1):
        if pd.isna(g.game_start_utc):
            continue
        tip = int(pd.Timestamp(g.game_start_utc).timestamp())
        for h in cutoffs:
            cut = tip - h * 3600
            lb = _lookback_s(h)
            base = {"game_id": g.game_id, "cutoff_h": h, "cutoff_ts": cut}

            pm_home = pm_price_at(g.pm_token_home, cut, lb)
            pm_away = pm_price_at(g.pm_token_away, cut, lb)
            rows.append({**base, "platform": "polymarket", "basis": "mid",
                         "price": pm_home["price"], "obs_ts": pm_home["obs_ts"],
                         "complement_sum": (None if pm_home["price"] is None or pm_away["price"] is None
                                            else pm_home["price"] + pm_away["price"])})

            k = kalshi_prices_at(g.k_ticker_home, cut, lb)
            rows.append({**base, "platform": "kalshi", "basis": "mid",
                         "price": k["mid"], "obs_ts": k["mid_ts"], "spread": k["spread"]})
            rows.append({**base, "platform": "kalshi", "basis": "trade",
                         "price": k["trade"], "obs_ts": k["trade_ts"]})
        if progress and (i % 25 == 0 or i == n):
            print(f"  prices: {i}/{n} games")
    df = pd.DataFrame(rows)
    df["age_s"] = df["cutoff_ts"] - df["obs_ts"]
    return df


def build_analysis_table(games: pd.DataFrame, prices: pd.DataFrame,
                         basis: str = config.PRICE_BASIS, pm_basis: str = "mid",
                         staleness: dict | None = None) -> pd.DataFrame:
    """Wide table: one row per game x cutoff with p_pm, p_k, y and inclusion.

    `basis` picks the Kalshi price; `pm_basis` the Polymarket one ("mid" = CLOB
    /prices-history, "trade" = last on-chain fill from onchain.last_trades_at).
    """
    pm = prices[(prices.platform == "polymarket") & (prices.basis == pm_basis)]
    if "complement_sum" not in pm:
        pm = pm.assign(complement_sum=None)
    k = prices[(prices.platform == "kalshi") & (prices.basis == basis)]
    k_mid = prices[(prices.platform == "kalshi") & (prices.basis == "mid")]
    keep = ["game_id", "cutoff_h", "price", "age_s"]
    wide = (pm[keep + ["complement_sum"]].rename(columns={"price": "p_pm", "age_s": "age_pm_s"})
            .merge(k[keep].rename(columns={"price": "p_k", "age_s": "age_k_s"}), on=["game_id", "cutoff_h"])
            .merge(k_mid[["game_id", "cutoff_h", "spread"]].rename(columns={"spread": "k_spread"}),
                   on=["game_id", "cutoff_h"], how="left"))
    wide = wide.merge(games[["game_id", "y_home", "outcome_agree", "rules_verified",
                             "pm_rule_flags", "k_rule_flags"]], on="game_id")

    # `staleness` overrides the per-cutoff limits (used for exploratory cutoffs).
    limit = wide["cutoff_h"].map(staleness or config.STALENESS_LIMIT_S)
    reasons = pd.Series("", index=wide.index)
    reasons[wide["p_pm"].isna()] += "no_pm_price;"
    reasons[wide["p_k"].isna()] += "no_kalshi_price;"
    reasons[wide["age_pm_s"] > limit] += "pm_stale;"
    reasons[wide["age_k_s"] > limit] += "kalshi_stale;"
    reasons[~wide["outcome_agree"].astype(bool)] += "outcome_disagree;"
    wide["exclude_reason"] = reasons.str.rstrip(";")
    wide["included"] = wide["exclude_reason"] == ""
    wide["basis_k"] = basis
    wide["basis_pm"] = pm_basis
    return wide.sort_values(["cutoff_h", "game_id"]).reset_index(drop=True)
