-- Q9 (Phase 3): Thermal & humidity excursion summary by warehouse zone / vehicle and hour
SELECT d.year_month,
       f.asset_type,
       COALESCE(w.warehouse_name, 'In-Transit') AS warehouse_name,
       COALESCE(z.storage_zone_id, dev.device_id) AS zone_or_vehicle,
       f.event_hour,
       COUNT(*) AS reading_count,
       ROUND(AVG(f.temperature_c), 2) AS avg_temp_c,
       ROUND(AVG(f.relative_humidity_pct), 2) AS avg_humidity_pct,
       SUM(f.temperature_breach_flag) AS temp_breach_count,
       SUM(f.humidity_breach_flag) AS humidity_breach_count,
       SUM(f.threshold_breach_flag) AS total_breach_count
FROM fact_iot_telemetry f
JOIN dim_event_date d        ON d.date_key = f.event_date_key
JOIN dim_device dev          ON dev.device_key = f.device_key
LEFT JOIN dim_warehouse w    ON w.warehouse_key = f.warehouse_key
LEFT JOIN dim_storage_zone z ON z.storage_zone_key = f.storage_zone_key
GROUP BY d.year_month, f.asset_type, warehouse_name, zone_or_vehicle, f.event_hour
ORDER BY total_breach_count DESC, d.year_month, f.event_hour;
