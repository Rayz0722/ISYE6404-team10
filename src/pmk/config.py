"""Study settings in one place.

Everything marked PILOT must be fixed (and written into the report's methods
section) after the pilot and *before* the main analysis is run.
"""
from __future__ import annotations

from pathlib import Path

# --- Paths -------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"            # cached API responses (JSON), safe to delete
INTERIM = DATA / "interim"    # market lists pulled from each platform
PROCESSED = DATA / "processed"  # matched games, prices, analysis table
FIGURES = ROOT / "reports" / "figures"
TABLES = ROOT / "reports" / "tables"

# --- API endpoints (public, no auth needed for reads) ------------------------
GAMMA_BASE = "https://gamma-api.polymarket.com"
CLOB_BASE = "https://clob.polymarket.com"
KALSHI_BASE = "https://external-api.kalshi.com/trade-api/v2"

# --- Study scope -------------------------------------------------------------
# NBA 2025-26 regular season (verify exact dates against nba.com before the
# main run; play-in and playoff games are excluded).
SEASON_START = "2025-10-21"
SEASON_END = "2026-04-12"

KALSHI_SERIES = "KXNBAGAME"         # Kalshi "NBA Game" winner series
POLYMARKET_SLUG_PREFIX = "nba-"     # moneyline slugs look like nba-nyk-sas-2026-06-13
POLYMARKET_MARKET_TYPE = "moneyline"

# YES convention used for every pair: "the HOME team wins".
YES_SIDE = "home"

# --- Prediction clocks ---------------------------------------------------------
PRIMARY_CUTOFF_H = 24
CUTOFFS_H = (24, 1)  # hours before tip-off (Polymarket gameStartTime)

# PILOT (fixed 2026-11-16): maximum allowed age (seconds) of the price used at
# each cutoff. Kept as planned: in the 30-game full-season pilot the oldest mid
# was 8 min at 24 h and under 1 min at 1 h, so neither limit binds.
STALENESS_LIMIT_S = {24: 60 * 60, 1: 10 * 60}

# PILOT: which price definition is primary.
#   "mid"   = bid/ask midpoint
#   "trade" = last trade before the cutoff
# Polymarket's /prices-history appears to return a per-minute midpoint-like
# series rather than trades (see README, "Price definition").
# Fixed 2026-11-16 as "mid": in the pilot 78% of Polymarket values sat on a
# half-cent and p(home) + p(away) was exactly 1, i.e. a midpoint series.
PRICE_BASIS = "mid"

# EXPLORATORY (added 2026-12-08, after the main results were seen): extra
# cutoffs for the lead-time curve. Not part of the pre-set analysis; report
# them as exploratory. 12 h and 6 h need new API requests; 2 h is read from the
# window already cached for the 1 h cutoff (tip-off minus 3 h to minus 1 h).
EXPLORATORY_CUTOFFS_H = (12, 6, 2)
EXPLORATORY_STALENESS_S = 10 * 60   # same limit as the 1 h cutoff
EXPLORATORY_LOOKBACK_S = 2 * 3600

# --- Inference -----------------------------------------------------------------
SEED = 6404
BOOTSTRAP_B = 10_000
ALPHA = 0.05

# PILOT (fixed 2026-11-16): practical-equivalence margin for mean paired Brier
# difference (Brier-score units). Never tuned after seeing main results.
# Justification: with pilot E|m - y| = 0.391, a systematic one-cent price
# difference moves Brier by about 2 * 0.391 * 0.01 = 0.008, so 0.005 is roughly
# two-thirds of a cent, i.e. below Kalshi's one-cent tick. Pilot SD(D) = 0.0081
# implies about 29 games for a 90% CI half-width of margin/2.
EQUIVALENCE_MARGIN: float | None = 0.005

# Fixed probability groups for calibration (edges, inclusive of 0 and 1).
CALIBRATION_EDGES = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
CALIBRATION_SIMS = 10_000
