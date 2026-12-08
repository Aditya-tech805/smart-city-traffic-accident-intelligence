-- Share of traffic and of accidents falling in the seven peak hours (Module 5)
SELECT
  (SELECT ROUND(100.0 * SUM(CASE WHEN is_peak_hour = 1 THEN mean_volume ELSE 0 END) / SUM(mean_volume), 1) FROM v_peak_hours WHERE year = 2024) AS peak_traffic_share_pct,
  (SELECT ROUND(100.0 * SUM(CASE WHEN t.is_peak_hour = 1 THEN 1 ELSE 0 END) / COUNT(*), 1)
     FROM fact_accidents f JOIN dim_time t ON t.time_id = f.time_id) AS peak_accident_share_pct;
