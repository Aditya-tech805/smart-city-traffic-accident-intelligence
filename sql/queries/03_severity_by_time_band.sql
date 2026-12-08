-- Share of accidents vs fatality rate by time band (Module 3)
SELECT time_band, SUM(accidents) AS accidents,
       ROUND(100.0 * SUM(accidents) / (SELECT COUNT(*) FROM fact_accidents), 1) AS share_pct,
       ROUND(100.0 * SUM(CASE WHEN severity = 'Fatal' THEN accidents ELSE 0 END) / SUM(accidents), 1) AS fatality_rate_pct,
       SUM(accidents * severity_score) AS swas
FROM v_severity GROUP BY time_band ORDER BY fatality_rate_pct DESC;
