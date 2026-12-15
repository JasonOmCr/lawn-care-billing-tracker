# Green Valley Lawn Care — Weekly Operations & Billing Executive Summary

**Report As-Of Date:** `2026-06-29`  
**Coverage Window:** 8 full service weeks (`2026-05-04` through `2026-06-27`)  
**Reconciliation Status:** **ALL 5 CHECKS PASSED (0 exceptions, $0.00 variance)**

---

## 1. Executive KPI Snapshot

| Metric | Value |
| :--- | ---: |
| Active Customers / Properties | 18 customers / 24 properties |
| Completed Visits / Skipped or Canceled | 158 completed / 10 skipped or canceled |
| Total Earned Revenue (8 Weeks) | **$19,200.00** |
| Billed Revenue (Invoiced) | $17,995.00 |
| **Completed-but-Unbilled Backlog** | **$1,205.00** (12 visits) |
| Cash Collected | $11,205.00 (62.3% of billed) |
| **Total Outstanding AR** | **$6,790.00** (20 open invoices) |
| Past-Due AR (1+ Days Overdue) | $1,590.00 |
| High-Priority Overdue AR (16+ Days) | **$453.00** (6 invoices) |

---

## 2. Priority Actions for This Week

### Action A — Invoice Completed-but-Unbilled Backlog ($1,205.00 across 12 visits)
Issue invoices immediately for the following customers to capture earned revenue and close billing lag (oldest unbilled visit dates back to the week of `2026-06-08`):

| Customer | Billing Cadence | Unbilled Visits | Oldest Unbilled Week | Unbilled Dollars |
| :--- | :--- | ---: | :---: | ---: |
| Elena Vance | weekly | 2 | 2026-06-15 | **$215.00** |
| Summit Veterinary Clinic | monthly | 1 | 2026-06-22 | **$160.00** |
| Oakridge Business Park | monthly | 1 | 2026-06-22 | **$140.00** |
| Meadowbrook HOA | monthly | 1 | 2026-06-22 | **$135.00** |
| Claire Beaumont | weekly | 1 | 2026-06-15 | **$90.00** |
| Marcus Holloway | weekly | 1 | 2026-06-22 | **$90.00** |
| Sofia Alvarez | weekly | 1 | 2026-06-22 | **$85.00** |
| Arthur Pendelton | per_visit | 1 | 2026-06-22 | **$80.00** |
| Priya Patel | weekly | 1 | 2026-06-22 | **$75.00** |
| Hannah Lindqvist | per_visit | 1 | 2026-06-15 | **$70.00** |
| Trevor Brooks | per_visit | 1 | 2026-06-08 | **$65.00** |

### Action B — Collections Follow-Up on 16+ Days Overdue Invoices ($453.00)
Contact the following accounts today via phone/email to resolve aged balances before they cross into 60-day delinquency:

| Invoice # | Customer | Aging Bucket | Days Past Due | Invoice Total | Paid | Balance Due | Preferred Method |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| INV-2026-0004 | Trevor Brooks | 30+ Days Past Due | 44 | $65.00 | $0.00 | **$65.00** | cash |
| INV-2026-0002 | Daniel Kowalski | 30+ Days Past Due | 41 | $80.00 | $0.00 | **$80.00** | check |
| INV-2026-0016 | Elena Vance | 30+ Days Past Due | 34 | $75.00 | $0.00 | **$75.00** | zelle |
| INV-2026-0026 | Marcus Holloway | 16-30 Days Past Due | 27 | $170.00 | $102.00 | **$68.00** | zelle |
| INV-2026-0036 | Sofia Alvarez | 16-30 Days Past Due | 20 | $85.00 | $0.00 | **$85.00** | zelle |
| INV-2026-0030 | Daniel Kowalski | 16-30 Days Past Due | 20 | $80.00 | $0.00 | **$80.00** | check |

### Action C — Friendly Reminder for 1–15 Days Past Due ($1,137.00)
Send automated courtesy reminders to recently past-due accounts (including partial-payment check-ins):

| Invoice # | Customer | Due Date | Days Past Due | Status | Balance Due |
| :--- | :--- | :---: | ---: | :--- | ---: |
| INV-2026-0038 | Meadowbrook HOA | 2026-06-15 | 14 | partial | **$634.50** |
| INV-2026-0037 | Graham Whitaker | 2026-06-15 | 14 | unpaid | **$380.00** |
| INV-2026-0043 | Priya Patel | 2026-06-16 | 13 | unpaid | **$75.00** |
| INV-2026-0050 | Elena Vance | 2026-06-23 | 6 | partial | **$47.50** |

---

## 3. AR Aging Breakdown (As of 2026-06-29)

| Aging Bucket | Open Invoices | Balance Due | % of Total AR |
| :--- | ---: | ---: | ---: |
| Current | 10 | $5,200.00 | 76.6% |
| 1-15 Days Past Due | 4 | $1,137.00 | 16.7% |
| 16-30 Days Past Due | 3 | $233.00 | 3.4% |
| 30+ Days Past Due | 3 | $220.00 | 3.2% |

---

## 4. Operational Highlights
- **Historical Rate Snapshotting:** 3 properties received mid-period rate increases on `2026-06-01`; all May visits preserved prior `base_price_charged` values with zero retroactive invoice distortion.
- **Weather Resilience:** 4 Tuesday visits on `2026-05-19` were rescheduled due to rain and completed on Wednesday `2026-05-20` with zero missed billing.
- **Add-On Upsells:** 13 completed visits included add-on services (mulch, edging, shrub trimming, cleanup), contributing **$910.00** in incremental revenue.
- **Consolidated Billing:** 20 invoices consolidated multiple visits and/or multi-property services onto a single customer statement.
- **Non-Completed Visits Control:** All 10 skipped/canceled visits were recorded at `$0.00` and excluded from invoicing (verified by Reconciliation Check 3).

---

## 5. Automated SQL Reconciliation Audit

| Check ID | Reconciliation Rule | Status | Exceptions | Variance | Audit Details |
| :--- | :--- | :---: | ---: | ---: | :--- |
| CHECK_1 | Revenue Tie-Out (Completed = Billed + Unbilled) | **PASS** | 0 | $0.00 | Completed=$19200.00; Billed=$17995.00 + Unbilled=$1205.00; RowMathErr=0; VoidLinks=0 |
| CHECK_2 | Invoice-to-Visit Tie-Out (Non-Void Invoices) | **PASS** | 0 | $0.00 | Verified 78 non-void invoices; mismatched=0 |
| CHECK_3 | No Billing Non-Completed Work (Skipped/Canceled) | **PASS** | 0 | $0.00 | Skipped/canceled visits with invoice or non-zero amount=0 |
| CHECK_4 | Payment-to-Status Integrity (Paid/Partial/Unpaid/Void) | **PASS** | 0 | $0.00 | Verified 79 invoices against payment sums; status mismatches=0 |
| CHECK_5 | Customer Consistency (Visit Property = Invoice Customer) | **PASS** | 0 | $0.00 | Cross-customer visit-to-invoice mismatches=0 |
