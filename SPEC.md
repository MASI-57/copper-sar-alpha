# Test specification

Written on 28 December 2026, before the ship counts were joined to any price data.

**Question.** Does the number of large ships seen by radar at Puerto Coloso, Antofagasta and
Mejillones help predict next month's copper price?

**Signal.** Each radar pass gives a count of ships 140 m or longer. The count is compared with the
previous 365 days of passes at the same port from the same direction, and expressed in standard
deviations. At least 15 earlier passes are required. The port signal is the monthly average, and the
main signal is the plain average of the ports. Nothing from the future is used.

The length limit was raised from 90 m to 140 m, and fixed piers were masked out, after looking at
radar images only. No price data had been used at that point.

**Target.** The change in the log of the IMF monthly average copper price, from month *m* to *m+1*.

**Benchmark.** A regression on a constant and this month's price change. Monthly averages trend by
construction, so a signal must beat this rather than zero.

**Main test.** Both models are re-estimated every month on past data only, starting after 36 months.
The signal passes only if all three hold:

1. its out-of-sample R² against the benchmark is above zero;
2. the Clark-West test gives p < 0.05;
3. fewer than 5% of time-shifted copies of the signal do as well.

No direction is assumed. More ships can mean more exports, or a queue caused by a disruption.

**Secondary tests, reported whatever they show.** Each port alone, a three-month horizon, and the
main test without 2020 and 2021. These cannot turn a failed main test into a pass.

## Follow-up test: Escondida's own pier

Added on 28 December 2026, after the main test had failed and before pier data was joined to prices.

**Signal.** For each pass, whether a ship is tied up at the Puerto Coloso pier (1 or 0). It is turned
into a monthly signal exactly as above. Target, benchmark and the three conditions are unchanged,
but both p-values must be below 0.025, because this is a second attempt on the same prices.

## Backtest

Added last, on 28 December 2026. It describes how the forecasts would have done and cannot turn a
failed test into a pass. Each month it goes long if the forecast is up and short if it is down, and
pays 0.1% per unit of position change. The price-only model runs from 2000. The radar models can only
run from 2020, because usable radar data starts in 2017 and the model needs past data first.

Monthly average prices make next month's change look predictable when it is not. The rows with a
one-month wait between forecast and position remove this effect, so those are the ones to judge.

## Change after the first results

The Antofagasta zone was extended south from 23.665° S to 23.700° S after the tests had been run
once, because it cut through the area where ships wait. Fifteen images there that could not be
aligned were dropped. The test rules did not change. The main test failed before the change
(out-of-sample R² -0.016) and after it (-0.014).

## Daily price test

Written on 28 December 2026, after the monthly tests had failed, and before any price in the daily
file was looked at. Only its column names, date range and number of rows had been checked. The
monthly results were already known, so this is a third attempt at the same question.

**Ports.** The first three plus eight more that ship copper: Punta Patache, Caldera, Los Vilos and
Quintero in Chile, and Matarani, Ilo, Ilo South and Huarmey in Peru. (Ilo South, the terminal of the
Quellaveco mine, was added after the rules were written but still before any daily price was seen.) Each zone includes the area offshore where
ships wait. Ship detection and the comparison with the previous 365 days are unchanged.

**Signal.** On the last trading day of each week, take every pass of the past 30 days up to the day
before. Average them per port, then average the ports. At least five ports are needed.

**Target.** The change in the log of the daily copper futures price from the close of the next
trading day to the same point one week later. Waiting a day leaves time to receive the images.

**Benchmark.** A regression on a constant and the price change over the past week.

**Main test.** Walk-forward as before, starting after 104 weeks. The same three conditions apply,
but both p-values must be below 0.0167 (0.05 divided by three attempts).

**Secondary tests, reported whatever they show.** A four-week horizon, the original three ports
alone, the eight new ports alone, and Escondida's pier. These cannot turn a failure into a pass.

**Backtest.** Long or short each week by the sign of the forecast, paying 0.1% per unit of position
change. The price-only model also runs from 2000.

This test is run once. The signal, ports and limits will not be adjusted afterwards to improve it.

## Result of the daily test

Run once on 28 December 2026: failed (out-of-sample R² -0.002, Clark-West p 0.59, placebo p 0.26).
Before the run, and before any daily price was seen, a strip of coast was cut from the Matarani zone
because the radar images showed it being counted as ships.

## Macro comparison (exploratory)

Written on 28 December 2026, after every ship test had failed on these same years and before the
macro data was joined to copper prices. It asks two questions: does macro data help, and do ships
add anything once macro is included? Because the years are not new, nothing here can count as a pass.

**Factors.** Four, chosen in advance and not swapped or tuned afterwards. Each is the log change over
the past week, up to the decision day:

1. the US dollar, as the plain average against the euro, yen, pound, Canadian dollar, Swiss franc
   and Swedish krona;
2. the Chinese yuan against the dollar, because China is the largest copper buyer;
3. the VIX index, for market fear;
4. Brent oil, for energy cost and general demand.

**Models.** Price; price + ships; price + macro; price + macro + ships. Weeks, delays, training rule
and trading rule are those of the daily price test. Every model is a plain regression, and none is
chosen or adjusted for its return.

**Comparisons.** Price + macro against price, and price + macro + ships against price + macro, with
the same three measures as before. The ship signal itself is not touched by macro data.

**Explaining, not predicting.** Separately, a regression of the past week's copper price change on the
same week's four factors shows how much of copper's movement macro accounts for. It uses information
that is only known afterwards, so it is not a forecast.

## Correction to the ship counts (28 December 2026)

Found after every test above had been run, while drawing the port pictures: in evening passes of the
new Sentinel-1D satellite, about 18 since late April 2026, parts of the shoreline south of Ilo were
counted as ships. That satellite places this coast up to about 200 m further out to sea, beyond the
edge of the water zone.

The fix was chosen before any test was repeated, without looking at prices. A pixel that is bright
in more than 20% of passes was already treated as a pier or rock, not a ship. That limit is now also
applied to each satellite's own passes, in each viewing direction, if there are at least 15 of them,
but only to bright patches that touch the shore. It applies to all ports. The detector, the signal
and the test rules are unchanged.

Two broader versions were tried first and discarded, also without looking at prices. One cut out
sheltered water where ships anchor. The other cut out offshore moorings, which made morning and
evening counts agree less. All tests are then repeated once, and the earlier results stay in this file.

### Results before and after the correction

| Test | R² before | R² after | Clark-West p before | after | Placebo p before | after | Passed |
|---|---:|---:|---:|---:|---:|---:|---|
| Monthly main test | -0.014 | -0.014 | 0.24 | 0.25 | 0.57 | 0.62 | No |
| Daily main test | -0.002 | -0.002 | 0.59 | 0.61 | 0.26 | 0.26 | No |
| Ships on top of price + macro | -0.002 | -0.002 | 0.54 | 0.55 | 0.26 | 0.25 | Cannot pass |

Weekly backtest, return per year: price + ships went from -9.0% to -5.4%, and price + macro + ships
from -2.0% to -0.3%. Models without ships did not change. No conclusion changed. The size of these
moves after a small correction shows how little weight a seven-year backtest can carry.

## Result of the macro comparison

Macro did not improve the forecast (out-of-sample R² -0.011, Clark-West p 0.31, placebo p 0.51), and
ships added nothing on top of it. The four factors account for 29% of copper's move in the same week,
which is known only afterwards. Ships account for 1%.
