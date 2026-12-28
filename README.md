# copper-sar-alpha

> Eleven copper ports, nearly ten years of satellite radar, and one question fixed in advance: do
> ships waiting offshore carry information about the copper price?

![ports](https://img.shields.io/badge/ports-11_in_Chile_and_Peru-257de0)
![radar passes](https://img.shields.io/badge/radar_passes-6%2C248-257de0)
![years](https://img.shields.io/badge/years-2017_to_2026-257de0)
![rules](https://img.shields.io/badge/test_rules-written_first-00b894)

An open research pipeline that turns raw Sentinel-1 radar into a weekly measure of ship queues at
the ports that serve Escondida, Collahuasi, Antamina, Cerro Verde and other large copper mines, and
then tests it against the copper price. "SAR" is the type of radar.

- **Real measurements.** 6,248 port observations from public radar images, not a proxy built from prices.
- **Checked counts.** Morning and evening passes, taken independently, are compared at every port.
- **Rules before results.** Each test was written down in [SPEC.md](SPEC.md) before it was run, with
  past-only forecasts, trading costs and a test against luck.
- **Reproducible.** Code, counts, scene list and result tables are all here.

![All eleven ports seen by radar](output/ports.png)

*Blue circles are ships found by the detector. The [results of the price tests](#results) are below.*

## Status

| Part | State | What exists |
|---|---|---|
| Port coverage | complete | 11 ports with their waiting areas, 2017 to 2026 |
| Ship detection | complete | ships of 140 m or longer, every image aligned to a fixed coastline |
| Escondida pier monitor | complete | ship or no ship at the mine's own pier, per pass |
| Quality checks | complete | morning against evening, sea roughness, pier agreement |
| Price tests | complete | monthly and weekly, with and without macro data: [no predictive edge found](#results) |
| Version 2 | ideas | [new questions for the same data](#what-version-2-would-test) |

## How it works

```mermaid
flowchart LR
    subgraph space [From space]
        A[Sentinel-1 radar<br/>6,248 port images] --> B[Line up every image<br/>with the same coast]
        B --> C[Find ships of<br/>140 m or longer]
    end
    subgraph signal [Signal]
        C --> D[Compare with the<br/>past year, port by port]
        D --> E[One weekly number<br/>for all ports]
    end
    subgraph testing [Test]
        F[Copper price] --> G
        E --> G{Better than<br/>price alone?}
        G --> H[3 checks,<br/>all needed]
    end
```

The order matters. Ships are counted first, without looking at prices. Each forecast then uses only
what was known on that day, and is compared with what copper did afterwards.

## Why radar?

Radar works at night and through cloud, so fog on this coast doesn't leave gaps. Metal ships shine
brightly against the dark sea, which makes them easier to find than in an ordinary photo.

## Ports

| Port | Country | Ships copper from |
|---|---|---|
| Puerto Coloso | Chile | Escondida |
| Antofagasta | Chile | Several mines, including copper cathode |
| Mejillones | Chile | Several mines; also acid, coal and general cargo |
| Punta Patache | Chile | Collahuasi; salt and coal terminals nearby |
| Caldera | Chile | Candelaria |
| Los Vilos | Chile | Los Pelambres |
| Quintero | Chile | Andina and Los Bronces; also coal, oil and gas |
| Matarani | Peru | Cerro Verde, Las Bambas, Antapaccay, Constancia |
| Ilo | Peru | Southern Copper |
| Ilo South | Peru | Quellaveco, since September 2022 |
| Huarmey | Peru | Antamina |

Every zone includes the area offshore where ships wait for a berth.

## Why the counts can be trusted

- The morning and evening satellite passes are independent looks at the same port. Their monthly
  averages correlate at 0.93 for Mejillones, 0.78 for Antofagasta and 0.70 for Puerto Coloso, and
  between 0.47 and 0.77 for the newer ports. Ilo South is the exception (0.15): ships rarely wait there.
- Counts are almost unrelated to how rough the sea is (correlations between -0.07 and 0.15).
- At Escondida's pier, passes split into two clear groups, ship or no ship, with almost nothing in
  between. Passes about 11 hours apart agree 87% of the time, against 61% expected by chance.
- Images from before March 2020 place this coast about 1.1 km from its true position. Every image is
  re-aligned to a fixed reference, so the correction in 2020 doesn't look like a change in shipping.
  Images that could not be aligned (191 of 6,439) were dropped.

## Safeguards

| Safeguard | Mistake it prevents |
|---|---|
| Rules written in [SPEC.md](SPEC.md) before prices are joined | Changing the test until it works |
| Forecasts use past data only | Knowing the future by accident |
| One day between signal and trade | Trading on images that had not arrived yet |
| Price-only model as the benchmark | Taking credit for a price trend |
| Time-shifted copies of the ship signal | Mistaking luck for skill |
| Stricter limits after each failed attempt | Passing by trying often enough |
| Every image matched to a fixed coastline | Reading a mapping change as a change in shipping |
| Failed tests and corrections stay published | Showing only the good results |

```mermaid
flowchart TD
    A[New idea] --> B[Write the rules in SPEC.md]
    B --> C[Run the test once]
    C --> D{R² above zero?}
    D -->|no| X[Report the failure]
    D -->|yes| E{Clark-West p<br/>below the limit?}
    E -->|no| X
    E -->|yes| F{Beats time-shifted<br/>copies?}
    F -->|no| X
    F -->|yes| P[Report a pass]
```

## Results

**No model passed.** Neither the ship queues nor the activity at Escondida's pier improved a copper
price forecast, one week or one month ahead, and no model beat holding copper. These signals should
not be traded.

| Question | Answer | Out-of-sample R² |
|---|---|---:|
| Do ships predict next week's price? | No | -0.002 |
| Do ships predict next month's price? | No | -0.014 |
| Does macro data predict next week's price? | No | -0.011 |
| Do ships add anything to macro? | No | -0.002 |

An out-of-sample R² below zero means the forecast got worse.

![Value of 100 invested from August 2019 to December 2026](output/performance.png)

*The models trade weekly. The holding line uses public monthly average prices, so it is smoother.*

### Why there was no signal

**The queues have little in common.** If a shortage of copper were building up, several ports should
change together. They don't: the average correlation between two ports is 0.01. That points to local
causes, such as weather, repairs or how one terminal plans its ships. Averaging eleven ports then
mostly averages noise.

![Correlation between the ports](output/port_correlation.png)

**The link to the price is tiny in both directions.** The ship signal has a correlation of 0.09 with
copper's move in the week before and 0.03 with the week after.

Three further reasons are likely, but this data can't prove them:

- A queue is ambiguous. It can mean strong exports, or a port that is stuck.
- Radar sees ships, not cargo. Several of these ports also handle coal, acid, salt or oil.
- Copper trades worldwide on interest rates, Chinese demand and stocks. News about a mine or port may
  reach traders well before a queue shows up in a satellite image.

### Does macro help?

Four public series were chosen in advance: the US dollar, the Chinese yuan, the VIX fear index and
Brent oil. They are kept apart from the ship signal, so they can't hide its result or carry it.

| Model, 385 weeks, 2019-2026 | Direction right | Return per year | Sharpe |
|---|---:|---:|---:|
| Price only | 50% | -1.2% | -0.05 |
| Price + ships | 50% | -5.4% | -0.21 |
| Price + macro | 53% | -0.7% | -0.03 |
| Price + macro + ships | 53% | -0.3% | -0.01 |
| *Holding copper* | 55% of weeks up | 10.3% | 0.41 |

Macro accounts for 29% of copper's move in the same week, against 1% for ships, but did not forecast the next. The small differences between
the models are noise: correcting the ship counts at one port moved "price + ships" from -9.0% to
-5.4%. This comparison is exploratory, because the same years had already been used for other tests.

### All test results

#### Daily prices: eleven ports

| Test | Forecasts | Out-of-sample R² vs benchmark | Clark-West p | Placebo p | Passed |
|---|---:|---:|---:|---:|---|
| **Main test: all ports, 1 week** | 385 | -0.002 | 0.61 | 0.26 | No |
| All ports, 4 weeks | 379 | -0.009 | 0.99 | 0.42 | No |
| First three ports, 1 week | 385 | -0.001 | 0.34 | 0.23 | No |
| Eight new ports, 1 week | 384 | -0.003 | 0.93 | 0.46 | No |
| Escondida's pier, 1 week | 385 | -0.000 | 0.38 | 0.16 | No |

A pass needed an R² above zero and both p-values below 0.0167. Trading on Escondida's pier returned
-0.8% per year. The price-only rule returned -0.7% per year over 1,301 weeks since 2002.

#### Monthly prices: first three ports

| Test | Forecasts | Out-of-sample R² vs benchmark | Clark-West p | Placebo p | Passed |
|---|---:|---:|---:|---:|---|
| **Main test: all ports, 1 month** | 76 | -0.014 | 0.25 | 0.62 | No |
| Antofagasta only, 1 month | 54 | -0.021 | 0.45 | 0.70 | No |
| Puerto Coloso only, 1 month | 76 | -0.022 | 0.85 | 0.74 | No |
| Mejillones only, 1 month | 76 | -0.003 | 0.37 | 0.21 | No |
| All ports, 3 months | 72 | -0.043 | 0.58 | 0.82 | No |
| All ports, 1 month, without 2020-21 | 52 | -0.059 | 0.38 | 0.86 | No |
| **Follow-up: ship at Escondida's pier, 1 month** | 76 | -0.004 | 0.38 | 0.20 | No |

The follow-up was added after the main test failed, so it had to meet a stricter limit.

These numbers were recalculated after a correction: in 2026, a new satellite's images had caused part
of the shoreline at Ilo to be counted as ships. No conclusion changed. [SPEC.md](SPEC.md) has the
results before and after.

#### Monthly backtest since 2000

A simple rule: buy if the forecast is up, sell short if it is down, paying 0.1% per position change.

| Model, with a one-month wait | Period | Months | Direction right | Return per year | Sharpe |
|---|---|---:|---:|---:|---:|
| Price only | 2000-2026 | 321 | 49% | 0.9% | 0.04 |
| *Buy and hold* | 2000-2026 | 321 | 56% | 7.4% | 0.35 |
| Price only | 2020-2026 | 74 | 51% | 13.8% | 0.84 |
| Price + ships | 2020-2026 | 74 | 43% | -0.1% | -0.01 |
| Price + Escondida's pier | 2020-2026 | 74 | 45% | 0.6% | 0.04 |
| *Buy and hold* | 2020-2026 | 74 | 55% | 10.9% | 0.65 |

- Since 2000 the price-only model has been no better than a coin flip. Its good run since 2020 is
  short and does not hold over the longer period.
- Adding ships or the pier made the rule worse.
- The radar models start in 2020 because usable radar images of these ports start in 2017 and the
  model first needs past data to learn from. No satellite backtest from 2000 is possible.
- `output/backtest.csv` also has versions without the wait. They look much better (Sharpe about 1.0
  since 2000), but that comes from using monthly average prices, which nobody can trade at.

## What version 2 would test

These are untested ideas, not findings. Each would need its own rules, written first, and data that
has not been used yet.

- **Physical targets instead of price.** Do the counts track monthly copper exports from Chile and
  Peru? That is closer to what the radar measures.
- **Which ships carry copper.** Ship-tracking (AIS) data could separate copper carriers from coal,
  acid and oil ships.
- **Ports weighted by copper shipped**, instead of all counting equally.
- **Single events.** What do queues look like around strikes, storms and port closures?

## Limits

- Except at Escondida's pier, only ships off the port are counted. Ships tied up merge with the pier
  on radar, and a strip about 60 m wide along the shore is left out.
- A few tightly packed small boats can still pass for one large ship, for example in Ilo's harbour.
- The cut between "ship" and "no ship" at Escondida's pier is set once from all years together.
- Radar can't see cargo. Mejillones also handles coal, acid and general cargo.
- About nine years of data can only reveal a fairly strong link. A weak one could still exist.
- An effect that fades within a day would be missed, because trades start the day after the signal.
- Coverage is uneven. Los Vilos has almost no evening passes before 2025.
- Antofagasta has gaps in 2023 and 2024, when few images covered the whole port.

## Run it

You need Python 3.10 or newer. No account or key is needed.

On a Mac, double-click `run_on_mac.command`. It installs what it needs inside this folder and runs
the tests. Or use a terminal:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python main.py test      # monthly tests and backtest from the saved counts, in seconds
python main.py daily     # daily price test, needs your own price file (see below)
python main.py macro     # macro comparison, needs the same price file
python main.py charts    # redraw the charts
python main.py update    # download the radar data again and recount (about 15 GB)
python main.py report    # redraw the radar pictures (needs the radar data)
python -m pytest         # check the code
```

**Daily prices** are not included, because Investing.com does not allow its data to be republished.
Download "Copper Futures Historical Data" there and save it as `data/copper_price_daily.csv`. It needs
a `Date` column like 12/28/2026 and a `Price` column.

`update` doesn't refresh prices: replace `data/copper_price_imf.csv` with the current file from the
source below.

## Files

| Path | Purpose |
|---|---|
| `main.py` | the commands above |
| `config.py` | ports, satellite tracks, detection limits and test rules |
| `SPEC.md` | the test rules, in words |
| `src/catalog.py`, `src/chips.py` | find radar scenes and cut out the ports |
| `src/alignment.py` | correct position errors |
| `src/detect.py`, `src/berth.py` | find ships at sea and at Escondida's pier |
| `src/signal.py` | turn counts into monthly signals |
| `src/evaluate.py`, `src/backtest.py`, `src/daily.py` | the tests and the backtests |
| `src/macro.py` | the macro comparison |
| `src/report.py` | the charts and radar pictures |
| `data/catalog.csv` | every radar scene used |
| `data/ship_counts.csv`, `data/coloso_berth.csv` | results per satellite pass, 2017 to 2026 |
| `data/copper_price_imf.csv` | monthly copper price |
| `data/macro_daily.csv` | dollar, yuan, VIX and Brent oil, daily |
| `output/` | result tables, charts and radar pictures |

The radar cut-outs (about 15 GB) are too large for the repository. `update` downloads them again.

## Sources

- Radar: contains modified Copernicus Sentinel data 2017-2026, read from the
  [public archive on AWS](https://registry.opendata.aws/sentinel-1/).
- Prices: International Monetary Fund, Primary Commodity Prices, through
  [datasets/commodity-prices](https://github.com/datasets/commodity-prices). Copper column only.
  The IMF asks commercial users to request permission.
- Macro: [exchange-rates](https://github.com/datasets/exchange-rates) (Federal Reserve),
  [finance-vix](https://github.com/datasets/finance-vix) (CBOE) and
  [oil-prices](https://github.com/datasets/oil-prices) (US Energy Information Administration), all
  released into the public domain.
- The idea of testing a radar signal under rules fixed in advance was inspired by
  [bassdav2/sar-stockpile-alpha](https://github.com/bassdav2/sar-stockpile-alpha), which studies iron
  ore stockpiles in China. No code or port outlines were taken from it.

## License

The code and the ship counts are released under the [MIT License](LICENSE). Data from other sources
keeps its own terms: the copper prices from the IMF, the macro series and the Copernicus Sentinel
radar data. See [Sources](#sources).
