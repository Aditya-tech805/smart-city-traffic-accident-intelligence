-- Smart City Traffic & Accident Intelligence System
-- Star-schema data warehouse (MySQL 8.0). The SQLite variant used by the Python loader is schema_sqlite.sql.
CREATE DATABASE IF NOT EXISTS traffic_dw CHARACTER SET utf8mb4;
USE traffic_dw;

CREATE TABLE dim_location (
    location_id   INT PRIMARY KEY,
    junction_name VARCHAR(60) NOT NULL,
    zone          VARCHAR(20) NOT NULL,
    road_type     VARCHAR(20) NOT NULL,
    capacity_vph  INT NOT NULL,
    latitude      DECIMAL(9,6) NOT NULL,
    longitude     DECIMAL(9,6) NOT NULL,
    sensor_id     CHAR(4) NOT NULL
);

CREATE TABLE dim_date (
    date_id     INT PRIMARY KEY,            -- yyyymmdd
    full_date   DATE NOT NULL,
    year        SMALLINT NOT NULL,
    month       TINYINT NOT NULL,
    month_name  CHAR(3) NOT NULL,
    day_of_week CHAR(3) NOT NULL,
    is_weekend  BOOLEAN NOT NULL,
    season      VARCHAR(12) NOT NULL
);

CREATE TABLE dim_time (
    time_id      TINYINT PRIMARY KEY,        -- hour 0-23
    time_band    VARCHAR(24) NOT NULL,
    is_peak_hour BOOLEAN NOT NULL
);

CREATE TABLE dim_weather (
    weather_id  TINYINT PRIMARY KEY,
    weather     VARCHAR(20) NOT NULL
);

CREATE TABLE dim_vehicle (
    vehicle_id   TINYINT PRIMARY KEY,
    vehicle_type VARCHAR(24) NOT NULL
);

CREATE TABLE fact_accidents (
    accident_id     INT PRIMARY KEY,
    location_id     INT NOT NULL,
    date_id         INT NOT NULL,
    time_id         TINYINT NOT NULL,
    weather_id      TINYINT NOT NULL,
    vehicle_id      TINYINT NOT NULL,
    severity        ENUM('Minor','Serious','Fatal') NOT NULL,
    severity_score  TINYINT NOT NULL,           -- 1 / 4 / 12
    persons_killed  TINYINT NOT NULL,
    persons_injured TINYINT NOT NULL,
    road_condition  VARCHAR(24) NOT NULL,
    latitude        DECIMAL(9,6) NOT NULL,
    longitude       DECIMAL(9,6) NOT NULL,
    reported_by     VARCHAR(20),
    FOREIGN KEY (location_id) REFERENCES dim_location(location_id),
    FOREIGN KEY (date_id)     REFERENCES dim_date(date_id),
    FOREIGN KEY (time_id)     REFERENCES dim_time(time_id),
    FOREIGN KEY (weather_id)  REFERENCES dim_weather(weather_id),
    FOREIGN KEY (vehicle_id)  REFERENCES dim_vehicle(vehicle_id),
    INDEX ix_acc_loc_date (location_id, date_id),
    INDEX ix_acc_sev (severity)
);

CREATE TABLE fact_traffic_hourly (
    location_id      INT NOT NULL,
    date_id          INT NOT NULL,
    time_id          TINYINT NOT NULL,
    volume           INT NOT NULL,
    volume_imputed   BOOLEAN NOT NULL,
    congestion_index DECIMAL(5,3) NOT NULL,     -- volume / capacity
    los              CHAR(1) NOT NULL,          -- A-F
    PRIMARY KEY (location_id, date_id, time_id),
    FOREIGN KEY (location_id) REFERENCES dim_location(location_id),
    FOREIGN KEY (date_id)     REFERENCES dim_date(date_id),
    FOREIGN KEY (time_id)     REFERENCES dim_time(time_id)
);

-- Load helpers (adjust paths; requires local_infile=1)
-- LOAD DATA LOCAL INFILE 'data/processed/accidents_clean.csv' INTO TABLE staging_accidents FIELDS TERMINATED BY ',' IGNORE 1 LINES;
