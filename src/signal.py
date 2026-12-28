"""Turn ship counts per pass into a monthly signal, using past data only."""
import numpy as np
import pandas as pd

from config import MIN_HISTORY


def pass_anomaly(counts: pd.DataFrame) -> pd.DataFrame:
    """Each count in standard deviations from the previous year, same port and direction."""
    parts = []
    for _, g in counts.sort_values("time").groupby(["site", "direction"]):
        g = g.set_index("time")
        past = g["ships"].rolling("365D", closed="left", min_periods=MIN_HISTORY)
        parts.append(g.assign(z=(g["ships"] - past.mean()) / past.std().clip(lower=0.5)).reset_index())
    return pd.concat(parts, ignore_index=True)


def monthly_signal(counts: pd.DataFrame) -> pd.DataFrame:
    z = pass_anomaly(counts).dropna(subset=["z"])
    month = z["time"].dt.tz_localize(None).dt.to_period("M")
    table = z.groupby([month, "site"])["z"].mean().unstack()
    table["main"] = table.mean(axis=1)
    return table.replace([np.inf, -np.inf], np.nan)
