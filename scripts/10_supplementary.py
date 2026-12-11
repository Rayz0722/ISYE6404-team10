"""Supplementary nonparametric analyses on the primary (24 h, mid vs mid) sample.

    uv run python scripts/10_supplementary.py
Needs data/processed/analysis_table.csv and prices.csv (step 03). The volume
analysis also needs data/interim/polymarket_v1_trades.parquet (step 06) and is
skipped if that file is missing.

Outputs
  reports/tables/supplementary.json        every number below
  reports/tables/descriptive.csv           price, spread, age and gap summaries
  reports/tables/mean_d_methods.csv        six ways to test E[D] = 0
  reports/tables/strata_month.csv, strata_strength.csv
  reports/tables/calibration_smooth.csv    kernel calibration curves with bands
  reports/figures/{price_density,d_qq,calibration_smooth,gap_by_month,gap_weekly_trend,gap_vs_volume}.{png,pdf}
"""
import json

import numpy as np
import pandas as pd
from scipy import stats

from pmk import config
from pmk.analysis import plots
from pmk.analysis import supplementary as sup
from pmk.analysis.accuracy import paired_diff

rng = np.random.default_rng(config.SEED + 10)   # own stream: main results stay untouched
B = config.BOOTSTRAP_B
T, F = config.TABLES, config.FIGURES
out = {}

table = pd.read_csv(config.PROCESSED / "analysis_table.csv")
prim = table[table.included & (table.cutoff_h == config.PRIMARY_CUTOFF_H)].copy()
prim["date"] = pd.to_datetime(prim.game_id.str[:10])
prim["d"] = paired_diff(prim.p_pm, prim.p_k, prim.y_home)
prim["gap"] = (prim.p_pm - prim.p_k).abs()
y = prim.y_home.to_numpy(float)
d = prim.d.to_numpy()

# --- 1. Descriptive summary ------------------------------------------------------
def describe(x):
    x = pd.Series(x).dropna()
    q = x.quantile([0.25, 0.5, 0.75])
    return {"n": len(x), "mean": x.mean(), "sd": x.std(), "min": x.min(),
            "q1": q[0.25], "median": q[0.5], "q3": q[0.75], "max": x.max()}

rows = []
for h in config.CUTOFFS_H:
    t = table[table.included & (table.cutoff_h == h)]
    for label, x in (("Polymarket price", t.p_pm), ("Kalshi price", t.p_k),
                     ("|Polymarket - Kalshi|", (t.p_pm - t.p_k).abs()),
                     ("Kalshi bid-ask spread", t.k_spread),
                     ("Polymarket price age (s)", t.age_pm_s), ("Kalshi price age (s)", t.age_k_s),
                     ("Brier, Polymarket", (t.p_pm - t.y_home) ** 2),
                     ("Brier, Kalshi", (t.p_k - t.y_home) ** 2)):
        rows.append({"cutoff_h": h, "variable": label, **describe(x)})
pd.DataFrame(rows).to_csv(T / "descriptive.csv", index=False)
out["sample"] = {"n": len(prim), "home_win_rate": float(y.mean()),
                 "first_game": str(prim.date.min().date()), "last_game": str(prim.date.max().date())}
plots.price_density(prim.p_pm.to_numpy(), prim.p_k.to_numpy(), F / "price_density")

# Is one platform's price systematically higher? (paired location tests on prices)
dp = (prim.p_k - prim.p_pm).to_numpy()
nzp = dp[np.abs(dp) > 1e-12]
out["price_offset"] = {
    "mean_k_minus_pm": float(dp.mean()), "median_k_minus_pm": float(np.median(dp)),
    "k_higher": int((nzp > 0).sum()), "pm_higher": int((nzp < 0).sum()), "equal": int(len(dp) - len(nzp)),
    "sign_p": float(stats.binomtest(int((nzp > 0).sum()), len(nzp), 0.5).pvalue),
    "wilcoxon_p": float(stats.wilcoxon(nzp).pvalue),
    "hodges_lehmann": sup.hodges_lehmann(dp),
}

