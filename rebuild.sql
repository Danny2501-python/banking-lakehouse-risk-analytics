-- Spark SQL. Bronze views are registered by glue/rebuild.py.
CREATE OR REPLACE TEMP VIEW dim_loan_account AS
SELECT try_cast(a.SNAPSHOT_DATE AS DATE) snapshot_date,
       l.ACN loan_id, l.CID customer_id, l.BOO branch_code,
       upper(trim(l.CRCD)) currency_code, l.CCODE segment_code,
       try_cast(l.BAL AS DECIMAL(24,2)) outstanding,
       try_cast(a.ORIGINAL_PRINCIPAL AS DECIMAL(24,2)) original_principal,
       try_cast(a.DPD AS INT) dpd, upper(trim(a.LOAN_STATUS)) loan_status
FROM prf_ln l LEFT JOIN stg_loan_attributes a ON l.ACN=a.ACN AND l.CID=a.CID;

CREATE OR REPLACE TEMP VIEW dq_loan_exceptions AS
SELECT *, CASE
 WHEN snapshot_date IS NULL THEN 'MISSING_SNAPSHOT'
 WHEN currency_code IS NULL OR currency_code='' THEN 'MISSING_CURRENCY'
 WHEN outstanding IS NULL OR outstanding<0 THEN 'INVALID_BALANCE'
 WHEN dpd IS NULL OR dpd<0 THEN 'INVALID_DPD'
END rule_code
FROM dim_loan_account
WHERE snapshot_date IS NULL OR currency_code IS NULL OR currency_code=''
   OR outstanding IS NULL OR outstanding<0 OR dpd IS NULL OR dpd<0;

CREATE OR REPLACE TEMP VIEW valid_loans AS
SELECT * FROM dim_loan_account
WHERE snapshot_date IS NOT NULL AND currency_code IS NOT NULL AND currency_code<>''
  AND outstanding>=0 AND dpd>=0;

CREATE OR REPLACE TEMP VIEW mart_lending_portfolio_daily AS
SELECT snapshot_date,currency_code,count(*) total_loans,count(DISTINCT customer_id) total_customers,
 sum(outstanding) total_outstanding,sum(original_principal) total_original_principal,
 avg(outstanding) avg_outstanding,count_if(dpd>=1) overdue_loans,
 count_if(loan_status='ACTIVE') active_loans,count_if(loan_status='CLOSED') closed_loans
FROM valid_loans GROUP BY snapshot_date,currency_code;

CREATE OR REPLACE TEMP VIEW mart_credit_risk_daily AS
SELECT snapshot_date,currency_code,count(*) total_loans,sum(outstanding) total_outstanding,
 count_if(dpd>=1) dpd1_loans,count_if(dpd>=30) dpd30_loans,count_if(dpd>=60) dpd60_loans,count_if(dpd>=90) dpd90_loans,
 sum(CASE WHEN dpd>=1 THEN outstanding ELSE 0 END) dpd1_balance,
 sum(CASE WHEN dpd>=30 THEN outstanding ELSE 0 END) dpd30_balance,
 sum(CASE WHEN dpd>=60 THEN outstanding ELSE 0 END) dpd60_balance,
 sum(CASE WHEN dpd>=90 THEN outstanding ELSE 0 END) dpd90_balance,
 100*try_divide(sum(CASE WHEN dpd>=30 THEN outstanding ELSE 0 END),sum(outstanding)) par30_pct
FROM valid_loans GROUP BY snapshot_date,currency_code;

CREATE OR REPLACE TEMP VIEW mart_branch_performance_daily AS
SELECT snapshot_date,currency_code,branch_code,count(*) total_loans,
 count(DISTINCT customer_id) total_customers,sum(outstanding) total_outstanding,
 100*try_divide(sum(CASE WHEN dpd>=30 THEN outstanding ELSE 0 END),sum(outstanding)) par30_pct
FROM valid_loans GROUP BY snapshot_date,currency_code,branch_code;

CREATE OR REPLACE TEMP VIEW mart_customer_segment_daily AS
SELECT snapshot_date,currency_code,coalesce(nullif(trim(segment_code),''),'UNKNOWN') customer_segment,
 count(*) total_loans,count(DISTINCT customer_id) total_customers,sum(outstanding) total_outstanding,
 100*try_divide(sum(CASE WHEN dpd>=30 THEN outstanding ELSE 0 END),sum(outstanding)) par30_pct
FROM valid_loans GROUP BY snapshot_date,currency_code,coalesce(nullif(trim(segment_code),''),'UNKNOWN');

CREATE OR REPLACE TEMP VIEW mart_customer_concentration_daily AS
WITH customers AS (
 SELECT snapshot_date,currency_code,customer_id,sum(outstanding) balance
 FROM valid_loans GROUP BY snapshot_date,currency_code,customer_id
), ranked AS (
 SELECT *,row_number() OVER(PARTITION BY snapshot_date,currency_code ORDER BY balance DESC,customer_id) rn
 FROM customers
)
SELECT snapshot_date,currency_code,count(*) total_customers,sum(balance) total_outstanding,
 100*try_divide(sum(IF(rn=1,balance,0)),sum(balance)) top1_pct,
 100*try_divide(sum(IF(rn<=5,balance,0)),sum(balance)) top5_pct,
 100*try_divide(sum(IF(rn<=10,balance,0)),sum(balance)) top10_pct,
 100*try_divide(sum(IF(rn<=20,balance,0)),sum(balance)) top20_pct
FROM ranked GROUP BY snapshot_date,currency_code;

CREATE OR REPLACE TEMP VIEW mart_data_quality_daily AS
SELECT snapshot_date,currency_code,rule_code,count(*) total_exceptions,count(*) open_exceptions,
 cast(0 AS BIGINT) investigating_exceptions,cast(0 AS BIGINT) resolved_exceptions,
 sum(coalesce(outstanding,0)) affected_balance
FROM dq_loan_exceptions GROUP BY snapshot_date,currency_code,rule_code;
