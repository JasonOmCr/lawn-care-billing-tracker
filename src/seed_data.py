"""Deterministic fictional data generator for Green Valley Lawn Care.

Generates 100% fictional customers, properties, 8 weeks of mowing visits,
consolidated and per-visit invoices, and payment histories with realistic
operational edge cases (rate increases, rain delays, skips, add-on extras,
unbilled backlog, partial payments, and overdue AR).
"""

from __future__ import annotations

import random
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

AS_OF_DATE = date(2026, 6, 29)  # Fixed report as-of date (Monday)
FIRST_WEEK_MONDAY = date(2026, 5, 4)  # 8 full weeks: 2026-05-04 to 2026-06-27
NUM_WEEKS = 8

DAY_OFFSETS = {
    "Monday": 0,
    "Tuesday": 1,
    "Wednesday": 2,
    "Thursday": 3,
    "Friday": 4,
    "Saturday": 5,
}


def _d(val: str | float | int | Decimal) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"))


def _fmt_time(total_minutes: int) -> str:
    hours, mins = divmod(total_minutes, 60)
    return f"{hours:02d}:{mins:02d}"


def _build_customers() -> list[dict]:
    """18 fictional customers: 4 commercial/HOA, 14 residential."""
    return [
        # Commercial / HOA (4)
        {
            "customer_name": "Oakridge Business Park",
            "customer_type": "commercial",
            "email": "ap@oakridgepark.example.com",
            "phone": "555-0101",
            "billing_frequency": "monthly",
            "preferred_payment_method": "check",
            "created_at": "2025-03-10",
        },
        {
            "customer_name": "Meadowbrook HOA",
            "customer_type": "commercial",
            "email": "board@meadowbrookhoa.example.com",
            "phone": "555-0102",
            "billing_frequency": "monthly",
            "preferred_payment_method": "check",
            "created_at": "2025-03-18",
        },
        {
            "customer_name": "Riverbend Dental Plaza",
            "customer_type": "commercial",
            "email": "billing@riverbenddental.example.com",
            "phone": "555-0103",
            "billing_frequency": "monthly",
            "preferred_payment_method": "card",
            "created_at": "2025-04-02",
        },
        {
            "customer_name": "Summit Veterinary Clinic",
            "customer_type": "commercial",
            "email": "office@summitvet.example.com",
            "phone": "555-0104",
            "billing_frequency": "monthly",
            "preferred_payment_method": "card",
            "created_at": "2025-04-15",
        },
        # Residential — multi-property (2)
        {
            "customer_name": "Elena Vance",
            "customer_type": "residential",
            "email": "elena.vance@example.com",
            "phone": "555-0105",
            "billing_frequency": "weekly",
            "preferred_payment_method": "zelle",
            "created_at": "2025-04-20",
        },
        {
            "customer_name": "Marcus Holloway",
            "customer_type": "residential",
            "email": "m.holloway@example.com",
            "phone": "555-0106",
            "billing_frequency": "weekly",
            "preferred_payment_method": "zelle",
            "created_at": "2025-05-01",
        },
        # Residential — single-property (12)
        {
            "customer_name": "Priya Patel",
            "customer_type": "residential",
            "email": "priya.patel@example.com",
            "phone": "555-0107",
            "billing_frequency": "weekly",
            "preferred_payment_method": "card",
            "created_at": "2025-05-04",
        },
        {
            "customer_name": "Daniel Kowalski",
            "customer_type": "residential",
            "email": "d.kowalski@example.com",
            "phone": "555-0108",
            "billing_frequency": "weekly",
            "preferred_payment_method": "check",
            "created_at": "2025-05-12",
        },
        {
            "customer_name": "Hannah Lindqvist",
            "customer_type": "residential",
            "email": "hannah.l@example.com",
            "phone": "555-0109",
            "billing_frequency": "per_visit",
            "preferred_payment_method": "zelle",
            "created_at": "2025-06-01",
        },
        {
            "customer_name": "Trevor Brooks",
            "customer_type": "residential",
            "email": "tbrooks@example.com",
            "phone": "555-0110",
            "billing_frequency": "per_visit",
            "preferred_payment_method": "cash",
            "created_at": "2025-06-15",
        },
        {
            "customer_name": "Sofia Alvarez",
            "customer_type": "residential",
            "email": "sofia.alvarez@example.com",
            "phone": "555-0111",
            "billing_frequency": "weekly",
            "preferred_payment_method": "zelle",
            "created_at": "2025-07-03",
        },
        {
            "customer_name": "Graham Whitaker",
            "customer_type": "residential",
            "email": "gwhitaker@example.com",
            "phone": "555-0112",
            "billing_frequency": "monthly",
            "preferred_payment_method": "check",
            "created_at": "2025-07-19",
        },
        {
            "customer_name": "Naomi Okafor",
            "customer_type": "residential",
            "email": "naomi.okafor@example.com",
            "phone": "555-0113",
            "billing_frequency": "per_visit",
            "preferred_payment_method": "card",
            "created_at": "2025-08-08",
        },
        {
            "customer_name": "Caleb Mercer",
            "customer_type": "residential",
            "email": "caleb.mercer@example.com",
            "phone": "555-0114",
            "billing_frequency": "per_visit",
            "preferred_payment_method": "cash",
            "created_at": "2025-08-22",
        },
        {
            "customer_name": "Claire Beaumont",
            "customer_type": "residential",
            "email": "claire.b@example.com",
            "phone": "555-0115",
            "billing_frequency": "weekly",
            "preferred_payment_method": "zelle",
            "created_at": "2025-09-10",
        },
        {
            "customer_name": "Devon Gallagher",
            "customer_type": "residential",
            "email": "dgallagher@example.com",
            "phone": "555-0116",
            "billing_frequency": "per_visit",
            "preferred_payment_method": "card",
            "created_at": "2025-10-05",
        },
        {
            "customer_name": "Tessa Callahan",
            "customer_type": "residential",
            "email": "tessa.c@example.com",
            "phone": "555-0117",
            "billing_frequency": "monthly",
            "preferred_payment_method": "check",
            "created_at": "2026-03-01",
        },
        {
            "customer_name": "Arthur Pendelton",
            "customer_type": "residential",
            "email": "arthur.p@example.com",
            "phone": "555-0118",
            "billing_frequency": "per_visit",
            "preferred_payment_method": "cash",
            "created_at": "2026-03-20",
        },
    ]


