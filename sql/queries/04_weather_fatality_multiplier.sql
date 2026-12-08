-- Fatality rate by weather condition relative to the network rate (Module 4)
WITH net AS (SELECT 100.0 * SUM(CASE WHEN severity = 'Fatal' THEN 1 ELSE 0 END) / COUNT(*) AS fr FROM fact_accidents)
SELECT weather, SUM(accidents) AS accidents, SUM(fatal_accidents) AS fatal_accidents,
       ROUND(100.0 * SUM(fatal_accidents) / SUM(accidents), 1) AS fatality_rate_pct,
       ROUND(100.0 * SUM(fatal_accidents) / SUM(accidents) / (SELECT fr FROM net), 2) AS multiplier_vs_network
FROM v_weather_road GROUP BY weather ORDER BY fatality_rate_pct DESC;
