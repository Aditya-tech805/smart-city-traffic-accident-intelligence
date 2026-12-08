"""Static chart exports (matplotlib) - the same views that the Power BI / Tableau dashboards show."""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import config as C
from .analysis import kde_density, run_all

BLUE, ORANGE, RED, GREY, GREEN = "#1F5AA6", "#E67E22", "#C0392B", "#7F8C8D", "#27AE60"
SEV_COLORS = {"Minor": BLUE, "Serious": ORANGE, "Fatal": RED}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .25, "figure.dpi": 150})


def save(fig, name):
    C.OUT_FIGURES.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(); fig.savefig(C.OUT_FIGURES / name, bbox_inches="tight"); plt.close(fig)


def fig_yearly(t):
    y = t["m1_yearly_summary"]
    fig, ax = plt.subplots(figsize=(7, 3.6)); ax2 = ax.twinx(); ax2.grid(False)
    ax.bar(y.year.astype(str), y.accidents, color=BLUE, width=.55, label="Accidents")
    ax.bar(y.year.astype(str), y.fatal_accidents, color=RED, width=.55, label="Fatal accidents")
    ax2.plot(y.year.astype(str), y.network_aadt, color=ORANGE, marker="o", lw=2, label="Network AADT (veh/day)")
    for i, r in y.iterrows():
        ax.text(i, r.accidents + 40, f"{r.accidents:,}", ha="center", fontsize=8)
        ax.text(i, r.fatal_accidents + 40, f"{r.fatal_accidents}", ha="center", fontsize=8, color="white" if False else RED)
    ax.set_ylabel("Accidents"); ax2.set_ylabel("AADT"); ax.set_ylim(0, 4000); ax2.set_ylim(0, 55000)
    ax.set_title("Accidents, fatal accidents and traffic exposure by year")
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels(); ax.legend(h1 + h2, l1 + l2, loc="upper left", frameon=False)
    save(fig, "01_yearly_trend.png")


