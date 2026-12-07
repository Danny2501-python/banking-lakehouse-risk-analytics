-- Replace banking_rebuild_gold and banking_rebuild_silver with the deployed databases.
SELECT 'lending_portfolio' AS mart, count(*) AS row_count,
       sum(total_outstanding) AS balance_vnd, CAST(NULL AS bigint) AS exceptions
FROM banking_rebuild_gold.mart_lending_portfolio_daily
WHERE snapshot_date = DATE '2026-11-20' AND currency_code = 'VND'
UNION ALL
SELECT 'credit_risk', count(*), sum(total_outstanding), NULL
FROM banking_rebuild_gold.mart_credit_risk_daily
WHERE snapshot_date = DATE '2026-11-20' AND currency_code = 'VND'
UNION ALL
SELECT 'branch_performance', count(*), sum(total_outstanding), NULL
FROM banking_rebuild_gold.mart_branch_performance_daily
WHERE snapshot_date = DATE '2026-11-20' AND currency_code = 'VND'
UNION ALL
SELECT 'customer_segment', count(*), sum(total_outstanding), NULL
FROM banking_rebuild_gold.mart_customer_segment_daily
WHERE snapshot_date = DATE '2026-11-20' AND currency_code = 'VND'
UNION ALL
SELECT 'customer_concentration', count(*), sum(total_outstanding), NULL
FROM banking_rebuild_gold.mart_customer_concentration_daily
WHERE snapshot_date = DATE '2026-11-20' AND currency_code = 'VND'
UNION ALL
SELECT 'data_quality', count(*), NULL, coalesce(sum(total_exceptions), 0)
FROM banking_rebuild_gold.mart_data_quality_daily
WHERE snapshot_date = DATE '2026-11-20' AND currency_code = 'VND';

WITH silver_counts AS (
    SELECT snapshot_date, currency_code,
           count(*) AS silver_loan_rows,
           count(DISTINCT customer_id) AS distinct_cid,
           count(DISTINCT loan_id) AS distinct_acn,
           sum(outstanding) AS silver_balance,
           count_if(dpd >= 1) AS silver_overdue_loans
    FROM banking_rebuild_silver.dim_loan_account
    WHERE snapshot_date = DATE '2026-11-20' AND currency_code = 'VND'
      AND outstanding >= 0 AND dpd >= 0
    GROUP BY snapshot_date, currency_code
)
SELECT s.*, g.total_loans, g.total_customers, g.total_outstanding, g.overdue_loans
FROM silver_counts AS s
JOIN banking_rebuild_gold.mart_lending_portfolio_daily AS g
  USING (snapshot_date, currency_code);
