-- Q9 Optimized: reads agg_thermal_excursion_daily
SELECT year_month,
       asset_type,
       warehouse_name,
       zone_or_vehicle,
       event_hour,
       SUM(reading_count) AS reading_count,
       ROUND(SUM(avg_temp_c * reading_count) / NULLIF(SUM(reading_count), 0), 2) AS avg_temp_c,
       ROUND(SUM(avg_humidity_pct * reading_count) / NULLIF(SUM(reading_count), 0), 2) AS avg_humidity_pct,
       SUM(temp_breach_count) AS temp_breach_count,
       SUM(humidity_breach_count) AS humidity_breach_count,
       SUM(total_breach_count) AS total_breach_count
FROM agg_thermal_excursion_daily
GROUP BY year_month, asset_type, warehouse_name, zone_or_vehicle, event_hour
ORDER BY total_breach_count DESC, year_month, event_hour;
