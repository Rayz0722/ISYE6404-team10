# Polymarket vs. Kalshi: A Paired Comparison of Forecast Accuracy and Calibration

ISyE 6404 term project (Team 10). This project matches NBA 2025–26
regular-season game-winner markets on Polymarket and Kalshi. YES always means
the home team wins. Prices are taken 24 h before tip-off (primary) and 1 h
before tip-off.

| Question | Analysis | Module |
| --- | --- | --- |
| Which platform has the lower mean Brier score 24 h before tip-off? (primary) | Mean paired Brier difference, game-level bootstrap CI, sign test with ties, pre-set equivalence margin (TOST via 90% CI) | `pmk.analysis.accuracy` |
| Are quoted probabilities calibrated? | Reliability diagrams; grouped residual statistic with Bernoulli-simulated null; paired bootstrap of the reliability term | `pmk.analysis.calibration` |
| Does accuracy, and the platform gap, change from 24 h to 1 h? | Within-game changes, paired bootstrap | `pmk.analysis.timing` |

---

## Quick start

If you only want to reproduce the results, the repository already contains
every cached API response and every intermediate CSV. Only the on-chain
trades (step 06) need downloading; everything else runs in about a minute:

```bash
git clone https://github.com/Rayz0722/ISYE6404-team10.git
cd ISYE6404-team10
uv sync
uv run pytest
uv run python scripts/06_fetch_onchain_trades.py   # only file not in git (~11 GB streamed, ~110 MB kept)
uv run python scripts/05_analyze.py
uv run python scripts/08_onchain_check.py
uv run python scripts/05_analyze.py --table data/processed/analysis_table_sens_ktrade.csv --tag _sens_ktrade
uv run python scripts/05_analyze.py --table data/processed/analysis_table_sens_trade.csv --tag _sens_trade
uv run python scripts/05_analyze.py --table data/processed/analysis_table_sens_pmtrade.csv --tag _sens_pmtrade
uv run python scripts/09_sensitivity_summary.py
uv run python scripts/10_supplementary.py
uv run python scripts/11_fetch_extra_cutoffs.py
uv run python scripts/12_lead_time.py
```

Results go to `reports/tables/` and `reports/figures/`. Section 3 explains
each step.

---

## 1. Install the environment

### 1.1 With uv (recommended)

