-- Q12 (Phase 3): Hourly thermal exposure & compliance by asset type
SELECT asset_type,
       event_hour,
       SUM(reading_count) AS readings,
       ROUND(AVG(avg_temp_c), 2) AS avg_temp_c,
       SUM(total_breach_count) AS breaches,
       ROUND(AVG(excursion_degree_hours), 3) AS avg_degree_hours,
       ROUND(AVG(thermal_compliance_pct), 2) AS compliance_pct
FROM fact_hourly_thermal_exposure
GROUP BY asset_type, event_hour
ORDER BY asset_type, event_hour;
