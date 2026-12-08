# Tableau hotspot density map

1. Connect to `data/processed/accidents_clean.csv` (or the `v_hotspots` view) and `data/processed/dim_junction.csv`;
   relate on `junction_id`.
2. Drag `longitude` to Columns and `latitude` to Rows (set both as dimensions, geographic role Lon/Lat).
3. Marks type **Density**. Drop `severity_score` on **Size/Weight** so fatal crashes count twelve times a minor one.
   Density intensity about 65 %, radius about 15 px, which matches a 250 m kernel bandwidth at the default zoom.
4. Add a second marks layer with `dim_junction` points, label the top-10 junctions using the
   `chi_rank` field from `outputs/tables/m2_junction_ranking.csv`.
5. Filters: Year, Zone, Severity, Weather, Hour band; show as single-value dropdowns and apply to all worksheets.
6. Tooltip: Junction | Zone | Accidents | Fatal | Fatality rate | AADT | CHI rank.
7. Combine with the severity and weather sheets in a dashboard sized 1280 x 800 and publish to Tableau Public.

The static equivalent produced by Python is `outputs/figures/06_hotspot_density_map.png`.
