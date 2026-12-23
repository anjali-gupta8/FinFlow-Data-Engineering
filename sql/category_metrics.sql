SELECT m.merchant_category, COUNT(*) AS approved_count,
       COUNT(DISTINCT f.customer_id) AS unique_customers,
       SUM(f.amount_minor) / 100.0 AS approved_value_inr
FROM fact_transaction f JOIN dim_merchant m ON f.merchant_id = m.merchant_id
WHERE f.status = 'APPROVED' GROUP BY m.merchant_category ORDER BY approved_value_inr DESC;
