-- Athena read-only example. Returns non-overlapping DPD bands by snapshot and currency.
SELECT snapshot_date, currency_code, band AS delinquency_band, balance
FROM banking_gold.mart_credit_risk_daily
CROSS JOIN UNNEST(
    ARRAY['Current', '1–29 days', '30–59 days', '60–89 days', '90+ days'],
    ARRAY[
        total_outstanding - dpd1_balance,
        dpd1_balance - dpd30_balance,
        dpd30_balance - dpd60_balance,
        dpd60_balance - dpd90_balance,
        dpd90_balance
    ]
) AS bands(band, balance);
