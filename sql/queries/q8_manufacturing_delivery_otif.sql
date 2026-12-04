-- Q8 (Phase 2): Inbound replenishment OTIF & freight efficiency by warehouse and carrier
SELECT d.year_month,
       w.warehouse_name,
       w.region,
       c.carrier_name,
       COUNT(*) AS shipment_lines,
       ROUND(100.0 * SUM(f.otif_flag) / NULLIF(COUNT(*), 0), 2) AS otif_pct,
       ROUND(AVG(f.transit_hours), 1) AS avg_transit_hours,
       ROUND(SUM(f.freight_cost_usd), 2) AS freight_cost_usd
FROM fact_manufacturer_delivery f
JOIN dim_dispatch_date d ON d.date_key = f.dispatch_date_key
JOIN dim_warehouse w     ON w.warehouse_key = f.warehouse_key
JOIN dim_carrier c       ON c.carrier_key = f.carrier_key
GROUP BY d.year_month, w.warehouse_name, w.region, c.carrier_name
ORDER BY d.year_month, otif_pct DESC;
