# Project Spec: Lawn Care Operations & Billing Tracker (v1)

## 1. Objective
Build a clean, reproducible Business Analyst / Data Analyst portfolio project for a fictional company, **Green Valley Lawn Care**.

The system replaces paper tracking for customer properties, recurring mowing visits, invoicing, and payments, and produces a **Weekly Completed-but-Unbilled Report**, an **Accounts Receivable Aging Report**, and automated **SQL Reconciliation Checks** proving zero revenue leakage or double-counting.

**Privacy Rule:** 100% fictional names, addresses, emails, phone numbers, and dollar figures. No real personal or business data anywhere in the repository.

---

## 2. Strict v1 Scope vs. v2 Roadmap

### In Scope (Build Now)
- Normalized SQLite database (`data/lawn_care.db`) created from `sql/schema.sql`.
- Deterministic Python data generator (`src/seed_data.py`) creating realistic, slightly messy fictional operations data.
- Standalone SQL reporting and reconciliation scripts (`sql/`).
- Python report runner (`src/run_reports.py`) that executes all SQL queries, exports CSVs, validates reconciliation checks (failing loudly if any check fails), generates PNG charts, and writes an executive summary.
- Automated test suite (`tests/test_reconciliation.py`).
- Portfolio documentation (`docs/business_requirements.md`, `docs/er_diagram.md`, and recruiter-ready `README.md`).

### Out of Scope (Document in v2 Roadmap Only — Do NOT Build)
- Web frontend, mobile app, or authentication.
- Route optimization / traffic API integration (keep `service_day`, `start_time`, and `end_time` columns in `visits` so the schema is v2-ready).
- PDF invoice generation or email sending.

---

## 3. Target Repository Structure

```text
lawn-care-billing-tracker/
├── README.md
├── SPEC.md
├── BUILD_SUMMARY.md
├── requirements.txt
├── .gitignore
├── docs/
│   ├── business_requirements.md
│   └── er_diagram.md
├── sql/
│   ├── schema.sql
│   ├── 01_completed_unbilled_weekly.sql
│   ├── 02_invoice_aging_ar.sql
│   ├── 03_reconciliation_checks.sql
│   └── 04_customer_kpi_summary.sql
├── src/
│   ├── init_db.py
│   ├── seed_data.py
│   └── run_reports.py
├── data/
│   └── lawn_care.db
├── outputs/
│   ├── csv/
│   ├── charts/
│   └── weekly_executive_summary.md
└── tests/
    └── test_reconciliation.py
```

---

## 4. Relational Schema (`sql/schema.sql`)
Enable `PRAGMA foreign_keys = ON;`. Use integer cents OR REAL rounded consistently to 2 decimal places (document choice clearly; INTEGER cents or strict 2-decimal NUMERIC is preferred to avoid floating-point drift).

### Tables
- **customers**
  - `customer_id` (PK)
  - `customer_name` (TEXT, NOT NULL)
  - `customer_type` (TEXT, CHECK IN `'residential'`, `'commercial'`)
  - `email` (TEXT)
  - `phone` (TEXT)
  - `billing_frequency` (TEXT, CHECK IN `'per_visit'`, `'weekly'`, `'monthly'`)
  - `preferred_payment_method` (TEXT, CHECK IN `'cash'`, `'check'`, `'zelle'`, `'card'`)
  - `is_active` (INTEGER, DEFAULT 1)
  - `created_at` (TEXT, ISO date)

- **properties**
  - `property_id` (PK)
  - `customer_id` (FK -> `customers.customer_id`)
  - `property_label` (TEXT, NOT NULL — e.g., `"Main Residence"`, `"North Entrance"`)
  - `street_address` (TEXT, NOT NULL)
  - `service_day` (TEXT, CHECK IN `'Monday'`, `'Tuesday'`, `'Wednesday'`, `'Thursday'`, `'Friday'`, `'Saturday'`)
  - `cadence` (TEXT, CHECK IN `'weekly'`, `'biweekly'`)
  - `current_base_price` (NUMERIC, NOT NULL)
  - `estimated_minutes` (INTEGER, NOT NULL)
  - `is_active` (INTEGER, DEFAULT 1)

- **invoices**
  - `invoice_id` (PK)
  - `customer_id` (FK -> `customers.customer_id`)
  - `invoice_number` (TEXT, UNIQUE, NOT NULL — e.g., `INV-2026-0001`)
  - `invoice_date` (TEXT, ISO date, NOT NULL)
  - `due_date` (TEXT, ISO date, NOT NULL)
  - `invoice_total` (NUMERIC, NOT NULL)
  - `status` (TEXT, CHECK IN `'unpaid'`, `'partial'`, `'paid'`, `'void'`)

- **visits**
  - `visit_id` (PK)
  - `property_id` (FK -> `properties.property_id`)
  - `scheduled_date` (TEXT, ISO date, NOT NULL)
  - `actual_date` (TEXT, ISO date, NULL if skipped/canceled)
  - `status` (TEXT, CHECK IN `'completed'`, `'skipped'`, `'rescheduled'`, `'canceled'`)
  - `base_price_charged` (NUMERIC, NOT NULL — snapshotted at visit time so rate increases do not rewrite history)
  - `extra_services_amount` (NUMERIC, DEFAULT 0)
  - `extra_services_note` (TEXT)
  - `total_visit_amount` (NUMERIC, NOT NULL — equals `base_price_charged + extra_services_amount` for completed visits; `0` for skipped/canceled)
  - `start_time` (TEXT, HH:MM, nullable — v2 route prep)
  - `end_time` (TEXT, HH:MM, nullable — v2 route prep)
  - `invoice_id` (FK -> `invoices.invoice_id`, NULL when unbilled)
  - `notes` (TEXT)