# --- 2. Is D normal? ---------------------------------------------------------------
out["normality_d"] = sup.normality_checks(d)
plots.qq_normal(d, F / "d_qq")

# --- 3. Six ways to test E[D] = 0 ---------------------------------------------------
mi = sup.mean_inference(d, B, rng)
out["mean_d_methods"] = mi
pd.DataFrame([
    {"method": "Paired t (parametric benchmark)", "tests": "mean", "p": mi["t_test"]["p"],
     "ci_lo": mi["t_test"]["ci95"][0], "ci_hi": mi["t_test"]["ci95"][1]},
    {"method": "Bootstrap, percentile", "tests": "mean", "p": np.nan,
     "ci_lo": mi["bootstrap_percentile"]["ci95"][0], "ci_hi": mi["bootstrap_percentile"]["ci95"][1]},
    {"method": "Bootstrap, BCa", "tests": "mean", "p": np.nan,
     "ci_lo": mi["bootstrap_bca"]["ci95"][0], "ci_hi": mi["bootstrap_bca"]["ci95"][1]},
    {"method": "Sign-flip permutation", "tests": "mean", "p": mi["sign_flip_permutation"]["p"]},
    {"method": "Wilcoxon signed-rank", "tests": "pseudo-median", "p": mi["wilcoxon_signed_rank"]["p"]},
    {"method": "Sign test", "tests": "median", "p": mi["sign_test"]["p"]},
]).to_csv(T / "mean_d_methods.csv", index=False)

# Why the mean and the rank tests disagree: split D by who was favoured and who won.
# Same tie tolerance as the sign test, so these counts add up to its 467 / 463.
out["d_by_outcome"] = {
    ("home won" if w else "away won"): {
        "n": int(len(g)), "mean_d": float(g.d.mean()), "median_d": float(g.d.median()),
        "pm_better": int((g.d < -1e-12).sum()), "k_better": int((g.d > 1e-12).sum())}
    for w, g in prim.groupby(prim.y_home == 1)}

# --- 4. Rank correlations -------------------------------------------------------------
corr = {"pm_price_vs_k_price": sup.rank_correlations(prim.p_pm, prim.p_k),
        "gap_vs_k_spread": sup.rank_correlations(prim.gap, prim.k_spread),
        "gap_vs_favourite_strength": sup.rank_correlations(prim.gap, (prim.p_pm - 0.5).abs())}

trades_path = config.INTERIM / "polymarket_v1_trades.parquet"
if trades_path.exists():
    games = pd.read_csv(config.PROCESSED / "games.csv", usecols=["game_id", "pm_condition_id"])
    cut = pd.read_csv(config.PROCESSED / "prices.csv", usecols=["game_id", "cutoff_h", "cutoff_ts"])
    cut = cut[cut.cutoff_h == config.PRIMARY_CUTOFF_H].drop_duplicates("game_id")
    key = games.merge(cut, on="game_id").set_index("pm_condition_id")
    tr = pd.read_parquet(trades_path, columns=["condition_id", "block_timestamp", "usdc_amount"])
    tr = tr[tr.block_timestamp.to_numpy() < tr.condition_id.map(key.cutoff_ts).to_numpy()]
    vol = tr.groupby("condition_id").usdc_amount.agg(["sum", "size"])
    vol.index = vol.index.map(key.game_id)
    prim["volume_pre"] = prim.game_id.map(vol["sum"])
    prim["fills_pre"] = prim.game_id.map(vol["size"])
    del tr
    out["volume_pre_cutoff"] = {k: float(v) for k, v in describe(prim.volume_pre).items()}
    corr["gap_vs_pm_volume"] = sup.rank_correlations(prim.gap, prim.volume_pre)
    corr["abs_d_vs_pm_volume"] = sup.rank_correlations(prim.d.abs(), prim.volume_pre)
    corr["k_spread_vs_pm_volume"] = sup.rank_correlations(prim.k_spread, prim.volume_pre)
    v = prim.dropna(subset=["volume_pre"])
    plots.gap_vs_volume(v.volume_pre.to_numpy(), v.gap.to_numpy(), F / "gap_vs_volume")
    # Low- vs high-volume games: same accuracy gap?
    lo_v = v.volume_pre <= v.volume_pre.median()
    mw = stats.mannwhitneyu(v.gap[lo_v], v.gap[~lo_v])
    out["volume_split"] = {"median_volume": float(v.volume_pre.median()),
                           "mean_gap_low": float(v.gap[lo_v].mean()), "mean_gap_high": float(v.gap[~lo_v].mean()),
                           "mann_whitney_p_gap": float(mw.pvalue),
                           "mean_d_low": float(v.d[lo_v].mean()), "mean_d_high": float(v.d[~lo_v].mean()),
                           "mann_whitney_p_d": float(stats.mannwhitneyu(v.d[lo_v], v.d[~lo_v]).pvalue)}
