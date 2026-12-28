"""Settings: ports, satellite tracks, dates, detection limits and test rules."""
from dataclasses import dataclass
import datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CHIPS = DATA / "chips"          # downloaded radar cut-outs, not in the repository
OUTPUT = ROOT / "output"

# --- Ports ---
PIXEL_M = 10


@dataclass(frozen=True)
class Site:
    key: str
    name: str
    bbox: tuple[float, float, float, float]  # lon_min, lat_min, lon_max, lat_max
    role: str
    tracks: tuple[int, int] = (54, 47)       # one morning and one evening satellite track
    utm: str = "EPSG:32719"                  # map projection, in metres


SITES = {
    s.key: s
    for s in [
        Site("coloso", "Puerto Coloso", (-70.500, -23.785, -70.455, -23.740),
             "Escondida's own concentrate terminal"),
        Site("antofagasta", "Antofagasta", (-70.470, -23.700, -70.390, -23.615),
             "Mixed port, including copper cathode"),
        Site("mejillones", "Mejillones", (-70.500, -23.110, -70.350, -23.020),
             "Bay with copper, acid, coal and general cargo"),
        Site("patache", "Punta Patache", (-70.270, -20.850, -70.170, -20.740),
             "Collahuasi; salt and coal terminals nearby"),
        Site("caldera", "Caldera", (-70.900, -27.090, -70.790, -27.000),
             "Candelaria (Punta Padrones)", (156, 120)),
        Site("los_vilos", "Los Vilos", (-71.580, -31.950, -71.480, -31.850),
             "Los Pelambres (Punta Chungo)", (156, 18)),
        Site("quintero", "Quintero", (-71.580, -32.800, -71.470, -32.700),
             "Ventanas: Andina and Los Bronces; also coal, oil and gas", (156, 18)),
        Site("matarani", "Matarani", (-72.190, -17.070, -72.050, -16.970),
             "Cerro Verde, Las Bambas, Antapaccay, Constancia", (127, 47)),
        Site("ilo", "Ilo", (-71.430, -17.690, -71.320, -17.500),
             "Southern Copper", (127, 47)),
        Site("ilo_engie", "Ilo South (Engie)", (-71.330, -17.870, -71.160, -17.765),
             "Quellaveco, shipping since September 2022", (127, 47)),
        Site("huarmey", "Huarmey", (-78.260, -10.140, -78.150, -10.040),
             "Antamina (Punta Lobitos)", (69, 18), "EPSG:32718"),
    ]
}
FIRST_PORTS = ("coloso", "antofagasta", "mejillones")


# --- Satellite tracks ---
@dataclass(frozen=True)
class Track:
    """A repeating Sentinel-1 ground track. Passes recur every 6 or 12 days."""

    rel_orbit: int
    direction: str
    reference: dt.date
    minutes: tuple[int, int]  # first and last UTC time as HHMM


TRACKS = {
    t.rel_orbit: t
    for t in [
        Track(47, "ASC", dt.date(2024, 3, 1), (2312, 2317)),
        Track(54, "DESC", dt.date(2024, 3, 2), (1007, 1011)),
        Track(156, "DESC", dt.date(2024, 3, 9), (1000, 1005)),
        Track(120, "ASC", dt.date(2024, 3, 6), (2319, 2323)),
        Track(18, "ASC", dt.date(2024, 3, 11), (2326, 2335)),
        Track(127, "DESC", dt.date(2024, 3, 7), (1014, 1017)),
        Track(69, "DESC", dt.date(2024, 3, 3), (1045, 1049)),
    ]
}

# (absolute orbit - offset) % 175 + 1 gives the relative orbit.
ORBIT_OFFSET = {"A": 73, "B": 27}
NEW_MISSIONS = ("C", "D")
NEW_MISSIONS_FROM = dt.date(2025, 3, 1)

FIRST_DAY = dt.date(2017, 1, 1)  # both radar channels are available here from 2017
REFERENCE_YEAR = "2021"          # passes are aligned to the first one from this year on

# --- Ship detection ---
THRESHOLD = 1.0         # natural-log brightness above local sea (about 8.7 dB in power)
MIN_LENGTH_M = 140      # radar glare adds some length, so this leaves out fishing boats and tugs
MAX_LENGTH_M = 450
MIN_PIXELS = 12
SHORE_MARGIN_PX = 6     # ignore the surf line and small alignment errors
MIN_PASSES_FOR_MASK = 15  # passes a satellite needs before its own view of the coast is used
ALWAYS_BRIGHT = 0.20    # bright in this share of passes means a pier, not a ship
BACKGROUND_PX = 81      # window for the local sea level
PIER_BOX = (slice(165, 205), slice(335, 400))  # Escondida's pier: rows, cols of the Coloso grid

# --- Tests (see SPEC.md) ---
MIN_HISTORY = 15        # earlier passes needed before a count is used
MIN_TRAIN = 36          # months of data before the first forecast
BACKTEST_START = "2000-01"
COST = 0.001            # assumed cost of each unit of position change

DAILY_SPLIT = 0.05 / 3  # significance limit of the daily test
DAILY_WINDOW = 30       # days of passes in the daily signal
DAILY_MIN_PORTS = 5
DAILY_MIN_TRAIN = 104   # weeks

# --- Macro comparison: public-domain series maintained at github.com/datasets ---
MACRO_SOURCE = "https://raw.githubusercontent.com/datasets/"
DOLLAR_AGAINST = ("Euro", "Japan", "United Kingdom", "Canada", "Switzerland", "Sweden")