- **payments**
  - `payment_id` (PK)
  - `invoice_id` (FK -> `invoices.invoice_id`)
  - `payment_date` (TEXT, ISO date, NOT NULL)
  - `amount_paid` (NUMERIC, NOT NULL)
  - `payment_method` (TEXT, CHECK IN `'cash'`, `'check'`, `'zelle'`, `'card'`)

---

## 5. Fictional Dataset Requirements (`src/seed_data.py`)
Use a fixed random seed (`random.seed(42)`) and a fixed "report as-of date" (e.g., `2026-06-29`) so all aging numbers and reports are 100% deterministic.

- **Scale:** 18 customers (14 residential, 4 commercial/HOA) owning 24 properties total (at least 4 customers have multiple properties).
- **Time Window:** 8 full weeks of scheduled visits (~150–200 visit rows).
- **Required Realistic Scenarios (for portfolio storytelling):**
  - **Historical Rate Changes:** At least 2 properties had a base price increase mid-period (e.g., $85 -> $95). Earlier visits retain the old `base_price_charged`; later visits use the new rate.
  - **Rain Delays & Skips:** Include 1 rainy Tuesday where visits were pushed to Wednesday (`actual_date` later than `scheduled_date`), plus ~8–12 skipped/canceled visits with $0 charged and `invoice_id IS NULL`.
  - **Add-On Extras:** ~10–15 completed visits include extra services (edging, mulch, bush trimming, leaf cleanup).
  - **Completed-but-Unbilled Backlog:** Leave 10–14 completed visits across the last 2–3 weeks with `invoice_id IS NULL` so the weekly report flags clear, actionable unbilled revenue.
  - **Mixed Invoice & Payment States:** Include paid invoices, partially paid invoices (multiple or partial rows in `payments`), current unpaid invoices, and at least 3 overdue invoices (16–30 days and 30+ days past due).
  - **Consolidated Billing:** At least 3 invoices consolidate multiple visits (and/or multiple properties for the same customer) onto a single invoice.

---

## 6. Required SQL Queries (`sql/`)
- **`01_completed_unbilled_weekly.sql`**
  - Lists every completed visit with `invoice_id IS NULL` (detail view) AND/OR weekly summary grouped by service week, customer, and property, showing visit count and total unbilled dollars.
- **`02_invoice_aging_ar.sql`**
  - Computes `amount_paid` (from `payments`) and `balance_due` for every non-void invoice with `balance_due` greater than 0, categorized into `Current`, `1-15 Days Past Due`, `16-30 Days Past Due`, and `30+ Days Past Due` relative to the fixed as-of date.
- **`03_reconciliation_checks.sql`**
  - Must verify and return pass/fail rows for:
    - **Check 1 (Revenue Tie-Out):** `SUM(completed visits)` equals `SUM(billed completed visits) + SUM(unbilled completed visits)` (variance = 0).
    - **Check 2 (Invoice-to-Visit Tie-Out):** Every non-void invoice's `invoice_total` equals the sum of `total_visit_amount` of its linked visits (0 mismatched invoices).
    - **Check 3 (No Billing Non-Completed Work):** 0 skipped or canceled visits have a non-null `invoice_id` or non-zero `total_visit_amount`.
    - **Check 4 (Payment-to-Status Integrity):** Invoice `status` (`paid`, `partial`, `unpaid`) matches actual `SUM(payments.amount_paid)` vs. `invoice_total` (0 mismatches).
    - **Check 5 (Customer Consistency):** Every linked visit's property belongs to the same `customer_id` as its invoice (0 cross-customer errors).
- **`04_customer_kpi_summary.sql`**
  - Per-customer summary: property count, completed visits, skipped visits, total earned revenue, unbilled revenue, collected cash, and outstanding AR balance.

---

## 7. Outputs & Visualizations (`src/run_reports.py`)
- Export each SQL report to `outputs/csv/`.
- Generate 2–3 clean, presentation-ready matplotlib PNG charts in `outputs/charts/`:
  - `weekly_revenue_billed_vs_unbilled.png` (stacked bar chart by week).
  - `ar_aging_summary.png` (outstanding balance by aging bucket).
  - `top_customers_revenue_vs_outstanding.png` (horizontal bar chart).
- Generate `outputs/weekly_executive_summary.md` highlighting exact dollar figures and concrete next actions for the business owner (e.g., which customers to invoice immediately, which overdue accounts to follow up on).

---

## 8. Documentation & Acceptance Criteria
- `docs/business_requirements.md`: Plain-language problem statement, stakeholder workflow, business rules, and v1/v2 boundary.
- `docs/er_diagram.md`: Mermaid ER diagram plus brief design rationale (multi-property customers, visit-level price snapshotting, consolidated invoicing).
- `README.md`: Recruiter-ready overview structured as Business Problem -> Data Model & Reconciliation -> Key Findings (with embedded chart images) -> How to Run Locally -> v2 Roadmap.
- **Done Definition:** Running `python src/init_db.py && python src/run_reports.py && pytest` succeeds cleanly with zero errors and 100% passing reconciliation checks.
