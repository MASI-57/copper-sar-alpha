"""Cut small, map-aligned radar chips out of the full scenes without downloading them."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import GCPTransformer, from_origin
from rasterio.warp import transform as warp_points
from rasterio.warp import transform_bounds
from scipy.ndimage import map_coordinates

from .catalog import BUCKET
from config import PIXEL_M, SITES

GDAL = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4",
            GDAL_HTTP_RETRY_DELAY="1", GDAL_HTTP_MULTIRANGE="YES")


def site_grid(site_key: str):
    """Fixed 10 m grid for a site, so every pass lines up pixel for pixel."""
    w, s, e, n = transform_bounds("EPSG:4326", SITES[site_key].utm, *SITES[site_key].bbox)
    w, n = np.floor(w / PIXEL_M) * PIXEL_M, np.ceil(n / PIXEL_M) * PIXEL_M
    return from_origin(w, n, PIXEL_M, PIXEL_M), int((n - s) // PIXEL_M), int((e - w) // PIXEL_M)


MESH = 50  # pixels between exact geolocation points; positions in between are interpolated


def _source_pixels(gcps, site_key: str, shift=(0, 0)) -> list[np.ndarray]:
    """Row and column in the raw scene for every pixel of the site grid.

    `shift` (rows, cols) is how far the scene's own geolocation is off, from `alignment.py`.
    """
    transform, height, width = site_grid(site_key)
    rr, cc = np.arange(0, height + MESH, MESH), np.arange(0, width + MESH, MESH)
    c, r = np.meshgrid(cc, rr)
    x, y = transform * (c.ravel() + 0.5 + shift[1], r.ravel() + 0.5 + shift[0])
    lon, lat = warp_points(SITES[site_key].utm, "EPSG:4326", x, y)
    with GCPTransformer(gcps, tps=True) as tf:
        rows, cols = tf.rowcol(lon, lat, op=lambda v: v)
    fine = np.mgrid[0:height, 0:width].astype("float32") / MESH
    return [map_coordinates(np.asarray(v, dtype="float64").reshape(r.shape), fine, order=1,
                            output="float32") - 0.5 for v in (rows, cols)]


def read_chips(path: str, site_key: str, shift=(0, 0)) -> dict[str, np.ndarray]:
    """Both polarisations of one scene, cut to the site grid."""
    chips, rows = {}, None
    for pol in ("vh", "vv"):
        url = f"/vsicurl/{BUCKET}/{path}measurement/iw-{pol}.tiff"
        with rasterio.Env(**GDAL), rasterio.open(url) as src:
            if rows is None:  # the two polarisations share one geometry
                rows, cols = _source_pixels(src.gcps[0], site_key, shift)
                r0, r1 = int(rows.min()) - 2, int(rows.max()) + 3
                c0, c1 = int(cols.min()) - 2, int(cols.max()) + 3
            raw = src.read(1, window=((r0, r1), (c0, c1)), boundless=True, fill_value=0)
        chip = map_coordinates(raw.astype("float32"), [rows - r0, cols - c0], order=1)
        chips[pol] = np.round(chip).astype("uint16")
    return chips


def chip_path(folder: Path, row) -> Path:
    return folder / row.site / f"{pd.Timestamp(row.time):%Y%m%dT%H%M%S}_{row.direction}.npz"


def _save(scene: str, path: str, site: str, out: Path, shift=(0, 0)) -> str | None:
    try:
        chips = read_chips(path, site, shift)
    except (rasterio.errors.RasterioError, ValueError) as exc:
        return f"{scene} {site}: {exc}"
    if any((c == 0).mean() > 0.02 for c in chips.values()):
        return f"{scene} {site}: scene does not fully cover the site"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        np.savez_compressed(f, shift=np.array(shift), **chips)
    tmp.rename(out)
    return None


def download_chips(catalog: pd.DataFrame, folder: Path, workers: int = 16) -> list[str]:
    """Fetch every missing chip. Returns the scenes that could not be used."""
    jobs = [(r.scene, r.path, r.site, out) for r in catalog.itertuples()
            if not (out := chip_path(folder, r)).exists()]
    return _run(jobs, workers)


def refetch_shifted(catalog: pd.DataFrame, shifts: dict[Path, tuple[int, int]], folder: Path,
                    workers: int = 16) -> list[str]:
    """Fetch chips again at their corrected position."""
    jobs = [(r.scene, r.path, r.site, out, shifts[out]) for r in catalog.itertuples()
            if (out := chip_path(folder, r)) in shifts]
    return _run(jobs, workers)


def _run(jobs, workers: int) -> list[str]:
    errors = []
    with ProcessPoolExecutor(workers) as ex:
        for job in as_completed([ex.submit(_save, *j) for j in jobs]):
            if msg := job.result():
                errors.append(msg)
    return errors
