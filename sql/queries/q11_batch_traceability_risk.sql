-- Q11 (Phase 3): Cold-chain batch traceability & inventory quarantine risk
SELECT qa_disposition,
       region,
       warehouse_name,
       COUNT(*) AS batches,
       SUM(current_available_packs) AS available_packs,
       ROUND(SUM(at_risk_value_usd), 2) AS at_risk_value_usd
FROM agg_batch_traceability_risk
GROUP BY qa_disposition, region, warehouse_name
ORDER BY at_risk_value_usd DESC;
