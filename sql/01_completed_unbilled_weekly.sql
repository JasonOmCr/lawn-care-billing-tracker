-- =============================================================================
-- Report 01: Weekly Completed-but-Unbilled Summary
-- Purpose: Identify completed visits with no linked invoice (invoice_id IS NULL),
--          grouped by service week (Monday start), customer, and property so the
--          owner can immediately generate missing invoices and prevent leakage.
-- =============================================================================

SELECT
    DATE(
        v.actual_date,
        '-' || ((CAST(STRFTIME('%w', v.actual_date) AS INTEGER) + 6) % 7) || ' days'
    )                                                  AS service_week_start,
    c.customer_id,
    c.customer_name,
    c.customer_type,
    c.billing_frequency,
    p.property_id,
    p.property_label,
    COUNT(v.visit_id)                                  AS unbilled_visit_count,
    GROUP_CONCAT(v.actual_date, ', ')                  AS visit_dates,
    ROUND(SUM(v.base_price_charged), 2)                AS unbilled_base_amount,
    ROUND(SUM(v.extra_services_amount), 2)             AS unbilled_extras_amount,
    ROUND(SUM(v.total_visit_amount), 2)                AS total_unbilled_amount,
    COALESCE(GROUP_CONCAT(v.extra_services_note, '; '), '') AS extra_service_notes
FROM visits AS v
INNER JOIN properties AS p
    ON p.property_id = v.property_id
INNER JOIN customers AS c
    ON c.customer_id = p.customer_id
WHERE v.status = 'completed'
  AND v.invoice_id IS NULL
GROUP BY
    service_week_start,
    c.customer_id,
    c.customer_name,
    c.customer_type,
    c.billing_frequency,
    p.property_id,
    p.property_label
ORDER BY
    service_week_start ASC,
    total_unbilled_amount DESC,
    c.customer_name ASC;