def fig_monthly(t):
    m = t["m1_monthly_trend"]
    piv = m.pivot(index="year", columns="month", values="accidents")
    fig, ax = plt.subplots(figsize=(8, 2.8))
    im = ax.imshow(piv.values, cmap="YlOrRd", aspect="auto")
    ax.set_xticks(range(12)); ax.set_xticklabels(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_yticks(range(len(piv))); ax.set_yticklabels(piv.index); ax.grid(False)
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            ax.text(j, i, int(piv.values[i, j]), ha="center", va="center", fontsize=7.5, color="black" if piv.values[i, j] < 300 else "white")
    plt.colorbar(im, ax=ax, fraction=.02, pad=.02, label="Accidents")
    ax.set_title("Monthly accident counts (winter and monsoon peaks)")
    save(fig, "02_monthly_heatmap.png")


def fig_hourly(t):
    h = t["m1_hourly_profile"]
    fig, ax = plt.subplots(figsize=(8, 3.6)); ax2 = ax.twinx(); ax2.grid(False)
    colors = [ORANGE if p else BLUE for p in h.is_peak_hour]
    ax.bar(h.hour, h.accidents, color=colors, width=.8, label="Accidents (peak hours in orange)")
    ax2.plot(h.hour, h.network_volume_2024, color=GREY, lw=2, marker=".", label="Network hourly volume 2024 (veh/h, all 24 junctions)")
    ax.set_xticks(range(24)); ax.set_xlabel("Hour of day"); ax.set_ylabel("Accidents (2022-24)"); ax2.set_ylabel("Vehicles / hour")
    ax.set_title("Hour-of-day accident profile against traffic volume")
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels(); ax.legend(h1 + h2, l1 + l2, loc="upper left", frameon=False, fontsize=8)
    save(fig, "03_hourly_profile.png")


def fig_weekday_hour(t):
    m = t["m1_weekday_hour_matrix"].set_index("day_of_week")
    fig, ax = plt.subplots(figsize=(8.5, 2.9))
    im = ax.imshow(m.values, cmap="Reds", aspect="auto"); ax.grid(False)
    ax.set_xticks(range(24)); ax.set_yticks(range(7)); ax.set_yticklabels(m.index); ax.set_xlabel("Hour of day")
    plt.colorbar(im, ax=ax, fraction=.02, pad=.02, label="Accidents")
    ax.set_title("Weekday x hour accident density (Saturday evening is the hottest cell)")
    save(fig, "04_weekday_hour_heatmap.png")


def fig_chi(t):
    r = t["m2_junction_ranking"].sort_values("chi")
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    colors = [RED if hs else BLUE for hs in r.is_hotspot]
    ax.barh(r.junction_name, r.chi, color=colors)
    for i, (v, a) in enumerate(zip(r.chi, r.accidents)):
        ax.text(v + .01, i, f"{v:.3f}  ({a} acc.)", va="center", fontsize=7.5)
    ax.set_xlim(0, 1.25); ax.set_xlabel("Composite Hotspot Index  (0.5 accidents + 0.3 fatal + 0.2 AADT, min-max normalised)")
    ax.set_title("Junction ranking by Composite Hotspot Index - top 10 highlighted")
    save(fig, "05_chi_ranking.png")


def fig_kde(res):
    acc, junctions = res["acc"], res["junctions"]
    gx, gy, dens = kde_density(acc)
    fig, ax = plt.subplots(figsize=(7.5, 7.5))
    ax.set_facecolor("#F4F6F7"); ax.grid(False)
    ax.imshow(np.ma.masked_less(dens, dens.max() * .01), extent=[gx[0], gx[-1], gy[0], gy[-1]], origin="lower", cmap="YlOrRd", alpha=.9, aspect="auto")
    ax.scatter(acc.longitude, acc.latitude, s=1, color="black", alpha=.08)
    top = res["tables"]["m2_junction_ranking"].head(10)
    for _, j in junctions.iterrows():
        hot = j.junction_id in set(top.junction_id)
        ax.plot(j.longitude, j.latitude, marker="o", ms=5 if hot else 3, color=RED if hot else GREY, mec="white")
        if hot:
            ax.annotate(j.junction_name, (j.longitude, j.latitude), xytext=(4, 4), textcoords="offset points", fontsize=7, weight="bold")
    ax.set_xlim(C.LON_MIN, C.LON_MAX); ax.set_ylim(C.LAT_MIN, C.LAT_MAX)
    ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude")
    ax.set_title(f"Severity-weighted accident density (quartic KDE, bandwidth {C.KDE_BANDWIDTH_M} m)")
    save(fig, "06_hotspot_density_map.png")


def fig_severity(t):
    mix, zone = t["m3_severity_mix"], t["m3_severity_by_zone"].sort_values("accidents", ascending=False)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.8), gridspec_kw={"width_ratios": [1, 1.5]})
    a1.pie(mix.accidents, labels=[f"{s}\n{n:,} ({p}%)" for s, n, p in zip(mix.severity, mix.accidents, mix.share_pct)],
           colors=[SEV_COLORS[s] for s in mix.severity], startangle=90, wedgeprops={"width": .45}, textprops={"fontsize": 8})
    a1.set_title("Severity mix (9,600 accidents)"); a1.grid(False)
    bottom = np.zeros(len(zone))
    for s in ["minor", "serious", "fatal"]:
        a2.bar(zone.zone, zone[s], bottom=bottom, color=SEV_COLORS[s.capitalize()], label=s.capitalize()); bottom += zone[s].values
    for x, (tot, fr) in enumerate(zip(zone.accidents, zone.fatality_rate_pct)):
        a2.text(x, tot + 30, f"FR {fr}%", ha="center", fontsize=8)
    a2.set_ylim(0, 3000); a2.set_title("Severity by zone with fatality rate"); a2.legend(frameon=False)
    save(fig, "07_severity_mix_by_zone.png")


def fig_vehicle_band(t):
    v, b = t["m3_severity_by_vehicle"], t["m3_severity_by_time_band"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8))
    a1.barh(v.vehicle_type, v.accidents, color=BLUE); a1.invert_yaxis()
    for i, (n, fr) in enumerate(zip(v.accidents, v.fatality_rate_pct)):
        a1.text(n + 40, i, f"{n:,}  |  FR {fr}%", va="center", fontsize=8)
    a1.set_xlim(0, 6200); a1.set_title("Accidents and fatality rate by vehicle type")
    a2.bar(range(len(b)), b.share_pct, color=BLUE, width=.38, label="Share of accidents %")
    a2.bar(np.arange(len(b)) + .4, b.fatality_rate_pct, color=RED, width=.38, label="Fatality rate %")
    a2.set_xticks(np.arange(len(b)) + .2); a2.set_xticklabels([s.replace(" (", "\n(") for s in b.time_band], fontsize=7.5)
    a2.set_title("Time band: accident share vs fatality rate"); a2.legend(frameon=False)
    save(fig, "08_vehicle_and_time_band.png")


