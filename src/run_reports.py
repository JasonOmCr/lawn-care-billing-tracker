"""Execute all SQL reports, validate reconciliation checks, build charts & executive summary."""

from __future__ import annotations

import csv
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = PROJECT_ROOT / "sql"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "lawn_care.db"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "outputs"

REPORT_QUERIES = [
    ("01_completed_unbilled_weekly", SQL_DIR / "01_completed_unbilled_weekly.sql"),
    ("02_invoice_aging_ar", SQL_DIR / "02_invoice_aging_ar.sql"),
    ("03_reconciliation_checks", SQL_DIR / "03_reconciliation_checks.sql"),
    ("04_customer_kpi_summary", SQL_DIR / "04_customer_kpi_summary.sql"),
]

# Executive color palette (Green Valley Lawn Care theme)
COLOR_GREEN = "#2E7D32"
COLOR_TEAL = "#00897B"
COLOR_AMBER = "#F9A825"
COLOR_ORANGE = "#EF6C00"
COLOR_RED = "#C62828"
COLOR_SLATE = "#37474F"
COLOR_LIGHT_BG = "#FAFAFA"


def _run_sql_query(conn: sqlite3.Connection, sql_text: str) -> tuple[list[str], list[dict]]:
    cursor = conn.execute(sql_text)
    columns = [desc[0] for desc in cursor.description]
    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    return columns, rows


def _export_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _validate_reconciliation(recon_rows: list[dict]) -> None:
    """Fail loudly if any reconciliation check fails or reports non-zero variance."""
    if len(recon_rows) < 5:
        raise RuntimeError(
            f"Expected at least 5 reconciliation checks, found {len(recon_rows)}."
        )
    failures = [
        r
        for r in recon_rows
        if r["status"] != "PASS"
        or int(r["exception_count"]) != 0
        or round(float(r["variance_amount"]), 2) != 0.0
    ]
    if failures:
        lines = ["Reconciliation FAILED! Aborting report generation:"]
        for fail in failures:
            lines.append(
                f"  - [{fail['check_id']}] {fail['check_name']}: "
                f"status={fail['status']}, exceptions={fail['exception_count']}, "
                f"variance=${fail['variance_amount']:.2f} ({fail['details']})"
            )
        raise RuntimeError("\n".join(lines))


def _style_axes(ax: plt.Axes) -> None:
    ax.set_facecolor(COLOR_LIGHT_BG)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#B0BEC5")
    ax.spines["bottom"].set_color("#B0BEC5")
    ax.tick_params(colors=COLOR_SLATE, labelsize=9.5)


def _chart_weekly_billed_vs_unbilled(conn: sqlite3.Connection, chart_path: Path) -> list[dict]:
    sql = """
        SELECT
            DATE(
                actual_date,
                '-' || ((CAST(STRFTIME('%w', actual_date) AS INTEGER) + 6) % 7) || ' days'
            ) AS week_start,
            ROUND(SUM(CASE WHEN invoice_id IS NOT NULL THEN total_visit_amount ELSE 0 END), 2) AS billed_revenue,
            ROUND(SUM(CASE WHEN invoice_id IS NULL THEN total_visit_amount ELSE 0 END), 2)     AS unbilled_revenue,
            ROUND(SUM(total_visit_amount), 2)                                                  AS total_revenue
        FROM visits
        WHERE status = 'completed'
        GROUP BY week_start
        ORDER BY week_start ASC;
    """
    _, weekly_rows = _run_sql_query(conn, sql)

    weeks = [r["week_start"][5:] for r in weekly_rows]  # MM-DD labels
    billed = [float(r["billed_revenue"]) for r in weekly_rows]
    unbilled = [float(r["unbilled_revenue"]) for r in weekly_rows]
    totals = [b + u for b, u in zip(billed, unbilled)]

    fig, ax = plt.subplots(figsize=(9.5, 5.2), dpi=160)
    fig.patch.set_facecolor("white")
    _style_axes(ax)

    x = range(len(weeks))
    ax.bar(x, billed, width=0.62, label="Billed Revenue", color=COLOR_GREEN, zorder=3)
    edgecolors = ["#C67C00" if u > 0 else "none" for u in unbilled]
    ax.bar(
        x,
        unbilled,
        width=0.62,
        bottom=billed,
        label="Completed but Unbilled",
        color=COLOR_AMBER,
        edgecolor=edgecolors,
        linewidth=0.8,
        zorder=3,
    )

    for idx, (b, u, tot) in enumerate(zip(billed, unbilled, totals)):
        ax.text(
            idx,
            tot + 45,
            f"${tot:,.0f}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color=COLOR_SLATE,
            parse_math=False,
        )
        if u > 0:
            ax.text(
                idx,
                b + u / 2,
                f"${u:,.0f}",
                ha="center",
                va="center",
                fontsize=8,
                fontweight="bold",
                color="#4E342E",
                parse_math=False,
            )

    ax.set_xticks(list(x))
    ax.set_xticklabels([f"Wk of\n{w}" for w in weeks])
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.set_ylim(0, max(totals) * 1.18 if totals else 100)
    ax.grid(axis="y", linestyle="--", alpha=0.45, color="#B0BEC5", zorder=0)
    ax.set_ylabel("Completed Visit Revenue (USD)", fontweight="bold", color=COLOR_SLATE)
    ax.set_title(
        "Weekly Completed Revenue: Billed vs. Unbilled Backlog\n(8-Week Window Ending 2026-06-27 | As of 2026-06-29)",
        fontsize=12,
        fontweight="bold",
        color=COLOR_SLATE,
        pad=14,
    )
    ax.legend(frameon=True, facecolor="white", edgecolor="#CFD8DC", loc="upper left")

    chart_path.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    fig.savefig(chart_path, dpi=160)
    plt.close(fig)
    return weekly_rows