def _build_properties() -> list[dict]:
    """24 fictional properties across 18 customers (4 multi-property customers).

    Properties with an `old_price_before_week5` field experienced a base rate
    increase starting Week 5 (2026-06-01); `current_base_price` reflects the
    updated rate while earlier visits retain the historical rate.
    """
    return [
        # Customer 1: Oakridge Business Park (3 properties)
        {
            "customer_id": 1,
            "property_label": "North Entrance",
            "street_address": "100 Oakridge Blvd, Suite A",
            "service_day": "Monday",
            "cadence": "weekly",
            "current_base_price": _d("205.00"),
            "old_price_before_week5": _d("185.00"),
            "estimated_minutes": 75,
        },
        {
            "customer_id": 1,
            "property_label": "South Courtyard",
            "street_address": "110 Oakridge Blvd, Bldg B",
            "service_day": "Monday",
            "cadence": "weekly",
            "current_base_price": _d("165.00"),
            "estimated_minutes": 60,
        },
        {
            "customer_id": 1,
            "property_label": "West Parking Perimeter",
            "street_address": "120 Oakridge Blvd, Lot W",
            "service_day": "Thursday",
            "cadence": "weekly",
            "current_base_price": _d("140.00"),
            "estimated_minutes": 50,
        },
        # Customer 2: Meadowbrook HOA (3 properties)
        {
            "customer_id": 2,
            "property_label": "Clubhouse Lawn",
            "street_address": "400 Meadowbrook Way",
            "service_day": "Tuesday",
            "cadence": "weekly",
            "current_base_price": _d("220.00"),
            "estimated_minutes": 85,
        },
        {
            "customer_id": 2,
            "property_label": "Pocket Park East",
            "street_address": "442 Meadowbrook Way",
            "service_day": "Tuesday",
            "cadence": "weekly",
            "current_base_price": _d("150.00"),
            "estimated_minutes": 55,
        },
        {
            "customer_id": 2,
            "property_label": "Main Entryway",
            "street_address": "401 Meadowbrook Way",
            "service_day": "Friday",
            "cadence": "weekly",
            "current_base_price": _d("135.00"),
            "estimated_minutes": 45,
        },
        # Customer 3: Riverbend Dental Plaza (1 property)
        {
            "customer_id": 3,
            "property_label": "Clinic Grounds",
            "street_address": "850 Riverbend Pkwy",
            "service_day": "Wednesday",
            "cadence": "weekly",
            "current_base_price": _d("175.00"),
            "estimated_minutes": 65,
        },
        # Customer 4: Summit Veterinary Clinic (1 property)
        {
            "customer_id": 4,
            "property_label": "Clinic & Dog Run",
            "street_address": "925 Summit Ave",
            "service_day": "Thursday",
            "cadence": "weekly",
            "current_base_price": _d("160.00"),
            "estimated_minutes": 60,
        },
        # Customer 5: Elena Vance (2 properties)
        {
            "customer_id": 5,
            "property_label": "Main Residence",
            "street_address": "214 Birchwood Ln",
            "service_day": "Monday",
            "cadence": "weekly",
            "current_base_price": _d("95.00"),
            "old_price_before_week5": _d("85.00"),
            "estimated_minutes": 45,
        },
        {
            "customer_id": 5,
            "property_label": "Rental Duplex",
            "street_address": "318 Cedar Grove Rd",
            "service_day": "Friday",
            "cadence": "weekly",
            "current_base_price": _d("75.00"),
            "estimated_minutes": 35,
        },
        # Customer 6: Marcus Holloway (2 properties)
        {
            "customer_id": 6,
            "property_label": "Primary Home",
            "street_address": "512 Sycamore Dr",
            "service_day": "Tuesday",
            "cadence": "weekly",
            "current_base_price": _d("90.00"),
            "estimated_minutes": 40,
        },
        {
            "customer_id": 6,
            "property_label": "Corner Lot Rental",
            "street_address": "590 Sycamore Dr",
            "service_day": "Friday",
            "cadence": "biweekly",
            "current_base_price": _d("80.00"),
            "estimated_minutes": 40,
        },
        # Customers 7–18 (12 single-property residential customers)
        {
            "customer_id": 7,
            "property_label": "Main Residence",
            "street_address": "144 Willow Creek Ct",
            "service_day": "Monday",
            "cadence": "weekly",
            "current_base_price": _d("75.00"),
            "old_price_before_week5": _d("65.00"),
            "estimated_minutes": 35,
        },
        {
            "customer_id": 8,
            "property_label": "Main Residence",
            "street_address": "278 Maple Ridge Ave",
            "service_day": "Tuesday",
            "cadence": "weekly",
            "current_base_price": _d("80.00"),
            "estimated_minutes": 40,
        },
        {
            "customer_id": 9,
            "property_label": "Main Residence",
            "street_address": "615 Hawthorne St",
            "service_day": "Wednesday",
            "cadence": "weekly",
            "current_base_price": _d("70.00"),
            "estimated_minutes": 35,
        },
        {
            "customer_id": 10,
            "property_label": "Main Residence",
            "street_address": "703 Pinehurst Pl",
            "service_day": "Wednesday",
            "cadence": "weekly",
            "current_base_price": _d("65.00"),
            "estimated_minutes": 30,
        },
        {
            "customer_id": 11,
            "property_label": "Main Residence",
            "street_address": "829 Laurel Oak Rd",
            "service_day": "Thursday",
            "cadence": "weekly",
            "current_base_price": _d("85.00"),
            "estimated_minutes": 40,
        },
        {
            "customer_id": 12,
            "property_label": "Main Residence",
            "street_address": "904 Chestnut Hill Ln",
            "service_day": "Thursday",
            "cadence": "weekly",
            "current_base_price": _d("95.00"),
            "estimated_minutes": 45,
        },
        {
            "customer_id": 13,
            "property_label": "Main Residence",
            "street_address": "1120 Elmwood Terrace",
            "service_day": "Friday",
            "cadence": "weekly",
            "current_base_price": _d("70.00"),
            "estimated_minutes": 35,
        },
        {
            "customer_id": 14,
            "property_label": "Main Residence",
            "street_address": "1205 Aspen Way",
            "service_day": "Wednesday",
            "cadence": "biweekly",
            "current_base_price": _d("85.00"),
            "estimated_minutes": 45,
        },
        {
            "customer_id": 15,
            "property_label": "Main Residence",
            "street_address": "1318 Cypress Bend",
            "service_day": "Friday",
            "cadence": "biweekly",
            "current_base_price": _d("90.00"),
            "estimated_minutes": 45,
        },
        {
            "customer_id": 16,
            "property_label": "Main Residence",
            "street_address": "1440 Juniper Ct",
            "service_day": "Saturday",
            "cadence": "biweekly",
            "current_base_price": _d("75.00"),
            "estimated_minutes": 35,
        },
        {
            "customer_id": 17,
            "property_label": "Main Residence",
            "street_address": "1502 Magnolia Dr",
            "service_day": "Saturday",
            "cadence": "biweekly",
            "current_base_price": _d("100.00"),
            "estimated_minutes": 50,
        },
        {
            "customer_id": 18,
            "property_label": "Main Residence",
            "street_address": "1611 Alderbrook Ln",
            "service_day": "Saturday",
            "cadence": "biweekly",
            "current_base_price": _d("80.00"),
            "estimated_minutes": 40,
        },
    ]


