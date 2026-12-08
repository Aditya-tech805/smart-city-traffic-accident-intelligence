-- Top-10 junctions by accident count with exposure-adjusted rate (Module 2)
SELECT junction_name, zone, accidents, fatal_accidents, fatality_rate_pct, aadt, accidents_per_million_vehicles
FROM v_hotspots ORDER BY accidents DESC LIMIT 10;
