-- Q10 Optimized: reads agg_carrier_otif_telemetry
SELECT carrier_name,
       transport_mode,
       SUM(shipment_lines) AS shipment_lines,
       ROUND(100.0 * SUM(otif_lines) / NULLIF(SUM(shipment_lines), 0), 2) AS otif_pct,
       ROUND(100.0 * SUM(excursion_shipments) / NULLIF(SUM(shipment_lines), 0), 2) AS excursion_rate_pct,
       ROUND(SUM(freight_cost_usd) / NULLIF(SUM(shipped_packs), 0), 4) AS freight_per_pack_usd,
       ROUND(SUM(avg_transit_hours * shipment_lines) / NULLIF(SUM(shipment_lines), 0), 1) AS avg_transit_hours
FROM agg_carrier_otif_telemetry
GROUP BY carrier_name, transport_mode
ORDER BY otif_pct DESC;