def seed_database(conn: sqlite3.Connection) -> dict:
    """Populate all 5 tables deterministically and return summary counts."""
    rng = random.Random(42)
    conn.execute("PRAGMA foreign_keys = ON;")

    customers = _build_customers()
    properties = _build_properties()

    # 1. Insert customers
    customer_meta: dict[int, dict] = {}
    for idx, c in enumerate(customers, start=1):
        conn.execute(
            """
            INSERT INTO customers (
                customer_name, customer_type, email, phone,
                billing_frequency, preferred_payment_method, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                c["customer_name"],
                c["customer_type"],
                c["email"],
                c["phone"],
                c["billing_frequency"],
                c["preferred_payment_method"],
                c["created_at"],
            ),
        )
        customer_meta[idx] = {**c, "customer_id": idx}

    # 2. Insert properties
    property_meta: dict[int, dict] = {}
    for idx, p in enumerate(properties, start=1):
        conn.execute(
            """
            INSERT INTO properties (
                customer_id, property_label, street_address, service_day,
                cadence, current_base_price, estimated_minutes, is_active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                p["customer_id"],
                p["property_label"],
                p["street_address"],
                p["service_day"],
                p["cadence"],
                float(p["current_base_price"]),
                p["estimated_minutes"],
            ),
        )
        property_meta[idx] = {**p, "property_id": idx}

    # 3. Define deterministic operational scenarios across 8 weeks
    # Skipped & canceled visits: (property_id, week_num) -> (status, note)
    skipped_or_canceled: dict[tuple[int, int], tuple[str, str]] = {
        (9, 2): ("skipped", "Backyard gate locked; crew unable to enter"),
        (15, 2): ("canceled", "Customer canceled 24h prior — hosting patio event"),
        (19, 3): ("skipped", "Large dog loose in yard; skipped per safety policy"),
        (11, 4): ("skipped", "Sprinkler leak flooded back lawn; postponed"),
        (20, 4): ("canceled", "Customer traveling; requested biweekly skip"),
        (14, 5): ("skipped", "Driveway paving crew blocked equipment access"),
        (16, 5): ("skipped", "Heavy tree limbs down after storm; lawn inaccessible"),
        (10, 6): ("canceled", "Tenant requested skip for moving truck"),
        (18, 7): ("skipped", "Gate padlock changed; no access code on file"),
        (22, 8): ("skipped", "Homeowner requested skip due to dry turf"),
    }

    # Add-on extra services: (property_id, week_num) -> (Decimal amount, note)
    add_on_extras: dict[tuple[int, int], tuple[Decimal, str]] = {
        (1, 2): (_d("120.00"), "Monument sign bed mulch refresh & edging"),
        (4, 2): (_d("95.00"), "Clubhouse hedge shaping & haul-away"),
        (7, 3): (_d("75.00"), "Front parking island bush trimming"),
        (9, 3): (_d("45.00"), "Front walkway edging & ornamental bed weeding"),
        (13, 4): (_d("35.00"), "Spring leaf & twig cleanup along fence line"),
        (2, 5): (_d("110.00"), "Courtyard mulch top-dress (2 yards)"),
        (8, 5): (_d("65.00"), "Dog run fence-line weed trimming & cleanup"),
        (11, 5): (_d("50.00"), "Shrub pruning & clippings removal"),
        (5, 6): (_d("85.00"), "Pocket park perimeter edging & mulch touch-up"),
        (17, 6): (_d("40.00"), "Back patio stone edging & weed pull"),
        (1, 7): (_d("90.00"), "Entryway perennial bed weeding & trim"),
        (14, 7): (_d("55.00"), "Front hedge trimming & debris haul"),
        (9, 8): (_d("45.00"), "Mid-summer shrub shaping & bed edging"),
    }

    # Completed-but-unbilled backlog (12 completed visits across Weeks 6, 7, 8)
    unbilled_keys: set[tuple[int, int]] = {
        # Week 6 (1 older missed slip)
        (16, 6),  # Trevor Brooks — missed paper ticket
        # Week 7 (3 unbilled visits)
        (10, 7),  # Elena Vance — Rental Duplex
        (15, 7),  # Hannah Lindqvist
        (21, 7),  # Claire Beaumont
        # Week 8 (8 unbilled visits across commercial & residential)
        (3, 8),   # Oakridge Business Park — West Parking Perimeter
        (6, 8),   # Meadowbrook HOA — Main Entryway
        (8, 8),   # Summit Veterinary Clinic
        (9, 8),   # Elena Vance — Main Residence (includes $45 extra!)
        (11, 8),  # Marcus Holloway — Primary Home
        (13, 8),  # Priya Patel
        (17, 8),  # Sofia Alvarez
        (24, 8),  # Arthur Pendelton
    }

    # Rainy Tuesday in Week 3: 2026-05-19 pushed to Wednesday 2026-05-20
    rainy_tuesday = date(2026, 5, 19)

    # Track daily start minutes per actual_date so route times never overlap unrealistically
    day_clock: dict[date, int] = defaultdict(lambda: 8 * 60)  # Crew starts at 08:00

    visits_records: list[dict] = []
    for week_num in range(1, NUM_WEEKS + 1):
        week_monday = FIRST_WEEK_MONDAY + timedelta(weeks=week_num - 1)
        for prop_id in range(1, len(properties) + 1):
            p = property_meta[prop_id]
            # Biweekly properties run on odd weeks (1,3,5,7) or even weeks (2,4,6,8)
            if p["cadence"] == "biweekly":
                odd_schedule = prop_id in {12, 21, 23}
                if odd_schedule and week_num % 2 == 0:
                    continue
                if not odd_schedule and week_num % 2 == 1:
                    continue

            sched_date = week_monday + timedelta(days=DAY_OFFSETS[p["service_day"]])
            key = (prop_id, week_num)

            if key in skipped_or_canceled:
                status, note = skipped_or_canceled[key]
                visits_records.append(
                    {
                        "property_id": prop_id,
                        "customer_id": p["customer_id"],
                        "week_num": week_num,
                        "scheduled_date": sched_date,
                        "actual_date": None,
                        "status": status,
                        "base_price_charged": _d("0.00"),
                        "extra_services_amount": _d("0.00"),
                        "extra_services_note": None,
                        "total_visit_amount": _d("0.00"),
                        "start_time": None,
                        "end_time": None,
                        "invoice_id": None,
                        "notes": note,
                        "force_unbilled": True,
                    }
                )
                continue

            # Completed visit
            actual_date = sched_date
            notes = None
            if sched_date == rainy_tuesday:
                actual_date = sched_date + timedelta(days=1)
                notes = "Rain delay: rescheduled from Tue 2026-05-19 to Wed 2026-05-20"

            # Snapshot base price at visit time (preserves pre-increase rates in Weeks 1-4)
            if week_num < 5 and "old_price_before_week5" in p:
                base_price = p["old_price_before_week5"]
            else:
                base_price = p["current_base_price"]

            extra_amt, extra_note = add_on_extras.get(key, (_d("0.00"), None))
            total_amt = (base_price + extra_amt).quantize(Decimal("0.01"))

            # Realistic start/end times for v2 route readiness
            start_min = day_clock[actual_date]
            duration_var = rng.randint(-5, 10)
            extra_duration = 20 if extra_amt > 0 else 0
            actual_duration = max(20, p["estimated_minutes"] + duration_var + extra_duration)
            end_min = start_min + actual_duration
            day_clock[actual_date] = end_min + rng.randint(10, 20)  # drive buffer

            visits_records.append(
                {
                    "property_id": prop_id,
                    "customer_id": p["customer_id"],
                    "week_num": week_num,
                    "scheduled_date": sched_date,
                    "actual_date": actual_date,
                    "status": "completed",
                    "base_price_charged": base_price,
                    "extra_services_amount": extra_amt,
                    "extra_services_note": extra_note,
                    "total_visit_amount": total_amt,
                    "start_time": _fmt_time(start_min),
                    "end_time": _fmt_time(end_min),
                    "invoice_id": None,
                    "notes": notes,
                    "force_unbilled": key in unbilled_keys,
                }
            )

    # 4. Group billable completed visits into invoices by customer billing_frequency
    invoice_groups: dict[tuple[int, str], list[int]] = defaultdict(list)
    for idx, v in enumerate(visits_records):
        if v["status"] != "completed" or v["force_unbilled"]:
            continue
        cust = customer_meta[v["customer_id"]]
        freq = cust["billing_frequency"]
        if freq == "monthly":
            bucket = v["actual_date"].strftime("%Y-%m")
        elif freq == "weekly":
            bucket = f"W{v['week_num']:02d}"
        else:  # per_visit
            bucket = f"V{idx:04d}"
        invoice_groups[(v["customer_id"], bucket)].append(idx)

    # Sort invoice groups chronologically by last visit date in each group
    sorted_groups = sorted(
        invoice_groups.items(),
        key=lambda item: (
            max(visits_records[i]["actual_date"] for i in item[1]),
            item[0][0],
            item[0][1],
        ),
    )

    invoices_records: list[dict] = []
    inv_seq = 1
    for (cust_id, bucket), visit_indices in sorted_groups:
        cust = customer_meta[cust_id]
        group_visits = [visits_records[i] for i in visit_indices]
        last_visit_date = max(v["actual_date"] for v in group_visits)
        invoice_total = sum((v["total_visit_amount"] for v in group_visits), _d("0.00"))

        if cust["billing_frequency"] == "monthly":
            if bucket == "2026-05":
                inv_date = date(2026, 5, 31)
            else:
                inv_date = date(2026, 6, 27)
            due_date = inv_date + timedelta(days=15)
        elif cust["billing_frequency"] == "weekly":
            week_num = group_visits[0]["week_num"]
            inv_date = FIRST_WEEK_MONDAY + timedelta(weeks=week_num - 1, days=5)
            due_date = inv_date + timedelta(days=10)
        else:
            inv_date = last_visit_date
            due_date = inv_date + timedelta(days=10)

        inv_id = inv_seq
        inv_seq += 1
        invoices_records.append(
            {
                "invoice_id": inv_id,
                "customer_id": cust_id,
                "bucket": bucket,
                "invoice_number": f"INV-2026-{inv_id:04d}",
                "invoice_date": inv_date,
                "due_date": due_date,
                "invoice_total": invoice_total,
                "status": "paid",  # Updated after payment allocation below
                "visit_indices": visit_indices,
            }
        )
        for i in visit_indices:
            visits_records[i]["invoice_id"] = inv_id

    # Add 1 voided duplicate-draft invoice (0 linked visits, 0 payments)
    void_inv_id = inv_seq
    invoices_records.append(
        {
            "invoice_id": void_inv_id,
            "customer_id": 3,
            "bucket": "VOID",
            "invoice_number": f"INV-2026-{void_inv_id:04d}",
            "invoice_date": date(2026, 5, 31),
            "due_date": date(2026, 6, 15),
            "invoice_total": _d("175.00"),
            "status": "void",
            "visit_indices": [],
        }
    )

    # 5. Assign realistic payment states (paid, partial, unpaid across all 4 AR buckets)
    # Identify specific invoices by (customer_id, bucket) to guarantee all scenarios:
    #   - 30+ Days Past Due (due <= 2026-05-29)
    #   - 16-30 Days Past Due (2026-05-30 .. 2026-06-13)
    #   - 1-15 Days Past Due (2026-06-14 .. 2026-06-28)
    #   - Current (due >= 2026-06-29)
    ar_overrides: dict[tuple[int, str], dict] = {
        # 30+ Days Past Due (2 invoices)
        (8, "W01"): {"mode": "unpaid"},  # Daniel Kowalski, due 2026-05-19 (41 days past due)
        (5, "W02"): {"mode": "unpaid"},  # Elena Vance, due 2026-05-26 (34 days past due)
        # 16-30 Days Past Due (3 invoices, including 1 partial with 2 payments)
        (6, "W03"): {"mode": "partial_two", "pcts": [Decimal("0.40"), Decimal("0.20")]},  # due 2026-06-02 (27d)
        (11, "W04"): {"mode": "unpaid"},  # Sofia Alvarez, due 2026-06-09 (20d)
        (8, "W04"): {"mode": "unpaid"},   # Daniel Kowalski, due 2026-06-09 (20d)
        # 1-15 Days Past Due (4 invoices, including commercial partial with 2 payments)
        (2, "2026-05"): {"mode": "partial_two", "pcts": [Decimal("0.45"), Decimal("0.25")]},  # Meadowbrook HOA, due 2026-06-15 (14d)
        (12, "2026-05"): {"mode": "unpaid"},  # Graham Whitaker, due 2026-06-15 (14d)
        (7, "W05"): {"mode": "unpaid"},       # Priya Patel, due 2026-06-16 (13d)
        (5, "W06"): {"mode": "partial_one", "pct": Decimal("0.50")},  # Elena Vance, due 2026-06-23 (6d)
        # Current (due >= 2026-06-29): June monthly commercial invoices + late-June weekly
        (1, "2026-06"): {"mode": "partial_one", "pct": Decimal("0.50")},  # Oakridge Business Park, due 2026-07-12
        (2, "2026-06"): {"mode": "unpaid"},  # Meadowbrook HOA, due 2026-07-12
        (3, "2026-06"): {"mode": "unpaid"},  # Riverbend Dental Plaza, due 2026-07-12
        (4, "2026-06"): {"mode": "unpaid"},  # Summit Veterinary Clinic, due 2026-07-12
        (12, "2026-06"): {"mode": "unpaid"}, # Graham Whitaker, due 2026-07-12
        (17, "2026-06"): {"mode": "unpaid"}, # Tessa Callahan, due 2026-07-12
        (8, "W07"): {"mode": "unpaid"},      # Daniel Kowalski, due 2026-06-30
        (7, "W07"): {"mode": "unpaid"},      # Priya Patel, due 2026-06-30
        (6, "W07"): {"mode": "unpaid"},      # Marcus Holloway, due 2026-06-30
    }

    # Also keep 1 per_visit invoice from Week 1 overdue (30+ days) and 1 from Week 7 current
    per_visit_overdue_assigned = False
    per_visit_current_assigned = False

    payments_records: list[dict] = []
    for inv in invoices_records:
        if inv["status"] == "void":
            continue

        cust = customer_meta[inv["customer_id"]]
        key = (inv["customer_id"], inv["bucket"])
        spec = ar_overrides.get(key)

        # Assign two extra per_visit scenarios deterministically
        if spec is None and cust["billing_frequency"] == "per_visit":
            if (
                not per_visit_overdue_assigned
                and inv["customer_id"] == 10  # Trevor Brooks
                and inv["due_date"] <= date(2026, 5, 25)
            ):
                spec = {"mode": "unpaid"}
                per_visit_overdue_assigned = True
            elif (
                not per_visit_current_assigned
                and inv["customer_id"] == 13  # Naomi Okafor
                and inv["due_date"] >= AS_OF_DATE
            ):
                spec = {"mode": "unpaid"}
                per_visit_current_assigned = True

        inv_total: Decimal = inv["invoice_total"]
        pay_method = cust["preferred_payment_method"]

        if spec is None:
            # Fully paid
            pay_offset = rng.randint(1, 9)
            pay_date = min(inv["invoice_date"] + timedelta(days=pay_offset), AS_OF_DATE)
            payments_records.append(
                {
                    "invoice_id": inv["invoice_id"],
                    "payment_date": pay_date,
                    "amount_paid": inv_total,
                    "payment_method": pay_method,
                }
            )
            inv["status"] = "paid"
        elif spec["mode"] == "unpaid":
            inv["status"] = "unpaid"
        elif spec["mode"] == "partial_one":
            amt = (inv_total * spec["pct"]).quantize(Decimal("0.01"))
            pay_date = min(inv["invoice_date"] + timedelta(days=2), AS_OF_DATE)
            payments_records.append(
                {
                    "invoice_id": inv["invoice_id"],
                    "payment_date": pay_date,
                    "amount_paid": amt,
                    "payment_method": pay_method,
                }
            )
            inv["status"] = "partial"
        elif spec["mode"] == "partial_two":
            p1 = (inv_total * spec["pcts"][0]).quantize(Decimal("0.01"))
            p2 = (inv_total * spec["pcts"][1]).quantize(Decimal("0.01"))
            d1 = min(inv["invoice_date"] + timedelta(days=5), AS_OF_DATE - timedelta(days=4))
            d2 = min(inv["invoice_date"] + timedelta(days=14), AS_OF_DATE - timedelta(days=1))
            payments_records.append(
                {
                    "invoice_id": inv["invoice_id"],
                    "payment_date": d1,
                    "amount_paid": p1,
                    "payment_method": pay_method,
                }
            )
            payments_records.append(
                {
                    "invoice_id": inv["invoice_id"],
                    "payment_date": d2,
                    "amount_paid": p2,
                    "payment_method": pay_method,
                }
            )
            inv["status"] = "partial"

    # 6. Insert invoices
    for inv in invoices_records:
        conn.execute(
            """
            INSERT INTO invoices (
                invoice_id, customer_id, invoice_number, invoice_date,
                due_date, invoice_total, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                inv["invoice_id"],
                inv["customer_id"],
                inv["invoice_number"],
                inv["invoice_date"].isoformat(),
                inv["due_date"].isoformat(),
                float(inv["invoice_total"]),
                inv["status"],
            ),
        )

    # 7. Insert visits
    for v in visits_records:
        conn.execute(
            """
            INSERT INTO visits (
                property_id, scheduled_date, actual_date, status,
                base_price_charged, extra_services_amount, extra_services_note,
                total_visit_amount, start_time, end_time, invoice_id, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                v["property_id"],
                v["scheduled_date"].isoformat(),
                v["actual_date"].isoformat() if v["actual_date"] else None,
                v["status"],
                float(v["base_price_charged"]),
                float(v["extra_services_amount"]),
                v["extra_services_note"],
                float(v["total_visit_amount"]),
                v["start_time"],
                v["end_time"],
                v["invoice_id"],
                v["notes"],
            ),
        )

    # 8. Insert payments
    for pay in payments_records:
        conn.execute(
            """
            INSERT INTO payments (
                invoice_id, payment_date, amount_paid, payment_method
            ) VALUES (?, ?, ?, ?)
            """,
            (
                pay["invoice_id"],
                pay["payment_date"].isoformat(),
                float(pay["amount_paid"]),
                pay["payment_method"],
            ),
        )

    conn.commit()

    return {
        "customers": len(customers),
        "properties": len(properties),
        "visits": len(visits_records),
        "completed_visits": sum(1 for v in visits_records if v["status"] == "completed"),
        "skipped_or_canceled_visits": sum(1 for v in visits_records if v["status"] in ("skipped", "canceled")),
        "unbilled_completed_visits": sum(
            1 for v in visits_records if v["status"] == "completed" and v["invoice_id"] is None
        ),
        "invoices": len(invoices_records),
        "payments": len(payments_records),
        "as_of_date": AS_OF_DATE.isoformat(),
    }


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    db_path = project_root / "data" / "lawn_care.db"
    if not db_path.exists():
        raise FileNotFoundError(
            f"Database not found at {db_path}. Run `python src/init_db.py` first."
        )
    with sqlite3.connect(db_path) as connection:
        summary = seed_database(connection)
    print("Seeded database:", summary)
