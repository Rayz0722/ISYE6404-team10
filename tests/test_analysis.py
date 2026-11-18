import numpy as np
import pandas as pd

from pmk.analysis.accuracy import analyze_accuracy, classify_equivalence, paired_diff, sign_test
from pmk.analysis.calibration import calibration_test, grouped_residual_stat, reliability_table
from pmk.analysis.timing import analyze_timing, both_cutoffs

EDGES = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)


def test_paired_diff_decomposition():
    rng = np.random.default_rng(0)
    p1, p2 = rng.random(200), rng.random(200)
    y = (rng.random(200) < 0.5).astype(float)
    d = paired_diff(p1, p2, y)
    assert np.allclose(d, 2 * (p1 - p2) * ((p1 + p2) / 2 - y))


def test_sign_test_counts_ties():
    s = sign_test(np.array([-1.0, -1.0, 1.0, 0.0, 0.0]))
    assert (s.n_pm_better, s.n_k_better, s.n_ties) == (2, 1, 2)
    assert s.tie_share == 0.4


def test_equivalence_four_way():
    assert classify_equivalence(0.001, 0.002, 0.0012, 0.0018, 0.005) == "detectable but negligible"
    assert classify_equivalence(0.01, 0.02, 0.011, 0.019, 0.005) == "difference"
    assert classify_equivalence(-0.001, 0.001, -0.0008, 0.0008, 0.005) == "equivalent"
    assert classify_equivalence(-0.01, 0.01, -0.008, 0.008, 0.005) == "inconclusive"


def test_identical_forecasts_give_zero_difference():
    rng = np.random.default_rng(1)
    p = rng.random(300)
    y = (rng.random(300) < p).astype(float)
    r = analyze_accuracy(p, p, y, B=500, rng=rng, margin=0.005)
    assert r.mean_d == 0 and r.sign["n_ties"] == 300 and r.verdict == "equivalent"


def test_better_forecaster_detected():
    rng = np.random.default_rng(2)
    truth = rng.random(2000)
    y = (rng.random(2000) < truth).astype(float)
    noisy = np.clip(truth + rng.normal(0, 0.15, 2000), 0.01, 0.99)
    r = analyze_accuracy(truth, noisy, y, B=1000, rng=rng, margin=None)
    assert r.ci95[1] < 0  # Polymarket (= truth) has lower Brier score


def test_calibration_null_not_rejected_when_calibrated():
    rng = np.random.default_rng(3)
    p = rng.uniform(0.05, 0.95, 600)
    y = (rng.random(600) < p).astype(float)
    assert calibration_test(p, y, EDGES, sims=2000, rng=rng)["p_value"] > 0.01


def test_grouped_stat_catches_flat_forecast_miscalibration():
    # every p = 0.5 but 90% YES: pooled Brier is blind to this, grouped stat is not
    rng = np.random.default_rng(4)
    p = np.full(200, 0.5)
    y = (rng.random(200) < 0.9).astype(float)
    assert grouped_residual_stat(p, y, EDGES) > 50
    assert calibration_test(p, y, EDGES, sims=2000, rng=rng)["p_value"] < 0.001


def test_reliability_table_columns():
    p = np.array([0.1, 0.15, 0.5, 0.55, 0.9])
    y = np.array([0, 0, 1, 0, 1.0])
    t = reliability_table(p, y, EDGES)
    assert set(t.columns) >= {"n", "mean_p", "obs_freq", "ci_lo", "ci_hi"}
    assert t["n"].sum() == 5


def test_timing_uses_common_games():
    rows = []
    for gid, y in (("g1", 1), ("g2", 0), ("g3", 1)):
        for h, p in ((24, 0.6), (1, 0.7)):
            rows.append({"game_id": gid, "cutoff_h": h, "p_pm": p, "p_k": p - 0.05,
                         "y_home": y, "included": not (gid == "g3" and h == 1)})
    w = both_cutoffs(pd.DataFrame(rows))
    assert list(w.index) == ["g1", "g2"]
    out = analyze_timing(w, B=200, rng=np.random.default_rng(5))
    assert out["n"] == 2
