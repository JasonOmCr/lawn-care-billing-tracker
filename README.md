# Lawn Care Operations & Billing Tracker (v1)

A reproducible Business Analyst / Data Analyst portfolio project built for a fictional service business, **Green Valley Lawn Care**. Using a normalized SQLite database, standalone SQL reporting scripts, automated financial reconciliation checks, and a Python reporting pipeline, this project replaces paper-based tracking with an audit-ready revenue and Accounts Receivable (AR) workflow.

> **Privacy Note:** 100% of customer names, addresses, emails, phone numbers, and dollar figures in this repository are fictional and deterministically generated (`random.seed(42)`).

---

## 1. Business Problem

Small field-service businesses relying on paper clipboards and manual spreadsheets routinely suffer from:
- **Unbilled Completed Work (Revenue Leakage):** Finished mowing jobs or add-on mulch/edging tickets slip through the cracks between the field crew and weekly billing.
- **Double-Counting & Disputed Invoices:** Multi-property commercial/HOA accounts receive consolidated bills that are difficult to tie back to individual visits, or skipped/canceled visits get billed by mistake.
- **Unmanaged Accounts Receivable:** Partial check payments and 30+ day overdue balances go unnoticed without structured AR aging.
- **Broken Historical Pricing:** Mid-season price increases overwrite spreadsheet rates and distort historical revenue tie-outs.

**Solution:** A 5-table relational SQLite schema paired with automated SQL reconciliation checks that **fail loudly** if a single penny is miscounted, plus weekly CSV exports, visual charts, and an actionable executive summary.

---

## 2. Data Model & Reconciliation

### Normalized 5-Table Schema (`sql/schema.sql`)
- **`customers`** (18 accounts: 14 residential, 4 commercial/HOA) — billing cadence (`per_visit`, `weekly`, `monthly`) and payment preferences.
- **`properties`** (24 service locations; 4 multi-property accounts) — service day, `weekly`/`biweekly` cadence, `current_base_price`, and `estimated_minutes`.
- **`visits`** (168 scheduled rows across 8 full weeks) — snapshots `base_price_charged` at visit time, captures add-on extras, tracks rain delays and `$0` skips/cancellations, links to `invoice_id` (NULL when unbilled), and stores `start_time`/`end_time` for v2 route analysis.
- **`invoices`** (79 invoices: 78 active + 1 voided draft) — supports single-visit and consolidated multi-visit/multi-property billing.
- **`payments`** (64 payment rows) — supports full, partial, and multi-installment settlements across cash, check, Zelle, and card.

See [docs/er_diagram.md](docs/er_diagram.md) for the full Mermaid ER diagram and design rationale, and [docs/business_requirements.md](docs/business_requirements.md) for business rules and stakeholder workflows.

### Automated SQL Reconciliation Controls (`sql/03_reconciliation_checks.sql`)
Every pipeline run executes five integer-cent SQL tie-out checks and aborts with a non-zero exit code if any check fails:

| Check ID | Reconciliation Control | Result | Exceptions | Variance | Audit Proof |
| :--- | :--- | :---: | ---: | ---: | :--- |
| `CHECK_1` | Revenue Tie-Out (`Completed = Billed + Unbilled`) | **PASS** | 0 | $0.00 | Completed = $19,200.00; Billed = $17,995.00 + Unbilled = $1,205.00 |
| `CHECK_2` | Invoice-to-Visit Tie-Out (Non-Void Invoices) | **PASS** | 0 | $0.00 | 78 non-void invoices match linked visit sums |
| `CHECK_3` | No Billing Non-Completed Work | **PASS** | 0 | $0.00 | 0 skipped/canceled visits have an invoice or non-zero charge |
| `CHECK_4` | Payment-to-Status Integrity | **PASS** | 0 | $0.00 | 79 invoices (`paid`/`partial`/`unpaid`/`void`) match payment ledger |
| `CHECK_5` | Cross-Customer Consistency | **PASS** | 0 | $0.00 | 0 visits billed to a different customer's invoice |

