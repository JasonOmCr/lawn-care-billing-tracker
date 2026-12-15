-- =============================================================================
-- Report 03: Automated SQL Reconciliation Checks
-- Purpose: Prove zero revenue leakage, zero double-counting, and complete
--          referential & financial consistency across visits, invoices,
--          properties, and payments.
--
-- Every check compares integer-cent equivalents to avoid floating-point drift.
-- Any row with status = 'FAIL' causes src/run_reports.py to abort loudly.
-- =============================================================================

WITH
-- Check 1: Completed revenue = Billed completed revenue + Unbilled completed revenue
-- Also verifies row-level visit math (base + extras = total) and non-void linkage.
check_1_calc AS (
    SELECT
        COALESCE(SUM(CASE WHEN v.status = 'completed' THEN CAST(ROUND(v.total_visit_amount * 100) AS INTEGER) ELSE 0 END), 0) AS completed_cents,
        COALESCE(SUM(CASE WHEN v.status = 'completed' AND v.invoice_id IS NOT NULL AND i.status != 'void' THEN CAST(ROUND(v.total_visit_amount * 100) AS INTEGER) ELSE 0 END), 0) AS billed_completed_cents,
        COALESCE(SUM(CASE WHEN v.status = 'completed' AND v.invoice_id IS NULL THEN CAST(ROUND(v.total_visit_amount * 100) AS INTEGER) ELSE 0 END), 0) AS unbilled_completed_cents,
        COALESCE(SUM(CASE WHEN v.status = 'completed' AND CAST(ROUND((v.base_price_charged + v.extra_services_amount) * 100) AS INTEGER) != CAST(ROUND(v.total_visit_amount * 100) AS INTEGER) THEN 1 ELSE 0 END), 0) AS bad_row_math_count,
        COALESCE(SUM(CASE WHEN v.status = 'completed' AND v.invoice_id IS NOT NULL AND i.status = 'void' THEN 1 ELSE 0 END), 0) AS linked_to_void_count
    FROM visits AS v
    LEFT JOIN invoices AS i
        ON i.invoice_id = v.invoice_id
),

-- Check 2: Every non-void invoice_total equals SUM(total_visit_amount) of linked completed visits
invoice_visit_tie AS (
    SELECT
        i.invoice_id,
        CAST(ROUND(i.invoice_total * 100) AS INTEGER)                                                     AS inv_cents,
        COALESCE(SUM(CASE WHEN v.status = 'completed' THEN CAST(ROUND(v.total_visit_amount * 100) AS INTEGER) ELSE 0 END), 0) AS visits_cents,
        COUNT(v.visit_id)                                                                                 AS linked_visit_count
    FROM invoices AS i
    LEFT JOIN visits AS v
        ON v.invoice_id = i.invoice_id
    WHERE i.status != 'void'
    GROUP BY i.invoice_id, i.invoice_total
),
check_2_calc AS (
    SELECT
        COUNT(CASE WHEN inv_cents != visits_cents OR linked_visit_count = 0 THEN 1 END) AS mismatch_count,
        COALESCE(SUM(ABS(inv_cents - visits_cents)), 0)                                 AS total_variance_cents,
        COUNT(*)                                                                        AS checked_invoices
    FROM invoice_visit_tie
),

-- Check 3: Zero skipped or canceled visits have an invoice_id or non-zero amount
check_3_calc AS (
    SELECT
        COUNT(*) AS violation_count,
        COALESCE(SUM(CAST(ROUND(ABS(total_visit_amount) * 100) AS INTEGER)), 0) AS violation_cents
    FROM visits
    WHERE status IN ('skipped', 'canceled')
      AND (
          invoice_id IS NOT NULL
          OR CAST(ROUND(total_visit_amount * 100) AS INTEGER) != 0
          OR CAST(ROUND(base_price_charged * 100) AS INTEGER) != 0
          OR CAST(ROUND(extra_services_amount * 100) AS INTEGER) != 0
      )
),

