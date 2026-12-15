# Entity-Relationship Diagram & Data Model Rationale

## 1. Mermaid ER Diagram

```mermaid
erDiagram
    customers ||--|{ properties : "owns"
    customers ||--o{ invoices : "is_billed"
    properties ||--o{ visits : "receives"
    invoices o|--o{ visits : "consolidates"
    invoices ||--o{ payments : "settled_by"

    customers {
        INTEGER customer_id PK
        TEXT customer_name
        TEXT customer_type "residential | commercial"
        TEXT email
        TEXT phone
        TEXT billing_frequency "per_visit | weekly | monthly"
        TEXT preferred_payment_method "cash | check | zelle | card"
        INTEGER is_active
        TEXT created_at "ISO YYYY-MM-DD"
    }

    properties {
        INTEGER property_id PK
        INTEGER customer_id FK
        TEXT property_label
        TEXT street_address
        TEXT service_day "Monday..Saturday"
        TEXT cadence "weekly | biweekly"
        NUMERIC current_base_price "2-decimal USD"
        INTEGER estimated_minutes
        INTEGER is_active
    }

    invoices {
        INTEGER invoice_id PK
        INTEGER customer_id FK
        TEXT invoice_number UK
        TEXT invoice_date "ISO YYYY-MM-DD"
        TEXT due_date "ISO YYYY-MM-DD"
        NUMERIC invoice_total "2-decimal USD"
        TEXT status "unpaid | partial | paid | void"
    }

    visits {
        INTEGER visit_id PK
        INTEGER property_id FK
        TEXT scheduled_date "ISO YYYY-MM-DD"
        TEXT actual_date "nullable ISO date"
        TEXT status "completed | skipped | rescheduled | canceled"
        NUMERIC base_price_charged "snapshotted 2-decimal USD"
        NUMERIC extra_services_amount "2-decimal USD"
        TEXT extra_services_note
        NUMERIC total_visit_amount "2-decimal USD"
        TEXT start_time "nullable HH:MM (v2 prep)"
        TEXT end_time "nullable HH:MM (v2 prep)"
        INTEGER invoice_id FK "nullable until billed"
        TEXT notes
    }

    payments {
        INTEGER payment_id PK
        INTEGER invoice_id FK
        TEXT payment_date "ISO YYYY-MM-DD"
        NUMERIC amount_paid "2-decimal USD"
        TEXT payment_method "cash | check | zelle | card"
    }
```

---

## 2. Key Schema Design Decisions

### 2.1 Separating `customers` from `properties` (1:N)
In a flat spreadsheet, commercial accounts (such as HOAs and office parks) and residential landlords with multiple rental units end up duplicated across rows, making customer-level AR and revenue summaries error-prone. Splitting `customers` (the billing entity) from `properties` (the physical service locations) allows:
- Independent service schedules (`service_day`, `cadence`) and base prices per lot.
- Unified customer-level billing, payment preferences, and consolidated monthly/weekly statements.

### 2.2 Visit-Level Price Snapshotting (`visits.base_price_charged`)
`properties.current_base_price` always stores the active rate for *future* work, whereas `visits.base_price_charged` snapshots the rate charged *at the time of service*.
- When Green Valley Lawn Care raised rates on 3 properties starting `2026-06-01`, all May visits retained their original rates (`$185`, `$85`, `$65`) while June visits captured the new rates (`$205`, `$95`, `$75`).
- Historical invoices remain permanently reconciled to their underlying visits with zero retroactive drift.

### 2.3 Nullable Foreign Key for Consolidated Invoicing (`visits.invoice_id`)
Linking `visits.invoice_id -> invoices.invoice_id` (nullable) solves two critical operational requirements at once:
1. **Unbilled Revenue Detection:** Every completed visit with `invoice_id IS NULL` immediately surfaces in `sql/01_completed_unbilled_weekly.sql`.
2. **Flexible Consolidation Without Extra Join Complexity:** One `per_visit` invoice points to 1 visit, while a `monthly` commercial invoice seamlessly consolidates 10–12 visits across multiple properties onto a single invoice—while preserving a strict `1 visit -> at most 1 invoice` guarantee that prevents double-billing by design.

### 2.4 Monetary Precision & Floating-Point Protection
All monetary columns use strict 2-decimal `NUMERIC` values in US dollars guarded by schema-level constraints (`ROUND(col, 2) = col` and non-negative checks).
- Python generation (`src/seed_data.py`) computes totals using `decimal.Decimal`.
- SQL reconciliation checks (`sql/03_reconciliation_checks.sql`) compare integer-cent equivalents (`CAST(ROUND(val * 100) AS INTEGER)`) so tie-outs are immune to binary floating-point rounding drift while keeping dollar columns readable in SQL and CSV exports.

### 2.5 Grain-Safe Aggregation to Prevent Join Fan-Out
Because `customers` branches into two independent many-sided paths (`customers -> properties -> visits` and `customers -> invoices -> payments`), joining all five tables in a single flat `SELECT` would multiply rows and double-count revenue or payments. `sql/04_customer_kpi_summary.sql` avoids fan-out by aggregating each grain in its own CTE (`property_stats`, `visit_stats`, `payment_by_invoice`, `ar_stats`) before joining back to `customers`.

### 2.6 v2 Route-Optimization Readiness
`properties.service_day`, `properties.estimated_minutes`, `visits.start_time`, and `visits.end_time` are populated in v1 so that v2 route-efficiency analysis (actual vs. estimated crew duration, drive-time gaps, and daily route balancing) can be layered on without a breaking schema migration.
