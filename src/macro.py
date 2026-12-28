"""The macro comparison defined in SPEC.md. Exploratory: its years were already used."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from config import DAILY_MIN_PORTS, DAILY_MIN_TRAIN, DOLLAR_AGAINST, MACRO_SOURCE

from .backtest import net_returns, score
from .daily import weekly_forecasts, weekly_prices, weekly_signal
from .evaluate import evaluate

FACTORS = ["dollar", "yuan", "fear", "oil"]
MODELS = {
    "Price": ["momentum"],
    "Price + ships": ["momentum", "signal"],
    "Price + macro": ["momentum", *FACTORS],
    "Price + macro + ships": ["momentum", *FACTORS, "signal"],
}


def download(path: Path) -> None:
    """Fetch the four series and store them as logs in one small file."""
    fx = pd.read_csv(MACRO_SOURCE + "exchange-rates/main/data/daily.csv", parse_dates=["Date"])
    fx = np.log(fx.pivot(index="Date", columns="Country", values="Exchange rate"))  # per US dollar
    vix = pd.read_csv(MACRO_SOURCE + "finance-vix/main/data/vix-daily.csv", parse_dates=["DATE"])
    oil = pd.read_csv(MACRO_SOURCE + "oil-prices/main/data/brent-daily.csv", parse_dates=["Date"])
    df = pd.DataFrame({
        "dollar": fx[list(DOLLAR_AGAINST)].mean(axis=1, skipna=False),
        "yuan": -fx["China"],  # up means a stronger yuan
        "fear": np.log(vix.set_index("DATE")["CLOSE"]),
        "oil": np.log(oil.set_index("Date")["Price"]),
    }).loc["1999-12-01":]
    df.round(6).to_csv(path, index_label="date")


def weekly_changes(macro: pd.DataFrame, weeks: pd.DatetimeIndex) -> pd.DataFrame:
    """Change over the past week of each factor, using the last value up to each decision day."""
    known = macro.sort_index().ffill()
    return known.reindex(weeks, method="ffill").diff()


def build_frame(price, counts, macro) -> pd.DataFrame:
    weekly = weekly_prices(price)
    weekly[FACTORS] = weekly_changes(macro, weekly.index)[FACTORS]
    weeks = weekly.index[weekly.index >= counts["time"].min().tz_localize(None)]
    ships = weekly_signal(counts, weeks, sorted(counts["site"].unique()), DAILY_MIN_PORTS)
    return weekly.assign(signal=ships).dropna()


def explained(frame: pd.DataFrame, columns: list[str]) -> float:
    """Share of the same week's copper price change that the columns account for."""
    y = frame["momentum"].to_numpy()  # the past week's change, in the same week as the factors
    X = np.column_stack([np.ones(len(y)), frame[columns]])
    rest = y - X @ np.linalg.lstsq(X, y, rcond=None)[0]
    return float(1 - rest.var() / y.var())


def run(price: pd.Series, counts: pd.DataFrame, macro: pd.DataFrame):
    frame = build_frame(price, counts, macro)
    ask = {"Macro, on top of price": (MODELS["Price"], FACTORS),
           "Ships, on top of price + macro": (MODELS["Price + macro"], ["signal"])}
    tests = pd.DataFrame({k: asdict(evaluate(frame, 2, DAILY_MIN_TRAIN, base, added))
                          for k, (base, added) in ask.items()}).T
    forecasts = {name: weekly_forecasts(frame, cols) for name, cols in MODELS.items()}
    trades = pd.DataFrame({name: score(fc, 52) for name, fc in forecasts.items()}).T
    growth = pd.DataFrame({name: np.exp(net_returns(fc).astype(float).cumsum())
                           for name, fc in forecasts.items()})
    same_week = {"macro": explained(frame, FACTORS), "ships": explained(frame, ["signal"]),
                 "macro + ships": explained(frame, [*FACTORS, "signal"])}
    return tests, trades, growth, pd.Series(same_week, name="r2_same_week"), frame
