SELECT date_key, COUNT(*) AS transaction_count,
       SUM(CASE WHEN status = 'APPROVED' THEN 1 ELSE 0 END) AS approved_count,
       SUM(CASE WHEN status = 'DECLINED' THEN 1 ELSE 0 END) AS declined_count,
       SUM(CASE WHEN status = 'APPROVED' THEN amount_minor ELSE 0 END) / 100.0 AS approved_value_inr,
       ROUND(100.0 * SUM(CASE WHEN status = 'DECLINED' THEN 1 ELSE 0 END) / COUNT(*), 2) AS decline_rate_pct
FROM fact_transaction GROUP BY date_key ORDER BY date_key;
