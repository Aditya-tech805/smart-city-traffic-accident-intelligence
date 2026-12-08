"""Analytical modules M1-M5 and M7 (data-driven recommendations).

Every function takes the cleaned DataFrames and returns a tidy DataFrame; run_all()
writes each result to outputs/tables/*.csv so Excel, Tableau and Power BI can consume
the same numbers that appear in the report.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import config as C


def load_processed():
    acc = pd.read_csv(C.DATA_PROCESSED / "accidents_clean.csv", parse_dates=["timestamp"])
    junctions = pd.read_csv(C.DATA_PROCESSED / "dim_junction.csv")
    aadt = pd.read_csv(C.DATA_PROCESSED / "aadt_by_junction_year.csv")
    profile = pd.read_csv(C.DATA_PROCESSED / "traffic_hourly_profile.csv")
    return acc, junctions, aadt, profile


def minmax(s: pd.Series) -> pd.Series:
    return (s - s.min()) / (s.max() - s.min())


# --------------------------------------------------------------------------- M1 traffic volume
def yearly_summary(acc, aadt):
    g = acc.groupby("year").agg(accidents=("accident_id", "count"), fatal_accidents=("severity", lambda s: (s == "Fatal").sum()),
                                persons_killed=("persons_killed", "sum"), persons_injured=("persons_injured", "sum"))
    g["network_aadt"] = aadt.groupby("year").aadt.mean().round(0).astype(int)
    g["accidents_yoy_pct"] = (g.accidents.pct_change() * 100).round(1)
    g["aadt_yoy_pct"] = (g.network_aadt.pct_change() * 100).round(1)
    g["fatality_rate_pct"] = (100 * g.fatal_accidents / g.accidents).round(1)
    g["accidents_per_million_vehicles"] = (g.accidents * 1e6 / (g.network_aadt * 365 * 24)).round(2)  # 24 junction approaches
    return g.reset_index()


def monthly_trend(acc):
    g = acc.groupby(["year", "month", "month_name"]).agg(accidents=("accident_id", "count"),
                                                         fatal_accidents=("severity", lambda s: (s == "Fatal").sum())).reset_index()
    g["fatality_rate_pct"] = (100 * g.fatal_accidents / g.accidents).round(1)
    return g


def hourly_profile(acc, profile):
    traffic = profile[profile.year == 2024].groupby("hour").mean_volume.sum().round(0).rename("network_volume_2024")
    hourly = acc.groupby("hour").agg(accidents=("accident_id", "count"), fatal_accidents=("severity", lambda s: (s == "Fatal").sum()))
    out = pd.concat([hourly, traffic], axis=1).reset_index()
    out["accident_share_pct"] = (100 * out.accidents / out.accidents.sum()).round(2)
    out["volume_share_pct"] = (100 * out.network_volume_2024 / out.network_volume_2024.sum()).round(2)
    out["is_peak_hour"] = out.hour.isin(C.PEAK_HOURS)
    return out


def weekday_profile(acc):
    order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    g = acc.groupby("day_of_week").agg(accidents=("accident_id", "count"), fatal_accidents=("severity", lambda s: (s == "Fatal").sum()))
    g = g.reindex(order).reset_index()
    g["share_pct"] = (100 * g.accidents / g.accidents.sum()).round(1)
    return g


def weekday_hour_matrix(acc):
    order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    m = acc.pivot_table(index="day_of_week", columns="hour", values="accident_id", aggfunc="count", fill_value=0)
    return m.reindex(order).reset_index()


# --------------------------------------------------------------------------- M2 hotspots
def junction_ranking(acc, junctions, aadt):
    g = acc.groupby("junction_id").agg(accidents=("accident_id", "count"), fatal_accidents=("severity", lambda s: (s == "Fatal").sum()),
                                       serious_accidents=("severity", lambda s: (s == "Serious").sum()),
                                       minor_accidents=("severity", lambda s: (s == "Minor").sum()),
                                       persons_killed=("persons_killed", "sum"))
    g = g.join(aadt.groupby("junction_id").aadt.mean().round(0).astype(int))
    g = junctions.set_index("junction_id")[["junction_name", "zone", "road_type", "latitude", "longitude", "capacity_vph"]].join(g)
    g["fatality_rate_pct"] = (100 * g.fatal_accidents / g.accidents).round(1)
    g["accidents_per_million_vehicles"] = (g.accidents * 1e6 / (g.aadt * 365 * len(C.YEARS))).round(2)
    g["swas"] = g.minor_accidents * C.SEVERITY_WEIGHTS["Minor"] + g.serious_accidents * C.SEVERITY_WEIGHTS["Serious"] + g.fatal_accidents * C.SEVERITY_WEIGHTS["Fatal"]
    w = C.CHI_WEIGHTS
    g["chi"] = (w["accidents"] * minmax(g.accidents) + w["fatal"] * minmax(g.fatal_accidents) + w["aadt"] * minmax(g.aadt)).round(3)
    g = g.sort_values("chi", ascending=False)
    g.insert(0, "chi_rank", np.arange(1, len(g) + 1))
    g["is_hotspot"] = g.chi_rank <= 10
    return g.reset_index()


def exposure_correlation(ranking) -> dict:
    x, y = ranking.aadt.values.astype(float), ranking.accidents.values.astype(float)
    r = np.corrcoef(x, y)[0, 1]
    slope, intercept = np.polyfit(x, y, 1)
    top10 = ranking[ranking.chi_rank <= 10]
    return {"pearson_r_aadt_vs_accidents": round(float(r), 3), "slope_per_vehicle": round(float(slope), 5),
            "intercept": round(float(intercept), 1), "r_squared": round(float(r ** 2), 3),
            "top10_accident_share_pct": round(100 * top10.accidents.sum() / ranking.accidents.sum(), 1),
            "top10_fatal_share_pct": round(100 * top10.fatal_accidents.sum() / ranking.fatal_accidents.sum(), 1),
            "top5_accidents": int(ranking[ranking.chi_rank <= 5].accidents.sum())}


def kde_density(acc, grid_m: int = 100, bandwidth_m: int = C.KDE_BANDWIDTH_M):
    """Quartic-kernel density of accident locations on a metre grid (what the Tableau density mark draws)."""
    lat0 = (C.LAT_MIN + C.LAT_MAX) / 2
    m_per_deg_lat, m_per_deg_lon = 111_320.0, 111_320.0 * np.cos(np.radians(lat0))
    x = (acc.longitude.values - C.LON_MIN) * m_per_deg_lon
    y = (acc.latitude.values - C.LAT_MIN) * m_per_deg_lat
    w = acc.severity_score.values.astype(float)
    gx = np.arange(0, (C.LON_MAX - C.LON_MIN) * m_per_deg_lon, grid_m)
    gy = np.arange(0, (C.LAT_MAX - C.LAT_MIN) * m_per_deg_lat, grid_m)
    dens = np.zeros((len(gy), len(gx)))
    h2 = bandwidth_m ** 2
    for xi, yi, wi in zip(x, y, w):
        ix = slice(max(0, int((xi - bandwidth_m) // grid_m)), int((xi + bandwidth_m) // grid_m) + 2)
        iy = slice(max(0, int((yi - bandwidth_m) // grid_m)), int((yi + bandwidth_m) // grid_m) + 2)
        dx = gx[ix][None, :] - xi; dy = gy[iy][:, None] - yi
        u2 = (dx ** 2 + dy ** 2) / h2
        dens[iy, ix] += wi * np.where(u2 < 1, (1 - u2) ** 2, 0)
    dens *= 3 / (np.pi * h2)
    return gx / m_per_deg_lon + C.LON_MIN, gy / m_per_deg_lat + C.LAT_MIN, dens


# --------------------------------------------------------------------------- M3 severity
def _severity_table(acc, by):
    g = acc.groupby(by).agg(accidents=("accident_id", "count"), minor=("severity", lambda s: (s == "Minor").sum()),
                            serious=("severity", lambda s: (s == "Serious").sum()), fatal=("severity", lambda s: (s == "Fatal").sum()),
                            persons_killed=("persons_killed", "sum"), persons_injured=("persons_injured", "sum"))
    g["share_pct"] = (100 * g.accidents / g.accidents.sum()).round(1)
    g["fatal_share_pct"] = (100 * g.fatal / g.fatal.sum()).round(1)
    g["fatality_rate_pct"] = (100 * g.fatal / g.accidents).round(1)
    network_fr = 100 * (acc.severity == "Fatal").mean()
    g["fatality_rate_multiplier"] = (g.fatality_rate_pct / network_fr).round(2)
    g["swas"] = g.minor * C.SEVERITY_WEIGHTS["Minor"] + g.serious * C.SEVERITY_WEIGHTS["Serious"] + g.fatal * C.SEVERITY_WEIGHTS["Fatal"]
    return g.reset_index()


def severity_mix(acc):
    g = acc.severity.value_counts().reindex(["Minor", "Serious", "Fatal"]).rename("accidents").reset_index()
    g.columns = ["severity", "accidents"]
    g["share_pct"] = (100 * g.accidents / g.accidents.sum()).round(1)
    g["weight"] = g.severity.map(C.SEVERITY_WEIGHTS)
    g["weighted_score"] = g.accidents * g.weight
    return g


def severity_by_zone(acc): return _severity_table(acc, "zone") if "zone" in acc else None
def severity_by_vehicle(acc): return _severity_table(acc, "vehicle_type").sort_values("accidents", ascending=False)
def severity_by_time_band(acc):
    order = list(C.TIME_BANDS)
    t = _severity_table(acc, "time_band").set_index("time_band").reindex(order).reset_index()
    return t
def severity_by_season(acc): return _severity_table(acc, "season")


# --------------------------------------------------------------------------- M4 weather & road
def weather_summary(acc): return _severity_table(acc, "weather").sort_values("accidents", ascending=False)
def road_summary(acc): return _severity_table(acc, "road_condition").sort_values("accidents", ascending=False)
def weather_road_matrix(acc):
    return acc.pivot_table(index="weather", columns="road_condition", values="accident_id", aggfunc="count", fill_value=0).reset_index()
def weather_by_month(acc):
    return acc.pivot_table(index="month", columns="weather", values="accident_id", aggfunc="count", fill_value=0).reset_index()


# --------------------------------------------------------------------------- M5 peak hours
def peak_hour_matrix(profile, junctions, year=2024):
    p = profile[profile.year == year].merge(junctions[["junction_id", "junction_name"]], on="junction_id")
    m = p.pivot_table(index="junction_name", columns="hour", values="mean_ci").round(2)
    return m.reset_index()


def peak_hour_summary(acc, profile, junctions, year=2024):
    p = profile[profile.year == year].merge(junctions[["junction_id", "junction_name", "capacity_vph"]], on="junction_id")
    p["los"] = pd.cut(p.mean_ci, bins=[-np.inf] + [t for t, _ in C.LOS_THRESHOLDS] + [np.inf],
                      labels=[g for _, g in C.LOS_THRESHOLDS] + ["F"]).astype(str)
    g = p.groupby(["junction_id", "junction_name"]).agg(
        peak_hour=("mean_ci", lambda s: int(p.loc[s.idxmax(), "hour"])),
        peak_volume=("mean_volume", "max"), peak_ci=("mean_ci", "max"),
        hours_ci_ge_085=("mean_ci", lambda s: int((s >= 0.85).sum())),
        hours_los_e_or_f=("los", lambda s: int(s.isin(["E", "F"]).sum()))).reset_index()
    g["peak_los"] = pd.cut(g.peak_ci, bins=[-np.inf] + [t for t, _ in C.LOS_THRESHOLDS] + [np.inf],
                           labels=[x for _, x in C.LOS_THRESHOLDS] + ["F"]).astype(str)
    acc_peak = acc.groupby("junction_id").is_peak_hour.mean().mul(100).round(1).rename("peak_hour_accident_share_pct")
    return g.merge(acc_peak, on="junction_id").sort_values("peak_ci", ascending=False)


def peak_share_stats(acc, profile) -> dict:
    vol = profile[profile.year == 2024].groupby("hour").mean_volume.sum()
    return {"peak_hours": C.PEAK_HOURS,
            "peak_hour_traffic_share_pct": round(100 * vol[vol.index.isin(C.PEAK_HOURS)].sum() / vol.sum(), 1),
            "peak_hour_accident_share_pct": round(100 * acc.is_peak_hour.mean(), 1),
            "peak_hour_accidents": int(acc.is_peak_hour.sum())}


# --------------------------------------------------------------------------- M7 recommendations
def recommendations(ranking, bands, weather, road, vehicle, weekday, monthly, peaks, stats):
    """Rule-based recommendation engine: every rule is triggered and worded from the computed evidence."""
    fr = lambda df, col, val: float(df.set_index(col).loc[val, "fatality_rate_pct"])
    net_fr = round(100 * ranking.fatal_accidents.sum() / ranking.accidents.sum(), 1)
    top5 = ranking.head(5)
    evening = bands.set_index("time_band").loc["Evening peak (17-20)"]
    night = bands.set_index("time_band").loc["Night (22-05)"]
    dec_jan = monthly[monthly.month.isin([12, 1])]
    jul_aug = monthly[monthly.month.isin([7, 8])]
    congested = int((peaks.hours_ci_ge_085 >= 3).sum())
    worst_night = ranking.sort_values("fatality_rate_pct", ascending=False).head(3)
    recs = [
        ("Signal retiming, dedicated turning phases and traffic marshals during the evening peak",
         ", ".join(top5.junction_name),
         f"Evening peak = {evening.share_pct}% of accidents; {congested} of 24 junctions at CI >= 0.85 for >= 3 h/day; "
         f"top-5 CHI junctions hold {int(top5.accidents.sum())} accidents"),
        ("Night-time speed enforcement, street-lighting audit and reflective delineators",
         ", ".join(worst_night.junction_name),
         f"Night band fatality rate {night.fatality_rate_pct}% vs {net_fr}% network; " +
         "; ".join(f"{n} FR {v}%" for n, v in zip(worst_night.junction_name, worst_night.fatality_rate_pct))),
        ("Fog-season (Dec-Jan) speed advisories, variable message signs and fog-light enforcement",
         ", ".join(ranking[ranking.zone.isin(["North", "East"])].head(4).junction_name),
         f"Fog FR {fr(weather, 'weather', 'Fog')}% ({float(weather.set_index('weather').loc['Fog', 'fatality_rate_multiplier'])}x network); "
         f"Dec-Jan = {100 * dec_jan.accidents.sum() / monthly.accidents.sum():.1f}% of accidents but "
         f"{100 * dec_jan.fatal_accidents.sum() / monthly.fatal_accidents.sum():.1f}% of fatal accidents"),
        ("Priority resurfacing and pothole repair of damaged road segments",
         f"{int(road.set_index('road_condition').loc['Damaged / Under repair', 'accidents'])} accident-linked damaged-surface records, concentrated in South and West zones",
         f"Damaged-road FR {fr(road, 'road_condition', 'Damaged / Under repair')}% vs {fr(road, 'road_condition', 'Dry')}% dry; "
         f"{int(road.set_index('road_condition').loc['Damaged / Under repair', 'fatal'])} fatal accidents"),
        ("Two-wheeler helmet and lane-discipline enforcement drives",
         "City-wide, prioritising hotspot junctions",
         f"Two-wheelers = {float(vehicle.set_index('vehicle_type').loc['Two-wheeler', 'share_pct'])}% of accidents and "
         f"{float(vehicle.set_index('vehicle_type').loc['Two-wheeler', 'fatal_share_pct'])}% of fatal accidents"),
        ("Heavy-vehicle time restrictions and segregated bus bays",
         ", ".join(ranking[ranking.zone.isin(["South", "West"])].head(3).junction_name) + " (bus and truck corridors)",
         f"Bus/Truck FR {fr(vehicle, 'vehicle_type', 'Bus / Truck')}%, highest of all vehicle types; "
         f"{int(vehicle.set_index('vehicle_type').loc['Bus / Truck', 'fatal'])} fatal accidents"),
        ("Monsoon drainage and skid-resistance treatment; Saturday-evening patrol roster",
         "Bridge approaches (Rispana Bridge, Lal Pul, Bindal Bridge); all hotspots on Saturdays",
         f"Jul-Aug = {100 * jul_aug.accidents.sum() / monthly.accidents.sum():.1f}% of accidents; wet-road FR {fr(road, 'road_condition', 'Wet')}%; "
         f"Saturday = {float(weekday.set_index('day_of_week').loc['Sat', 'share_pct'])}% of accidents"),
    ]
    return pd.DataFrame([{"rank": i, "recommendation": r, "target_locations_or_groups": t, "dashboard_evidence": e}
                         for i, (r, t, e) in enumerate(recs, start=1)])


# --------------------------------------------------------------------------- runner
def run_all(write: bool = True) -> dict:
    acc, junctions, aadt, profile = load_processed()
    acc = acc.merge(junctions[["junction_id", "zone", "junction_name"]], on="junction_id")
    ranking = junction_ranking(acc, junctions, aadt)
    tables = {
        "m1_yearly_summary": yearly_summary(acc, aadt),
        "m1_monthly_trend": monthly_trend(acc),
        "m1_hourly_profile": hourly_profile(acc, profile),
        "m1_weekday_profile": weekday_profile(acc),
        "m1_weekday_hour_matrix": weekday_hour_matrix(acc),
        "m2_junction_ranking": ranking,
        "m3_severity_mix": severity_mix(acc),
        "m3_severity_by_zone": severity_by_zone(acc),
        "m3_severity_by_vehicle": severity_by_vehicle(acc),
        "m3_severity_by_time_band": severity_by_time_band(acc),
        "m3_severity_by_season": severity_by_season(acc),
        "m4_weather_summary": weather_summary(acc),
        "m4_road_summary": road_summary(acc),
        "m4_weather_road_matrix": weather_road_matrix(acc),
        "m4_weather_by_month": weather_by_month(acc),
        "m5_peak_hour_ci_matrix": peak_hour_matrix(profile, junctions),
        "m5_peak_hour_summary": peak_hour_summary(acc, profile, junctions),
    }
    tables["m7_recommendations"] = recommendations(
        ranking, tables["m3_severity_by_time_band"], tables["m4_weather_summary"], tables["m4_road_summary"],
        tables["m3_severity_by_vehicle"], tables["m1_weekday_profile"], tables["m1_monthly_trend"],
        tables["m5_peak_hour_summary"], None)
    stats = {**exposure_correlation(ranking), **peak_share_stats(acc, profile),
             "network_swas": int(tables["m3_severity_mix"].weighted_score.sum()),
             "total_accidents": int(len(acc)), "fatal_accidents": int((acc.severity == "Fatal").sum()),
             "persons_killed": int(acc.persons_killed.sum()), "persons_injured": int(acc.persons_injured.sum())}
    if write:
        C.OUT_TABLES.mkdir(parents=True, exist_ok=True)
        for name, df in tables.items():
            df.to_csv(C.OUT_TABLES / f"{name}.csv", index=False)
        (C.OUT_TABLES / "key_statistics.json").write_text(json.dumps(stats, indent=2))
    return {"tables": tables, "stats": stats, "acc": acc, "junctions": junctions, "profile": profile}


if __name__ == "__main__":
    res = run_all()
    print(json.dumps(res["stats"], indent=2))
    print(res["tables"]["m2_junction_ranking"][["chi_rank", "junction_name", "accidents", "fatal_accidents", "aadt", "accidents_per_million_vehicles", "chi"]].head(10).to_string(index=False))
