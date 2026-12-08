-- Junctions with three or more hours per day at CI >= 0.85 in 2024 (Module 5)
SELECT junction_name, zone, COUNT(*) AS hours_ci_ge_085, MAX(mean_ci) AS peak_ci,
       GROUP_CONCAT(hour) AS congested_hours
FROM v_peak_hours WHERE year = 2024 AND mean_ci >= 0.85
GROUP BY junction_name, zone HAVING COUNT(*) >= 3 ORDER BY peak_ci DESC;
