"""Polymarket on-chain trades from the public Polymarket-v1 archive (Hugging Face).

Used to check what Polymarket's CLOB /prices-history actually reports: the
archive's `daily_aligned/` layer is the cleaned on-chain fill tape (relayer
records removed), one Parquet file per day, ~11 GB for the 2025-26 season.

Checked 2026-11-18 on daily_aligned/2025_11_10.parquet: NBA moneyline fills
carry `market_slug` = our `pm_slug`, and `condition_id` / `asset_id` equal the
Gamma `conditionId` / `clobTokenIds`, so filtering on condition_id is exact.

Each day file is downloaded, filtered to the study's markets, and deleted, so
only the small filtered table stays on disk.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from . import config
from .http import session

HF_BASE = "https://huggingface.co/datasets/TimeSeventeen/Polymarket-v1/resolve/main"
LAYER = "daily_aligned"
KEEP_COLS = ["asset_id", "block_timestamp", "price", "usdc_amount", "taker_direction",
             "condition_id", "outcome_seq", "outcome_label", "market_slug"]
PARTS = config.RAW / "polymarket_v1" / "parts"   # one filtered file per day


def day_files(start: str, end: str) -> list[str]:
    """File names (YYYY_MM_DD.parquet) for every day in [start, end]."""
    return [d.strftime("%Y_%m_%d") + ".parquet" for d in pd.date_range(start, end, freq="D")]


def _download(name: str, dest: Path) -> bool:
    """Stream one day file to disk. Returns False if the archive has no such day."""
    url = f"{HF_BASE}/{LAYER}/{name}"
    with session().get(url, stream=True, timeout=120) as r:
        if r.status_code == 404:
            return False
        r.raise_for_status()
        tmp = dest.with_suffix(".part")
        with open(tmp, "wb") as fh:
            for chunk in r.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
        tmp.rename(dest)
    return True


def fetch_day(name: str, condition_ids: set[str]) -> tuple[str, int]:
    """Download one day, keep only fills on `condition_ids`, delete the full file."""
    out = PARTS / name
    if out.exists():
        return name, pq.read_metadata(out).num_rows
    PARTS.mkdir(parents=True, exist_ok=True)
    full = PARTS.parent / f"full_{name}"
    if not full.exists() and not _download(name, full):
        return name, -1
    table = pq.read_table(full, columns=KEEP_COLS)
    mask = pc.is_in(table["condition_id"], value_set=pa.array(sorted(condition_ids), type=pa.string()))
    kept = table.filter(mask)
    pq.write_table(kept, out)
    full.unlink()
    return name, kept.num_rows


def last_trades_at(trades: pd.DataFrame, games: pd.DataFrame,
                   cutoffs=config.CUTOFFS_H) -> pd.DataFrame:
    """Polymarket last on-chain trade at each cutoff, as P(home team wins).

    A fill on the away token at price q is read as 1 - q on the home axis. One
    taker order can fill against several resting orders in the same block, so
    the "last trade" is the size-weighted price of all fills in the last block
    second at or before the cutoff. Rows match prices.collect_prices (platform
    "polymarket", basis "trade").
    """
    g = games.dropna(subset=["game_start_utc"]).copy()
    g["tip"] = (pd.to_datetime(g.game_start_utc, utc=True)
                - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(seconds=1)
    g["pm_token_home"] = g.pm_token_home.astype(str)
    g["pm_token_away"] = g.pm_token_away.astype(str)
    t = trades.merge(g[["game_id", "pm_condition_id", "pm_token_home", "pm_token_away", "tip"]],
                     left_on="condition_id", right_on="pm_condition_id")
    t = t[(t.asset_id == t.pm_token_home) | (t.asset_id == t.pm_token_away)].copy()
    t["p_home"] = t.price.where(t.asset_id == t.pm_token_home, 1 - t.price)
    t["w"] = t.usdc_amount.clip(lower=1e-9)

    rows = []
    for h in cutoffs:
        cut = t.tip - h * 3600
        before = t[t.block_timestamp <= cut].assign(cutoff_ts=cut)
        last_ts = before.groupby("game_id").block_timestamp.transform("max")
        last = before[before.block_timestamp == last_ts]
        agg = (last.assign(wp=last.p_home * last.w)
               .groupby("game_id")
               .agg(wp=("wp", "sum"), w=("w", "sum"), obs_ts=("block_timestamp", "max"),
                    cutoff_ts=("cutoff_ts", "first"), n_fills=("p_home", "size")))
        agg["price"] = agg.wp / agg.w
        agg["cutoff_h"] = h
        rows.append(agg.reset_index()[["game_id", "cutoff_h", "cutoff_ts", "price", "obs_ts", "n_fills"]])
    out = pd.concat(rows, ignore_index=True)
    # games with no fill before a cutoff still get a row, with no price
    grid = g[["game_id", "tip"]].merge(pd.DataFrame({"cutoff_h": list(cutoffs)}), how="cross")
    grid["cutoff_ts"] = grid.tip - grid.cutoff_h * 3600
    out = grid.drop(columns="tip").merge(out.drop(columns="cutoff_ts"), on=["game_id", "cutoff_h"], how="left")
    out["platform"], out["basis"] = "polymarket", "trade"
    out["age_s"] = out.cutoff_ts - out.obs_ts
    return out


def fetch_trades(condition_ids: set[str], start: str, end: str, workers: int = 4,
                 log=print) -> pd.DataFrame:
    """Filtered on-chain fills for the given markets over [start, end]."""
    names = day_files(start, end)
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fetch_day, n, condition_ids): n for n in names}
        for f in as_completed(futs):
            name, n = f.result()
            done += 1
            log(f"[{done}/{len(names)}] {name}: {'missing' if n < 0 else f'{n} fills kept'}")
    parts = [PARTS / n for n in names if (PARTS / n).exists()]
    df = pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True)
    return df.drop_duplicates().sort_values(["condition_id", "block_timestamp"]).reset_index(drop=True)
