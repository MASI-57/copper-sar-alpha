"""The daily price test defined in SPEC.md: weekly decisions, made on daily prices."""
from __future__ import annotations

from dataclasses import asdict

import numpy as np
import pandas as pd

from config import (BACKTEST_START, DAILY_MIN_PORTS, DAILY_MIN_TRAIN, DAILY_SPLIT, DAILY_WINDOW,
                    FIRST_PORTS)

from .backtest import score
from .evaluate import _walk_forward, evaluate
from .signal import pass_anomaly


def load_daily_prices(path) -> pd.Series:
    """Reads a price download with `Date` and `Price` columns (US dates, any order)."""
    df = pd.read_csv(path, encoding="utf-8-sig", thousands=",")
    dates = pd.to_datetime(df["Date"], format="%m/%d/%Y")
    price = pd.Series(pd.to_numeric(df["Price"]).to_numpy(), index=dates).sort_index()
    return price[~price.index.duplicated(keep="last")]


def weekly_prices(price: pd.Series, weeks: int = 1) -> pd.DataFrame:
    """One row per week. Decide at the last close of the week, trade at the next close."""
    logp = np.log(price)
    pos = np.arange(len(logp))
    last = pd.Series(pos, index=logp.index).groupby(logp.index.to_period("W-FRI")).last()
    last = last[last + 1 < len(logp)].to_numpy()  # a trade needs a following close
    decide, entry = logp.to_numpy()[last], logp.to_numpy()[last + 1]
    df = pd.DataFrame({"entry": entry, "momentum": pd.Series(decide).diff().to_numpy()},
                      index=logp.index[last])
    df["target"] = df["entry"].shift(-weeks) - df["entry"]
    return df.drop(columns="entry")


def weekly_signal(counts: pd.DataFrame, weeks: pd.DatetimeIndex, sites, min_ports: int) -> pd.Series:
    """Average of the ports, each averaged over the passes of the 30 days before the decision."""
    z = pass_anomaly(counts[counts["site"].isin(sites)]).dropna(subset=["z"])
    day = z["time"].dt.tz_localize(None).dt.normalize()
    out = {}
    for w in weeks:
        recent = z[(day < w) & (day >= w - pd.Timedelta(days=DAILY_WINDOW))]
        ports = recent.groupby("site")["z"].mean()
        out[w] = ports.mean() if len(ports) >= min_ports else np.nan
    return pd.Series(out)


def weekly_forecasts(frame: pd.DataFrame, columns=("momentum",)) -> pd.DataFrame:
    y = frame["target"].to_numpy()
    X = np.column_stack([np.ones(len(y)), frame[list(columns)]])
    fc = _walk_forward(y, X, 2, DAILY_MIN_TRAIN)
    average = _walk_forward(y, X[:, :1], 2, DAILY_MIN_TRAIN)
    return pd.DataFrame({"forecast": fc, "actual": y[-len(fc):], "average": average},
                        index=frame.index[-len(fc):].strftime("%Y-%m-%d"))


def run(price: pd.Series, counts: pd.DataFrame, pier: pd.DataFrame):
    weekly = weekly_prices(price)
    weeks = weekly.index[weekly.index >= counts["time"].min().tz_localize(None)]
    everything = sorted(counts["site"].unique())
    new = [s for s in everything if s not in FIRST_PORTS]
    ships = weekly_signal(counts, weeks, everything, DAILY_MIN_PORTS)
    signals = {
        "Main test: all ports, 1 week": (ships, 1),
        "All ports, 4 weeks": (ships, 4),
        "First three ports, 1 week": (weekly_signal(counts, weeks, FIRST_PORTS, 2), 1),
        "Eight new ports, 1 week": (weekly_signal(counts, weeks, new, 4), 1),
        "Escondida's pier, 1 week": (weekly_signal(pier, weeks, ["pier"], 1), 1),
    }
    tests, trades = {}, {}
    for name, (signal, h) in signals.items():
        frame = weekly_prices(price, h).assign(signal=signal).dropna()
        # The trade starts a day after the decision, so its outcome arrives one period later.
        res = evaluate(frame, h + 1, DAILY_MIN_TRAIN)
        tests[name] = {**asdict(res), "passed": res.passed(DAILY_SPLIT)}
        if name.startswith("Main"):
            trades["Price only, radar period"] = score(weekly_forecasts(frame), 52)
            trades["Price + ships at all ports"] = score(weekly_forecasts(frame, ("momentum", "signal")), 52)
        elif name.startswith("Escondida"):
            trades["Price + Escondida's pier"] = score(weekly_forecasts(frame, ("momentum", "signal")), 52)
    long = weekly_forecasts(weekly.dropna())
    trades = {"Price only, longest period": score(long[long.index >= BACKTEST_START], 52), **trades}
    return pd.DataFrame(tests).T, pd.DataFrame(trades).T, ships
