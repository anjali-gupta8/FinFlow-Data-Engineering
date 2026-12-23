WITH spending AS (
 SELECT c.customer_id, SUM(f.amount_minor) / 100.0 AS approved_value_inr,
        COUNT(*) AS approved_count
 FROM fact_transaction f JOIN dim_customer c ON f.customer_id = c.customer_id
 WHERE f.status = 'APPROVED' GROUP BY c.customer_id
), ranked AS (
 SELECT *, DENSE_RANK() OVER (ORDER BY approved_value_inr DESC) AS spend_rank FROM spending
)
SELECT * FROM ranked WHERE spend_rank <= 10 ORDER BY spend_rank, customer_id;
