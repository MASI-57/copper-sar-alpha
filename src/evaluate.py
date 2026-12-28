"""The tests defined in SPEC.md."""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy import stats

from config import MIN_TRAIN


@dataclass(frozen=True)
class Result:
    n_forecasts: int
    oos_r2: float
    clark_west_p: float
    placebo_p: float
    correlation: float

    def passed(self, level: float = 0.05) -> bool:
        return self.oos_r2 > 0 and self.clark_west_p < level and self.placebo_p < level


def load_prices(path) -> pd.Series:
    df = pd.read_csv(path, usecols=["Date", "Copper"])
    return df.set_index(pd.PeriodIndex(df["Date"], freq="M"))["Copper"].dropna()


def make_frame(signal: pd.Series, price: pd.Series, horizon: int = 1) -> pd.DataFrame:
    logp = np.log(price)
    return pd.DataFrame({
        "target": logp.shift(-horizon) - logp, "momentum": logp.diff(), "signal": signal,
    }).dropna()


def _walk_forward(y, X, horizon: int, min_train: int = MIN_TRAIN) -> np.ndarray:
    """Forecast each month from a regression on earlier, already known outcomes."""
    out = []
    for t in range(min_train + horizon - 1, len(y)):
        known = t - horizon + 1  # the target of month t-h+1 onward is not yet observed at t
        beta = np.linalg.lstsq(X[:known], y[:known], rcond=None)[0]
        out.append(X[t] @ beta)
    return np.array(out)


def _score(y, base_X, signal, horizon, base_fc, min_train):
    fc = _walk_forward(y, np.column_stack([base_X, signal]), horizon, min_train)
    actual = y[-len(fc):]
    e0, e1 = actual - base_fc, actual - fc
    return 1 - (e1 @ e1) / (e0 @ e0), e0**2 - (e1**2 - (base_fc - fc) ** 2)


def _newey_west_t(x: np.ndarray, lags: int) -> float:
    d = x - x.mean()
    var = d @ d / len(x)
    for k in range(1, lags + 1):
        var += 2 * (1 - k / (lags + 1)) * (d[k:] @ d[:-k]) / len(x)
    return x.mean() / np.sqrt(var / len(x))


def evaluate(frame: pd.DataFrame, horizon: int = 1, min_train: int = MIN_TRAIN,
             base=("momentum",), added=("signal",)) -> Result:
    """Does adding the `added` columns improve a forecast from the `base` columns?

    `horizon` is how many periods pass before the outcome of a forecast is known.
    """
    y, s = frame["target"].to_numpy(), frame[list(added)].to_numpy()
    base_X = np.column_stack([np.ones(len(y)), frame[list(base)]])
    base_fc = _walk_forward(y, base_X, horizon, min_train)
    r2, cw = _score(y, base_X, s, horizon, base_fc, min_train)
    # Shifting the signal in time keeps its shape but breaks any real link to the price.
    shifts = range(6, len(s) - 5)
    placebo = [_score(y, base_X, np.roll(s, k, axis=0), horizon, base_fc, min_train)[0] for k in shifts]
    return Result(len(base_fc), float(r2), float(stats.norm.sf(_newey_west_t(cw, horizon))),
                  float((1 + sum(p >= r2 for p in placebo)) / (1 + len(placebo))),
                  float(np.corrcoef(s[:, 0], y)[0, 1]) if s.shape[1] == 1 else float("nan"))


def run_all(signals: pd.DataFrame, price: pd.Series, pier: pd.Series) -> pd.DataFrame:
    rows = {"Main test: all ports, 1 month": (signals["main"], 1, False)}
    for site in signals.columns.drop("main"):
        rows[f"{site.title()} only, 1 month"] = (signals[site], 1, False)
    rows["All ports, 3 months"] = (signals["main"], 3, False)
    rows["All ports, 1 month, without 2020-21"] = (signals["main"], 1, True)
    out = {}
    for name, (sig, h, skip) in rows.items():
        frame = make_frame(sig, price, h)
        if skip:
            frame = frame[~frame.index.year.isin([2020, 2021])]
        res = evaluate(frame, h)
        out[name] = {**asdict(res), "passed": res.passed()}
    res = evaluate(make_frame(pier, price))
    out["Follow-up: Escondida's pier, 1 month"] = {**asdict(res), "passed": res.passed(0.025)}
    return pd.DataFrame(out).T
