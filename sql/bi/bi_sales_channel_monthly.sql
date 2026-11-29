SELECT
    d.year_month,
    CAST(strptime(d.year_month || '-01', '%Y-%m-%d') AS DATE) AS sales_month,
    COALESCE(j.sales_channel, 'Unknown') AS sales_channel,
    SUM(f.net_sales_amount_usd) AS net_sales_usd,
    SUM(f.gross_margin_usd) AS gross_margin_usd,
    SUM(f.quantity_sold_packs) AS units_sold,
    COUNT(*) AS transactions
FROM fact_pharmacy_sales f
JOIN dim_sales_date d ON d.date_key = f.sales_date_key
JOIN dim_sales_junk j ON j.sales_junk_key = f.sales_junk_key
GROUP BY d.year_month, sales_month, sales_channel
ORDER BY d.year_month, sales_channel;
