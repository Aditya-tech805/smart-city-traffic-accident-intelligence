-- SQLite version of the traffic_dw star schema (used by src/traffic_intel/load_warehouse.py)
PRAGMA foreign_keys = ON;
DROP VIEW IF EXISTS v_hotspots; DROP VIEW IF EXISTS v_severity; DROP VIEW IF EXISTS v_weather_road; DROP VIEW IF EXISTS v_peak_hours;
DROP TABLE IF EXISTS fact_traffic_hourly; DROP TABLE IF EXISTS fact_accidents;
DROP TABLE IF EXISTS dim_location; DROP TABLE IF EXISTS dim_date; DROP TABLE IF EXISTS dim_time; DROP TABLE IF EXISTS dim_weather; DROP TABLE IF EXISTS dim_vehicle;

CREATE TABLE dim_location (location_id INTEGER PRIMARY KEY, junction_name TEXT NOT NULL, zone TEXT NOT NULL, road_type TEXT NOT NULL,
    capacity_vph INTEGER NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL, sensor_id TEXT NOT NULL);
CREATE TABLE dim_date (date_id INTEGER PRIMARY KEY, full_date TEXT NOT NULL, year INTEGER NOT NULL, month INTEGER NOT NULL,
    month_name TEXT NOT NULL, day_of_week TEXT NOT NULL, is_weekend INTEGER NOT NULL, season TEXT NOT NULL);
CREATE TABLE dim_time (time_id INTEGER PRIMARY KEY, time_band TEXT NOT NULL, is_peak_hour INTEGER NOT NULL);
CREATE TABLE dim_weather (weather_id INTEGER PRIMARY KEY, weather TEXT NOT NULL);
CREATE TABLE dim_vehicle (vehicle_id INTEGER PRIMARY KEY, vehicle_type TEXT NOT NULL);
CREATE TABLE fact_accidents (accident_id INTEGER PRIMARY KEY, location_id INTEGER NOT NULL REFERENCES dim_location, date_id INTEGER NOT NULL REFERENCES dim_date,
    time_id INTEGER NOT NULL REFERENCES dim_time, weather_id INTEGER NOT NULL REFERENCES dim_weather, vehicle_id INTEGER NOT NULL REFERENCES dim_vehicle,
    severity TEXT NOT NULL CHECK (severity IN ('Minor','Serious','Fatal')), severity_score INTEGER NOT NULL, persons_killed INTEGER NOT NULL,
    persons_injured INTEGER NOT NULL, road_condition TEXT NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL, reported_by TEXT);
CREATE TABLE fact_traffic_hourly (location_id INTEGER NOT NULL REFERENCES dim_location, date_id INTEGER NOT NULL REFERENCES dim_date,
    time_id INTEGER NOT NULL REFERENCES dim_time, volume INTEGER NOT NULL, volume_imputed INTEGER NOT NULL, congestion_index REAL NOT NULL,
    los TEXT NOT NULL, PRIMARY KEY (location_id, date_id, time_id));
CREATE INDEX ix_acc_loc_date ON fact_accidents(location_id, date_id);
CREATE INDEX ix_acc_sev ON fact_accidents(severity);