else:
    print(f"skip volume analysis: {trades_path.name} missing (run step 06)")
out["rank_correlations"] = corr

# --- 5. Smoothed calibration curve ----------------------------------------------------
# Evaluate only where there is data: the central 95% of quoted prices. Outside
# it a kernel estimate rests on a handful of games and is biased at the boundary.
q_lo, q_hi = np.quantile(np.r_[prim.p_pm, prim.p_k], [0.025, 0.975])
grid = np.round(np.arange(np.ceil(q_lo * 100), np.floor(q_hi * 100) + 1) / 100, 2)
curves, cal_rows, out["calibration_smooth"] = {}, [], {}
for name, col in (("Polymarket", "p_pm"), ("Kalshi", "p_k")):
    p = prim[col].to_numpy(float)
    h, scores = sup.loo_bandwidth(p, y, np.arange(0.02, 0.2001, 0.01))
    fit, lo, hi = sup.nw_band(p, y, grid, h, 2000, rng)
    curves[name] = (grid, fit, lo, hi, p)
    outside = (grid < lo) | (grid > hi)
    out["calibration_smooth"][name] = {
        "grid": [float(grid[0]), float(grid[-1])], "bandwidth": h, "loo_mse": scores[h], "loo_mse_by_h": scores,
        "max_abs_deviation": float(np.abs(fit - grid).max()),
        "share_of_grid_where_diagonal_outside_band": float(outside.mean()),
        "grid_where_outside": [float(g) for g in grid[outside]]}
    cal_rows += [{"platform": name, "price": g, "fit": f_, "lo": l_, "hi": h_}
                 for g, f_, l_, h_ in zip(grid, fit, lo, hi)]
pd.DataFrame(cal_rows).to_csv(T / "calibration_smooth.csv", index=False)
plots.calibration_smooth(curves, F / "calibration_smooth")

# --- 6. Stratified comparisons ---------------------------------------------------------
def strata(by, order=None):
    rows = []
    for k, g in prim.groupby(by, observed=True, sort=order is None):
        rows.append({"group": str(k), "n": len(g), "home_win_rate": g.y_home.mean(),
                     "brier_pm": ((g.p_pm - g.y_home) ** 2).mean(), "brier_k": ((g.p_k - g.y_home) ** 2).mean(),
                     "mean_d": g.d.mean(), "median_gap": g.gap.median(), "mean_gap": g.gap.mean()})
    return pd.DataFrame(rows)

def kw(col, by):
    r = stats.kruskal(*[g[col].to_numpy() for _, g in prim.groupby(by, observed=True)])
    return {"H": float(r.statistic), "df": int(prim[by].nunique() - 1), "p": float(r.pvalue)}

prim["month"] = prim.date.dt.strftime("%Y-%m")
# Rounded so that a price such as 0.60 or 0.40 always lands in the same group
# (|0.6 - 0.5| is 0.0999... in floating point, |0.4 - 0.5| is 0.1000...).
prim["strength"] = pd.cut((prim.p_pm - 0.5).abs().round(9), [-0.001, 0.1, 0.2, 0.3, 0.5],
                          labels=["toss-up (<10)", "lean (10-20)", "clear (20-30)", "heavy (>30)"])
