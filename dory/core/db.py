"""dory/core/db.py — SQLite WAL database with numbered migrations.

All SQL uses parameterised queries. No string interpolation into SQL.
Database file lives at %LOCALAPPDATA%\\Dory\\dory.db (never in the repo).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from dory.core.config import settings
from dory.core.logging import get_logger

log = get_logger(__name__)

_MIGRATIONS_DIR = Path(__file__).parent.parent.parent / "migrations"


def _db_path() -> Path:
    return settings.data_dir / "dory.db"


def _apply_migrations(conn: sqlite3.Connection) -> None:
    """Apply all numbered SQL migration files in order. Idempotent."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS _migrations "
        "(id INTEGER PRIMARY KEY, filename TEXT NOT NULL UNIQUE, applied_at TEXT NOT NULL)"
    )
    conn.commit()

    applied: set[str] = {
        row[0] for row in conn.execute("SELECT filename FROM _migrations").fetchall()
    }

    migration_files = sorted(_MIGRATIONS_DIR.glob("*.sql"))
    for path in migration_files:
        if path.name in applied:
            continue
        log.info("applying migration", extra={"migration_file": path.name})
        sql = path.read_text(encoding="utf-8")
        conn.executescript(sql)
        conn.execute(
            "INSERT INTO _migrations (filename, applied_at) VALUES (?, datetime('now'))",
            (path.name,),
        )
        conn.commit()
        log.info("migration applied", extra={"migration_file": path.name})


def open_db(db_path: Path | None = None) -> sqlite3.Connection:
    """Open (or create) the database, apply migrations, return connection."""
    if db_path is None:
        db_path = _db_path()

    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    _apply_migrations(conn)
    return conn


def insert_audit_event(
    conn: sqlite3.Connection,
    *,
    command_id: str,
    event_type: str,
    tool_name: str | None = None,
    args_redacted_json: str | None = None,
    speaker_score: float | None = None,
    spoof_score: float | None = None,
    exit_status: str | None = None,
    latency_ms: int | None = None,
) -> int:
    """Insert one row into audit_log. Returns the new event_id."""
    cur = conn.execute(
        """
        INSERT INTO audit_log
            (command_id, event_type, tool_name, args_redacted_json,
             speaker_score, spoof_score, exit_status, latency_ms, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        """,
        (
            command_id,
            event_type,
            tool_name,
            args_redacted_json,
            speaker_score,
            spoof_score,
            exit_status,
            latency_ms,
        ),
    )
    conn.commit()
    return int(cur.lastrowid or 0)


def get_command(conn: sqlite3.Connection, command_id: str) -> sqlite3.Row | None:
    row: sqlite3.Row | None = conn.execute(
        "SELECT * FROM commands WHERE command_id = ?", (command_id,)
    ).fetchone()
    return row


_COMMAND_COLS = (
    "command_id",
    "source_device",
    "transcript",
    "speaker_score",
    "spoof_score",
    "state",
    "created_at",
    "updated_at",
)


def upsert_command(conn: sqlite3.Connection, **fields: Any) -> None:
    """Insert or replace a command row. Column names are validated against the
    known schema — no user-supplied string is interpolated into SQL."""
    unknown = set(fields) - set(_COMMAND_COLS)
    if unknown:
        raise ValueError(f"Unknown command columns: {unknown}")
    cols = ", ".join(fields.keys())
    placeholders = ", ".join("?" * len(fields))
    # cols contains only validated names from _COMMAND_COLS — safe to interpolate
    conn.execute(  # noqa: S608
        f"INSERT OR REPLACE INTO commands ({cols}) VALUES ({placeholders})",  # noqa: S608
        list(fields.values()),
    )
    conn.commit()


def update_command_state(conn: sqlite3.Connection, command_id: str, state: str) -> None:
    conn.execute(
        "UPDATE commands SET state = ?, updated_at = datetime('now') WHERE command_id = ?",
        (state, command_id),
    )
    conn.commit()


def fail_nonterminal_commands(conn: sqlite3.Connection) -> int:
    """On startup: move any non-terminal command to FAILED. Returns count."""
    terminal = ("DONE", "REJECTED", "FAILED", "CANCELLED")
    placeholders = ",".join("?" * len(terminal))
    cur = conn.execute(
        f"""
        UPDATE commands
        SET state = 'FAILED', updated_at = datetime('now')
        WHERE state NOT IN ({placeholders})
        """,
        list(terminal),
    )
    conn.commit()
    count = cur.rowcount
    if count:
        log.warning("crash recovery: moved commands to FAILED", extra={"count": count})
    return count
