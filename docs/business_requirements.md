# Business Requirements Document — Green Valley Lawn Care Operations & Billing Tracker (v1)

## 1. Plain-Language Problem Statement

**Green Valley Lawn Care** (a fictional residential and commercial landscaping business managing 18 clients across 24 properties) currently tracks completed mowing visits on paper clipboards, creates customer invoices manually from memory or scattered notes, and records checks, cash, Zelle, and card payments in an informal spreadsheet.

That paper-based process creates four costly operational problems:

1. **Silent Revenue Leakage (Completed-but-Unbilled Work):** Crews complete a mow or add-on mulch/edging job, the paper ticket is misplaced, and the customer is never invoiced.
2. **Billing Disputes & Double-Counting:** Commercial and multi-property customers receive consolidated invoices that do not clearly tie back to specific property visit dates—or worse, skipped/canceled visits accidentally appear on a bill.
3. **Blind Spots in Accounts Receivable (AR):** Partial payments (e.g., an HOA sending two separate checks) and overdue balances are difficult to track, delaying follow-ups past 30 days.
4. **Historical Pricing Distortion:** When the owner raises a property's mowing rate mid-season, overwriting the price in a flat spreadsheet corrupts historical revenue numbers and prior invoice tie-outs.

**v1 Goal:** Replace paper tracking with a single normalized SQLite database, automated SQL reporting, and fail-loud financial reconciliation checks that prove **zero revenue leakage and zero double-counting** every week.

---

## 2. Stakeholder Workflow

```text
1. Schedule & Service     2. Log Visit Outcome      3. Consolidate & Invoice     4. Record Payments       5. Weekly Review & Audit
─────────────────────     ────────────────────      ────────────────────────     ──────────────────       ────────────────────────
Active properties    ──►  Crew logs actual_date, ──► Office groups billable   ──► Payments logged as  ──►  run_reports.py runs 5
scheduled by cadence      status, snapshotted        completed visits per         cash/check/zelle/        SQL tie-out checks,
(weekly/biweekly) &       base_price_charged,        customer cadence             card (full or            flags unbilled backlog
service_day.              add-on extras, and         (per_visit, weekly,          partial); invoice        & aged AR, and builds
                          start/end times.           monthly) onto invoices.      status updated.          charts + action brief.
```

### Primary Stakeholders
- **Business Owner / Operations Manager:** Reviews `outputs/weekly_executive_summary.md` every Monday morning to see what completed work still needs invoicing and which overdue accounts require calls or reminders.
- **Bookkeeper / Billing Coordinator:** Uses `01_completed_unbilled_weekly.csv` to generate missing invoices, `02_invoice_aging_ar.csv` to run collections, and `03_reconciliation_checks.csv` to verify clean books before closing the week.
- **Field Crew Lead (v1 data producer / v2 route user):** Logs completed visits, rain reschedules, locked-gate skips, add-on work, and actual start/end timestamps.

---

## 3. Core Business Rules

### 3.1 Customers & Properties
- Every customer is classified as `residential` or `commercial` and assigned a billing cadence (`per_visit`, `weekly`, or `monthly`) and preferred payment method (`cash`, `check`, `zelle`, or `card`).
- A single customer may own **one or many properties** (e.g., commercial business parks, HOAs, or residential landlords with rental homes). Each property has its own `service_day`, `cadence` (`weekly` or `biweekly`), `current_base_price`, and `estimated_minutes`.

### 3.2 Visit Execution & Pricing
- **Visit-Time Price Snapshotting:** When a visit is completed, `visits.base_price_charged` copies the property's price in effect *on that date*. Subsequent increases to `properties.current_base_price` never alter historical visit revenue or previously issued invoices.
- **Add-On Services:** Optional upsells (edging, mulch, bush trimming, cleanup) are logged in `extra_services_amount` and `extra_services_note`. For every completed visit:
  `total_visit_amount = base_price_charged + extra_services_amount`.
- **Rain Delays:** Weather-delayed visits that are performed on a later day keep their original `scheduled_date`, record the actual completion date in `actual_date`, carry `status = 'completed'`, and are billed normally.
- **Skipped & Canceled Visits:** Visits with `status IN ('skipped', 'canceled')` must have `actual_date IS NULL`, `$0.00` charged across all amount columns, and `invoice_id IS NULL`. Non-completed work is never billed.

### 3.3 Invoicing & Payments
- **Consolidated Billing:** One invoice may cover a single visit (`per_visit`) or consolidate multiple visits across dates and/or multiple properties belonging to the **same customer** (`weekly` or `monthly`). Cross-customer billing on a single invoice is strictly prohibited.
- **Partial & Multi-Installment Payments:** An invoice may receive zero, one, or multiple payment rows in `payments`.
- **Invoice Status Integrity:** Every invoice status must strictly match its payment ledger:
  - `unpaid`: `SUM(payments.amount_paid) == $0.00`
  - `partial`: `$0.00 < SUM(payments.amount_paid) < invoice_total`
  - `paid`: `SUM(payments.amount_paid) == invoice_total`
  - `void`: Canceled draft/duplicate invoice; must have `$0.00` payments and `0` linked visits, and is excluded from AR aging and active revenue totals.

### 3.4 Reporting & Reconciliation Controls
- **Deterministic As-Of Date:** Aging calculations evaluate `days_past_due = as_of_date - due_date` relative to the fixed report date (`2026-06-29`) across four buckets: `Current`, `1-15 Days Past Due`, `16-30 Days Past Due`, and `30+ Days Past Due`.
- **Fail-Loud Reconciliation Gate:** Before executive summaries or charts are accepted, `03_reconciliation_checks.sql` must pass all 5 automated checks with **0 exceptions** and **$0.00 variance**:
  1. Revenue Tie-Out (`Completed = Billed + Unbilled`, plus row-level math and zero void links)
  2. Invoice-to-Visit Tie-Out (non-void `invoice_total == SUM(linked completed visits)`)
  3. No Billing Non-Completed Work (skipped/canceled visits are `$0.00` and unlinked)
  4. Payment-to-Status Integrity (payment sums match `paid` / `partial` / `unpaid` / `void` status)
  5. Customer Consistency (every linked visit's property belongs to its invoice's customer)

---

## 4. Strict v1 Scope vs. v2 Roadmap Boundary

| Capability | v1 (Built Now) | v2 Roadmap (Out of Scope for v1) |
| :--- | :--- | :--- |
| Data storage & integrity | Normalized 5-table SQLite DB (`data/lawn_care.db`) with FK & CHECK constraints | Multi-user PostgreSQL backend with audit log triggers |
| Operational dataset | Deterministic Python seed generator (`src/seed_data.py`) with 100% fictional data | Live mobile crew entry form & customer portal |
| Reporting & reconciliation | 4 standalone SQL scripts + Python runner (`src/run_reports.py`) exporting CSVs, PNGs, and Markdown brief | Interactive web dashboard & scheduled weekly email digests |
| Route & crew optimization | Schema-ready columns (`service_day`, `estimated_minutes`, `start_time`, `end_time`) | Geographic route clustering, drive-time traffic APIs, and crew capacity forecasting |
| Customer billing delivery | Structured invoice & AR ledger ready for export | Automated PDF invoice generation, Stripe/Zelle payment links, and overdue email reminders |
| Automated testing | `pytest` suite (`tests/test_reconciliation.py`) covering positive tie-outs and negative mutation traps | CI/CD pipeline with regression benchmarks |