-- Check 4: Payment-to-status integrity across all invoices (including void)
invoice_payment_tie AS (
    SELECT
        i.invoice_id,
        i.status,
        CAST(ROUND(i.invoice_total * 100) AS INTEGER)                                   AS inv_cents,
        COALESCE(SUM(CAST(ROUND(p.amount_paid * 100) AS INTEGER)), 0)                   AS paid_cents,
        (SELECT COUNT(*) FROM visits AS v WHERE v.invoice_id = i.invoice_id)            AS linked_visits
    FROM invoices AS i
    LEFT JOIN payments AS p
        ON p.invoice_id = i.invoice_id
    GROUP BY i.invoice_id, i.status, i.invoice_total
),
check_4_calc AS (
    SELECT
        COUNT(
            CASE
                WHEN status = 'paid'    AND paid_cents != inv_cents THEN 1
                WHEN status = 'partial' AND (paid_cents <= 0 OR paid_cents >= inv_cents) THEN 1
                WHEN status = 'unpaid'  AND paid_cents != 0 THEN 1
                WHEN status = 'void'    AND (paid_cents != 0 OR linked_visits != 0) THEN 1
            END
        ) AS mismatch_count,
        COALESCE(
            SUM(
                CASE
                    WHEN status = 'paid'   AND paid_cents != inv_cents THEN ABS(inv_cents - paid_cents)
                    WHEN status = 'unpaid' AND paid_cents != 0         THEN paid_cents
                    WHEN status = 'void'   AND paid_cents != 0         THEN paid_cents
                    WHEN status = 'partial' AND paid_cents >= inv_cents THEN paid_cents - inv_cents
                    ELSE 0
                END
            ),
            0
        ) AS variance_cents,
        COUNT(*) AS checked_invoices
    FROM invoice_payment_tie
),

-- Check 5: Every linked visit's property belongs to the same customer_id as its invoice
check_5_calc AS (
    SELECT
        COUNT(*) AS cross_customer_errors,
        COALESCE(SUM(CAST(ROUND(v.total_visit_amount * 100) AS INTEGER)), 0) AS misassigned_cents
    FROM visits AS v
    INNER JOIN properties AS p
        ON p.property_id = v.property_id
    INNER JOIN invoices AS i
        ON i.invoice_id = v.invoice_id
    WHERE p.customer_id != i.customer_id
)

SELECT
    'CHECK_1' AS check_id,
    'Revenue Tie-Out (Completed = Billed + Unbilled)' AS check_name,
    CASE
        WHEN (completed_cents - (billed_completed_cents + unbilled_completed_cents)) = 0
         AND bad_row_math_count = 0
         AND linked_to_void_count = 0
        THEN 'PASS'
        ELSE 'FAIL'
    END AS status,
    (bad_row_math_count + linked_to_void_count + CASE WHEN completed_cents != (billed_completed_cents + unbilled_completed_cents) THEN 1 ELSE 0 END) AS exception_count,
    ROUND((completed_cents - (billed_completed_cents + unbilled_completed_cents)) / 100.0, 2) AS variance_amount,
    PRINTF(
        'Completed=$%.2f; Billed=$%.2f + Unbilled=$%.2f; RowMathErr=%d; VoidLinks=%d',
        completed_cents / 100.0,
        billed_completed_cents / 100.0,
        unbilled_completed_cents / 100.0,
        bad_row_math_count,
        linked_to_void_count
    ) AS details
FROM check_1_calc

UNION ALL

SELECT
    'CHECK_2' AS check_id,
    'Invoice-to-Visit Tie-Out (Non-Void Invoices)' AS check_name,
    CASE
        WHEN mismatch_count = 0 AND total_variance_cents = 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS status,
    mismatch_count AS exception_count,
    ROUND(total_variance_cents / 100.0, 2) AS variance_amount,
    PRINTF(
        'Verified %d non-void invoices; mismatched=%d',
        checked_invoices,
        mismatch_count
    ) AS details
FROM check_2_calc

UNION ALL

SELECT
    'CHECK_3' AS check_id,
    'No Billing Non-Completed Work (Skipped/Canceled)' AS check_name,
    CASE
        WHEN violation_count = 0 AND violation_cents = 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS status,
    violation_count AS exception_count,
    ROUND(violation_cents / 100.0, 2) AS variance_amount,
    PRINTF(
        'Skipped/canceled visits with invoice or non-zero amount=%d',
        violation_count
    ) AS details
FROM check_3_calc

UNION ALL

SELECT
    'CHECK_4' AS check_id,
    'Payment-to-Status Integrity (Paid/Partial/Unpaid/Void)' AS check_name,
    CASE
        WHEN mismatch_count = 0 AND variance_cents = 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS status,
    mismatch_count AS exception_count,
    ROUND(variance_cents / 100.0, 2) AS variance_amount,
    PRINTF(
        'Verified %d invoices against payment sums; status mismatches=%d',
        checked_invoices,
        mismatch_count
    ) AS details
FROM check_4_calc

UNION ALL

SELECT
    'CHECK_5' AS check_id,
    'Customer Consistency (Visit Property = Invoice Customer)' AS check_name,
    CASE
        WHEN cross_customer_errors = 0 AND misassigned_cents = 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS status,
    cross_customer_errors AS exception_count,
    ROUND(misassigned_cents / 100.0, 2) AS variance_amount,
    PRINTF(
        'Cross-customer visit-to-invoice mismatches=%d',
        cross_customer_errors
    ) AS details
FROM check_5_calc;
