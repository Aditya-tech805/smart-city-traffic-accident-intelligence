"""Seeded synthetic data generator (Module 0 - data pipeline).

Produces three raw files in data/raw/:
    junctions.csv            24 monitored junctions with zone, road type, capacity, coordinates
    accidents_raw.csv        9,842 rows = 9,600 valid accident records + 242 injected defects
    traffic_hourly_raw.csv.gz  631,296 hourly sensor rows (24 junctions x 1,096 days x 24 h)
                             with 2.4 % of volumes blanked to simulate sensor gaps

The generator is deterministic (numpy default_rng(SEED)). Category totals are
reproduced *exactly* by allocating labels to records without replacement, while
weighted sampling injects realistic structure (fog in winter, rain in monsoon,
wet roads on rainy days, more fatal crashes at night, ...).
"""
from __future__ import annotations

import calendar
import json

import numpy as np
import pandas as pd

from . import config as C


# --------------------------------------------------------------------------- helpers
def largest_remainder(total: int, weights) -> list[int]:
    """Split `total` into integer parts proportional to `weights` (sums exactly)."""
    w = np.asarray(weights, dtype=float)
    raw = total * w / w.sum()
    parts = np.floor(raw).astype(int)
    for i in np.argsort(-(raw - parts))[: total - parts.sum()]:
        parts[i] += 1
    return parts.tolist()


def monthly_targets():
    """Monthly accident and fatal-accident counts per year (same rule as the report)."""
    out = {}
    for y, tot in C.ACCIDENTS_PER_YEAR.items():
        vals = [round(tot * s / 100) for s in C.MONTH_SHARE]
        vals[8] += tot - sum(vals)
        f = [v * r for v, r in zip(vals, C.MONTH_FATAL_RATE)]
        k = C.FATAL_PER_YEAR[y] / sum(f)
        f = [round(x * k) for x in f]
        f[8] += C.FATAL_PER_YEAR[y] - sum(f)
        out[y] = (vals, f)
    return out


def allocate_labels(rng, pool: np.ndarray, plan: list[tuple[str, int]], weight_fn, remainder_label: str):
    """Assign labels to record indices in `pool` without replacement.

    plan        -> [(label, count), ...] drawn in order with probability proportional to weight_fn(label, pool)
    remainder   -> every index still unassigned receives `remainder_label`
    """
    labels = pd.Series(remainder_label, index=pool, dtype=object)
    remaining = pool.copy()
    for label, count in plan:
        w = np.asarray(weight_fn(label, remaining), dtype=float)
        chosen = rng.choice(remaining, size=count, replace=False, p=w / w.sum())
        labels.loc[chosen] = label
        remaining = np.setdiff1d(remaining, chosen, assume_unique=True)
    return labels