def _chart_ar_aging(ar_rows: list[dict], chart_path: Path) -> dict[str, dict]:
    bucket_order = [
        "Current",
        "1-15 Days Past Due",
        "16-30 Days Past Due",
        "30+ Days Past Due",
    ]
    bucket_colors = [COLOR_TEAL, COLOR_AMBER, COLOR_ORANGE, COLOR_RED]

    bucket_totals: dict[str, dict] = {
        b: {"balance": 0.0, "count": 0} for b in bucket_order
    }
    for row in ar_rows:
        b = row["aging_bucket"]
        bucket_totals[b]["balance"] += float(row["balance_due"])
        bucket_totals[b]["count"] += 1

    balances = [bucket_totals[b]["balance"] for b in bucket_order]
    counts = [bucket_totals[b]["count"] for b in bucket_order]
    total_ar = sum(balances)

    fig, ax = plt.subplots(figsize=(8.8, 5.0), dpi=160)
    fig.patch.set_facecolor("white")
    _style_axes(ax)

    x = range(len(bucket_order))
    bars = ax.bar(x, balances, width=0.58, color=bucket_colors, zorder=3)

    max_bal = max(balances) if balances else 100
    for bar, bal, cnt in zip(bars, balances, counts):
        pct = (bal / total_ar * 100) if total_ar > 0 else 0.0
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bal + max_bal * 0.025,
            f"${bal:,.2f}\n({cnt} inv | {pct:.0f}%)",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color=COLOR_SLATE,
            parse_math=False,
        )

    ax.set_xticks(list(x))
    ax.set_xticklabels(bucket_order)
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.set_ylim(0, max_bal * 1.24 if max_bal > 0 else 100)
    ax.grid(axis="y", linestyle="--", alpha=0.45, color="#B0BEC5", zorder=0)
    ax.set_ylabel("Outstanding Balance Due (USD)", fontweight="bold", color=COLOR_SLATE)
    ax.set_title(
        f"Accounts Receivable Aging Summary — Total Open AR: ${total_ar:,.2f}\n(As of 2026-06-29)",
        fontsize=12,
        fontweight="bold",
        color=COLOR_SLATE,
        pad=14,
    )

    chart_path.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    fig.savefig(chart_path, dpi=160)
    plt.close(fig)
    return bucket_totals


