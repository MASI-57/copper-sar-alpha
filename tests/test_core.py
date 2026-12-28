import numpy as np
import pandas as pd

from src.alignment import estimate_shift
from src.detect import find_ships
from src.evaluate import evaluate
from src.signal import pass_anomaly

rng = np.random.default_rng(0)


def sea(shape=(300, 300)):
    return 30 * np.sqrt(rng.gamma(4, 0.25, shape))


def test_finds_a_ship_and_ignores_a_boat():
    img = sea()
    img[100:104, 100:119] = 400   # 190 m bulk carrier
    img[200:202, 200:203] = 400   # 30 m boat
    ships = find_ships(img, np.ones(img.shape, bool))
    assert len(ships) == 1
    assert abs(ships[0].row - 101.5) < 2 and 170 <= ships[0].length_m <= 230


def test_empty_sea_has_no_ships():
    assert find_ships(sea(), np.ones((300, 300), bool)) == []


def test_ships_outside_water_are_ignored():
    img = sea()
    img[100:104, 100:119] = 400
    assert find_ships(img, np.zeros(img.shape, bool) | (np.arange(300) > 200)) == []


def test_shift_is_recovered():
    scene = sea((260, 260))
    scene[80:180, 120:150] = 300
    scene[60:75, 40:110] = 200
    assert estimate_shift(np.roll(scene, (-28, 40), (0, 1)), scene) == (-28, 40)


def test_anomaly_never_uses_the_future():
    t = pd.date_range("2020-01-01", periods=80, freq="6D", tz="UTC")
    df = pd.DataFrame({"site": "a", "direction": "ASC", "time": t, "ships": rng.integers(0, 6, 80)})
    changed = df.copy()
    changed.loc[60:, "ships"] = 99
    a, b = pass_anomaly(df)["z"], pass_anomaly(changed)["z"]
    pd.testing.assert_series_equal(a[:60], b[:60])


def frame(link):
    s, m = rng.normal(size=110), rng.normal(size=110)
    return pd.DataFrame({"target": link * s + rng.normal(size=110), "momentum": m, "signal": s})


def test_a_real_link_passes():
    assert evaluate(frame(0.8)).passed()


def test_noise_rarely_passes():
    assert sum(evaluate(frame(0.0)).passed() for _ in range(20)) <= 3


def test_long_horizon_does_not_peek():
    f = frame(0.0)
    late = f.copy()
    late.iloc[-1, 0] = 1e6  # the last outcome is unknown when every forecast is made
    from src.evaluate import _walk_forward
    X = np.column_stack([np.ones(len(f)), f["signal"]])
    np.testing.assert_allclose(_walk_forward(f["target"].to_numpy(), X, 3),
                               _walk_forward(late["target"].to_numpy(), X, 3))


def test_berth_split_separates_two_groups():
    from src.berth import _split
    x = np.r_[rng.normal(3.6, 0.1, 100), rng.normal(4.9, 0.2, 250)]
    assert 3.8 < _split(x) < 4.5


def test_backtest_forecasts_ignore_later_prices():
    from src.backtest import forecasts
    months = pd.period_range("2000-01", periods=80, freq="M")
    price = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.05, 80))), index=months)
    changed = price.copy()
    changed.iloc[60:] *= 3
    for wait in (0, 1):
        a, b = forecasts(price, None, wait)["forecast"], forecasts(changed, None, wait)["forecast"]
        early = a.index < months[60]
        pd.testing.assert_series_equal(a[early], b[early[: len(b)]])


def fake_market(link=0.0, seed=5):
    """Six years of daily prices; ship counts lead the price when `link` is not zero."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2017-01-02", "2022-12-30")
    news = pd.Series(rng.normal(size=len(days)), index=days).rolling(30, min_periods=1).mean() * 5
    price = pd.Series(100 * np.exp(np.cumsum(link * news.shift(2).fillna(0) + rng.normal(0, .01, len(days)))),
                      index=days)
    passes = days[::3]
    counts = pd.concat([pd.DataFrame({
        "site": s, "direction": "ASC", "time": passes.tz_localize("UTC") + pd.Timedelta(hours=10),
        "ships": np.round(8 + 3 * news[passes].to_numpy() + rng.normal(0, 1, len(passes)))})
        for s in ("coloso", "antofagasta", "mejillones", "a", "b", "c", "d")])
    return price, counts


def daily_result(link):
    from src.daily import run
    price, counts = fake_market(link)
    pier = counts[counts["site"] == "coloso"].assign(site="pier")
    return run(price, counts, pier)[0].iloc[0]


def test_daily_test_finds_a_planted_link_and_not_noise():
    assert daily_result(0.004)["passed"]
    assert not daily_result(0.0)["passed"]


def test_daily_signal_uses_only_earlier_passes():
    from src.daily import weekly_signal
    price, counts = fake_market()
    weeks = pd.DatetimeIndex(["2019-06-07"])
    later = counts.copy()
    later.loc[later["time"] >= pd.Timestamp("2019-06-07", tz="UTC"), "ships"] = 99
    sites = ["a", "b", "c", "d"]
    pd.testing.assert_series_equal(weekly_signal(counts, weeks, sites, 4), weekly_signal(later, weeks, sites, 4))


def test_weekly_trade_starts_after_the_decision():
    from src.daily import weekly_prices
    days = pd.bdate_range("2020-01-06", periods=15)  # three full weeks from a Monday
    logp = np.arange(15.0)
    df = weekly_prices(pd.Series(np.exp(logp), index=days))
    assert df.index[0] == days[4] and df["target"].iloc[0] == 5  # Monday close to Monday close


def test_macro_uses_only_values_up_to_the_decision_day():
    from src.macro import weekly_changes
    days = pd.bdate_range("2020-01-06", periods=20)
    macro = pd.DataFrame({"oil": np.arange(20.0)}, index=days)
    changed = macro.copy()
    changed.iloc[10:] = 99
    weeks = days[[4, 9]]
    pd.testing.assert_frame_equal(weekly_changes(macro, weeks), weekly_changes(changed, weeks))
    assert weekly_changes(macro, weeks)["oil"].iloc[1] == 5
