# Power BI dashboard (six pages)

The `.pbix` file is built in Power BI Desktop from the star schema and is not versioned here
(binary). Rebuild it in about 20 minutes with these steps.

## 1. Connect
* **Get Data > MySQL** (`traffic_dw`) or **Get Data > ODBC/SQLite** pointing at `outputs/traffic_dw.sqlite`,
  or simply import the CSVs in `data/processed/` and `outputs/tables/` (Folder connector).
* Import `dim_location`, `dim_date`, `dim_time`, `dim_weather`, `dim_vehicle`, `fact_accidents`, `fact_traffic_hourly`.
* Mark `dim_date` as the date table (`full_date`).

## 2. Model
Single-direction, one-to-many relationships from each dimension key to the two fact tables.
Paste the measures from [`measures.dax`](measures.dax) into a `_Measures` table.

## 3. Pages and visuals
| Page | Visuals | Measures / fields |
|---|---|---|
| Overview | 5 KPI cards, accidents by month (line), severity donut, zone bar | Total Accidents, Fatal Accidents, Persons Killed, AADT, Fatality Rate % |
| Hotspots | Map (bubble size = Total Accidents, colour = CHI), top-10 table, AADT vs accidents scatter | CHI, CHI Rank, Accidents per Million Vehicles, Pearson r |
| Severity | Stacked bar by zone, vehicle-type bar with FR line, time-band clustered bar | SWAS, Fatality Rate %, Fatality Multiplier |
| Weather & Road | Weather bar + FR line, road-condition bar, weather x road matrix | Fatality Multiplier |
| Peak Hours | Junction x hour matrix (conditional colour = Mean Congestion Index), LOS table, peak-share cards | Level of Service, Hours CI >= 0.85, Peak Hour Accident Share % |
| Recommendations | Table bound to `outputs/tables/m7_recommendations.csv`, with bookmark buttons to the evidence pages | - |

Slicers on every page: Year, Zone, Severity, Weather (synced). Theme: blue `#1F5AA6`, orange `#E67E22`, red `#C0392B`.
