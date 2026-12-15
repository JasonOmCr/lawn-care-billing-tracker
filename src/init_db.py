"""Initialize the Green Valley Lawn Care SQLite database from schema and seed data."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.seed_data import seed_database  # noqa: E402

SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "lawn_care.db"


def init_database(db_path: Path = DEFAULT_DB_PATH) -> dict:
    """Create (or recreate) the SQLite database and populate fictional seed data."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(schema_sql)
        summary = seed_database(conn)

    return summary


def main() -> None:
    summary = init_database(DEFAULT_DB_PATH)
    print(f"Initialized database at {DEFAULT_DB_PATH}")
    for key, val in summary.items():
        print(f"  {key}: {val}")


if __name__ == "__main__":
    main()