Automated negative tests in `tests/test_reconciliation.py` intentionally inject each failure mode (row math error, invoice total drift, billed skipped visit, status/payment mismatch, cross-customer link) to prove every control catches real-world data defects.

---

## 3. Key Findings (As of `2026-06-29`)

Across the 8-week operating window (`2026-05-04` to `2026-06-27`):
- **Total Earned Revenue:** **$19,200.00** across 158 completed visits (with 10 skipped/canceled visits properly zeroed out and unbilled).
- **Immediate Invoicing Opportunity (Unbilled Backlog):** **$1,205.00** across **12 completed visits** spanning the last 3 weeks (including a missed Week 6 residential ticket from `2026-06-08` and 8 recent Week 8 visits).
- **Cash Collection & Open AR:** **$11,205.00** collected (**62.3%** of billed revenue), leaving **$6,790.00** in open AR across 20 invoices—of which **$5,200.00 (76.6%)** is current (mostly June monthly commercial invoices due `2026-07-12`) and **$1,590.00 (23.4%)** is past due, including **$453.00** across 6 invoices aged **16+ days**.
- **Operational Edge Cases Handled Cleanly:** 3 mid-period property rate increases preserved May historical pricing; 4 rain-delayed Tuesday visits (`2026-05-19` -> `2026-05-20`) were completed and billed without disruption; 13 add-on service upsells generated **$910.00** in incremental revenue; and 20 invoices consolidated multiple visits/properties onto single customer statements.

### Weekly Completed Revenue: Billed vs. Unbilled Backlog
![Weekly Revenue Billed vs Unbilled](outputs/charts/weekly_revenue_billed_vs_unbilled.png)

### Accounts Receivable Aging Summary
![AR Aging Summary](outputs/charts/ar_aging_summary.png)

### Top 10 Customers: Collected Cash vs. Outstanding AR & Unbilled Work
![Top Customers Revenue vs Outstanding](outputs/charts/top_customers_revenue_vs_outstanding.png)

Full owner action tables and prioritized follow-up lists are generated in [outputs/weekly_executive_summary.md](outputs/weekly_executive_summary.md).

---

## 4. How to Run Locally

### Prerequisites
- Python 3.10+ (tested on Python 3.12)
- Minimal dependencies (`matplotlib`, `pytest`) listed in `requirements.txt`

### Setup & Execute End-to-End Pipeline
```bash
pip install -r requirements.txt
python src/init_db.py && python src/run_reports.py && pytest
```

*(On Windows PowerShell 5.1, run commands sequentially with `;` instead of `&&`.)*

### Repository Structure
```text
lawn-care-billing-tracker/
├── README.md
├── SPEC.md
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
│   │   ├── 01_completed_unbilled_weekly.csv
│   │   ├── 02_invoice_aging_ar.csv
│   │   ├── 03_reconciliation_checks.csv
│   │   └── 04_customer_kpi_summary.csv
│   ├── charts/
│   │   ├── weekly_revenue_billed_vs_unbilled.png
│   │   ├── ar_aging_summary.png
│   │   └── top_customers_revenue_vs_outstanding.png
│   └── weekly_executive_summary.md
└── tests/
    └── test_reconciliation.py
```

---

## 5. v2 Roadmap (Planned Future Enhancements)
- **Crew Route Optimization & Duration Variance Analysis:** Leverage the existing `service_day`, `estimated_minutes`, `start_time`, and `end_time` columns to benchmark actual vs. estimated crew duration, reduce cross-town drive gaps, and integrate traffic/routing APIs.
- **Automated Invoice PDFs & Payment Reminders:** Generate branded PDF statements directly from `invoices` + linked `visits` and trigger courtesy reminders at 1, 15, and 30 days past due.
- **Lightweight Web / Mobile Interface:** Add authenticated crew check-in forms and an owner dashboard backed by PostgreSQL for live multi-user operations.
