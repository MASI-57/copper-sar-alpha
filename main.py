"""python main.py <test | daily | macro | charts | update | report>"""
import argparse
import datetime as dt

import numpy as np
import pandas as pd

from config import CHIPS, DATA, FIRST_DAY, FIRST_PORTS, OUTPUT
from src import backtest, daily, evaluate, macro, signal


def counts() -> pd.DataFrame:
    return pd.read_csv(DATA / "ship_counts.csv", parse_dates=["time"])


def pier_visits() -> pd.DataFrame:
    """Escondida's pier, in the same shape as a port: 1 if a ship is there, otherwise 0."""
    df = pd.read_csv(DATA / "coloso_berth.csv", parse_dates=["time"])
    return df.assign(site="pier", ships=df["occupied"])


def daily_prices() -> pd.Series:
    path = DATA / "copper_price_daily.csv"
    if not path.exists():
        raise SystemExit(f"Put a daily copper price file at {path} first. README.md explains how.")
    return daily.load_daily_prices(path)


def test_macro() -> None:
    """Compare price, macro and ship models (SPEC.md). Needs your own price file too."""
    factors = pd.read_csv(DATA / "macro_daily.csv", index_col="date", parse_dates=True)
    tests, trades, growth, same_week, _ = macro.run(daily_prices(), counts(), factors)
    OUTPUT.mkdir(exist_ok=True)
    tests.to_csv(OUTPUT / "macro_tests.csv")
    trades.to_csv(OUTPUT / "macro_backtest.csv")
    growth.round(4).to_csv(OUTPUT / "macro_growth.csv", index_label="week")
    same_week.round(4).to_csv(OUTPUT / "macro_same_week.csv")
    pd.set_option("display.width", 250)
    print("MACRO COMPARISON (exploratory, rules in SPEC.md)")
    print(tests.to_string(float_format=lambda v: f"{v:.3f}"))
    print("\nBACKTEST, weekly trades (1.0 = 100%)")
    print(trades.to_string(float_format=lambda v: f"{v:.3f}"))
    print("\nShare of the same week's copper move explained")
    print(same_week.to_string(float_format=lambda v: f"{v:.1%}"))


def test_daily() -> None:
    """Run the daily price test in SPEC.md. Needs your own price file, see README.md."""
    results, trades, ships = daily.run(daily_prices(), counts(), pier_visits())
    OUTPUT.mkdir(exist_ok=True)
    results.to_csv(OUTPUT / "daily_test_results.csv")
    trades.to_csv(OUTPUT / "daily_backtest.csv")
    ships.rename("signal").to_csv(DATA / "weekly_signal.csv", index_label="week")
    pd.set_option("display.width", 250)
    print("DAILY PRICE TEST (rules in SPEC.md)")
    print(results.to_string(float_format=lambda v: f"{v:.3f}"))
    print("\nBACKTEST, weekly trades (1.0 = 100%)")
    print(trades.to_string(float_format=lambda v: f"{v:.3f}"))
    print("\nVerdict:", "the main signal PASSED" if results["passed"].iloc[0] else "the main signal did not pass")


def test() -> None:
    """Rebuild the monthly signals from the saved counts, then run those tests and the backtest."""
    sig = signal.monthly_signal(counts().query("site in @FIRST_PORTS"))
    sig.to_csv(DATA / "monthly_signal.csv")
    pier = signal.monthly_signal(pier_visits())["pier"]
    price = evaluate.load_prices(DATA / "copper_price_imf.csv")

    OUTPUT.mkdir(exist_ok=True)
    pd.set_option("display.width", 250)
    results = evaluate.run_all(sig, price, pier)
    results.to_csv(OUTPUT / "test_results.csv")
    print("TESTS (rules in SPEC.md)")
    print(results.to_string(float_format=lambda v: f"{v:.3f}"))
    trades = backtest.run(price, sig["main"], pier)
    trades.to_csv(OUTPUT / "backtest.csv")
    print("\nBACKTEST (1.0 = 100%)")
    print(trades.to_string(float_format=lambda v: f"{v:.3f}"))
    passed = results["passed"].iloc[[0, -1]].any()
    print("\nVerdict:", "a radar signal PASSED" if passed else "no radar signal passed")


def update(start: dt.date, end: dt.date) -> None:
    """Download radar cut-outs, align them and recount the ships."""
    from src import alignment, berth, catalog, chips, detect
    cat = catalog.build_catalog(start, end)
    cat.to_csv(DATA / "catalog.csv", index=False)
    skipped = chips.download_chips(cat, CHIPS)
    print(f"{len(cat)} scenes listed, {len(skipped)} unusable")
    off = {f: total for f, (total, left) in alignment.find_shifts(CHIPS).items()
           if max(map(abs, left)) >= 2}
    print(f"re-reading {len(off)} misplaced scenes")
    chips.refetch_shifted(cat, off, CHIPS)
    lost = [f for f, (_, left) in alignment.find_shifts(CHIPS).items() if max(map(abs, left)) >= 2]
    print(f"discarding {len(lost)} scenes that could not be aligned")
    for f in lost:
        f.unlink()
    masks = detect.load_masks(CHIPS, cat)
    np.savez_compressed(DATA / "water_masks.npz", **masks)
    detect.count_all(CHIPS, masks).to_csv(DATA / "ship_counts.csv", index=False)
    berth.berth_occupancy(CHIPS).to_csv(DATA / "coloso_berth.csv", index=False)
    macro.download(DATA / "macro_daily.csv")


def charts() -> None:
    """Draw the charts that need only the files in this repository."""
    from src import report
    growth = pd.read_csv(OUTPUT / "macro_growth.csv", index_col="week", parse_dates=True)
    ships = pd.read_csv(DATA / "weekly_signal.csv", index_col="week", parse_dates=True)["signal"]
    copper = evaluate.load_prices(DATA / "copper_price_imf.csv")
    report.draw_performance(growth, copper, ships, OUTPUT / "performance.png")
    report.draw_correlation(report.port_correlation(counts()), OUTPUT / "port_correlation.png")


def draw() -> None:
    """Draw the radar pictures. Needs the downloaded radar data."""
    from src import report
    files = sorted((CHIPS / "mejillones").glob("*.npz"))
    if not files:
        raise SystemExit("Run `python main.py update` first: the picture needs the radar data.")
    masks = np.load(DATA / "water_masks.npz")
    report.draw(files[-1], masks["mejillones"], counts(), OUTPUT / "overview.png")
    report.draw_ports(CHIPS, masks, OUTPUT / "ports.png")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["test", "daily", "macro", "charts", "update", "report"])
    p.add_argument("--start", type=dt.date.fromisoformat, default=FIRST_DAY)
    p.add_argument("--end", type=dt.date.fromisoformat, default=dt.date.today())
    a = p.parse_args()
    commands = {"test": test, "daily": test_daily, "macro": test_macro, "charts": charts, "report": draw,
                "update": lambda: update(a.start, a.end)}
    commands[a.command]()


if __name__ == "__main__":
    main()
