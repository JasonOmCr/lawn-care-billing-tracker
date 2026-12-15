-- =============================================================================
-- Report 04: Customer KPI Summary
-- Purpose: Per-customer operational & financial scorecard aggregated in
--          separate grain-safe CTEs to prevent join fan-out.
-- =============================================================================

WITH property_stats AS (
    SELECT
        customer_id,
        COUNT(property_id) AS property_count
    FROM properties
    WHERE is_active = 1
    GROUP BY customer_id
),
visit_stats AS (
    SELECT
        p.customer_id,
        SUM(CASE WHEN v.status = 'completed' THEN 1 ELSE 0 END)                                      AS completed_visits,
        SUM(CASE WHEN v.status IN ('skipped', 'canceled') THEN 1 ELSE 0 END)                         AS skipped_visits,
        ROUND(SUM(CASE WHEN v.status = 'completed' THEN v.total_visit_amount ELSE 0 END), 2)         AS total_earned_revenue,
        ROUND(SUM(CASE WHEN v.status = 'completed' AND v.invoice_id IS NOT NULL THEN v.total_visit_amount ELSE 0 END), 2) AS billed_revenue,
        ROUND(SUM(CASE WHEN v.status = 'completed' AND v.invoice_id IS NULL THEN v.total_visit_amount ELSE 0 END), 2)     AS unbilled_revenue
    FROM properties AS p
    LEFT JOIN visits AS v
        ON v.property_id = p.property_id
    GROUP BY p.customer_id
),
payment_by_invoice AS (
    SELECT
        invoice_id,
        ROUND(SUM(amount_paid), 2) AS amount_paid
    FROM payments
    GROUP BY invoice_id
),
ar_stats AS (
    SELECT
        i.customer_id,
        COUNT(i.invoice_id)                                                       AS non_void_invoices,
        ROUND(SUM(i.invoice_total), 2)                                            AS total_invoiced,
        ROUND(SUM(COALESCE(pbi.amount_paid, 0.00)), 2)                            AS collected_cash,
        ROUND(SUM(i.invoice_total - COALESCE(pbi.amount_paid, 0.00)), 2)          AS outstanding_ar_balance
    FROM invoices AS i
    LEFT JOIN payment_by_invoice AS pbi
        ON pbi.invoice_id = i.invoice_id
    WHERE i.status != 'void'
    GROUP BY i.customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    c.customer_type,
    c.billing_frequency,
    c.preferred_payment_method,
    COALESCE(ps.property_count, 0)         AS property_count,
    COALESCE(vs.completed_visits, 0)       AS completed_visits,
    COALESCE(vs.skipped_visits, 0)         AS skipped_visits,
    ROUND(COALESCE(vs.total_earned_revenue, 0.00), 2)   AS total_earned_revenue,
    ROUND(COALESCE(vs.billed_revenue, 0.00), 2)         AS billed_revenue,
    ROUND(COALESCE(vs.unbilled_revenue, 0.00), 2)       AS unbilled_revenue,
    ROUND(COALESCE(ar.collected_cash, 0.00), 2)         AS collected_cash,
    ROUND(COALESCE(ar.outstanding_ar_balance, 0.00), 2) AS outstanding_ar_balance,
    CASE
        WHEN COALESCE(ar.total_invoiced, 0) > 0
        THEN ROUND((COALESCE(ar.collected_cash, 0.00) / ar.total_invoiced) * 100.0, 1)
        ELSE 0.0
    END AS collection_rate_pct
FROM customers AS c
LEFT JOIN property_stats AS ps
    ON ps.customer_id = c.customer_id
LEFT JOIN visit_stats AS vs
    ON vs.customer_id = c.customer_id
LEFT JOIN ar_stats AS ar
    ON ar.customer_id = c.customer_id
ORDER BY
    total_earned_revenue DESC,
    c.customer_name ASC;
