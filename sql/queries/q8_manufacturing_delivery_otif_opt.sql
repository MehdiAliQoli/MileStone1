-- Q8 Optimized: reads pre-aggregated agg_replenishment_otif_monthly
SELECT year_month,
       warehouse_name,
       region,
       carrier_name,
       SUM(shipment_lines) AS shipment_lines,
       ROUND(100.0 * SUM(otif_lines) / NULLIF(SUM(shipment_lines), 0), 2) AS otif_pct,
       ROUND(SUM(avg_transit_hours * shipment_lines) / NULLIF(SUM(shipment_lines), 0), 1) AS avg_transit_hours,
       ROUND(SUM(freight_cost_usd), 2) AS freight_cost_usd
FROM agg_replenishment_otif_monthly
GROUP BY year_month, warehouse_name, region, carrier_name
ORDER BY year_month, otif_pct DESC;
