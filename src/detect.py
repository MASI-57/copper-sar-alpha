"""Find ships: bright, ship-sized objects on water."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import ndimage as ndi

from config import (ALWAYS_BRIGHT, BACKGROUND_PX, MAX_LENGTH_M, MIN_LENGTH_M, MIN_PASSES_FOR_MASK,
                    MIN_PIXELS, PIXEL_M,
                    SHORE_MARGIN_PX, THRESHOLD)


@dataclass(frozen=True)
class Ship:
    row: float
    col: float
    length_m: float


def _log(img: np.ndarray) -> np.ndarray:
    return np.log(img.astype("float32") + 1)


def always_bright(vh_stack: np.ndarray) -> np.ndarray:
    """Bright in too many passes to be passing ships, plus a margin."""
    sea = np.median(_log(vh_stack[:, :80, :80]))  # open sea corner
    bright = np.zeros(vh_stack.shape[1:])
    for img in vh_stack:
        bright += _log(ndi.uniform_filter(img.astype("float32"), 3)) > sea + THRESHOLD
    return ndi.binary_dilation(bright / len(vh_stack) > ALWAYS_BRIGHT, iterations=SHORE_MARGIN_PX)


def water_mask(vh_stack: np.ndarray, vv_stack: np.ndarray) -> np.ndarray:
    """Water is dark in VH on a typical day, and its VV brightness changes with the wind.

    Desert is just as dark in VH, but hardly changes, which is what separates the two.
    """
    dark = ndi.gaussian_filter(np.median(_log(vh_stack), axis=0), 1.5)
    q75, q25 = np.percentile(_log(vv_stack), [75, 25], axis=0)
    change = ndi.gaussian_filter(q75 - q25, 4)
    sea_dark, sea_change = np.median(dark[:80, :80]), np.median(change[:80, :80])  # open sea corner
    water = (dark < sea_dark + 0.25) & (change > 0.6 * sea_change)
    water = ndi.binary_opening(water, iterations=2)
    labels, _ = ndi.label(water)
    water = ndi.binary_fill_holes(labels == labels[40, 40])
    smooth = np.stack([_log(ndi.uniform_filter(img.astype("float32"), 3)) for img in vh_stack])
    structure = (smooth > sea_dark + THRESHOLD).mean(axis=0) > ALWAYS_BRIGHT
    structure = ndi.binary_dilation(structure, iterations=SHORE_MARGIN_PX)
    return ndi.binary_erosion(water, iterations=SHORE_MARGIN_PX) & ~structure


def find_ships(vh: np.ndarray, water: np.ndarray) -> list[Ship]:
    smooth = _log(ndi.uniform_filter(vh.astype("float32"), 3))
    # Local sea level from water pixels only, with bright objects held back.
    sea = np.median(smooth[water])
    weight = ndi.uniform_filter((water & (smooth < sea + THRESHOLD / 2)).astype("float32"), BACKGROUND_PX)
    level = ndi.uniform_filter(
        np.where(water & (smooth < sea + THRESHOLD / 2), smooth, 0), BACKGROUND_PX)
    background = np.where(weight > 0.05, level / np.maximum(weight, 1e-6), sea)
    labels, n = ndi.label((smooth > background + THRESHOLD) & water, structure=np.ones((3, 3)))
    ships = []
    for i, box in enumerate(ndi.find_objects(labels), 1):
        rows, cols = np.nonzero(labels[box] == i)
        if len(rows) < MIN_PIXELS:
            continue
        pts = np.stack([rows, cols], 1).astype(float)
        axis = np.linalg.eigh(np.cov(pts.T) + 1e-9 * np.eye(2))[1][:, 1]
        length = (np.ptp(pts @ axis) + 1) * PIXEL_M
        if MIN_LENGTH_M <= length <= MAX_LENGTH_M:
            ships.append(Ship(rows.mean() + box[0].start, cols.mean() + box[1].start, length))
    return ships


def _read(file: Path) -> tuple[np.ndarray, np.ndarray]:
    with np.load(file) as chip:
        return chip["vh"], chip["vv"]


def _sample(files: list[Path], most: int = 60) -> tuple[np.ndarray, np.ndarray]:
    files = [files[i] for i in np.linspace(0, len(files) - 1, min(most, len(files))).astype(int)]
    vh, vv = zip(*map(_read, files))
    return np.stack(vh), np.stack(vv)


def site_mask(files: list[Path], satellite: dict[str, str]) -> np.ndarray:
    """Water in both viewing directions, minus the shoreline as each satellite sees it.

    The satellites place parts of the coast up to a few hundred metres apart. A shoreline that only
    a new satellite puts inside the water zone would otherwise be counted as ships. Bright spots
    away from the shore stay in, because ships often return to the same mooring.
    """
    directions, satellites = {}, {}
    for file in sorted(files):
        stamp, direction = file.stem.split("_")
        directions.setdefault(direction, []).append(file)
        satellites.setdefault((direction, satellite[stamp]), []).append(file)
    mask = True
    for group in directions.values():
        mask = mask & water_mask(*_sample(group))
    for group in satellites.values():
        if len(group) >= MIN_PASSES_FOR_MASK:
            mask = mask & ~touching_shore(always_bright(_sample(group)[0]), mask)
    return mask


def touching_shore(bright: np.ndarray, water: np.ndarray) -> np.ndarray:
    """The bright patches in the water that reach land."""
    labels, _ = ndi.label(bright & water)
    land, _ = ndi.label(~water)
    size = np.bincount(land.ravel())
    size[0] = 0
    beside_land = ndi.binary_dilation(land == size.argmax())
    return (labels > 0) & np.isin(labels, np.unique(labels[beside_land & (labels > 0)]))


def load_masks(folder: Path, catalog: pd.DataFrame) -> dict[str, np.ndarray]:
    """One water mask per site."""
    stamps = pd.to_datetime(catalog["time"], utc=True).dt.strftime("%Y%m%dT%H%M%S")
    satellite = dict(zip(stamps, catalog["scene"].str[:3]))
    return {site.name: site_mask(list(site.glob("*.npz")), satellite)
            for site in sorted(p for p in Path(folder).iterdir() if p.is_dir())}


def _job(args) -> dict:
    file, water = args
    vh, vv = _read(file)
    ships = find_ships(vh, water)
    stamp, direction = file.stem.split("_")
    return {"site": file.parent.name, "time": pd.to_datetime(stamp, utc=True), "direction": direction,
            "ships": len(ships), "ship_metres": sum(s.length_m for s in ships),
            "sea_vv": float(np.median(vv[water]))}


def count_all(folder: Path, masks: dict, workers: int = 4) -> pd.DataFrame:
    jobs = [(f, masks[s]) for s in masks for f in sorted((Path(folder) / s).glob("*.npz"))]
    with ProcessPoolExecutor(workers) as ex:
        return pd.DataFrame(ex.map(_job, jobs, chunksize=16)).sort_values(["site", "time"])
