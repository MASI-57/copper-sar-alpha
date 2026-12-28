"""Put every pass on the same footing.

Until March 2020 Sentinel-1 scenes were geolocated with one average terrain height per image
line. At this steep coast that moves the shoreline by about 1.1 km. Uncorrected, the switch to
proper heights looks like a sudden change in port activity. Later scenes still wander by up to
270 m. So each chip is matched against a fixed reference pass from the same direction.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter

from config import REFERENCE_YEAR


def _features(vh: np.ndarray) -> np.ndarray:
    img = np.clip(gaussian_filter(np.log(vh.astype("float32") + 1), 2), 3.4, 5.5)
    window = np.outer(np.hanning(img.shape[0]), np.hanning(img.shape[1]))
    return np.fft.rfft2((img - img.mean()) * window)


def estimate_shift(vh: np.ndarray, reference: np.ndarray) -> tuple[int, int]:
    """(rows, cols) by which `vh` is displaced from `reference`, by phase correlation."""
    cross = _features(vh) * np.conj(_features(reference))
    mag = np.abs(cross)
    peak = np.fft.irfft2(cross / (mag + 1e-3 * mag.max()), vh.shape)
    at = np.array(np.unravel_index(peak.argmax(), peak.shape))
    size = np.array(peak.shape)
    at = np.where(at > size / 2, at - size, at)
    return int(at[0]), int(at[1])


def _job(args) -> tuple[Path, tuple[int, int]]:
    file, ref = args
    with np.load(file) as chip:
        extra = estimate_shift(chip["vh"], np.load(ref)["vh"])
        done = chip["shift"] if "shift" in chip else (0, 0)
    return file, (int(done[0]) + extra[0], int(done[1]) + extra[1]), extra


def find_shifts(folder: Path, workers: int = 4) -> dict[Path, tuple[tuple[int, int], tuple[int, int]]]:
    """For every chip: its total shift, and how much of that is still uncorrected."""
    jobs = []
    for site in sorted(p for p in Path(folder).iterdir() if p.is_dir()):
        for direction in ("ASC", "DESC"):
            files = sorted(site.glob(f"*_{direction}.npz"))
            ref = next(f for f in files if f.name >= REFERENCE_YEAR)
            jobs += [(f, ref) for f in files]
    with ProcessPoolExecutor(workers) as ex:
        return {f: (total, left) for f, total, left in ex.map(_job, jobs, chunksize=20)}
