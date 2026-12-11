-- Q10 (Phase 3): Carrier OTIF & freight cost efficiency correlated with IoT cold-chain breaches
WITH ship_iot AS (
    SELECT shipment_id,
           SUM(threshold_breach_flag) AS total_breaches,
           AVG(temperature_c) AS avg_temp_c
    FROM fact_iot_telemetry
    WHERE shipment_id IS NOT NULL AND shipment_id <> ''
    GROUP BY shipment_id
)
SELECT c.carrier_name,
       c.transport_mode,
       COUNT(*) AS shipment_lines,
       ROUND(100.0 * SUM(f.otif_flag) / NULLIF(COUNT(*), 0), 2) AS otif_pct,
       ROUND(100.0 * SUM(CASE WHEN COALESCE(s.total_breaches, 0) > 0 OR COALESCE(f.temperature_excursion_flag, 0) = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS excursion_rate_pct,
       ROUND(SUM(f.freight_cost_usd) / NULLIF(SUM(f.shipped_quantity_packs), 0), 4) AS freight_per_pack_usd,
       ROUND(AVG(f.transit_hours), 1) AS avg_transit_hours
FROM fact_manufacturer_delivery f
JOIN dim_carrier c ON c.carrier_key = f.carrier_key
LEFT JOIN ship_iot s ON s.shipment_id = f.shipment_id
GROUP BY c.carrier_name, c.transport_mode
ORDER BY otif_pct DESC;
