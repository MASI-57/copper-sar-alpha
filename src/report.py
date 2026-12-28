"""The pictures in README.md."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import PIXEL_M, SITES

from .daily import weekly_signal
from .detect import find_ships

INK, MUTED, GRID, BLUE, SURFACE = "#191919", "#666666", "#e7e7e7", "#257de0", "#ffffff"
MODEL_COLORS = {"Price": BLUE, "Price + ships": "#f47230", "Price + macro": "#00b894",
                "Price + macro + ships": "#f2a600"}


def draw(chip_file: Path, mask: np.ndarray, counts: pd.DataFrame, out: Path) -> None:
    fig = plt.figure(figsize=(15, 7), facecolor=SURFACE, layout="constrained")
    grid = fig.add_gridspec(3, 2, width_ratios=[1.15, 1])
    ax = fig.add_subplot(grid[:, 0])
    vh = np.load(chip_file)["vh"]
    ax.imshow(np.log(vh + 1.0), cmap="gray", vmin=3, vmax=6)
    ships = find_ships(vh, mask)
    ax.plot([s.col for s in ships], [s.row for s in ships], "o", ms=17, mfc="none", mec="#5fa8ff", mew=2)
    km = 2000 / PIXEL_M
    ax.plot([60, 60 + km], [960, 960], color="white", lw=3)
    ax.text(60 + km / 2, 940, "2 km", color="white", ha="center", va="bottom")
    day = pd.to_datetime(chip_file.stem.split("_")[0])
    ax.set_title(f"Mejillones bay by radar, {day.day} {day:%B %Y}: {len(ships)} large ships detected",
                 loc="left", color=INK, fontsize=13)
    ax.axis("off")

    month = counts["time"].dt.tz_localize(None).dt.to_period("M")
    monthly = counts.groupby(["site", month])["ships"].mean()
    for i, key in enumerate(["mejillones", "antofagasta", "coloso"]):
        a = fig.add_subplot(grid[i, 1], facecolor=SURFACE)
        s = monthly[key]
        s = s.reindex(pd.period_range(s.index.min(), s.index.max(), freq="M"))  # keep gaps as gaps
        a.plot(s.index.to_timestamp(), s, color=BLUE, lw=2)
        a.set_title(f"{SITES[key].name}: large ships off the port, monthly average per pass", loc="left",
                    color=INK, fontsize=12)
        a.set_ylim(0)
        a.set_xlim(pd.Timestamp("2017-01-01"), pd.Timestamp("2027-01-01"))
        a.grid(axis="y", color=GRID, lw=0.8)
        a.spines[["top", "right", "left"]].set_visible(False)
        a.spines["bottom"].set_color("#c3c2b7")
        a.tick_params(colors=MUTED, length=0)
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=110, facecolor=SURFACE)
    plt.close(fig)


def _clean(ax) -> None:
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#c9c9c9")
    ax.tick_params(colors=MUTED, length=0)


def draw_performance(growth: pd.DataFrame, copper: pd.Series, signal: pd.Series, out: Path) -> None:
    """What 100 would have become. Copper itself is the IMF monthly average, which is public."""
    start, end = growth.index[0], growth.index[-1]
    hold = copper[copper.index >= start.to_period("M")]
    hold = 100 * hold / hold.iloc[0]
    fig, (ax, low) = plt.subplots(2, 1, figsize=(13, 9), sharex=True, layout="constrained",
                                  height_ratios=[3, 1], facecolor=SURFACE)
    lines = {"Holding copper": (hold.index.to_timestamp() + pd.Timedelta(days=14), hold.to_numpy(), "#8a8a8a")}
    for name, color in MODEL_COLORS.items():
        lines[name] = (growth.index, 100 * growth[name].to_numpy(), color)
    ends = []
    for name, (x, y, color) in lines.items():
        ax.plot(x, y, color=color, lw=2, label=name, solid_capstyle="round")
        ends.append([y[-1], name, color, y[-1]])
    ends.sort()  # push the end labels apart so that they never overlap
    for a, b in zip(ends, ends[1:]):
        b[0] = max(b[0], a[0] + 9)
    for y, name, color, value in ends:
        ax.plot(end + pd.Timedelta(days=30), y, "o", color=color, ms=7, clip_on=False)
        ax.text(end + pd.Timedelta(days=50), y, f"{name}: {value:.0f}", va="center", color=INK, fontsize=11)
    ax.plot([start, end], [100, 100], color="#c9c9c9", lw=1, zorder=1)
    ax.set_xlim(start, end + pd.Timedelta(days=560))
    ax.set_xticks([pd.Timestamp(year, 1, 1) for year in range(start.year + 1, end.year + 1)],
                  range(start.year + 1, end.year + 1))
    ax.set_title("No model beat simply holding copper", loc="left", color=INK, fontsize=16, pad=26)
    ax.text(0, 1.02, f"Value of 100 invested in {start:%B %Y}, after 0.1% cost per position change",
            transform=ax.transAxes, color=MUTED, fontsize=11)
    ax.legend(loc="upper left", frameon=False, labelcolor=MUTED, ncols=3)
    _clean(ax)
    s = signal[(signal.index >= start) & (signal.index <= end)]
    low.plot(s.index, s, color=BLUE, lw=1.6)
    low.axhline(0, color="#c9c9c9", lw=1)
    low.set_title("Ships waiting at the 11 ports, compared with the previous year "
                  "(0 = normal, in standard deviations)", loc="left", color=INK, fontsize=12)
    _clean(low)
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=110, facecolor=SURFACE)
    plt.close(fig)


def port_correlation(counts: pd.DataFrame) -> pd.DataFrame:
    weeks = pd.date_range("2018-01-05", counts["time"].max().tz_localize(None), freq="W-FRI")
    keys = [k for k in SITES if k in set(counts["site"])]
    return pd.DataFrame({SITES[k].name: weekly_signal(counts, weeks, [k], 1) for k in keys}).corr()


def draw_correlation(corr: pd.DataFrame, out: Path) -> None:
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("div", ["#dc3c3d", "#efefef", "#257de0"])
    values = corr.to_numpy()
    n = len(corr)
    average = values[np.triu_indices(n, 1)].mean()
    shown = np.where(np.tri(n, k=-1, dtype=bool), values, np.nan)[1:, :-1]
    fig, ax = plt.subplots(figsize=(10, 8), layout="constrained", facecolor=SURFACE)
    ax.imshow(shown, cmap=cmap, vmin=-1, vmax=1)
    for i, j in zip(*np.nonzero(~np.isnan(shown))):
        ax.text(j, i, f"{shown[i, j]:.1f}".replace("-0.0", "0.0"), ha="center", va="center", color=INK)
    ax.set_xticks(range(n - 1), corr.columns[:-1], rotation=40, ha="right", color=MUTED)
    ax.set_yticks(range(n - 1), corr.index[1:], color=MUTED)
    ax.tick_params(length=0)
    ax.spines[:].set_visible(False)
    ax.set_title(f"Queues at different ports have little in common (average {average:.2f})", loc="left",
                 color=INK, fontsize=15, pad=26)
    ax.text(0, 1.02, "Correlation of weekly ship signals since 2018. 1 = move together, 0 = unrelated.",
            transform=ax.transAxes, color=MUTED, fontsize=11)
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=110, facecolor=SURFACE)
    plt.close(fig)


def draw_ports(folder: Path, masks, out: Path) -> None:
    """The latest pass over every port in which at least one large ship was found."""
    fig, axes = plt.subplots(3, 4, figsize=(16, 12.5), layout="constrained", facecolor=SURFACE)
    for ax in axes.flat:
        ax.axis("off")
    for ax, (key, site) in zip(axes.flat, SITES.items()):
        for file in sorted((folder / key).glob("*.npz"))[::-1]:
            with np.load(file) as chip:
                vh = chip["vh"]
            vh = vh[:masks[key].shape[0], :masks[key].shape[1]]
            ships = find_ships(vh, masks[key])
            if ships:
                break
        size = min(vh.shape)  # a square window around the ships
        r0 = int(np.clip(np.mean([s.row for s in ships]) - size / 2, 0, vh.shape[0] - size))
        c0 = int(np.clip(np.mean([s.col for s in ships]) - size / 2, 0, vh.shape[1] - size))
        ax.imshow(np.log(vh[r0:r0 + size, c0:c0 + size] + 1.0), cmap="gray", vmin=3, vmax=6)
        seen = [(s.col - c0, s.row - r0) for s in ships if 0 <= s.col - c0 < size and 0 <= s.row - r0 < size]
        ax.plot(*zip(*seen), "o", ms=13, mfc="none", mec="#5fa8ff", mew=2)
        ax.set_title(f"{site.name}, {pd.to_datetime(file.stem[:8]):%b %Y}", loc="left", color=INK, fontsize=13)
    axes.flat[-1].text(0, 0.62, "Sentinel-1 radar", fontsize=17, color=INK)
    axes.flat[-1].text(0, 0.32, "Each square is one satellite pass.\nBlue circles are ships of 140 m\nor longer "
                       "found by the detector.", fontsize=12.5, color=MUTED)
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=90, facecolor=SURFACE)
    plt.close(fig)
