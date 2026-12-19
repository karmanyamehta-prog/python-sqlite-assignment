"""Import users (name, email) from a CSV file into a SQLite database.

Rows with a missing name or an invalid email are rejected and reported with their
line number. Emails are stored in lowercase and must be unique, so running the
import twice does not create duplicates.

Usage:
    python csv_import/import_users.py
    python csv_import/import_users.py --csv path/to/users.csv --db users.db
"""

import argparse
import csv
import logging
import re
import sqlite3
import sys
from pathlib import Path

DEFAULT_CSV = Path(__file__).with_name("users.csv")
REQUIRED_COLUMNS = {"name", "email"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

log = logging.getLogger("csv_import")


def read_rows(path: Path) -> list[tuple[int, dict]]:
    """Return (line_number, row) pairs. Line 1 is the header."""
    # utf-8-sig also handles the byte-order mark Excel adds to CSV exports
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        columns = {c.strip().lower() for c in (reader.fieldnames or [])}
        missing = REQUIRED_COLUMNS - columns
        if missing:
            raise ValueError(f"CSV is missing column(s): {', '.join(sorted(missing))}")
        rows = []
        for line_no, row in enumerate(reader, start=2):
            rows.append((line_no, {k.strip().lower(): (v or "") for k, v in row.items() if k}))
        return rows


def clean_row(row: dict) -> tuple[str, str] | None:
    """Return (name, email) if the row is valid, otherwise None."""
    name = " ".join(row.get("name", "").split())
    email = row.get("email", "").strip().lower()
    if not name or not EMAIL_RE.match(email):
        return None
    return name, email


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


def insert_users(conn: sqlite3.Connection, users: list[tuple[str, str]]) -> int:
    """Insert all users in one transaction. Returns how many rows were added."""
    before = conn.total_changes
    with conn:
        conn.executemany("INSERT OR IGNORE INTO users (name, email) VALUES (?, ?)", users)
    return conn.total_changes - before


def import_csv(csv_path: Path, conn: sqlite3.Connection) -> dict:
    rows = read_rows(csv_path)
    valid, invalid = [], []
    for line_no, row in rows:
        cleaned = clean_row(row)
        if cleaned is None:
            invalid.append(line_no)
            log.warning("Line %d rejected (missing name or invalid email): %s", line_no, row)
        else:
            valid.append(cleaned)

    init_db(conn)
    inserted = insert_users(conn, valid)
    return {
        "read": len(rows),
        "inserted": inserted,
        "duplicates": len(valid) - inserted,
        "invalid": len(invalid),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Import users from a CSV file into SQLite.")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="CSV file with name,email columns")
    parser.add_argument("--db", default="users.db", help="SQLite database file")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    conn = sqlite3.connect(args.db)
    try:
        summary = import_csv(args.csv, conn)
    except (OSError, ValueError, csv.Error) as exc:
        log.error("Import failed: %s", exc)
        sys.exit(1)

    print(f"\nRows read:          {summary['read']}")
    print(f"Inserted:           {summary['inserted']}")
    print(f"Skipped duplicates: {summary['duplicates']}")
    print(f"Rejected (invalid): {summary['invalid']}\n")

    print(f"{'ID':<4} {'Name':<20} Email")
    print("-" * 55)
    for user_id, name, email in conn.execute("SELECT id, name, email FROM users ORDER BY id"):
        print(f"{user_id:<4} {name:<20} {email}")
    conn.close()


if __name__ == "__main__":
    main()
