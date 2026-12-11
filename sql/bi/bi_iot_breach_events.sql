SELECT f.event_timestamp_utc,
       f.sensor_reading_id,
       COALESCE(f.asset_type, 'Unknown') AS asset_type,
       COALESCE(d.device_id, 'Unknown') AS device_id,
       COALESCE(w.warehouse_name, 'In-Transit') AS warehouse_name,
       COALESCE(w.region, 'In-Transit') AS region,
       COALESCE(z.storage_zone_id, d.device_id, 'Unknown') AS zone_or_vehicle,
       COALESCE(f.shipment_id, '') AS shipment_id,
       f.temperature_c,
       f.storage_min_temp_c,
       f.storage_max_temp_c,
       f.temp_deviation_c,
       f.relative_humidity_pct,
       f.shock_g,
       COALESCE(f.door_open_flag, 0) AS door_open_flag,
       COALESCE(aj.alert_severity, 'Warning') AS alert_severity,
       f.latitude,
       f.longitude
FROM fact_iot_telemetry f
JOIN dim_device d            ON d.device_key = f.device_key
JOIN dim_alert_junk aj       ON aj.alert_junk_key = f.alert_junk_key
LEFT JOIN dim_warehouse w    ON w.warehouse_key = f.warehouse_key
LEFT JOIN dim_storage_zone z ON z.storage_zone_key = f.storage_zone_key
WHERE f.threshold_breach_flag = 1
ORDER BY f.event_timestamp_utc DESC
LIMIT 1000;
