import pandas as pd
import pytest

from pmk.onchain import last_trades_at

TIP = 1_000_000


def _games():
    return pd.DataFrame([{"game_id": "g", "pm_condition_id": "c", "pm_token_home": "H", "pm_token_away": "A",
                          "game_start_utc": pd.Timestamp(TIP, unit="s", tz="UTC")},
                         {"game_id": "empty", "pm_condition_id": "c2", "pm_token_home": "H2",
                          "pm_token_away": "A2", "game_start_utc": pd.Timestamp(TIP, unit="s", tz="UTC")}])


def _fill(asset, ts, price, usdc):
    return {"asset_id": asset, "block_timestamp": ts, "price": price, "usdc_amount": usdc, "condition_id": "c"}


def test_last_trade_home_axis_and_same_block_vwap():
    cut24 = TIP - 24 * 3600
    trades = pd.DataFrame([
        _fill("H", cut24 - 600, 0.40, 10),       # older, ignored
        _fill("A", cut24 - 60, 0.58, 30),        # away token at 0.58 -> home 0.42
        _fill("H", cut24 - 60, 0.44, 10),        # same block second -> size-weighted
        _fill("H", cut24 + 1, 0.99, 10),         # after the cutoff, ignored
        _fill("H", TIP - 3600 - 5, 0.47, 5),     # last before the 1 h cutoff
    ])
    out = last_trades_at(trades, _games()).set_index(["game_id", "cutoff_h"])

    r = out.loc[("g", 24)]
    assert r.price == pytest.approx((0.42 * 30 + 0.44 * 10) / 40)
    assert r.age_s == 60 and r.n_fills == 2
    assert out.loc[("g", 1)].price == pytest.approx(0.47)
    assert out.loc[("g", 1)].age_s == 5
    # a game with no fills keeps a row with no price
    assert pd.isna(out.loc[("empty", 24)].price)
    assert set(out.basis) == {"trade"} and set(out.platform) == {"polymarket"}
