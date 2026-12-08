"""Central configuration: paths, calibration targets and model parameters.

Every number here is a *calibration target* for the synthetic data generator
(see generate_data.py). The proportions are aligned with published MoRTH
"Road Accidents in India" distributions; the city layout is modelled on
Dehradun, Uttarakhand. Nothing in this repository is real police or sensor data.
"""
from pathlib import Path

# --------------------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
OUT_TABLES = ROOT / "outputs" / "tables"
OUT_FIGURES = ROOT / "outputs" / "figures"
SQL_DIR = ROOT / "sql"
WAREHOUSE_DB = ROOT / "outputs" / "traffic_dw.sqlite"

SEED = 42
START, END = "2022-01-01", "2024-12-31"          # 1,096 days
YEARS = [2022, 2023, 2024]

# --------------------------------------------------------------------------- accident totals
ACCIDENTS_PER_YEAR = {2022: 3012, 2023: 3198, 2024: 3390}   # 9,600 valid records
FATAL_PER_YEAR = {2022: 268, 2023: 290, 2024: 306}          # 864 fatal accidents
SERIOUS_TOTAL = 2784                                        # 29.0 %
MINOR_TOTAL = 5952                                          # 62.0 %
INJECTED_DEFECTS = 242                                      # raw rows = 9,842

MONTH_SHARE = [9.2, 7.4, 7.6, 7.5, 8.1, 8.3, 9.6, 9.4, 7.9, 8.4, 7.9, 8.7]   # % Jan..Dec
MONTH_FATAL_RATE = [.118, .095, .082, .078, .080, .085, .096, .094, .082, .086, .098, .122]
HOUR_SHARE = [1.6, 1.4, 1.3, 1.2, 1.3, 1.7, 2.1, 3.4, 5.2, 6.6, 6.5, 5.8,
              4.9, 4.4, 4.1, 4.1, 5.0, 7.4, 8.6, 8.1, 7.1, 4.3, 2.3, 1.6]      # % 00..23 h
DOW_SHARE = [14.3, 14.3, 14.3, 14.3, 14.3, 16.4, 12.1]                        # % Mon..Sun

# time bands used in the severity analysis (hour -> band)
TIME_BANDS = {
    "Night (22-05)": [22, 23, 0, 1, 2, 3, 4, 5],
    "Morning (06-08)": [6, 7, 8],
    "Morning peak (09-11)": [9, 10, 11],
    "Afternoon (12-16)": [12, 13, 14, 15, 16],
    "Evening peak (17-20)": [17, 18, 19, 20],
    "Late evening (21)": [21],
}
# fatality-rate multiplier per band relative to the network rate (9.0 %)
BAND_FATAL_MULT = {"Night (22-05)": 1.69, "Morning (06-08)": 1.05, "Morning peak (09-11)": 0.90,
                   "Afternoon (12-16)": 1.00, "Evening peak (17-20)": 0.93, "Late evening (21)": 1.15}
PEAK_HOURS = [9, 10, 11, 17, 18, 19, 20]