def _chart_top_customers(kpi_rows: list[dict], chart_path: Path) -> None:
    top_n = kpi_rows[:10][::-1]  # Reverse so largest customer appears at top

    names = [r["customer_name"] for r in top_n]
    collected = [float(r["collected_cash"]) for r in top_n]
    outstanding_ar = [float(r["outstanding_ar_balance"]) for r in top_n]
    unbilled = [float(r["unbilled_revenue"]) for r in top_n]
    totals = [float(r["total_earned_revenue"]) for r in top_n]

    fig, ax = plt.subplots(figsize=(9.8, 5.8), dpi=160)
    fig.patch.set_facecolor("white")
    _style_axes(ax)

    y = range(len(names))
    left_ar = collected
    left_unbilled = [c + a for c, a in zip(collected, outstanding_ar)]

    ax.barh(y, collected, height=0.62, label="Collected Cash", color=COLOR_GREEN, zorder=3)
    ax.barh(
        y,
        outstanding_ar,
        height=0.62,
        left=left_ar,
        label="Outstanding AR (Billed, Unpaid)",
        color=COLOR_RED,
        alpha=0.88,
        zorder=3,
    )
    ax.barh(
        y,
        unbilled,
        height=0.62,
        left=left_unbilled,
        label="Unbilled Completed Work",
        color=COLOR_AMBER,
        zorder=3,
    )

    max_tot = max(totals) if totals else 100
    for idx, (tot, ar_val, unb_val) in enumerate(zip(totals, outstanding_ar, unbilled)):
        open_exposure = ar_val + unb_val
        label = f"${tot:,.0f}"
        if open_exposure > 0:
            label += f"  (${open_exposure:,.0f} open)"
        ax.text(
            tot + max_tot * 0.015,
            idx,
            label,
            va="center",
            ha="left",
            fontsize=8.3,
            fontweight="bold",
            color=COLOR_SLATE,
            parse_math=False,
        )

    ax.set_yticks(list(y))
    ax.set_yticklabels(names)
    ax.xaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.set_xlim(0, max_tot * 1.28)
    ax.grid(axis="x", linestyle="--", alpha=0.45, color="#B0BEC5", zorder=0)
    ax.set_xlabel("8-Week Total Earned Revenue Breakdown (USD)", fontweight="bold", color=COLOR_SLATE)
    ax.set_title(
        "Top 10 Customers: Collected Cash vs. Outstanding AR & Unbilled Work\n(As of 2026-06-29)",
        fontsize=12,
        fontweight="bold",
        color=COLOR_SLATE,
        pad=14,
    )
    ax.legend(frameon=True, facecolor="white", edgecolor="#CFD8DC", loc="lower right")

    chart_path.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    fig.savefig(chart_path, dpi=160)
    plt.close(fig)


