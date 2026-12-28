"""List Sentinel-1 scenes over the sites from the public AWS archive (no login needed)."""
from __future__ import annotations

import datetime as dt
import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests
from shapely.geometry import box, shape

from config import NEW_MISSIONS, NEW_MISSIONS_FROM, ORBIT_OFFSET, SITES, TRACKS, Track

BUCKET = "https://sentinel-s1-l1c.s3.eu-central-1.amazonaws.com"
_session = requests.Session()
_session.mount("https://", requests.adapters.HTTPAdapter(max_retries=4, pool_maxsize=64))


def pass_dates(track: Track, start: dt.date, end: dt.date) -> list[dt.date]:
    """All possible pass days: every 6 days either side of the reference day."""
    first = track.reference - dt.timedelta(days=6 * ((track.reference - start).days // 6))
    n = (end - first).days // 6 + 1
    return [d for i in range(n) if start <= (d := first + dt.timedelta(days=6 * i)) <= end]


def relative_orbit(scene: str) -> int | None:
    offset = ORBIT_OFFSET.get(scene[2])
    return None if offset is None else (int(scene.split("_")[6]) - offset) % 175 + 1


def _list_day(args) -> list[tuple[str, Track]]:
    track, day, missions = args
    found = []
    first, last = track.minutes
    for mission in missions:
        for tens in range(first // 10, last // 10 + 1):  # the archive is searched by ten minutes
            prefix = (f"GRD/{day.year}/{day.month}/{day.day}/IW/DV/"
                      f"S1{mission}_IW_GRDH_1SDV_{day:%Y%m%d}T{tens}")
            r = _session.get(BUCKET, params={"list-type": 2, "delimiter": "/", "prefix": prefix},
                             timeout=60)
            r.raise_for_status()
            for path in re.findall(r"<Prefix>(GRD/[^<]*/)</Prefix>", r.text):
                # For the newer satellites the footprint check below decides instead.
                scene = path.split("/")[-2]
                on_time = first <= int(scene.split("_")[4][9:13]) <= last
                if on_time and relative_orbit(scene) in (track.rel_orbit, None):
                    found.append((path, track))
    return found


def _coverage(item) -> list[dict]:
    path, track = item
    r = _session.get(f"{BUCKET}/{path}productInfo.json", timeout=60)
    if r.status_code != 200:
        return []
    footprint = shape(r.json()["footprint"])
    scene = path.split("/")[-2]
    return [
        {"scene": scene, "path": path, "site": s.key, "direction": track.direction,
         "time": pd.to_datetime(scene.split("_")[4], utc=True)}
        for s in SITES.values()
        if track.rel_orbit in s.tracks and footprint.contains(box(*s.bbox))
    ]


def build_catalog(start: dt.date, end: dt.date, workers: int = 48) -> pd.DataFrame:
    jobs = [(t, d, tuple(ORBIT_OFFSET)) for t in TRACKS.values() for d in pass_dates(t, start, end)]
    # Sentinel-1C and 1D changed phase during 2026, so check every day for them.
    jobs += [(t, d.date(), NEW_MISSIONS) for t in TRACKS.values()
             for d in pd.date_range(max(start, NEW_MISSIONS_FROM), end)]
    with ThreadPoolExecutor(workers) as ex:
        scenes = [s for found in ex.map(_list_day, jobs) for s in found]
        rows = [r for rs in ex.map(_coverage, scenes) for r in rs]
    df = pd.DataFrame(rows).sort_values(["site", "time", "scene"])
    # Reprocessed scenes appear twice under the same start time: keep the last.
    return df.drop_duplicates(["site", "time"], keep="last").reset_index(drop=True)
