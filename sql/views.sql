-- Reporting views consumed by Excel, Tableau and Power BI (portable SQL: runs on MySQL 8 and SQLite)

-- M2: junction-level exposure-adjusted hotspot metrics (CHI is finished in Python/DAX because it needs min-max over the filtered set)
CREATE VIEW v_hotspots AS
WITH acc AS (
    SELECT location_id, COUNT(*) AS accidents,
           SUM(CASE WHEN severity = 'Fatal' THEN 1 ELSE 0 END) AS fatal_accidents,
           SUM(severity_score) AS swas, SUM(persons_killed) AS persons_killed
    FROM fact_accidents GROUP BY location_id),
exposure AS (
    SELECT t.location_id, SUM(t.volume) * 1.0 / COUNT(DISTINCT t.date_id) AS aadt, COUNT(DISTINCT d.year) AS years
    FROM fact_traffic_hourly t JOIN dim_date d ON d.date_id = t.date_id GROUP BY t.location_id)
SELECT l.location_id, l.junction_name, l.zone, l.latitude, l.longitude,
       a.accidents, a.fatal_accidents, a.swas, a.persons_killed,
       ROUND(100.0 * a.fatal_accidents / a.accidents, 1) AS fatality_rate_pct,
       ROUND(e.aadt, 0) AS aadt,
       ROUND(a.accidents * 1000000.0 / (e.aadt * 365 * e.years), 2) AS accidents_per_million_vehicles
FROM dim_location l JOIN acc a ON a.location_id = l.location_id JOIN exposure e ON e.location_id = l.location_id;

-- M3: severity mix by zone, vehicle type and time band
CREATE VIEW v_severity AS
SELECT l.zone, v.vehicle_type, t.time_band, d.season, f.severity, f.severity_score,
       COUNT(*) AS accidents, SUM(f.persons_killed) AS persons_killed, SUM(f.persons_injured) AS persons_injured
FROM fact_accidents f
JOIN dim_location l ON l.location_id = f.location_id
JOIN dim_vehicle v ON v.vehicle_id = f.vehicle_id
JOIN dim_time t ON t.time_id = f.time_id
JOIN dim_date d ON d.date_id = f.date_id
GROUP BY l.zone, v.vehicle_type, t.time_band, d.season, f.severity, f.severity_score;

-- M4: weather and road-surface condition
CREATE VIEW v_weather_road AS
SELECT w.weather, f.road_condition, d.month, d.season,
       COUNT(*) AS accidents,
       SUM(CASE WHEN f.severity = 'Fatal' THEN 1 ELSE 0 END) AS fatal_accidents,
       ROUND(100.0 * SUM(CASE WHEN f.severity = 'Fatal' THEN 1 ELSE 0 END) / COUNT(*), 1) AS fatality_rate_pct
FROM fact_accidents f JOIN dim_weather w ON w.weather_id = f.weather_id JOIN dim_date d ON d.date_id = f.date_id
GROUP BY w.weather, f.road_condition, d.month, d.season;

-- M1/M5: hourly volume, congestion index and LOS per junction and year
CREATE VIEW v_peak_hours AS
SELECT l.junction_name, l.zone, d.year, t.time_id AS hour, t.is_peak_hour,
       ROUND(AVG(f.volume), 0) AS mean_volume, ROUND(AVG(f.congestion_index), 3) AS mean_ci,
       CASE WHEN AVG(f.congestion_index) <= 0.35 THEN 'A' WHEN AVG(f.congestion_index) <= 0.55 THEN 'B'
            WHEN AVG(f.congestion_index) <= 0.75 THEN 'C' WHEN AVG(f.congestion_index) <= 0.90 THEN 'D'
            WHEN AVG(f.congestion_index) <= 1.00 THEN 'E' ELSE 'F' END AS los
FROM fact_traffic_hourly f JOIN dim_location l ON l.location_id = f.location_id
JOIN dim_date d ON d.date_id = f.date_id JOIN dim_time t ON t.time_id = f.time_id
GROUP BY l.junction_name, l.zone, d.year, t.time_id, t.is_peak_hour;
