"""Data cleaning and feature engineering (Python stage of the pipeline).

accidents_raw.csv  ->  data/processed/accidents_clean.csv
    * drop records with missing severity or impossible casualty counts
    * drop records whose coordinates fall outside the Dehradun bounding box
    * remove exact duplicates (same timestamp, junction, vehicle, severity and position)
    * derive calendar features, season, time band and the severity score
traffic_hourly_raw.csv.gz  ->  data/processed/traffic_hourly_clean.csv.gz
    * impute sensor gaps with the weekday-hour median of the surrounding +-4 weeks
    * derive the congestion index (CI = volume / capacity) and Level of Service grade
Both stages write a JSON cleaning log for the report's test cases.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import config as C

SEASON = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Summer", 4: "Summer", 5: "Summer", 6: "Summer",
          7: "Monsoon", 8: "Monsoon", 9: "Monsoon", 10: "Post-monsoon", 11: "Post-monsoon"}
HOUR_TO_BAND = {h: band for band, hours in C.TIME_BANDS.items() for h in hours}


def los_grade(ci: pd.Series) -> pd.Series:
    bins = [-np.inf] + [t for t, _ in C.LOS_THRESHOLDS] + [np.inf]
    labels = [g for _, g in C.LOS_THRESHOLDS] + ["F"]
    return pd.cut(ci, bins=bins, labels=labels).astype(str)


def clean_accidents(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    log = {"raw_rows": len(raw)}
    df = raw.copy()
    df["timestamp"] = pd.to_datetime(df.timestamp, errors="coerce")

    bad = df.severity.isna() | ~df.severity.isin(C.SEVERITY_WEIGHTS) | df.timestamp.isna() \
        | (df.persons_killed < 0) | (df.persons_injured < 0)
    log["dropped_invalid_values"] = int(bad.sum()); df = df[~bad]

    in_box = df.latitude.between(C.LAT_MIN, C.LAT_MAX) & df.longitude.between(C.LON_MIN, C.LON_MAX)
    log["dropped_out_of_bbox"] = int((~in_box).sum()); df = df[in_box]

    key = ["timestamp", "junction_id", "vehicle_type", "severity", "latitude", "longitude"]
    dup = df.duplicated(subset=key, keep="first")
    log["dropped_duplicates"] = int(dup.sum()); df = df[~dup]

    df = df.sort_values("timestamp").reset_index(drop=True)
    df.insert(0, "accident_id", np.arange(1, len(df) + 1))
    df["date"] = df.timestamp.dt.date.astype(str)
    df["year"] = df.timestamp.dt.year
    df["month"] = df.timestamp.dt.month
    df["month_name"] = df.timestamp.dt.strftime("%b")
    df["day_of_week"] = df.timestamp.dt.strftime("%a")
    df["is_weekend"] = df.timestamp.dt.weekday >= 5
    df["hour"] = df.timestamp.dt.hour
    df["season"] = df.month.map(SEASON)
    df["time_band"] = df.hour.map(HOUR_TO_BAND)
    df["is_peak_hour"] = df.hour.isin(C.PEAK_HOURS)
    df["severity_score"] = df.severity.map(C.SEVERITY_WEIGHTS)
    df = df.drop(columns=["record_id"])
    log["clean_rows"] = len(df)
    return df, log


def impute_traffic(traffic: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Weekday-hour median imputation over a +-4 week window (equation 5.2 in the report)."""
    df = traffic.copy()
    df["date"] = pd.to_datetime(df.date)
    df["weekday"] = df.date.dt.weekday
    missing = df.volume.isna()
    log = {"traffic_rows": len(df), "missing_before": int(missing.sum())}
    df = df.sort_values(["junction_id", "hour", "weekday", "date"])
    # rolling median of the 9 same-weekday observations centred on each date (4 weeks either side)
    med = (df.groupby(["junction_id", "hour", "weekday"], sort=False)["volume"]
             .transform(lambda s: s.rolling(9, center=True, min_periods=1).median()))
    df["volume_imputed"] = df.volume.isna()
    df["volume"] = df.volume.fillna(med)
    # safety net for any gap the rolling window could not fill
    df["volume"] = df.volume.fillna(df.groupby(["junction_id", "hour"])["volume"].transform("median"))
    df["volume"] = df.volume.round().astype(int)
    log["missing_after"] = int(df.volume.isna().sum())
    log["imputed_rows"] = int(df.volume_imputed.sum())
    return df.sort_values(["junction_id", "date", "hour"]).reset_index(drop=True), log


def enrich_traffic(df: pd.DataFrame, junctions: pd.DataFrame) -> pd.DataFrame:
    df = df.merge(junctions[["junction_id", "capacity_vph"]], on="junction_id")
    df["year"] = df.date.dt.year
    df["day_of_week"] = df.date.dt.strftime("%a")
    df["congestion_index"] = (df.volume / df.capacity_vph).round(3)
    df["los"] = los_grade(df.congestion_index)
    df["is_peak_hour"] = df.hour.isin(C.PEAK_HOURS)
    df["date"] = df.date.dt.strftime("%Y-%m-%d")
    cols = ["sensor_id", "junction_id", "date", "year", "day_of_week", "hour", "volume", "volume_imputed",
            "capacity_vph", "congestion_index", "los", "is_peak_hour"]
    return df[cols]


def main() -> dict:
    C.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    junctions = pd.read_csv(C.DATA_RAW / "junctions.csv")
    raw = pd.read_csv(C.DATA_RAW / "accidents_raw.csv")
    acc, log_a = clean_accidents(raw)
    acc.to_csv(C.DATA_PROCESSED / "accidents_clean.csv", index=False)

    traffic = pd.read_csv(C.DATA_RAW / "traffic_hourly_raw.csv.gz")
    traffic, log_t = impute_traffic(traffic)
    traffic = enrich_traffic(traffic, junctions)
    traffic.to_csv(C.DATA_PROCESSED / "traffic_hourly_clean.csv.gz", index=False, compression="gzip")

    # compact aggregates that are small enough to version-control and to feed Excel/BI directly
    aadt = (traffic.groupby(["junction_id", "year"]).volume.sum() / traffic.groupby(["junction_id", "year"]).date.nunique())
    aadt.round(0).astype(int).rename("aadt").reset_index().to_csv(C.DATA_PROCESSED / "aadt_by_junction_year.csv", index=False)
    profile = traffic.groupby(["junction_id", "year", "hour"]).agg(mean_volume=("volume", "mean"),
                                                                   mean_ci=("congestion_index", "mean")).round(2).reset_index()
    profile.to_csv(C.DATA_PROCESSED / "traffic_hourly_profile.csv", index=False)
    junctions.drop(columns=["target_accidents", "target_fatal", "target_aadt"]).to_csv(C.DATA_PROCESSED / "dim_junction.csv", index=False)

    log = {"accidents": log_a, "traffic": log_t}
    (C.DATA_PROCESSED / "cleaning_log.json").write_text(json.dumps(log, indent=2))
    print("cleaned:", json.dumps(log))
    return log


if __name__ == "__main__":
    main()