[uv](https://docs.astral.sh/uv/) installs the right Python version and the
locked dependencies (`uv.lock`) in one step.

Install uv once:

macOS / Linux:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

macOS with Homebrew:

```bash
brew install uv
```

Windows (PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Then, in the project folder:

```bash
uv sync
```

This creates `.venv/` and installs the project package `pmk` plus its
dependencies: requests, pandas, numpy, scipy, matplotlib, pyarrow and pytest.

Run any script with `uv run python scripts/<name>.py`. You don't need to
activate the environment first.

### 1.2 Without uv

You need Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e . pytest
```

Then drop the `uv run` prefix from every command in this README, for example
`python scripts/05_analyze.py`. These installs are not pinned to `uv.lock`,
so package versions may differ slightly.

### 1.3 Check the install

```bash
uv run pytest
```

This should report 18 tests passing. The tests use synthetic data and need
no network.

Optionally, check that this machine can reach the live APIs. This makes a
few real requests and needs network access:

```bash
uv run python scripts/00_check_apis.py
```

**No API keys are needed.** Every data source is public and read-only.

---

## 2. Data: what is in git and what you must download

| Location | Contents | In git? | Size |
| --- | --- | --- | --- |
| `data/raw/gamma-api/`, `clob/`, `external-api/` | Cached Polymarket and Kalshi API responses (JSON) | yes | ~250 MB |
| `data/raw/site/` | Cached ESPN scoreboard responses | yes | ~19 MB |
| `data/interim/*.csv` | Market lists, ESPN results | yes | small |
| `data/processed/*.csv` | Matched games, prices, analysis tables | yes | ~5 MB |
| `data/interim/polymarket_v1_trades.parquet` | Polymarket on-chain fills for our 1231 markets | **no** (over GitHub's 100 MB limit) | ~110 MB |
| `data/raw/polymarket_v1/parts/` | Per-day filtered fills, used to resume step 06 | **no** | ~120 MB |

`src/pmk/http.py` caches every API response under `data/raw/`, keyed by
URL and parameters. When a cached file exists, no request is sent. As a
result:

- A fresh clone can run steps 01–05 and 07 entirely from the cache.
- Step 00, and the one `historical/cutoff` call in step 01, always go to
  the network.
- To force a fresh download, delete the matching folder under `data/raw/`.
  The live APIs may have changed since the data was cached (2026-11-16 for
  the main markets and prices, 2026-11-18 for ESPN scores, 2026-12-07/08 for
  the 12 h, 6 h and 2 h cutoffs).

Step 06 is the only download you must run yourself. It streams about
11 GB from Hugging Face but keeps only about 110 MB (see 06 below).

---

## 3. Running the pipeline, step by step

Run the scripts in numeric order. Each one reads the files the previous
steps wrote, so you can rerun any single step once its inputs exist. All
paths are relative to the project folder.

### 00 — Check API access (optional)

```bash
uv run python scripts/00_check_apis.py
```

- **Does:** fetches one known game (NYK at SAS, 2026-06-13) from all three
  APIs and prints the price each one returns.
- **Network:** yes. **Writes:** nothing important.

### 01 — Download market lists

```bash
uv run python scripts/01_fetch_markets.py
```

- **Does:** lists every closed NBA moneyline market on Polymarket (Gamma API)
  and every `KXNBAGAME` market on Kalshi (`/historical/markets`) within
  `SEASON_START`..`SEASON_END` in `config.py`.
- **Writes:** `data/interim/polymarket_markets.csv`,
  `data/interim/kalshi_markets.csv`.
- **Time:** a few seconds from cache; a few minutes from scratch.

### 02 — Match games across platforms

```bash
uv run python scripts/02_match_games.py
```

- **Does:** pairs markets on (US game date, away team, home team), orients
  both to "home team wins", and flags rule keywords.
- **Writes:** `data/processed/games.csv`; `unmatched_polymarket.csv` and
  `unmatched_kalshi.csv` for manual review.
- **Fixing unmatched teams:** if a team code isn't recognised, add an alias
  to `src/pmk/teams.py` and rerun this step.
- **⚠️ Rerunning this step overwrites `games.csv`,** including any
  `rules_verified` values you set by hand. Back them up first.

### 03 — Prices at the cutoffs

The pilot run comes first. It samples 30 games at random with a fixed seed:

```bash
uv run python scripts/03_fetch_prices.py --pilot 30
```

Then the full sample:

```bash
uv run python scripts/03_fetch_prices.py
```

- **Does:** for each game and cutoff (24 h, 1 h), records:
  - the latest Polymarket CLOB `/prices-history` value;
  - the latest Kalshi 1-minute candle mid and last trade;
  - how old each value is.

  It then builds the analysis table, which marks each row included or
  excluded and gives the reason.
- **Writes:**
  - pilot run: `games_pilot.csv`, `prices_pilot.csv`, `analysis_table_pilot.csv`
  - full run: `prices.csv`, `analysis_table.csv`

  All are in `data/processed/`.
- **Time:** under a minute from cache. From scratch it makes about 7,400
  requests (rate-limited to about 6 per second), so 20–40 minutes.

### 04 — Pilot report

```bash
uv run python scripts/04_pilot_report.py
```

- **Does:** prints the numbers needed for the go / no-go decisions: match
  rate, coverage, staleness, price-definition checks, and SD(D) with the
  games needed for each candidate margin.
- **Reads:** the `*_pilot.csv` files from step 03. **Writes:** nothing; it
  only prints.
- These decisions are already fixed in `src/pmk/config.py`, dated
  2026-11-16: `PRICE_BASIS`, `STALENESS_LIMIT_S` and `EQUIVALENCE_MARGIN`.
  Don't change them after seeing the main results.

### 05 — Main analysis

```bash
uv run python scripts/05_analyze.py
```

- **Does:** runs the accuracy, calibration and timing analyses on
  `analysis_table.csv` (10,000 bootstrap draws, seed 6404) and draws the
  figures.
- **Writes:** `reports/tables/results.json`, `reliability_*.csv`, and
  `reports/figures/{reliability,paired_diff_hist,price_scatter}.{png,pdf}`.
- **Options:**
  - `--pilot` runs on the pilot table and adds a `_pilot` suffix to every
    output file.
  - `--table <csv> --tag <suffix>` runs on any other analysis table (used for
    the sensitivity runs). `--tag` is required with `--table` so the main
    results are never overwritten.
- The main run refuses to start if `EQUIVALENCE_MARGIN` is unset.

### 06 — Polymarket on-chain trades (the one large download)

```bash
uv run python scripts/06_fetch_onchain_trades.py
```

- **Does:** downloads the `daily_aligned/` layer of the
  [Polymarket-v1](https://huggingface.co/datasets/TimeSeventeen/Polymarket-v1)
  archive. This is the cleaned on-chain fill tape, one Parquet file per day.
  It covers 2025-10-19 to 2026-04-14 (178 files, ~11 GB). Each day file is
  filtered to our 1231 markets by `condition_id` and then deleted, using
  4 downloads in parallel.
- **Writes:** `data/interim/polymarket_v1_trades.parquet` (~9.5 M fills,
  ~110 MB) and `data/raw/polymarket_v1/parts/` (per-day filtered files).
- **Disk:** under ~1 GB at peak. **Time:** depends on bandwidth; about
  10 minutes on a fast connection, an hour or more on a slow one.
- **Interrupted?** Run it again. Days already in `parts/` are skipped. If a
  half-written `full_*.part` file is left in `data/raw/polymarket_v1/`,
  delete it.
- Once the parquet exists, you can delete `parts/` to free about 120 MB.
  Step 06 will then re-download everything if you run it again.

### 07 — Independent game results

```bash
uv run python scripts/07_fetch_results.py
```

- **Does:** fetches final scores from ESPN's public scoreboard API, one
  request per date. It then checks each game's Polymarket and Kalshi
  settlement against that score. A game postponed on its scheduled date is
  matched to the make-up game between the same teams within 90 days.
- **Why ESPN:** the proposal named official NBA records, but stats.nba.com
  and cdn.nba.com refuse scripted requests.
- **Writes:** `data/interim/espn_results.csv`,
  `data/processed/results_check.csv`.
- **Time:** seconds from cache; about a minute from scratch.

### 08 — On-chain price check and sensitivity tables

```bash
uv run python scripts/08_onchain_check.py
```

- **Needs:** the parquet from step 06 and `prices.csv` from step 03.
- **Does:**
  1. Finds Polymarket's last on-chain trade at each cutoff and expresses it
     as P(home wins). A fill on the away token at price q counts as 1 − q.
     Fills in the same block second are size-weighted.
  2. Compares that trade with the CLOB value and with Kalshi's mid and last
     trade.
  3. Builds three alternative analysis tables:

| Tag | Polymarket price | Kalshi price |
| --- | --- | --- |
| `_sens_ktrade` | CLOB series (mid) | last trade |
| `_sens_trade` | on-chain last trade | last trade (the proposal's original basis) |
| `_sens_pmtrade` | on-chain last trade | mid |

- **Writes:**
  - `data/processed/prices_onchain.csv`
  - `data/processed/analysis_table_sens_*.csv`
  - `reports/tables/onchain_check.csv`, `onchain_check_summary.json`
  - `reports/figures/onchain_gap_hist.{png,pdf}`

### Sensitivity runs (step 05 on each table from 08)

```bash
uv run python scripts/05_analyze.py --table data/processed/analysis_table_sens_ktrade.csv --tag _sens_ktrade
```

```bash
uv run python scripts/05_analyze.py --table data/processed/analysis_table_sens_trade.csv --tag _sens_trade
```

```bash
uv run python scripts/05_analyze.py --table data/processed/analysis_table_sens_pmtrade.csv --tag _sens_pmtrade
```

- **Writes:** `reports/tables/results_sens_*.json`, the matching
  `reliability_*_sens_*.csv`, and figures with the same suffix.

### 09 — Sensitivity summary

```bash
uv run python scripts/09_sensitivity_summary.py
```

- **Does:** puts the main run and the three sensitivity runs side by side.
  The table includes how often Kalshi beats Polymarket when the home team
  won and when it lost. This shows whether a significant sign test reflects
  better accuracy or just a systematic price offset.
- **Writes:** `reports/tables/sensitivity_summary.csv`.

### 10 — Supplementary nonparametric analyses

```bash
uv run python scripts/10_supplementary.py
```

- **Needs:** `analysis_table.csv` and `prices.csv` from step 03. The volume
  analysis also needs the parquet from step 06 and is skipped without it.
- **Does:** on the primary sample (24 h, mid vs mid):
  1. descriptive summaries and price densities;
  2. normality checks on D (Shapiro–Wilk, Anderson–Darling, Q–Q plot);
  3. six ways to test E[D] = 0: paired t, percentile and BCa bootstrap,
     sign-flip permutation, Wilcoxon signed-rank, sign test;
  4. Spearman and Kendall correlations (prices, price gap, volume);
  5. a kernel (Nadaraya–Watson) calibration curve with a bootstrap band,
     bandwidth chosen by leave-one-out cross-validation;
  6. Kruskal–Wallis by month and by favourite strength, with Holm-adjusted
     pairwise Mann–Whitney tests;
  7. Theil–Sen slope and Mann–Kendall test on weekly means;
  8. exact McNemar test on which platform picks the winner.
- **Writes:** `reports/tables/supplementary.json`, `descriptive.csv`,
  `mean_d_methods.csv`, `strata_*.csv`, `weekly.csv`,
  `calibration_smooth.csv`, and six figures in `reports/figures/`.
- It uses its own random stream (`SEED + 10`), so the main results in
  `results.json` do not change. **Time:** about a minute.

### 11 — Prices at exploratory cutoffs

```bash
uv run python scripts/11_fetch_extra_cutoffs.py
```

- **Does:** records prices 12 h, 6 h and 2 h before tip-off, with a 10-minute
  staleness limit (`EXPLORATORY_*` in `config.py`). The 2 h values are read
  from the window step 03 cached for the 1 h cutoff, so they need no requests.
- **Writes:** `data/processed/prices_extra.csv` and
  `analysis_table_lead.csv` (all five cutoffs: 24, 12, 6, 2, 1 h).
- **Time:** seconds from cache; about 7,400 requests (roughly an hour) from
  scratch.
- These cutoffs were added on 2026-12-08, **after** the main results were
  seen. Treat everything built on them as exploratory.

### 12 — Lead-time analysis (exploratory)

```bash
uv run python scripts/12_lead_time.py
```

- **Does:** on the games included at all five cutoffs, computes mean Brier
  score, mean D, the price gap and the Kalshi spread per cutoff with
  bootstrap CIs, then Friedman tests and Page's trend test across cutoffs
  (games as blocks) and the change at each step.
- **Writes:** `reports/tables/lead_time.csv`, `lead_time.json`,
  `reports/figures/lead_time.{png,pdf}`.

---

## 4. Where the results are

| What | File |
| --- | --- |
| Main results (accuracy, calibration, timing) | `reports/tables/results.json` |
| Reliability tables | `reports/tables/reliability_{polymarket,kalshi}.csv` |
| Sensitivity runs | `reports/tables/results_sens_*.json`, `sensitivity_summary.csv` |
| Lead-time curve (exploratory) | `reports/tables/lead_time.csv`, `lead_time.json` |
| Supplementary analyses | `reports/tables/supplementary.json` and the tables listed under step 10 |
| CLOB vs on-chain trades | `reports/tables/onchain_check_summary.json`, `onchain_check.csv` |
| Settlement check vs ESPN | `data/processed/results_check.csv` |
| Figures (PNG + PDF) | `reports/figures/` |
| Excluded rows and reasons | `data/processed/analysis_table.csv` (`included`, `exclude_reason`) |

## 5. Study settings

All settings are in `src/pmk/config.py`. Items marked `PILOT` were fixed on
2026-11-16 after the 30-game pilot, before the main run. Each has its
justification in a comment:

| Setting | Value |
| --- | --- |
| Season window | 2025-10-21 to 2026-04-12, regular season only |
| Cutoffs | 24 h (primary) and 1 h before Polymarket `gameStartTime` |
| Exploratory cutoffs | 12 h, 6 h, 2 h; 10-minute staleness limit (added after the main results) |
| `PRICE_BASIS` | `"mid"` |
| `STALENESS_LIMIT_S` | 1 h at the 24 h cutoff, 10 min at the 1 h cutoff |
| `EQUIVALENCE_MARGIN` | 0.005 Brier units |
| Bootstrap | B = 10,000, seed 6404 |
| Calibration | groups 0 / .2 / .4 / .6 / .8 / 1, 10,000 simulations |

## 6. Data sources

| Source | Used for | Endpoint |
| --- | --- | --- |
| Polymarket Gamma API | Market list, team tokens, tip-off time (`gameStartTime`), resolution | `https://gamma-api.polymarket.com/markets` |
| Polymarket CLOB | Price history per team token | `https://clob.polymarket.com/prices-history` |
| Kalshi Trade API v2 | `KXNBAGAME` markets, results, 1-minute candles (trade, YES bid/ask) | `https://external-api.kalshi.com/trade-api/v2/historical/...` |
| Polymarket-v1 (Hugging Face) | On-chain fills, to check the Polymarket price definition and for the trade-basis sensitivity runs | `https://huggingface.co/datasets/TimeSeventeen/Polymarket-v1` |
| ESPN scoreboard API | Independent final scores to check both settlements | `https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard` |

Facts checked against the live APIs while building this:

- Kalshi's historical cutoff (`/historical/cutoff`) was 2026-09-16, so every
  2025–26 game is under `/historical/markets` and its candlesticks endpoint.
- Each Kalshi game is one event with two markets, one per team
  (`KXNBAGAME-26JUN13NYKSAS-SAS` pays YES if San Antonio wins). The event code
  is away team then home team.
- Polymarket NBA moneyline markets use slugs `nba-<away>-<home>-<date>`, with
  one CLOB token per team. In Polymarket-v1, `market_slug`, `condition_id`
  and `asset_id` match the Gamma slug, `conditionId` and `clobTokenIds`.

## 7. Price definition

The proposal targeted the *last trade* before each cutoff on both platforms.
Polymarket's `/prices-history` turned out to be a bid/ask **midpoint**
series, not a trade series:

- In the pilot, 78% of its values sat on a half-cent, and p(home) + p(away)
  was exactly 1.
- Against on-chain trades (step 08), the CLOB value differs from the last
  fill by a median of exactly 0.005, in both directions. Fills land on the
  bid or the ask; the CLOB value sits halfway between them.

The primary analysis therefore compares midpoints on both platforms. The
proposal's trade-vs-trade comparison is kept as a sensitivity run
(`_sens_trade`). The report's methods section must state this change.

## 8. Layout

```
src/pmk/
  config.py        all study settings (PILOT items marked)
  http.py          retries, rate limiting, JSON cache under data/raw/
  polymarket.py    Gamma market list, CLOB price history
  kalshi.py        historical markets and candlesticks
  teams.py         team codes and aliases
  matching.py      pairs games, orients to the home team, flags rules
  prices.py        prices at cutoffs, analysis table with exclusion reasons
  onchain.py       Polymarket-v1 download/filter, last on-chain trade at cutoffs
  results.py       ESPN final scores, settlement check
  analysis/        accuracy, calibration, timing, supplementary, bootstrap, plots
scripts/           00-12 pipeline steps (section 3)
tests/             synthetic tests (no network)
data/              raw (API cache) / interim / processed
reports/           tables and figures for the write-up
```

## 9. Troubleshooting

- **HTTP 429 or 5xx errors:** requests already retry with backoff (5
  attempts). Rerun the script; cached responses are reused.
- **Step 06 stops partway:** rerun it; finished days are skipped.
- **`ModuleNotFoundError: pmk`:** run through `uv run`, or install with
  `pip install -e .` in the activated environment.
- **Parquet read error:** `pyarrow` is missing. Run `uv sync` again.
- **Results differ from the committed `reports/tables/`:** check whether you deleted
  `data/raw/` and re-downloaded. Live APIs can differ from the cached copy.

## 10. Team ownership

| Member | Area |
| --- | --- |
| Ruiyang Zhou | Polymarket data (`polymarket.py`, `onchain.py`), on-chain price validation, calibration |
| Haowen Jiang | Kalshi data (`kalshi.py`), event matching (`matching.py`), settlement-rule checks, cutoff comparisons |
| Jiaqi Wu | Paired accuracy analysis (`analysis/accuracy.py`), bootstrap inference, equivalence, figures |
