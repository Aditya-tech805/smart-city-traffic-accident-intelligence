-- Accidents, fatal accidents and casualties per year with year-over-year growth (Module 1)
WITH y AS (
    SELECT d.year, COUNT(*) AS accidents, SUM(CASE WHEN f.severity = 'Fatal' THEN 1 ELSE 0 END) AS fatal_accidents,
           SUM(f.persons_killed) AS persons_killed
    FROM fact_accidents f JOIN dim_date d ON d.date_id = f.date_id GROUP BY d.year)
SELECT year, accidents, fatal_accidents, persons_killed,
       ROUND(100.0 * (accidents - LAG(accidents) OVER (ORDER BY year)) / LAG(accidents) OVER (ORDER BY year), 1) AS yoy_pct
FROM y ORDER BY year;
