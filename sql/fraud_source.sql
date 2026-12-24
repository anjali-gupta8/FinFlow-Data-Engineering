SELECT f.transaction_id, f.customer_id, f.merchant_id,
       m.merchant_category, f.event_time, f.amount_minor
FROM fact_transaction AS f
JOIN dim_merchant AS m ON f.merchant_id = m.merchant_id
ORDER BY f.event_time, f.transaction_id;
