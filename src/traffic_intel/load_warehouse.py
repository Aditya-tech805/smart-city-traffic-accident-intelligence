"""Load the processed data into the traffic_dw star schema.

By default a self-contained SQLite file is built (outputs/traffic_dw.sqlite) so the whole
project runs without a database server; sql/schema_mysql.sql holds the equivalent MySQL DDL.
After loading, the reporting views are created and every query in sql/queries is executed
as a smoke test (results are saved to outputs/tables/sql_<name>.csv).
"""
from __future__ import annotations

import sqlite3

import pandas as pd

from . import config as C
from .clean_data import HOUR_TO_BAND

WEATHER_IDS = {w: i for i, (w, _, _) in enumerate(C.WEATHER, start=1)}
VEHICLE_IDS = {v: i for i, (v, _, _) in enumerate(C.VEHICLE, start=1)}


def build(db_path=C.WAREHOUSE_DB, run_queries: bool = True) -> dict:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.executescript((C.SQL_DIR / "schema_sqlite.sql").read_text())

    junctions = pd.read_csv(C.DATA_PROCESSED / "dim_junction.csv")
    acc = pd.read_csv(C.DATA_PROCESSED / "accidents_clean.csv", parse_dates=["timestamp"])
    traffic = pd.read_csv(C.DATA_PROCESSED / "traffic_hourly_clean.csv.gz")

    junctions.rename(columns={"junction_id": "location_id"}).to_sql("dim_location", con, if_exists="append", index=False)
    dates = pd.DataFrame({"full_date": pd.date_range(C.START, C.END)})
    dates["date_id"] = dates.full_date.dt.strftime("%Y%m%d").astype(int)
    dates["year"], dates["month"] = dates.full_date.dt.year, dates.full_date.dt.month
    dates["month_name"], dates["day_of_week"] = dates.full_date.dt.strftime("%b"), dates.full_date.dt.strftime("%a")
    dates["is_weekend"] = (dates.full_date.dt.weekday >= 5).astype(int)
    from .clean_data import SEASON
    dates["season"] = dates.month.map(SEASON)
    dates["full_date"] = dates.full_date.dt.strftime("%Y-%m-%d")
    dates.to_sql("dim_date", con, if_exists="append", index=False)
    pd.DataFrame({"time_id": range(24), "time_band": [HOUR_TO_BAND[h] for h in range(24)],
                  "is_peak_hour": [int(h in C.PEAK_HOURS) for h in range(24)]}).to_sql("dim_time", con, if_exists="append", index=False)
    pd.DataFrame({"weather_id": list(WEATHER_IDS.values()), "weather": list(WEATHER_IDS)}).to_sql("dim_weather", con, if_exists="append", index=False)
    pd.DataFrame({"vehicle_id": list(VEHICLE_IDS.values()), "vehicle_type": list(VEHICLE_IDS)}).to_sql("dim_vehicle", con, if_exists="append", index=False)

    fact = pd.DataFrame({
        "accident_id": acc.accident_id, "location_id": acc.junction_id,
        "date_id": acc.timestamp.dt.strftime("%Y%m%d").astype(int), "time_id": acc.hour,
        "weather_id": acc.weather.map(WEATHER_IDS), "vehicle_id": acc.vehicle_type.map(VEHICLE_IDS),
        "severity": acc.severity, "severity_score": acc.severity_score, "persons_killed": acc.persons_killed,
        "persons_injured": acc.persons_injured, "road_condition": acc.road_condition,
        "latitude": acc.latitude, "longitude": acc.longitude, "reported_by": acc.reported_by})
    fact.to_sql("fact_accidents", con, if_exists="append", index=False)

    ft = pd.DataFrame({"location_id": traffic.junction_id, "date_id": traffic.date.str.replace("-", "").astype(int),
                       "time_id": traffic.hour, "volume": traffic.volume, "volume_imputed": traffic.volume_imputed.astype(int),
                       "congestion_index": traffic.congestion_index, "los": traffic.los})
    ft.to_sql("fact_traffic_hourly", con, if_exists="append", index=False, chunksize=50_000)
    con.executescript((C.SQL_DIR / "views.sql").read_text())
    con.commit()

    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ["dim_location", "dim_date", "dim_time", "dim_weather", "dim_vehicle", "fact_accidents", "fact_traffic_hourly"]}
    counts["fk_violations"] = len(con.execute("PRAGMA foreign_key_check").fetchall())
    if run_queries:
        C.OUT_TABLES.mkdir(parents=True, exist_ok=True)
        for q in sorted((C.SQL_DIR / "queries").glob("*.sql")):
            df = pd.read_sql_query(q.read_text(), con)
            df.to_csv(C.OUT_TABLES / f"sql_{q.stem}.csv", index=False)
            print(f"\n-- {q.name}\n{df.to_string(index=False)}")
    con.close()
    print("\nwarehouse:", counts)
    return counts


if __name__ == "__main__":
    build()