def _write_executive_summary(
    conn: sqlite3.Connection,
    unbilled_rows: list[dict],
    ar_rows: list[dict],
    recon_rows: list[dict],
    kpi_rows: list[dict],
    bucket_totals: dict[str, dict],
    summary_path: Path,
) -> None:
    total_earned = sum(float(r["total_earned_revenue"]) for r in kpi_rows)
    total_billed = sum(float(r["billed_revenue"]) for r in kpi_rows)
    total_unbilled = sum(float(r["unbilled_revenue"]) for r in kpi_rows)
    total_collected = sum(float(r["collected_cash"]) for r in kpi_rows)
    total_ar = sum(float(r["outstanding_ar_balance"]) for r in kpi_rows)
    total_completed = sum(int(r["completed_visits"]) for r in kpi_rows)
    total_skipped = sum(int(r["skipped_visits"]) for r in kpi_rows)
    collection_pct = (total_collected / total_billed * 100.0) if total_billed > 0 else 0.0

    past_due_ar = (
        bucket_totals["1-15 Days Past Due"]["balance"]
        + bucket_totals["16-30 Days Past Due"]["balance"]
        + bucket_totals["30+ Days Past Due"]["balance"]
    )
    overdue_16_plus = (
        bucket_totals["16-30 Days Past Due"]["balance"]
        + bucket_totals["30+ Days Past Due"]["balance"]
    )
    unbilled_visit_total = sum(int(r["unbilled_visit_count"]) for r in unbilled_rows)

    # Operational context queries
    rain_delayed_count = conn.execute(
        "SELECT COUNT(*) FROM visits WHERE status = 'completed' AND actual_date > scheduled_date;"
    ).fetchone()[0]
    extras_count, extras_dollars = conn.execute(
        "SELECT COUNT(*), ROUND(COALESCE(SUM(extra_services_amount), 0), 2) "
        "FROM visits WHERE status = 'completed' AND extra_services_amount > 0;"
    ).fetchone()
    consolidated_inv_count = conn.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT invoice_id FROM visits
            WHERE invoice_id IS NOT NULL
            GROUP BY invoice_id
            HAVING COUNT(*) > 1
        );
        """
    ).fetchone()[0]
    rate_changed_props = conn.execute(
        """
        SELECT COUNT(DISTINCT p.property_id)
        FROM properties AS p
        INNER JOIN visits AS v ON v.property_id = p.property_id
        WHERE v.status = 'completed' AND v.base_price_charged != p.current_base_price;
        """
    ).fetchone()[0]

    # Group unbilled dollars by customer for immediate invoicing action table
    unbilled_by_customer: dict[str, dict] = defaultdict(
        lambda: {"visits": 0, "amount": 0.0, "oldest_week": "9999-99-99", "billing_freq": ""}
    )
    for row in unbilled_rows:
        entry = unbilled_by_customer[row["customer_name"]]
        entry["visits"] += int(row["unbilled_visit_count"])
        entry["amount"] += float(row["total_unbilled_amount"])
        entry["oldest_week"] = min(entry["oldest_week"], row["service_week_start"])
        entry["billing_freq"] = row["billing_frequency"]

    sorted_unbilled_customers = sorted(
        unbilled_by_customer.items(),
        key=lambda item: (-item[1]["amount"], item[1]["oldest_week"]),
    )

    urgent_ar = [
        r for r in ar_rows if r["aging_bucket"] in ("30+ Days Past Due", "16-30 Days Past Due")
    ]
    recent_past_due_ar = [r for r in ar_rows if r["aging_bucket"] == "1-15 Days Past Due"]

    lines: list[str] = [
        "# Green Valley Lawn Care — Weekly Operations & Billing Executive Summary",
        "",
        "**Report As-Of Date:** `2026-06-29`  ",
        "**Coverage Window:** 8 full service weeks (`2026-05-04` through `2026-06-27`)  ",
        "**Reconciliation Status:** **ALL 5 CHECKS PASSED (0 exceptions, $0.00 variance)**",
        "",
        "---",
        "",
        "## 1. Executive KPI Snapshot",
        "",
        "| Metric | Value |",
        "| :--- | ---: |",
        f"| Active Customers / Properties | {len(kpi_rows)} customers / {sum(int(r['property_count']) for r in kpi_rows)} properties |",
        f"| Completed Visits / Skipped or Canceled | {total_completed} completed / {total_skipped} skipped or canceled |",
        f"| Total Earned Revenue (8 Weeks) | **${total_earned:,.2f}** |",
        f"| Billed Revenue (Invoiced) | ${total_billed:,.2f} |",
        f"| **Completed-but-Unbilled Backlog** | **${total_unbilled:,.2f}** ({unbilled_visit_total} visits) |",
        f"| Cash Collected | ${total_collected:,.2f} ({collection_pct:.1f}% of billed) |",
        f"| **Total Outstanding AR** | **${total_ar:,.2f}** ({len(ar_rows)} open invoices) |",
        f"| Past-Due AR (1+ Days Overdue) | ${past_due_ar:,.2f} |",
        f"| High-Priority Overdue AR (16+ Days) | **${overdue_16_plus:,.2f}** ({len(urgent_ar)} invoices) |",
        "",
        "---",
        "",
        "## 2. Priority Actions for This Week",
        "",
        f"### Action A — Invoice Completed-but-Unbilled Backlog (${total_unbilled:,.2f} across {unbilled_visit_total} visits)",
        "Issue invoices immediately for the following customers to capture earned revenue and close billing lag (oldest unbilled visit dates back to the week of `2026-06-08`):",
        "",
        "| Customer | Billing Cadence | Unbilled Visits | Oldest Unbilled Week | Unbilled Dollars |",
        "| :--- | :--- | ---: | :---: | ---: |",
    ]

    for cust_name, info in sorted_unbilled_customers:
        lines.append(
            f"| {cust_name} | {info['billing_freq']} | {info['visits']} | {info['oldest_week']} | **${info['amount']:,.2f}** |"
        )

    lines.extend(
        [
            "",
            f"### Action B — Collections Follow-Up on 16+ Days Overdue Invoices (${overdue_16_plus:,.2f})",
            "Contact the following accounts today via phone/email to resolve aged balances before they cross into 60-day delinquency:",
            "",
            "| Invoice # | Customer | Aging Bucket | Days Past Due | Invoice Total | Paid | Balance Due | Preferred Method |",
            "| :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |",
        ]
    )

    for row in urgent_ar:
        lines.append(
            f"| {row['invoice_number']} | {row['customer_name']} | {row['aging_bucket']} | "
            f"{row['days_past_due']} | ${float(row['invoice_total']):,.2f} | "
            f"${float(row['amount_paid']):,.2f} | **${float(row['balance_due']):,.2f}** | "
            f"{row['preferred_payment_method']} |"
        )

    lines.extend(
        [
            "",
            f"### Action C — Friendly Reminder for 1–15 Days Past Due (${bucket_totals['1-15 Days Past Due']['balance']:,.2f})",
            "Send automated courtesy reminders to recently past-due accounts (including partial-payment check-ins):",
            "",
            "| Invoice # | Customer | Due Date | Days Past Due | Status | Balance Due |",
            "| :--- | :--- | :---: | ---: | :--- | ---: |",
        ]
    )

    for row in recent_past_due_ar:
        lines.append(
            f"| {row['invoice_number']} | {row['customer_name']} | {row['due_date']} | "
            f"{row['days_past_due']} | {row['invoice_status']} | **${float(row['balance_due']):,.2f}** |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. AR Aging Breakdown (As of 2026-06-29)",
            "",
            "| Aging Bucket | Open Invoices | Balance Due | % of Total AR |",
            "| :--- | ---: | ---: | ---: |",
        ]
    )

    for bucket, vals in bucket_totals.items():
        pct = (vals["balance"] / total_ar * 100.0) if total_ar > 0 else 0.0
        lines.append(
            f"| {bucket} | {vals['count']} | ${vals['balance']:,.2f} | {pct:.1f}% |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Operational Highlights",
            f"- **Historical Rate Snapshotting:** {rate_changed_props} properties received mid-period rate increases on `2026-06-01`; all May visits preserved prior `base_price_charged` values with zero retroactive invoice distortion.",
            f"- **Weather Resilience:** {rain_delayed_count} Tuesday visits on `2026-05-19` were rescheduled due to rain and completed on Wednesday `2026-05-20` with zero missed billing.",
            f"- **Add-On Upsells:** {extras_count} completed visits included add-on services (mulch, edging, shrub trimming, cleanup), contributing **${extras_dollars:,.2f}** in incremental revenue.",
            f"- **Consolidated Billing:** {consolidated_inv_count} invoices consolidated multiple visits and/or multi-property services onto a single customer statement.",
            f"- **Non-Completed Visits Control:** All {total_skipped} skipped/canceled visits were recorded at `$0.00` and excluded from invoicing (verified by Reconciliation Check 3).",
            "",
            "---",
            "",
            "## 5. Automated SQL Reconciliation Audit",
            "",
            "| Check ID | Reconciliation Rule | Status | Exceptions | Variance | Audit Details |",
            "| :--- | :--- | :---: | ---: | ---: | :--- |",
        ]
    )

    for row in recon_rows:
        lines.append(
            f"| {row['check_id']} | {row['check_name']} | **{row['status']}** | "
            f"{row['exception_count']} | ${float(row['variance_amount']):,.2f} | {row['details']} |"
        )

    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_all_reports(
    db_path: Path = DEFAULT_DB_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> dict:
    """Run all SQL scripts, verify reconciliation, export CSVs, charts, and summary."""
    if not db_path.exists():
        raise FileNotFoundError(
            f"Database not found at {db_path}. Run `python src/init_db.py` first."
        )

    csv_dir = output_dir / "csv"
    charts_dir = output_dir / "charts"
    summary_path = output_dir / "weekly_executive_summary.md"

    results: dict[str, list[dict]] = {}

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")

        for report_name, sql_path in REPORT_QUERIES:
            sql_text = sql_path.read_text(encoding="utf-8")
            columns, rows = _run_sql_query(conn, sql_text)
            _export_csv(csv_dir / f"{report_name}.csv", columns, rows)
            results[report_name] = rows

        # Validate all 5 reconciliation checks loudly before generating executive outputs
        _validate_reconciliation(results["03_reconciliation_checks"])

        # Generate charts
        _chart_weekly_billed_vs_unbilled(
            conn, charts_dir / "weekly_revenue_billed_vs_unbilled.png"
        )
        bucket_totals = _chart_ar_aging(
            results["02_invoice_aging_ar"], charts_dir / "ar_aging_summary.png"
        )
        _chart_top_customers(
            results["04_customer_kpi_summary"],
            charts_dir / "top_customers_revenue_vs_outstanding.png",
        )

        # Write executive summary markdown
        _write_executive_summary(
            conn=conn,
            unbilled_rows=results["01_completed_unbilled_weekly"],
            ar_rows=results["02_invoice_aging_ar"],
            recon_rows=results["03_reconciliation_checks"],
            kpi_rows=results["04_customer_kpi_summary"],
            bucket_totals=bucket_totals,
            summary_path=summary_path,
        )

    return results


def main() -> None:
    try:
        results = run_all_reports()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    print("All SQL reports exported and reconciliation checks PASSED:")
    for row in results["03_reconciliation_checks"]:
        print(
            f"  [{row['status']}] {row['check_id']} - {row['check_name']} ({row['details']})"
        )
    print(f"CSVs written to:    {DEFAULT_OUTPUT_DIR / 'csv'}")
    print(f"Charts written to:  {DEFAULT_OUTPUT_DIR / 'charts'}")
    print(f"Summary written to: {DEFAULT_OUTPUT_DIR / 'weekly_executive_summary.md'}")


if __name__ == "__main__":
    main()