def junction_frame() -> pd.DataFrame:
    rows = []
    for jid, (name, zone, acc, fatal, aadt, mx, my, rtype) in enumerate(C.JUNCTIONS, start=1):
        rows.append({
            "junction_id": jid, "junction_name": name, "zone": zone, "road_type": rtype,
            "capacity_vph": C.CAPACITY_VPH[rtype],
            "latitude": round(C.LAT_MAX - my * (C.LAT_MAX - C.LAT_MIN), 5),
            "longitude": round(C.LON_MIN + mx * (C.LON_MAX - C.LON_MIN), 5),
            "sensor_id": f"S-{jid:02d}", "target_accidents": acc, "target_fatal": fatal, "target_aadt": aadt,
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- accidents
def build_accidents(rng: np.random.Generator, junctions: pd.DataFrame) -> pd.DataFrame:
    # 1. severity per junction: fatal counts are fixed, serious counts are split within each zone
    sev = []
    for zone, (_, zone_serious, _) in C.ZONE_SEVERITY.items():
        js = junctions[junctions.zone == zone]
        serious = largest_remainder(zone_serious, (js.target_accidents - js.target_fatal).values)
        for (_, j), s in zip(js.iterrows(), serious):
            n_fatal, n_minor = int(j.target_fatal), int(j.target_accidents - j.target_fatal - s)
            sev += [(j.junction_id, "Fatal")] * n_fatal + [(j.junction_id, "Serious")] * s + [(j.junction_id, "Minor")] * n_minor
    df = pd.DataFrame(sev, columns=["junction_id", "severity"])
    df = df.merge(junctions[["junction_id", "zone", "latitude", "longitude"]], on="junction_id")
    n = len(df)
    assert n == sum(C.ACCIDENTS_PER_YEAR.values()) == 9600
    is_fatal = (df.severity == "Fatal").values

    # 2. year and month: exact monthly targets, fatal and non-fatal allocated separately
    targets = monthly_targets()
    year = np.empty(n, dtype=int); month = np.empty(n, dtype=int)
    for fatal_flag in (True, False):
        idx = rng.permutation(np.where(is_fatal == fatal_flag)[0])
        plan = []
        for y in C.YEARS:
            vals, fat = targets[y]
            for m in range(12):
                plan.append((y, m + 1, fat[m] if fatal_flag else vals[m] - fat[m]))
        pos = 0
        for y, m, cnt in plan:
            sel = idx[pos:pos + cnt]; pos += cnt
            year[sel] = y; month[sel] = m
        assert pos == len(idx)
    df["year"], df["month"] = year, month

    # 3. day of month weighted by day-of-week profile
    day = np.empty(n, dtype=int)
    dow_w = np.asarray(C.DOW_SHARE)
    for (y, m), grp in df.groupby(["year", "month"]).groups.items():
        days = np.arange(1, calendar.monthrange(y, m)[1] + 1)
        w = np.array([dow_w[pd.Timestamp(y, m, d).weekday()] for d in days], dtype=float)
        day[grp] = rng.choice(days, size=len(grp), p=w / w.sum())
    df["day"] = day
    df["date"] = pd.to_datetime(df[["year", "month", "day"]])

    # 4. hour of day: hour profile, fatal crashes skewed towards the night band
    hour_w = np.asarray(C.HOUR_SHARE, dtype=float) / 100
    mult = np.ones(24)
    for band, hours in C.TIME_BANDS.items():
        mult[hours] = C.BAND_FATAL_MULT[band]
    p_fatal = hour_w * mult; p_fatal /= p_fatal.sum()
    base_fr = sum(C.FATAL_PER_YEAR.values()) / n
    p_non = hour_w * (1 - base_fr * mult) / (1 - base_fr); p_non = np.clip(p_non, 1e-9, None); p_non /= p_non.sum()
    hour = np.where(is_fatal, rng.choice(24, size=n, p=p_fatal), rng.choice(24, size=n, p=p_non))
    df["hour"] = hour
    df["minute"] = rng.integers(0, 60, size=n)

    # 5. weather (seasonal), road condition (linked to weather and zone), vehicle type
    def plan_for(table, fatal_flag):
        total_f = sum(f for _, _, f in table)
        return [(lab, f if fatal_flag else a - f) for lab, a, f in table[1:]]   # first label is the remainder

    weather = pd.Series(index=df.index, dtype=object)
    road = pd.Series(index=df.index, dtype=object)
    vehicle = pd.Series(index=df.index, dtype=object)
    for fatal_flag in (True, False):
        pool = np.where(is_fatal == fatal_flag)[0]
        wx = allocate_labels(rng, pool, plan_for(C.WEATHER, fatal_flag),
                             lambda lab, ids: np.asarray(C.WEATHER_MONTH_WEIGHT[lab])[df.month.values[ids] - 1], "Clear")
        weather.iloc[pool] = wx.values

        def road_w(lab, ids):
            w = np.ones(len(ids))
            if lab == "Wet":
                wxv = weather.iloc[ids].values
                w = np.where(wxv == "Rain", 6.0, np.where(wxv == "Fog", 1.5, np.where(wxv == "Hail / Other", 2.5, 0.4)))
            elif lab == "Damaged / Under repair":
                w = np.array([C.DAMAGED_ZONE_WEIGHT[z] for z in df.zone.values[ids]])
            return w
        rd = allocate_labels(rng, pool, plan_for(C.ROAD, fatal_flag), road_w, "Dry")
        road.iloc[pool] = rd.values

        def veh_w(lab, ids):
            h = df.hour.values[ids]
            night = np.isin(h, C.TIME_BANDS["Night (22-05)"])
            if lab == "Bus / Truck":
                return np.where(night, 1.8, 1.0)
            if lab == "Pedestrian / Cycle":
                return np.where(np.isin(h, [7, 8, 9, 17, 18, 19]), 1.4, 1.0)
            return np.ones(len(ids))
        vh = allocate_labels(rng, pool, plan_for(C.VEHICLE, fatal_flag), veh_w, "Two-wheeler")
        vehicle.iloc[pool] = vh.values
    df["weather"], df["road_condition"], df["vehicle_type"] = weather.values, road.values, vehicle.values

    # 6. casualties
    killed = np.where(is_fatal, rng.choice([1, 2, 3], size=n, p=[.78, .17, .05]), 0)
    injured = np.select(
        [df.severity.values == "Fatal", df.severity.values == "Serious"],
        [rng.choice([0, 1, 2, 3, 4], size=n, p=[.30, .35, .20, .10, .05]),
         rng.choice([1, 2, 3, 4, 5], size=n, p=[.45, .30, .15, .07, .03])],
        rng.choice([0, 1, 2], size=n, p=[.55, .35, .10]))
    df["persons_killed"], df["persons_injured"] = killed, injured

    # 7. GPS position: junction centre + ~120 m jitter
    df["latitude"] = (df.latitude + rng.normal(0, C.GPS_JITTER_DEG, n)).round(6)
    df["longitude"] = (df.longitude + rng.normal(0, C.GPS_JITTER_DEG, n)).round(6)
    df["timestamp"] = df.date + pd.to_timedelta(df.hour, unit="h") + pd.to_timedelta(df.minute, unit="m")
    df["reported_by"] = rng.choice(["Traffic Police", "Highway Patrol", "Emergency 112", "Hospital"], size=n, p=[.55, .15, .2, .1])
    cols = ["timestamp", "junction_id", "latitude", "longitude", "severity", "vehicle_type", "weather",
            "road_condition", "persons_killed", "persons_injured", "reported_by"]
    return df[cols].sort_values("timestamp").reset_index(drop=True)


def inject_defects(rng: np.random.Generator, clean: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Add duplicate rows, out-of-area coordinates and invalid values; shuffle; assign raw ids."""
    n_dup, n_bbox, n_bad = 150, 40, C.INJECTED_DEFECTS - 190
    dups = clean.sample(n_dup, random_state=int(rng.integers(1 << 30))).copy()
    bbox = clean.sample(n_bbox, random_state=int(rng.integers(1 << 30))).copy()
    bbox["latitude"] = rng.uniform(28.0, 29.5, n_bbox).round(6)           # outside Dehradun
    bbox["longitude"] = rng.uniform(76.0, 77.5, n_bbox).round(6)
    bad = clean.sample(n_bad, random_state=int(rng.integers(1 << 30))).copy()
    half = n_bad // 2
    bad.iloc[:half, bad.columns.get_loc("severity")] = None                 # missing severity
    bad.iloc[half:, bad.columns.get_loc("persons_injured")] = -1            # impossible casualty count
    raw = pd.concat([clean, dups, bbox, bad], ignore_index=True)
    raw = raw.sample(frac=1, random_state=int(rng.integers(1 << 30))).reset_index(drop=True)
    raw.insert(0, "record_id", [f"ACC-{i:06d}" for i in range(1, len(raw) + 1)])
    log = {"valid_records": len(clean), "duplicates": n_dup, "out_of_bbox": n_bbox,
           "invalid_values": n_bad, "raw_rows": len(raw)}
    return raw, log


# --------------------------------------------------------------------------- traffic sensors
def build_traffic(rng: np.random.Generator, junctions: pd.DataFrame) -> pd.DataFrame:
    dates = pd.date_range(C.START, C.END, freq="D")
    n_d, n_h = len(dates), 24
    year_factor = 1 + C.TRAFFIC_GROWTH_PER_YEAR * (dates.year.values - 2022)        # 1.00, 1.09, 1.18
    dow_factor = np.asarray(C.DOW_SHARE)[dates.weekday.values] / np.mean(C.DOW_SHARE)
    hour_share = np.asarray(C.HOUR_SHARE) / 100
    frames = []
    for _, j in junctions.iterrows():
        base = j.target_aadt / year_factor.mean()                                     # so the 3-yr mean AADT hits the target
        daily = base * year_factor * dow_factor                                       # (n_d,)
        vol = daily[:, None] * hour_share[None, :] * rng.normal(1, C.TRAFFIC_NOISE_SD, (n_d, n_h))
        vol = np.clip(vol, 40, None)
        frames.append(pd.DataFrame({
            "sensor_id": j.sensor_id, "junction_id": j.junction_id,
            "date": np.repeat(dates.values, n_h), "hour": np.tile(np.arange(n_h), n_d),
            "volume": vol.round().astype(float).ravel(),
        }))
    traffic = pd.concat(frames, ignore_index=True)
    gaps = rng.random(len(traffic)) < C.SENSOR_GAP_RATE
    traffic.loc[gaps, "volume"] = np.nan
    return traffic


# --------------------------------------------------------------------------- entry point
def main() -> dict:
    rng = np.random.default_rng(C.SEED)
    C.DATA_RAW.mkdir(parents=True, exist_ok=True)
    junctions = junction_frame()
    junctions.to_csv(C.DATA_RAW / "junctions.csv", index=False)

    accidents = build_accidents(rng, junctions)
    raw, log = inject_defects(rng, accidents)
    raw.to_csv(C.DATA_RAW / "accidents_raw.csv", index=False)

    traffic = build_traffic(rng, junctions)
    traffic.to_csv(C.DATA_RAW / "traffic_hourly_raw.csv.gz", index=False, compression="gzip")
    log.update({"traffic_rows": len(traffic), "traffic_missing": int(traffic.volume.isna().sum())})
    (C.DATA_RAW / "generation_log.json").write_text(json.dumps(log, indent=2))
    print("generated:", json.dumps(log))
    return log


if __name__ == "__main__":
    main()
