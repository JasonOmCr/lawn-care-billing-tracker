"""Automated verification & reconciliation test suite for Green Valley Lawn Care."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.init_db import init_database  # noqa: E402
from src.run_reports import run_all_reports  # noqa: E402

RECON_SQL_PATH = PROJECT_ROOT / "sql" / "03_reconciliation_checks.sql"


@pytest.fixture()
def fresh_db(tmp_path: Path) -> Path:
    """Create an isolated, freshly seeded database for each test."""
    db_path = tmp_path / "test_lawn_care.db"
    init_database(db_path)
    return db_path


def _run_recon(db_path: Path) -> dict[str, dict]:
    sql_text = RECON_SQL_PATH.read_text(encoding="utf-8")
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        cursor = conn.execute(sql_text)
        cols = [d[0] for d in cursor.description]
        rows = [dict(zip(cols, r)) for r in cursor.fetchall()]
    return {row["check_id"]: row for row in rows}


def test_seed_dataset_meets_spec_scenarios(fresh_db: Path) -> None:
    """Verify scale, determinism, and every operational scenario required by SPEC.md."""
    with sqlite3.connect(fresh_db) as conn:
        # 18 customers (14 residential, 4 commercial)
        cust_counts = dict(
            conn.execute(
                "SELECT customer_type, COUNT(*) FROM customers GROUP BY customer_type;"
            ).fetchall()
        )
        assert cust_counts == {"residential": 14, "commercial": 4}

        # 24 properties, >= 4 multi-property customers
        prop_total = conn.execute("SELECT COUNT(*) FROM properties;").fetchone()[0]
        multi_prop_custs = conn.execute(
            "SELECT COUNT(*) FROM (SELECT customer_id FROM properties GROUP BY customer_id HAVING COUNT(*) > 1);"
        ).fetchone()[0]
        assert prop_total == 24
        assert multi_prop_custs >= 4

        # 150-200 visits across 8 weeks
        visit_total = conn.execute("SELECT COUNT(*) FROM visits;").fetchone()[0]
        assert 150 <= visit_total <= 200

        # Historical rate changes (>= 2 properties with pre-increase base_price_charged)
        rate_changed_props = conn.execute(
            """
            SELECT COUNT(DISTINCT p.property_id)
            FROM properties AS p
            INNER JOIN visits AS v ON v.property_id = p.property_id
            WHERE v.status = 'completed' AND v.base_price_charged != p.current_base_price;
            """
        ).fetchone()[0]
        assert rate_changed_props >= 2

        # Rainy Tuesday pushed to Wednesday
        rain_delayed = conn.execute(
            """
            SELECT COUNT(*) FROM visits
            WHERE status = 'completed'
              AND scheduled_date = '2026-05-19'
              AND actual_date = '2026-05-20';
            """
        ).fetchone()[0]
        assert rain_delayed >= 3

        # 8-12 skipped/canceled visits with $0 and NULL invoice_id
        skipped_cnt = conn.execute(
            "SELECT COUNT(*) FROM visits WHERE status IN ('skipped', 'canceled');"
        ).fetchone()[0]
        assert 8 <= skipped_cnt <= 12

        # 10-15 completed visits with add-on extra services
        extras_cnt = conn.execute(
            "SELECT COUNT(*) FROM visits WHERE status = 'completed' AND extra_services_amount > 0;"
        ).fetchone()[0]
        assert 10 <= extras_cnt <= 15

        # 10-14 completed-but-unbilled visits
        unbilled_cnt = conn.execute(
            "SELECT COUNT(*) FROM visits WHERE status = 'completed' AND invoice_id IS NULL;"
        ).fetchone()[0]
        assert 10 <= unbilled_cnt <= 14

        # >= 3 consolidated multi-visit invoices
        consolidated_cnt = conn.execute(
            """
            SELECT COUNT(*) FROM (
                SELECT invoice_id FROM visits
                WHERE invoice_id IS NOT NULL
                GROUP BY invoice_id
                HAVING COUNT(*) > 1
            );
            """
        ).fetchone()[0]
        assert consolidated_cnt >= 3

        # Mixed invoice statuses (paid, partial, unpaid, void)
        statuses = {
            row[0]
            for row in conn.execute("SELECT DISTINCT status FROM invoices;").fetchall()
        }
        assert {"paid", "partial", "unpaid", "void"}.issubset(statuses)


def test_all_five_reconciliation_checks_pass(fresh_db: Path) -> None:
    """Every reconciliation check must pass with 0 exceptions and $0.00 variance."""
    checks = _run_recon(fresh_db)
    assert set(checks.keys()) == {"CHECK_1", "CHECK_2", "CHECK_3", "CHECK_4", "CHECK_5"}
    for check_id, row in checks.items():
        assert row["status"] == "PASS", f"{check_id} failed: {row}"
        assert int(row["exception_count"]) == 0, f"{check_id} exceptions: {row}"
        assert round(float(row["variance_amount"]), 2) == 0.0, f"{check_id} variance: {row}"


def test_full_report_pipeline_and_cross_report_tie_outs(
    fresh_db: Path, tmp_path: Path
) -> None:
    """End-to-end report runner exports CSVs, PNGs, executive summary, and ties out across reports."""
    out_dir = tmp_path / "outputs"
    results = run_all_reports(db_path=fresh_db, output_dir=out_dir)

    # Verify files created
    expected_csvs = [
        "01_completed_unbilled_weekly.csv",
        "02_invoice_aging_ar.csv",
        "03_reconciliation_checks.csv",
        "04_customer_kpi_summary.csv",
    ]
    for name in expected_csvs:
        path = out_dir / "csv" / name
        assert path.exists() and path.stat().st_size > 0

    expected_charts = [
        "weekly_revenue_billed_vs_unbilled.png",
        "ar_aging_summary.png",
        "top_customers_revenue_vs_outstanding.png",
    ]
    for name in expected_charts:
        path = out_dir / "charts" / name
        assert path.exists() and path.stat().st_size > 5_000

    summary_md = out_dir / "weekly_executive_summary.md"
    assert summary_md.exists() and "ALL 5 CHECKS PASSED" in summary_md.read_text(encoding="utf-8")

    # Cross-report tie-out 1: unbilled backlog matches customer KPI summary
    unbilled_from_r1 = round(
        sum(float(r["total_unbilled_amount"]) for r in results["01_completed_unbilled_weekly"]), 2
    )
    unbilled_from_r4 = round(
        sum(float(r["unbilled_revenue"]) for r in results["04_customer_kpi_summary"]), 2
    )
    assert unbilled_from_r1 == unbilled_from_r4
    assert unbilled_from_r1 > 0

    # Cross-report tie-out 2: open AR matches customer KPI summary
    ar_from_r2 = round(
        sum(float(r["balance_due"]) for r in results["02_invoice_aging_ar"]), 2
    )
    ar_from_r4 = round(
        sum(float(r["outstanding_ar_balance"]) for r in results["04_customer_kpi_summary"]), 2
    )
    assert ar_from_r2 == ar_from_r4
    assert ar_from_r2 > 0

    # AR aging contains >= 3 overdue invoices in 16-30 and 30+ buckets
    aged_16_plus = [
        r
        for r in results["02_invoice_aging_ar"]
        if r["aging_bucket"] in ("16-30 Days Past Due", "30+ Days Past Due")
    ]
    assert len(aged_16_plus) >= 3

    # Cross-report tie-out 3: zero join fan-out in Customer KPI Summary
    with sqlite3.connect(fresh_db) as conn:
        raw_completed_rev = round(
            conn.execute(
                "SELECT SUM(total_visit_amount) FROM visits WHERE status = 'completed';"
            ).fetchone()[0],
            2,
        )
    kpi_earned_rev = round(
        sum(float(r["total_earned_revenue"]) for r in results["04_customer_kpi_summary"]), 2
    )
    assert kpi_earned_rev == raw_completed_rev


def test_check_1_catches_row_math_error(fresh_db: Path, tmp_path: Path) -> None:
    """Check 1 detects corrupted visit total math and run_all_reports fails loudly."""
    with sqlite3.connect(fresh_db) as conn:
        conn.execute(
            """
            UPDATE visits
            SET total_visit_amount = total_visit_amount + 10.00
            WHERE visit_id = (SELECT MIN(visit_id) FROM visits WHERE status = 'completed');
            """
        )
        conn.commit()

    checks = _run_recon(fresh_db)
    assert checks["CHECK_1"]["status"] == "FAIL"
    assert checks["CHECK_1"]["exception_count"] >= 1

    with pytest.raises(RuntimeError, match="Reconciliation FAILED"):
        run_all_reports(db_path=fresh_db, output_dir=tmp_path / "out")


def test_check_2_catches_invoice_to_visit_mismatch(fresh_db: Path, tmp_path: Path) -> None:
    """Check 2 detects when an invoice_total diverges from its linked visits."""
    with sqlite3.connect(fresh_db) as conn:
        conn.execute(
            """
            UPDATE invoices
            SET invoice_total = invoice_total + 25.00
            WHERE invoice_id = (SELECT MIN(invoice_id) FROM invoices WHERE status = 'unpaid');
            """
        )
        conn.commit()

    checks = _run_recon(fresh_db)
    assert checks["CHECK_2"]["status"] == "FAIL"
    assert checks["CHECK_2"]["exception_count"] == 1
    assert round(float(checks["CHECK_2"]["variance_amount"]), 2) == 25.00

    with pytest.raises(RuntimeError, match="CHECK_2"):
        run_all_reports(db_path=fresh_db, output_dir=tmp_path / "out")


def test_check_3_catches_billed_skipped_visit(fresh_db: Path, tmp_path: Path) -> None:
    """Check 3 detects when a skipped/canceled visit is accidentally billed or charged."""
    with sqlite3.connect(fresh_db) as conn:
        sample_inv_id = conn.execute(
            "SELECT MIN(invoice_id) FROM invoices WHERE status != 'void';"
        ).fetchone()[0]
        conn.execute(
            """
            UPDATE visits
            SET invoice_id = ?, total_visit_amount = 75.00
            WHERE visit_id = (SELECT MIN(visit_id) FROM visits WHERE status = 'skipped');
            """,
            (sample_inv_id,),
        )
        conn.commit()

    checks = _run_recon(fresh_db)
    assert checks["CHECK_3"]["status"] == "FAIL"
    assert checks["CHECK_3"]["exception_count"] == 1

    with pytest.raises(RuntimeError, match="CHECK_3"):
        run_all_reports(db_path=fresh_db, output_dir=tmp_path / "out")


def test_check_4_catches_payment_status_mismatch(fresh_db: Path, tmp_path: Path) -> None:
    """Check 4 detects when an invoice status disagrees with actual payment totals."""
    with sqlite3.connect(fresh_db) as conn:
        conn.execute(
            """
            UPDATE invoices
            SET status = 'paid'
            WHERE invoice_id = (SELECT MIN(invoice_id) FROM invoices WHERE status = 'unpaid');
            """
        )
        conn.commit()

    checks = _run_recon(fresh_db)
    assert checks["CHECK_4"]["status"] == "FAIL"
    assert checks["CHECK_4"]["exception_count"] == 1

    with pytest.raises(RuntimeError, match="CHECK_4"):
        run_all_reports(db_path=fresh_db, output_dir=tmp_path / "out")


def test_check_5_catches_cross_customer_invoice_link(fresh_db: Path, tmp_path: Path) -> None:
    """Check 5 detects when a visit is linked to an invoice belonging to another customer."""
    with sqlite3.connect(fresh_db) as conn:
        # Find a completed unbilled visit for customer A and an invoice belonging to customer B
        visit_id, visit_cust_id = conn.execute(
            """
            SELECT v.visit_id, p.customer_id
            FROM visits AS v
            INNER JOIN properties AS p ON p.property_id = v.property_id
            WHERE v.status = 'completed' AND v.invoice_id IS NULL
            LIMIT 1;
            """
        ).fetchone()
        other_inv_id = conn.execute(
            "SELECT invoice_id FROM invoices WHERE customer_id != ? AND status != 'void' LIMIT 1;",
            (visit_cust_id,),
        ).fetchone()[0]
        conn.execute(
            "UPDATE visits SET invoice_id = ? WHERE visit_id = ?;",
            (other_inv_id, visit_id),
        )
        conn.commit()

    checks = _run_recon(fresh_db)
    assert checks["CHECK_5"]["status"] == "FAIL"
    assert checks["CHECK_5"]["exception_count"] == 1

    with pytest.raises(RuntimeError, match="CHECK_5"):
        run_all_reports(db_path=fresh_db, output_dir=tmp_path / "out")
