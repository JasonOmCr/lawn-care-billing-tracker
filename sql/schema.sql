-- =============================================================================
-- Green Valley Lawn Care — Operations & Billing Tracker (v1)
-- Normalized SQLite Relational Schema
--
-- Monetary Precision Policy:
--   All currency columns use strict 2-decimal NUMERIC values in US dollars,
--   enforced by CHECK (ROUND(col, 2) = col). Python scripts calculate sums
--   with decimal.Decimal, and SQL reconciliation checks compare integer-cent
--   equivalents (CAST(ROUND(val * 100) AS INTEGER)) to eliminate floating-point
--   drift while keeping dollar columns directly readable in SQL and CSVs.
-- =============================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS visits;
DROP TABLE IF EXISTS invoices;
DROP TABLE IF EXISTS properties;
DROP TABLE IF EXISTS customers;

-- -----------------------------------------------------------------------------
-- 1. customers
-- -----------------------------------------------------------------------------
CREATE TABLE customers (
    customer_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_name            TEXT    NOT NULL,
    customer_type            TEXT    NOT NULL CHECK (customer_type IN ('residential', 'commercial')),
    email                    TEXT,
    phone                    TEXT,
    billing_frequency        TEXT    NOT NULL CHECK (billing_frequency IN ('per_visit', 'weekly', 'monthly')),
    preferred_payment_method TEXT    NOT NULL CHECK (preferred_payment_method IN ('cash', 'check', 'zelle', 'card')),
    is_active                INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at               TEXT    NOT NULL
);

-- -----------------------------------------------------------------------------
-- 2. properties
-- -----------------------------------------------------------------------------
CREATE TABLE properties (
    property_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id        INTEGER NOT NULL,
    property_label     TEXT    NOT NULL,
    street_address     TEXT    NOT NULL,
    service_day        TEXT    NOT NULL CHECK (service_day IN ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday')),
    cadence            TEXT    NOT NULL CHECK (cadence IN ('weekly', 'biweekly')),
    current_base_price NUMERIC NOT NULL CHECK (current_base_price > 0 AND ROUND(current_base_price, 2) = current_base_price),
    estimated_minutes  INTEGER NOT NULL CHECK (estimated_minutes > 0),
    is_active          INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

-- -----------------------------------------------------------------------------
-- 3. invoices
-- -----------------------------------------------------------------------------
CREATE TABLE invoices (
    invoice_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id    INTEGER NOT NULL,
    invoice_number TEXT    NOT NULL UNIQUE,
    invoice_date   TEXT    NOT NULL,
    due_date       TEXT    NOT NULL,
    invoice_total  NUMERIC NOT NULL CHECK (invoice_total >= 0 AND ROUND(invoice_total, 2) = invoice_total),
    status         TEXT    NOT NULL CHECK (status IN ('unpaid', 'partial', 'paid', 'void')),
    CHECK (due_date >= invoice_date),
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

-- -----------------------------------------------------------------------------
-- 4. visits
-- -----------------------------------------------------------------------------
CREATE TABLE visits (
    visit_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    property_id           INTEGER NOT NULL,
    scheduled_date        TEXT    NOT NULL,
    actual_date           TEXT,
    status                TEXT    NOT NULL CHECK (status IN ('completed', 'skipped', 'rescheduled', 'canceled')),
    base_price_charged    NUMERIC NOT NULL CHECK (base_price_charged >= 0 AND ROUND(base_price_charged, 2) = base_price_charged),
    extra_services_amount NUMERIC NOT NULL DEFAULT 0 CHECK (extra_services_amount >= 0 AND ROUND(extra_services_amount, 2) = extra_services_amount),
    extra_services_note   TEXT,
    total_visit_amount    NUMERIC NOT NULL CHECK (total_visit_amount >= 0 AND ROUND(total_visit_amount, 2) = total_visit_amount),
    start_time            TEXT,   -- HH:MM, nullable (v2 route optimization prep)
    end_time              TEXT,   -- HH:MM, nullable (v2 route optimization prep)
    invoice_id            INTEGER, -- NULL when unbilled
    notes                 TEXT,
    FOREIGN KEY (property_id) REFERENCES properties (property_id),
    FOREIGN KEY (invoice_id)  REFERENCES invoices (invoice_id)
);

-- -----------------------------------------------------------------------------
-- 5. payments
-- -----------------------------------------------------------------------------
CREATE TABLE payments (
    payment_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id     INTEGER NOT NULL,
    payment_date   TEXT    NOT NULL,
    amount_paid    NUMERIC NOT NULL CHECK (amount_paid > 0 AND ROUND(amount_paid, 2) = amount_paid),
    payment_method TEXT    NOT NULL CHECK (payment_method IN ('cash', 'check', 'zelle', 'card')),
    FOREIGN KEY (invoice_id) REFERENCES invoices (invoice_id)
);

-- -----------------------------------------------------------------------------
-- Indexes for operational reporting & reconciliation queries
-- -----------------------------------------------------------------------------
CREATE INDEX idx_properties_customer  ON properties (customer_id);
CREATE INDEX idx_invoices_customer    ON invoices (customer_id);
CREATE INDEX idx_invoices_status_due  ON invoices (status, due_date);
CREATE INDEX idx_visits_property      ON visits (property_id);
CREATE INDEX idx_visits_invoice       ON visits (invoice_id);
CREATE INDEX idx_visits_status_dates  ON visits (status, scheduled_date, actual_date);
CREATE INDEX idx_payments_invoice     ON payments (invoice_id);
