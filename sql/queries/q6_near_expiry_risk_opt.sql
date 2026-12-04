-- Q6 Optimized: reads pre-aggregated agg_near_expiry_latest
SELECT region,
       warehouse_name,
       therapeutic_class,
       expiry_bucket,
       SUM(lot_count)                   AS lot_count,
       SUM(available_packs)             AS available_packs,
       ROUND(SUM(at_risk_value_usd), 2) AS at_risk_value_usd
FROM agg_near_expiry_latest
GROUP BY region, warehouse_name, therapeutic_class, expiry_bucket
ORDER BY at_risk_value_usd DESC;
