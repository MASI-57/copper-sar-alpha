"""Is a ship tied up at Escondida's own pier at Puerto Coloso?

A moored ship adds a bright bar to the pier head. The rest of the pier hardly changes, so the
berth is simply the part of the pier whose brightness varies most between passes.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import ndimage as ndi

from config import PIER_BOX


def _split(x: np.ndarray) -> float:
    """Otsu's threshold: the cut that best separates two groups."""
    cuts = np.quantile(x, np.linspace(0.05, 0.95, 91))
    score = [(x <= c).mean() * (x > c).mean() * (x[x > c].mean() - x[x <= c].mean()) ** 2
             if (x > c).any() else 0 for c in cuts]
    return float(cuts[int(np.argmax(score))])


def berth_occupancy(folder: Path) -> pd.DataFrame:
    parts = []
    for direction in ("ASC", "DESC"):
        files = sorted((Path(folder) / "coloso").glob(f"*_{direction}.npz"))
        stack = np.stack([ndi.uniform_filter(np.log(np.load(f)["vh"][PIER_BOX] + 1.0), 3) for f in files])
        spread = stack.std(axis=0)
        berth = spread > 0.6 * spread.max()
        level = stack[:, berth].mean(axis=1)
        cut = _split(level)
        parts.append(pd.DataFrame({
            "time": pd.to_datetime([f.stem.split("_")[0] for f in files], utc=True),
            "direction": direction, "brightness": level, "occupied": (level > cut).astype(int)}))
    return pd.concat(parts).sort_values("time", ignore_index=True)
