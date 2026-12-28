"""Would following the forecasts have worked? Accuracy and a simple long/short rule.

Prices are monthly averages. Averaging makes next month's change partly predictable even when
daily prices are pure noise, and nobody can trade at an average. So every model is also run with a
one-month wait between forecast and position, which removes that effect. Judge by those rows.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import BACKTEST_START, COST, MIN_TRAIN


def forecasts(price: pd.Series, extra: pd.Series | None, wait: int) -> pd.DataFrame:
    """Walk-forward forecasts of one month's price change, made `wait` months before it starts."""
    logp = np.log(price)
    df = pd.DataFrame({"actual": logp.shift(-1 - wait) - logp.shift(-wait), "momentum": logp.diff()})
    if extra is not None:
        df["extra"] = extra
    df = df.dropna()
    y = df.pop("actual")
    X = np.column_stack([np.ones(len(df)), df])
    out = {}
    for t in range(MIN_TRAIN + wait, len(y)):
        known = t - wait  # later outcomes have not been observed yet at time t
        beta = np.linalg.lstsq(X[:known], y.iloc[:known], rcond=None)[0]
        out[y.index[t]] = (X[t] @ beta, y.iloc[t], y.iloc[:known].mean())
    return pd.DataFrame(out, index=["forecast", "actual", "average"]).T


def net_returns(fc: pd.DataFrame) -> pd.Series:
    """Log return per period of going long or short by the sign of the forecast, after costs."""
    position = np.sign(fc["forecast"])
    traded = position.diff().abs().fillna(position.abs())
    return position * fc["actual"] - COST * traded


def score(fc: pd.DataFrame, periods: int = 12) -> dict:
    position = np.sign(fc["forecast"])
    net = net_returns(fc)
    err, naive = fc["actual"] - fc["forecast"], fc["actual"] - fc["average"]
    return {
        "from": str(fc.index[0]), "to": str(fc.index[-1]), "periods": len(fc),
        "direction_right": (position == np.sign(fc["actual"])).mean(),
        "price_rose": (fc["actual"] > 0).mean(),
        "r2_vs_average": 1 - (err @ err) / (naive @ naive),
        "return_per_year": net.mean() * periods,
        "sharpe": net.mean() / net.std() * np.sqrt(periods),
        "buy_and_hold_per_year": fc["actual"].mean() * periods,
        "buy_and_hold_sharpe": fc["actual"].mean() / fc["actual"].std() * np.sqrt(periods),
    }


def run(price: pd.Series, ships: pd.Series, pier: pd.Series) -> pd.DataFrame:
    rows = {}
    for wait, label in ((1, "with one-month wait"), (0, "no wait, flattered by averaging")):
        long = forecasts(price, None, wait)
        rows[f"Price only, {label}"] = score(long[long.index >= pd.Period(BACKTEST_START, "M")])
        ship_fc, pier_fc = forecasts(price, ships, wait), forecasts(price, pier, wait)
        months = ship_fc.index.intersection(pier_fc.index)
        # Same months and same amount of training data, so the three rows are comparable.
        base = forecasts(price[price.index >= ships.dropna().index[0] - 1], None, wait)
        rows[f"Price only, radar period, {label}"] = score(base.loc[months.intersection(base.index)])
        rows[f"Price + ships, {label}"] = score(ship_fc.loc[months])
        rows[f"Price + Escondida pier, {label}"] = score(pier_fc.loc[months])
    return pd.DataFrame(rows).T
