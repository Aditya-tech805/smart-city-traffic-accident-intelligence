# Methodology

## Pipeline
```
generate_data.py  ->  data/raw/*            seeded synthetic generator (numpy default_rng(42))
clean_data.py     ->  data/processed/*      validation, de-duplication, imputation, feature engineering
load_warehouse.py ->  outputs/traffic_dw.sqlite   star schema + reporting views (MySQL DDL in sql/)
analysis.py       ->  outputs/tables/*.csv  modules M1-M5 and the recommendation engine (M7)
visualize.py      ->  outputs/figures/*.png static exports of the dashboard views (M6)
```

## Formulas (numbered as in the project report, chapter 5)
| # | Quantity | Definition |
|---|---|---|
| 5.1 | Duplicate key / bounding box | key = (timestamp, junction, vehicle, severity, lat, lon); valid if 30.22 <= lat <= 30.42 and 77.92 <= lon <= 78.12 |
| 5.2 | Gap imputation | missing hourly volume = median of the same weekday-hour within +-4 weeks at that junction |
| 5.3 | AADT and accident rate | AADT_j = mean daily volume; R_j = A_j x 10^6 / (AADT_j x 365 x 3) accidents per million entering vehicles |
| 5.4 | Severity-Weighted Accident Score | SWAS = 1 x minor + 4 x serious + 12 x fatal (network value 27,456) |
| 5.5 | Composite Hotspot Index | CHI_j = 0.5 A^_j + 0.3 F^_j + 0.2 AADT^_j with min-max normalisation over the 24 junctions |
| 5.6 | Fatality rate | FR_c = fatal_c / accidents_c; multiplier = FR_c / FR_network (9.0 %) |
| 5.7 | Congestion index and LOS | CI = volume / capacity; A <= 0.35, B <= 0.55, C <= 0.75, D <= 0.90, E <= 1.00, F > 1.00 |
| 5.8 | Peak-hour share | P = {09, 10, 11, 17, 18, 19, 20}; share of traffic = 50.1 %, share of accidents = 50.0 % |
| 5.9 | Exposure correlation | Pearson r between junction AADT and accident count = 0.89 |
| 5.10 | Hotspot density | quartic-kernel KDE, bandwidth 250 m, weighted by severity score |

## Why the data is synthetic
Dehradun's police FIR and sensor feeds are not public at record level. The generator reproduces the
*proportions* published in MoRTH "Road Accidents in India" (severity mix, two-wheeler share, night-time
fatality skew, monsoon and fog seasonality) and the city's real junction names and approximate locations,
so that every method in the repository can be demonstrated and re-run end-to-end. All findings must be
re-validated on real data before operational use.
