from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Generator, Optional

DEFAULT_DB_PATH = Path("state/applications.db")


def _ensure_db_directory(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)


def _migrate(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT NOT NULL,
            company TEXT NOT NULL,
            applied_at TEXT NOT NULL,
            status TEXT NOT NULL,
            run_id TEXT,
            notes TEXT,
            UNIQUE(job_id, company)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT,
            company TEXT,
            payload TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )
    conn.commit()


@contextmanager
def db_connection(path: Path = DEFAULT_DB_PATH) -> Generator[sqlite3.Connection, None, None]:
    _ensure_db_directory(path)
    conn = sqlite3.connect(path)
    try:
        _migrate(conn)
        yield conn
    finally:
        conn.close()


def has_recent_application(
    conn: sqlite3.Connection,
    job_id: str,
    company: str,
    lookback_days: int,
) -> bool:
    lookback_ts = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    cur = conn.execute(
        """
        SELECT 1 FROM applications
        WHERE job_id = ? AND company = ? AND applied_at >= ?
        LIMIT 1
        """,
        (job_id, company, lookback_ts.isoformat()),
    )
    return cur.fetchone() is not None


def record_application(
    conn: sqlite3.Connection,
    job_id: str,
    company: str,
    status: str,
    run_id: str,
    notes: str | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO applications (job_id, company, applied_at, status, run_id, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(job_id, company) DO UPDATE SET
            applied_at=excluded.applied_at,
            status=excluded.status,
            run_id=excluded.run_id,
            notes=excluded.notes
        """,
        (job_id, company, datetime.now(timezone.utc).isoformat(), status, run_id, notes),
    )
    conn.commit()


def record_event(
    conn: sqlite3.Connection,
    job_id: Optional[str],
    company: Optional[str],
    payload: str,
) -> None:
    conn.execute(
        "INSERT INTO events (job_id, company, payload) VALUES (?, ?, ?)",
        (job_id, company, payload),
    )
    conn.commit()

