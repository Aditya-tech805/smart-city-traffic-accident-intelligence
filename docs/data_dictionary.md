# Data dictionary

## data/raw/accidents_raw.csv (9,842 rows)
| Column | Type | Description |
|---|---|---|
| record_id | text | Raw row id `ACC-000001` ... (dropped after cleaning) |
| timestamp | datetime | Date and time of the accident |
| junction_id | int | 1-24, foreign key to `junctions.csv` |
| latitude, longitude | float | GPS position; valid area 30.22-30.42 N, 77.92-78.12 E |
| severity | text | Minor / Serious / Fatal (26 rows deliberately blank) |
| vehicle_type | text | Two-wheeler, Car, Auto / Taxi, Bus / Truck, Pedestrian / Cycle |
| weather | text | Clear, Rain, Fog, Hail / Other |
| road_condition | text | Dry, Wet, Damaged / Under repair |
| persons_killed, persons_injured | int | Casualties (26 rows carry an impossible -1) |
| reported_by | text | Reporting agency |

## data/processed/accidents_clean.csv (9,600 rows)
All raw columns plus `accident_id`, `date`, `year`, `month`, `month_name`, `day_of_week`, `is_weekend`, `hour`,
`season` (Winter Dec-Feb, Summer Mar-Jun, Monsoon Jul-Sep, Post-monsoon Oct-Nov), `time_band`,
`is_peak_hour` (09-11 h and 17-20 h) and `severity_score` (1 / 4 / 12).

## data/raw/traffic_hourly_raw.csv.gz (631,296 rows)
| Column | Description |
|---|---|
| sensor_id, junction_id | One loop-detector sensor per junction |
| date, hour | 2022-01-01 to 2024-12-31, hours 0-23 |
| volume | Vehicles counted in the hour; blank for 2.4 % of rows (sensor gaps) |

The cleaned version adds `volume_imputed`, `capacity_vph`, `congestion_index` (= volume / capacity), `los` (A-F) and `is_peak_hour`.
Because it is 5 MB it is not committed; `python run_pipeline.py --skip-generate` recreates it in about a minute.

## data/raw/junctions.csv (24 rows)
`junction_id`, `junction_name`, `zone` (Central, South, West, North, East), `road_type`
(Arterial 5,400 veh/h, Sub-arterial 4,500, Collector 3,600), `capacity_vph`, `latitude`, `longitude`, `sensor_id`
and the generator targets `target_accidents`, `target_fatal`, `target_aadt`.

## outputs/tables/
One CSV per analytical result (`m1_*` traffic volume, `m2_*` hotspots, `m3_*` severity, `m4_*` weather and road,
`m5_*` peak hours, `m7_recommendations`), the SQL smoke-test results (`sql_*`) and `key_statistics.json`.