# --------------------------------------------------------------------------- junctions
# name, zone, 3-yr accidents, 3-yr fatal accidents, mean AADT (veh/day), map x, map y, road type
JUNCTIONS = [
    ("ISBT Junction", "South", 712, 74, 68400, .38, .80, "Arterial"),
    ("Saharanpur Chowk", "West", 668, 61, 63900, .33, .56, "Arterial"),
    ("Prince Chowk", "Central", 641, 52, 55400, .47, .58, "Arterial"),
    ("Jogiwala Chowk", "East", 598, 58, 49600, .80, .70, "Sub-arterial"),
    ("Rispana Bridge", "South", 571, 55, 63500, .62, .68, "Arterial"),
    ("Clock Tower (Ghantaghar)", "Central", 547, 31, 58900, .50, .50, "Arterial"),
    ("Ballupur Chowk", "West", 512, 43, 59800, .28, .42, "Arterial"),
    ("Mohkampur Flyover", "South", 489, 57, 44200, .76, .80, "Sub-arterial"),
    ("Survey Chowk", "Central", 455, 29, 51800, .56, .47, "Sub-arterial"),
    ("Kargi Chowk", "South", 431, 40, 40900, .50, .78, "Sub-arterial"),
    ("Dilaram Chowk", "North", 358, 28, 48300, .55, .36, "Sub-arterial"),
    ("Lal Pul", "West", 336, 30, 47500, .30, .65, "Sub-arterial"),
    ("Premnagar Chowk", "West", 228, 24, 42600, .12, .44, "Sub-arterial"),
    ("Sahastradhara Crossing", "East", 302, 27, 38900, .82, .40, "Collector"),
    ("Ladpur (Raipur Road)", "East", 344, 38, 35100, .74, .52, "Collector"),
    ("Nehru Colony", "Central", 281, 20, 31600, .58, .60, "Collector"),
    ("Araghar Chowk", "Central", 302, 23, 39500, .54, .56, "Collector"),
    ("Bindal Bridge", "North", 244, 18, 33800, .42, .44, "Collector"),
    ("Kishan Nagar Chowk", "North", 227, 19, 32900, .36, .46, "Collector"),
    ("Mussoorie Diversion", "North", 251, 36, 24800, .52, .16, "Collector"),
    ("Balliwala Chowk", "Central", 272, 21, 36700, .35, .52, "Collector"),
    ("Niranjanpur Mandi", "South", 308, 31, 35600, .30, .72, "Collector"),
    ("Majra (Shimla Bypass)", "West", 276, 29, 34200, .22, .78, "Collector"),
    ("Jakhan (Rajpur Road)", "North", 247, 20, 34500, .58, .26, "Collector"),
]
CAPACITY_VPH = {"Arterial": 5400, "Sub-arterial": 4500, "Collector": 3600}   # HCM-style planning values
# bounding box used to convert map coordinates to lat/lon and to validate records
LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = 30.22, 30.42, 77.92, 78.12
GPS_JITTER_DEG = 0.0011   # ~120 m standard deviation around the junction centre

# zone-level severity targets (minor, serious, fatal) - consistent with the junction list
ZONE_SEVERITY = {"Central": (1622, 700, 176), "South": (1484, 770, 257), "West": (1243, 590, 187),
                 "North": (852, 354, 121), "East": (751, 370, 123)}

# category totals: (label, accidents, fatal accidents)
WEATHER = [("Clear", 5520, 397), ("Rain", 2285, 238), ("Fog", 1162, 172), ("Hail / Other", 633, 57)]
ROAD = [("Dry", 5894, 466), ("Wet", 2621, 252), ("Damaged / Under repair", 1085, 146)]
VEHICLE = [("Two-wheeler", 4416, 424), ("Car", 2592, 133), ("Auto / Taxi", 1056, 61),
           ("Bus / Truck", 864, 156), ("Pedestrian / Cycle", 672, 90)]
# seasonal preference weights (Jan..Dec) used when drawing the weather category without replacement
WEATHER_MONTH_WEIGHT = {
    "Fog": [9, 4, 1, .3, .2, .2, .3, .3, .4, 1, 5, 10],
    "Rain": [.5, .6, .8, 1, 1.5, 4, 9, 9, 5, 1.2, .4, .4],
    "Hail / Other": [2, 2.5, 3, 3, 2.5, 1.5, 1, 1, 1, 1, 1.5, 2],
}
DAMAGED_ZONE_WEIGHT = {"South": 1.8, "West": 1.6, "Central": 0.8, "North": 0.7, "East": 0.9}

# --------------------------------------------------------------------------- traffic sensors
TRAFFIC_GROWTH_PER_YEAR = 0.09        # +18 % between 2022 and 2024
TRAFFIC_NOISE_SD = 0.08
SENSOR_GAP_RATE = 0.024               # share of hourly rows blanked out for imputation testing

# --------------------------------------------------------------------------- scoring
SEVERITY_WEIGHTS = {"Minor": 1, "Serious": 4, "Fatal": 12}                  # SWAS
CHI_WEIGHTS = {"accidents": 0.5, "fatal": 0.3, "aadt": 0.2}                 # Composite Hotspot Index
LOS_THRESHOLDS = [(0.35, "A"), (0.55, "B"), (0.75, "C"), (0.90, "D"), (1.00, "E")]   # CI upper bounds; else F
KDE_BANDWIDTH_M = 250