def fig_weather_road(t):
    w, r = t["m4_weather_summary"], t["m4_road_summary"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8))
    for ax, d, col, title in [(a1, w, "weather", "Weather condition"), (a2, r, "road_condition", "Road surface condition")]:
        x = np.arange(len(d))
        ax.bar(x, d.accidents, color=BLUE, width=.5)
        ax2 = ax.twinx(); ax2.grid(False)
        ax2.plot(x, d.fatality_rate_pct, color=RED, marker="o", lw=2)
        ax2.axhline(9.0, color=GREY, ls="--", lw=1); ax2.text(-0.45, 9.3, "network 9.0%", fontsize=7, color=GREY, ha="left")
        for xi, (n, fr) in enumerate(zip(d.accidents, d.fatality_rate_pct)):
            ax.text(xi, n + 60, f"{n:,}", ha="center", fontsize=8); ax2.text(xi, fr + .5, f"{fr}%", ha="center", fontsize=8, color=RED)
        ax.set_xticks(x); ax.set_xticklabels([s.replace(" / ", "/\n") for s in d[col]], fontsize=8)
        ax.set_ylim(0, d.accidents.max() * 1.25); ax2.set_ylim(0, 20); ax2.set_ylabel("Fatality rate %")
        ax.set_title(f"{title}: accidents (bars) and fatality rate (line)")
    save(fig, "09_weather_and_road.png")


def fig_los(t):
    m = t["m5_peak_hour_ci_matrix"].set_index("junction_name")
    order = t["m2_junction_ranking"].junction_name
    m = m.loc[order]
    fig, ax = plt.subplots(figsize=(9, 6.5))
    bounds = [0, .35, .55, .75, .90, 1.0, 1.6]
    cmap = matplotlib.colors.ListedColormap(["#2ECC71", "#A9DFBF", "#F9E79F", "#F5B041", "#E74C3C", "#7B241C"])
    norm = matplotlib.colors.BoundaryNorm(bounds, cmap.N)
    im = ax.imshow(m.values, cmap=cmap, norm=norm, aspect="auto"); ax.grid(False)
    ax.set_xticks(range(24)); ax.set_yticks(range(len(m))); ax.set_yticklabels(m.index, fontsize=8); ax.set_xlabel("Hour of day (2024 mean)")
    cb = plt.colorbar(im, ax=ax, fraction=.03, pad=.02, ticks=[.175, .45, .65, .825, .95, 1.3]); cb.ax.set_yticklabels(list("ABCDEF")); cb.set_label("Level of Service")
    ax.set_title("Congestion index (volume / capacity) by junction and hour, graded A-F")
    save(fig, "10_los_heatmap.png")


def fig_scatter(t, stats):
    r = t["m2_junction_ranking"]
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    ax.scatter(r.aadt, r.accidents, s=r.fatal_accidents * 4, c=[RED if h else BLUE for h in r.is_hotspot], alpha=.75, edgecolor="white")
    xs = np.linspace(r.aadt.min(), r.aadt.max(), 10)
    ax.plot(xs, stats["slope_per_vehicle"] * xs + stats["intercept"], color=GREY, ls="--", lw=1.5)
    for _, j in r.head(6).iterrows():
        ax.annotate(j.junction_name.split(" (")[0], (j.aadt, j.accidents), xytext=(5, 3), textcoords="offset points", fontsize=7)
    ax.set_xlabel("Mean AADT (vehicles / day)"); ax.set_ylabel("Accidents 2022-24")
    ax.set_title(f"Exposure vs accidents: Pearson r = {stats['pearson_r_aadt_vs_accidents']} (bubble size = fatal accidents)")
    save(fig, "11_exposure_scatter.png")


def main():
    res = run_all(write=True)
    t, s = res["tables"], res["stats"]
    for f in (fig_yearly, fig_monthly, fig_hourly, fig_weekday_hour, fig_chi, fig_severity, fig_vehicle_band, fig_weather_road, fig_los):
        f(t)
    fig_kde(res); fig_scatter(t, s)
    print("figures written to", C.OUT_FIGURES)


if __name__ == "__main__":
    main()