strata("month").to_csv(T / "strata_month.csv", index=False)
strata("strength").to_csv(T / "strata_strength.csv", index=False)
out["kruskal_wallis"] = {"d_by_month": kw("d", "month"), "gap_by_month": kw("gap", "month"),
                         "d_by_strength": kw("d", "strength"), "gap_by_strength": kw("gap", "strength")}

# Pairwise follow-up for the gap by month (Mann-Whitney, Holm-adjusted).
months = sorted(prim.month.unique())
pairs = [(a, b) for i, a in enumerate(months) for b in months[i + 1:]]
raw = np.array([stats.mannwhitneyu(prim.gap[prim.month == a], prim.gap[prim.month == b]).pvalue for a, b in pairs])
order = np.argsort(raw)
adj = np.empty(len(raw))
adj[order] = np.minimum(1, np.maximum.accumulate(raw[order] * (len(raw) - np.arange(len(raw)))))
out["gap_by_month_pairwise_holm"] = {f"{a} vs {b}": float(p) for (a, b), p in zip(pairs, adj)}
label = {m: pd.Timestamp(m + "-01").strftime("%b") for m in months}
plots.gap_by_group({label[m]: prim.gap[prim.month == m].to_numpy() for m in months}, F / "gap_by_month", "Month")

# Favourite-longshot bias: is the favourite's price too low or too high?
fav_p = np.where(prim.p_pm >= 0.5, prim.p_pm, 1 - prim.p_pm)
fav_won = np.where(prim.p_pm >= 0.5, y, 1 - y)
fav_k = np.where(prim.p_pm >= 0.5, prim.p_k, 1 - prim.p_k)
res_pm, res_k = fav_won - fav_p, fav_won - fav_k
i = rng.integers(0, len(prim), (B, len(prim)))
out["favourite_bias"] = {
    "favourite_win_rate": float(fav_won.mean()),
    "mean_favourite_price_pm": float(fav_p.mean()), "mean_favourite_price_k": float(fav_k.mean()),
    "residual_pm": float(res_pm.mean()), "residual_pm_ci95": [float(q) for q in np.quantile(res_pm[i].mean(1), [0.025, 0.975])],
    "residual_k": float(res_k.mean()), "residual_k_ci95": [float(q) for q in np.quantile(res_k[i].mean(1), [0.025, 0.975])]}

# --- 7. Trend over the season -----------------------------------------------------------
prim["week"] = (prim.date - prim.date.min()).dt.days // 7 + 1
wk = prim.groupby("week").agg(n=("gap", "size"), gap=("gap", "mean"), d=("d", "mean"),
                              spread=("k_spread", "mean")).reset_index()
wk = wk[wk.n >= 10]     # drop thin weeks (All-Star break, season edges)
out["weekly_trend"] = {"weeks": int(len(wk)),
                       "gap": sup.monotone_trend(wk.week, wk.gap), "d": sup.monotone_trend(wk.week, wk.d),
                       "k_spread": sup.monotone_trend(wk.week, wk.spread)}
wk.to_csv(T / "weekly.csv", index=False)
g = out["weekly_trend"]["gap"]
plots.weekly_trend(wk.week.to_numpy(float), wk.gap.to_numpy(), g["theil_sen_slope"], g["intercept"], F / "gap_weekly_trend")

# --- 8. Who picks the winner more often? -------------------------------------------------
out["mcnemar"] = sup.mcnemar_picks(prim.p_pm, prim.p_k, y)   # a = Polymarket, b = Kalshi

(T / "supplementary.json").write_text(json.dumps(out, indent=2, default=float))
print(json.dumps({k: v for k, v in out.items() if k != "calibration_smooth"}, indent=1, default=float))
for name, c in out["calibration_smooth"].items():
    print(name, {k: v for k, v in c.items() if k != "loo_mse_by_h"})
