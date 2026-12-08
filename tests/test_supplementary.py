import numpy as np

from pmk.analysis import supplementary as sup


def test_sign_flip_detects_shift_and_respects_null():
    rng = np.random.default_rng(1)
    x = rng.normal(0, 1, 150)
    d0 = np.r_[x, -x]                      # mean exactly 0
    assert sup.sign_flip_test(d0, 2000, rng) > 0.9
    assert sup.sign_flip_test(d0 + 0.5, 2000, rng) < 0.01


def test_hodges_lehmann_symmetric_sample():
    assert sup.hodges_lehmann(np.array([-2.0, -1.0, 0.0, 1.0, 2.0]) + 3) == 3.0


def test_nw_curve_recovers_calibrated_prices():
    rng = np.random.default_rng(2)
    p = rng.uniform(0.1, 0.9, 20000)
    y = (rng.random(len(p)) < p).astype(float)
    grid = np.linspace(0.3, 0.7, 5)
    assert np.abs(sup.nw_curve(p, y, grid, 0.05) - grid).max() < 0.03


def test_mcnemar_counts_discordant_pairs():
    #            both right, only a, only b, no pick
    a = np.array([0.7, 0.6, 0.4, 0.5])
    b = np.array([0.8, 0.4, 0.6, 0.6])
    y = np.array([1.0, 1.0, 1.0, 1.0])
    r = sup.mcnemar_picks(a, b, y)
    assert (r["n"], r["dropped_no_pick"], r["both_right"], r["only_a_right"], r["only_b_right"]) == (3, 1, 1, 1, 1)


def test_monotone_trend_slope():
    t = np.arange(20.0)
    r = sup.monotone_trend(t, 2 - 0.1 * t)
    assert abs(r["theil_sen_slope"] + 0.1) < 1e-9 and r["mann_kendall_tau"] == -1.0
