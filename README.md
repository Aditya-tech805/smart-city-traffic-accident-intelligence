# Smart City Traffic & Accident Intelligence System

**Business Intelligence & Data Visualization capstone - Python, SQL, Excel, Tableau, Power BI**

An end-to-end analytics pipeline that turns three years of city traffic-sensor counts and road-accident
records into hotspot rankings, severity and weather insights, peak-hour congestion grades and a ranked,
evidence-linked list of road-safety interventions. The city model is Dehradun (24 monitored junctions,
five zones, 2022-2024). The dataset is **synthetic and seeded** (see [Data](#data)) so the whole project
reproduces bit-for-bit with one command.

![Hotspot density map](outputs/figures/06_hotspot_density_map.png)

## What it does

| Module | Question answered | Where |
|---|---|---|
| M1 Traffic Volume Analysis | How is traffic growing, by year, month, weekday and hour? | `analysis.yearly_summary`, `hourly_profile` |
| M2 Accident Hotspot Identification | Which junctions are the most dangerous once exposure (AADT) is accounted for? Composite Hotspot Index + KDE map | `junction_ranking`, `kde_density` |
| M3 Accident Severity Analysis | Where, when and for whom are crashes most often fatal? Severity-Weighted Accident Score | `severity_by_*` |
| M4 Weather & Road Condition Analysis | How much do fog, rain and damaged surfaces multiply the fatality rate? | `weather_summary`, `road_summary` |
| M5 Peak Hour Traffic Analysis | Which junctions run above capacity, and for how many hours a day? Congestion index + Level of Service | `peak_hour_summary` |
| M6 Interactive BI Dashboard | Six-page Power BI report and a Tableau density map built on a SQL star schema | [`dashboard/`](dashboard/) |
| M7 Data-driven Safety Recommendations | Seven ranked interventions, each worded from the computed evidence | `recommendations` |

## Quick start

```bash
git clone https://github.com/Aditya-tech805/smart-city-traffic-accident-intelligence.git
cd smart-city-traffic-accident-intelligence
pip install -r requirements.txt
python run_pipeline.py          # generate -> clean -> SQLite warehouse -> analyse -> charts  (about 1-2 min)
pytest -q                       # 8 checks mirroring the report's test cases
```

Outputs land in `outputs/tables/*.csv`, `outputs/figures/*.png` and `outputs/traffic_dw.sqlite`.
`python run_pipeline.py --skip-generate` reuses the committed raw data.

## Key results (2022-2024, 9,600 accidents)

| Finding | Value |
|---|---|
| Accidents / fatal accidents / persons killed | 9,600 / 864 (9.0 %) / 1,101 |
| Year-on-year growth in accidents | +6.2 % (2023), +6.0 % (2024), tracking an 18 % rise in traffic volume |
| Exposure vs accidents (junction level) | Pearson r = 0.89 between AADT and accident count |
| Top-10 CHI hotspots | 58.6 % of all accidents and 57.9 % of fatal accidents; ISBT Junction ranks first (CHI = 1.00) |
| Highest exposure-adjusted rate | Jogiwala Chowk, 11.0 accidents per million entering vehicles |
| Severity-Weighted Accident Score (network) | 27,456 (weights 1 / 4 / 12) |
| Night band (22-05 h) | 12.3 % of accidents but a 15.3 % fatality rate (1.7x network) |
| Evening peak (17-20 h) | 31.5 % of accidents, lowest fatality rate (7.8 %): congestion crashes |
| Fog | fatality rate 14.8 % = 1.64x network; Dec-Jan hold 23 % of fatal crashes |
| Damaged road surface | fatality rate 13.5 % vs 7.9 % on dry roads |
| Two-wheelers | 46.0 % of accidents and 49.1 % of fatal accidents; buses/trucks have the highest fatality rate (18.1 %) |
| Peak hours (09-11, 17-20) | 50.1 % of traffic and 50.0 % of accidents; 10 junctions sit at CI >= 0.85 for 3+ hours a day |

Full tables: [`outputs/tables/`](outputs/tables/). Charts: [`outputs/figures/`](outputs/figures/).

<p align="center">
<img src="outputs/figures/05_chi_ranking.png" width="48%"> <img src="outputs/figures/10_los_heatmap.png" width="48%">
<img src="outputs/figures/03_hourly_profile.png" width="48%"> <img src="outputs/figures/09_weather_and_road.png" width="48%">
</p>

## Architecture

```
 seeded generator ──> data/raw ──> Python cleaning ──> data/processed ──┬──> Excel pivots (validation)
 (numpy, 9,842 rows   (CSV/GZ)    (pandas: dedupe,     (CSV)            ├──> MySQL / SQLite star schema  traffic_dw
  + 631k sensor rows)              bbox, imputation)                     │      dim_location dim_date dim_time dim_weather dim_vehicle
                                                                        │      fact_accidents (9,600)  fact_traffic_hourly (631,296)
                                                                        │      views: v_hotspots v_severity v_weather_road v_peak_hours
                                                                        ├──> Python analytics M1-M5, M7 ──> outputs/tables, outputs/figures
                                                                        ├──> Tableau density map (KDE, 250 m)
                                                                        └──> Power BI 6-page dashboard (DAX measures in dashboard/power_bi)
```

## Repository layout

```
run_pipeline.py              one-command orchestration
src/traffic_intel/
  config.py                  calibration targets, junction list, scoring weights, LOS thresholds
  generate_data.py           seeded synthetic generator with injected data-quality defects
  clean_data.py              validation, de-duplication, weekday-hour median imputation, features
  load_warehouse.py          builds the SQLite star schema, creates views, runs sql/queries as a smoke test
  analysis.py                modules M1-M5 and the rule-based recommendation engine
  visualize.py               11 matplotlib exports of the dashboard views
sql/                         schema_mysql.sql, schema_sqlite.sql, views.sql, queries/01-06
dashboard/power_bi/          measures.dax + page-by-page build guide
dashboard/tableau/           density-map build guide
data/raw, data/processed     generated inputs (committed) and cleaned outputs
outputs/tables, figures      analytical results
docs/                        data dictionary, methodology (formulas 5.1-5.10)
tests/                       pytest smoke tests (row counts, totals, bbox, hotspot metrics)
```

## Methods in brief

* **Accident rate** R = A x 10^6 / (AADT x 365 x years), accidents per million entering vehicles.
* **Composite Hotspot Index** CHI = 0.5 x accidents + 0.3 x fatal + 0.2 x AADT, each min-max normalised over the 24 junctions.
* **SWAS** = 1 x minor + 4 x serious + 12 x fatal.
* **Congestion index** CI = hourly volume / junction capacity; LOS A <= 0.35, B <= 0.55, C <= 0.75, D <= 0.90, E <= 1.00, F above.
* **Hotspot density**: quartic-kernel KDE, bandwidth 250 m, weighted by severity score (the Tableau density mark).
* **Gap imputation**: median of the same weekday and hour within +-4 weeks at the same sensor.

Details and formula numbering in [docs/methodology.md](docs/methodology.md).

## Data

All records are generated by `generate_data.py` from a fixed seed. Annual totals, severity mix,
vehicle, weather and road-condition shares follow the proportions published in MoRTH's
*Road Accidents in India*; junction names and approximate positions are real Dehradun locations.
The generator also injects 242 defects (duplicates, out-of-area coordinates, missing or impossible
values) that the cleaning stage must remove, and blanks 2.4 % of sensor hours for imputation testing.
No real police, hospital or sensor records are included, and the findings must be re-validated on
real data before any operational use. Column definitions: [docs/data_dictionary.md](docs/data_dictionary.md).

## Dashboards

The Power BI `.pbix` and Tableau workbook are built interactively from the warehouse and are not stored
in git. [`dashboard/power_bi/README.md`](dashboard/power_bi/README.md) lists the six pages, their visuals
and slicers; [`measures.dax`](dashboard/power_bi/measures.dax) contains every measure (CHI with min-max over
the filtered set, SWAS, LOS, Pearson r, peak-hour shares). [`dashboard/tableau/README.md`](dashboard/tableau/README.md)
describes the density map. The PNGs in `outputs/figures/` are the static equivalents of those views.

## Authors

Mahima Rathi and Tanu Dixit, B.Tech capstone project (DSP-004), Shivalik College of Engineering, Dehradun.

## License

MIT - see [LICENSE](LICENSE).
