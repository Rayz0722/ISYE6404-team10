# Polymarket vs. Kalshi: A Paired Comparison of Forecast Accuracy and Calibration

ISyE 6404 term project. Matched NBA 2025–26 regular-season game-winner
markets on both platforms; YES = home team wins; prices taken 24 h (primary)
and 1 h before tip-off.

| Question | Analysis | Module |
| --- | --- | --- |
| Which platform has the lower mean Brier score 24 h before tip-off? (primary) | Mean paired Brier difference, game-level bootstrap CI, sign test with ties, pre-set equivalence margin (TOST via 90% CI) | `pmk.analysis.accuracy` |
| Are quoted probabilities calibrated? | Reliability diagrams; grouped residual statistic with Bernoulli-simulated null; paired bootstrap of the reliability term | `pmk.analysis.calibration` |
| Does accuracy, and the platform gap, change from 24 h to 1 h? | Within-game changes, paired bootstrap | `pmk.analysis.timing` |

## Setup

Requires [uv](https://docs.astral.sh/uv/) (or any Python ≥ 3.10).

```bash
uv sync                                   # creates .venv and installs deps
uv run pytest                             # synthetic tests, no network
uv run python scripts/00_check_apis.py    # confirms all APIs are reachable
```

All three data sources are public; no API keys are needed.

## Pipeline

```bash
uv run python scripts/01_fetch_markets.py        # market lists -> data/interim/
uv run python scripts/02_match_games.py          # paired games -> data/processed/games.csv
uv run python scripts/03_fetch_prices.py --pilot 30
uv run python scripts/04_pilot_report.py         # go / no-go numbers
# fix PRICE_BASIS, STALENESS_LIMIT_S, EQUIVALENCE_MARGIN in src/pmk/config.py
uv run python scripts/03_fetch_prices.py         # full sample
uv run python scripts/05_analyze.py              # tables -> reports/tables, figures -> reports/figures
```

Every API response is cached under `data/raw/`, so reruns are fast and the
report can be reproduced from exactly the data that was downloaded. Delete
`data/raw/` to force a fresh download.

## Data sources

| Source | Used for | Endpoint |
| --- | --- | --- |
| Polymarket Gamma API | Market list, team tokens, tip-off time (`gameStartTime`), resolution | `https://gamma-api.polymarket.com/markets` |
| Polymarket CLOB | Price history per team token | `https://clob.polymarket.com/prices-history` |
| Kalshi Trade API v2 | `KXNBAGAME` markets, results, 1-minute candles (trade, YES bid/ask) | `https://external-api.kalshi.com/trade-api/v2/historical/...` |
| Polymarket-v1 (Hugging Face) | Pilot check of the Polymarket price definition only | `https://huggingface.co/datasets/TimeSeventeen/Polymarket-v1` |

Facts checked against the live APIs while building this:

- Kalshi's historical cutoff (`/historical/cutoff`) was 2026-09-16, so every
  2025–26 game is under `/historical/markets` and its candlesticks endpoint.
- Each Kalshi game is one event with two markets, one per team
  (`KXNBAGAME-26JUN13NYKSAS-SAS` pays YES if San Antonio wins). The event code
  is away team then home team.
- Polymarket NBA moneyline markets use slugs `nba-<away>-<home>-<date>`, with
  one CLOB token per team.

## Price definition (open item for the pilot)

The proposal targets the *last trade* before each cutoff on both platforms.
A first check suggests Polymarket's `/prices-history` is **not** a trade
series. For NYK at SAS (2026-06-13), 24 h before tip-off, it returned 0.355 at
every minute. Kalshi's book at the same time was 0.35 bid / 0.36 ask, with a
last trade of 0.36. A constant half-cent value matches a bid/ask midpoint.

`PRICE_BASIS` therefore defaults to `"mid"` (Polymarket series vs. Kalshi
bid/ask midpoint), with Kalshi last trade kept as a sensitivity check.
`04_pilot_report.py` reports the share of half-cent values, gaps to the
Kalshi mid and trade, and whether the two team tokens sum to 1. Confirm
against on-chain trades for a few pilot games before fixing the basis. If the
basis changes from the proposal, say so in the report's methods section.

## Pilot gates (decide before the full run)

1. Matching: share of games paired automatically. Review
   `data/processed/unmatched_*.csv`, and add any missing team aliases to
   `src/pmk/teams.py`.
2. Rules: read both rule texts for the pilot games and set `rules_verified`
   in `games.csv`. Postponement and cancellation keywords are pre-flagged.
3. Coverage and staleness at 24 h and 1 h per platform. These set
   `STALENESS_LIMIT_S`.
4. Price definition, as described above.
5. Precision: SD(D) and the number of games needed for candidate margins. The
   equivalence margin is justified in Brier units and fixed before the main
   run. `05_analyze.py` refuses to run the main analysis until it is set.

## Layout

```
src/pmk/
  config.py        all study settings (PILOT items marked)
  http.py          retries, rate limiting, JSON cache
  polymarket.py    Gamma market list, CLOB price history
  kalshi.py        historical markets and candlesticks
  teams.py         team codes and aliases
  matching.py      pairs games, orients to the home team, flags rules
  prices.py        prices at cutoffs, analysis table with exclusion reasons
  analysis/        accuracy, calibration, timing, bootstrap, plots
scripts/           00-05 pipeline steps
tests/             synthetic tests (no network)
data/              raw / interim / processed (git-ignored)
reports/           figures and tables for the write-up
```

## Team ownership

| Member | Area |
| --- | --- |
| [Member 1] | `polymarket.py`, price-definition check, calibration |
| [Member 2] | `kalshi.py`, `matching.py`, rule verification, cutoff comparison |
| [Member 3] | `analysis/accuracy.py`, bootstrap, equivalence, figures |
