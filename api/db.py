"""SQLite storage. Week 5 moves this to PostgreSQL."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY,
    applicant_name TEXT NOT NULL,
    amount TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',   -- new, extracted, reviewed, approved, rejected
    created_by TEXT NOT NULL,
    annual_rate TEXT,                     -- empty only for applications made before this column
    months INTEGER
);
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES applications(id),
    type TEXT NOT NULL,
    file_path TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fields (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id),
    name TEXT NOT NULL,
    original_value TEXT,                  -- what the system read; never overwritten
    corrected_value TEXT,
    corrected_by TEXT,
    confidence REAL                       -- 0 to 1; empty when nothing was read
);
CREATE TABLE IF NOT EXISTS rule_results (
    id INTEGER PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES applications(id),
    rule TEXT NOT NULL,
    input_value TEXT NOT NULL,
    passed INTEGER NOT NULL,
    clause TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS memos (
    id INTEGER PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES applications(id),
    text TEXT NOT NULL,
    version INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY,
    application_id INTEGER NOT NULL UNIQUE REFERENCES applications(id),
    officer TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL,
    time TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY,
    officer TEXT NOT NULL,
    action TEXT NOT NULL,
    application_id INTEGER NOT NULL REFERENCES applications(id),
    time TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def storage_dir() -> Path:
    path = Path(os.environ.get("LOANSENSE_STORAGE", "storage"))
    (path / "uploads").mkdir(parents=True, exist_ok=True)
    return path


def create_tables() -> None:
    conn = sqlite3.connect(storage_dir() / "loansense.db")
    conn.executescript(SCHEMA)
    add_missing_columns(conn)
    conn.close()


def add_missing_columns(conn) -> None:
    """Upgrade a database made by an older version, keeping its data.

    CREATE TABLE IF NOT EXISTS skips a table that exists, so new columns are added here.
    """
    for table, name, kind in [
        ("applications", "annual_rate", "TEXT"),
        ("applications", "months", "INTEGER"),
        ("fields", "confidence", "REAL"),
    ]:
        existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")


@contextmanager
def transaction():
    """Save every change made inside the block, or none of them if something fails."""
    conn = sqlite3.connect(storage_dir() / "loansense.db", isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    finally:
        conn.close()  # closing without COMMIT undoes the changes
