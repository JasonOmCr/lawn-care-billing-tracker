-- =============================================================================
-- Report 02: Accounts Receivable (AR) Aging Report
-- Purpose: Compute amount_paid and balance_due for every non-void invoice with
--          an open balance (> $0.00), bucketed relative to the fixed report
--          as-of date (2026-06-29).
-- =============================================================================

WITH params AS (
    SELECT '2026-06-29' AS as_of_date
),
payment_totals AS (
    SELECT
        invoice_id,
        ROUND(SUM(amount_paid), 2) AS amount_paid,
        COUNT(payment_id)          AS payment_count,
        MAX(payment_date)          AS last_payment_date
    FROM payments
    GROUP BY invoice_id
),
open_invoices AS (
    SELECT
        i.invoice_id,
        i.invoice_number,
        c.customer_id,
        c.customer_name,
        c.customer_type,
        c.preferred_payment_method,
        i.invoice_date,
        i.due_date,
        i.status                                                           AS invoice_status,
        ROUND(i.invoice_total, 2)                                          AS invoice_total,
        ROUND(COALESCE(pt.amount_paid, 0.00), 2)                           AS amount_paid,
        ROUND(i.invoice_total - COALESCE(pt.amount_paid, 0.00), 2)         AS balance_due,
        COALESCE(pt.payment_count, 0)                                      AS payment_count,
        pt.last_payment_date,
        CAST(JULIANDAY(p.as_of_date) - JULIANDAY(i.due_date) AS INTEGER)   AS raw_days_past_due,
        p.as_of_date
    FROM invoices AS i
    INNER JOIN customers AS c
        ON c.customer_id = i.customer_id
    CROSS JOIN params AS p
    LEFT JOIN payment_totals AS pt
        ON pt.invoice_id = i.invoice_id
    WHERE i.status != 'void'
      AND CAST(ROUND((i.invoice_total - COALESCE(pt.amount_paid, 0.00)) * 100) AS INTEGER) > 0
)
SELECT
    invoice_id,
    invoice_number,
    customer_id,
    customer_name,
    customer_type,
    preferred_payment_method,
    invoice_date,
    due_date,
    invoice_status,
    invoice_total,
    amount_paid,
    balance_due,
    payment_count,
    COALESCE(last_payment_date, '') AS last_payment_date,
    CASE
        WHEN raw_days_past_due > 0 THEN raw_days_past_due
        ELSE 0
    END AS days_past_due,
    CASE
        WHEN raw_days_past_due <= 0 THEN 'Current'
        WHEN raw_days_past_due BETWEEN 1 AND 15 THEN '1-15 Days Past Due'
        WHEN raw_days_past_due BETWEEN 16 AND 30 THEN '16-30 Days Past Due'
        ELSE '30+ Days Past Due'
    END AS aging_bucket,
    as_of_date
FROM open_invoices
ORDER BY
    CASE
        WHEN raw_days_past_due > 30 THEN 1
        WHEN raw_days_past_due BETWEEN 16 AND 30 THEN 2
        WHEN raw_days_past_due BETWEEN 1 AND 15 THEN 3
        ELSE 4
    END ASC,
    days_past_due DESC,
    balance_due DESC,
    invoice_number ASC;
