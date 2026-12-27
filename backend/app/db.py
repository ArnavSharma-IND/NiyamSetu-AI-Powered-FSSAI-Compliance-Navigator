"""SQLite database layer with parameterized SQL and FTS5 clause retrieval table."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from app.models import utc_now_iso

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "niyamsetu.db"


def get_db_path(explicit_path: str | Path | None = None) -> Path:
    if explicit_path is not None:
        return Path(explicit_path)
    env_path = os.getenv("DATABASE_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def connect_db(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = get_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create all Phase 2 tables, indexes, and FTS5 virtual table."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            language TEXT NOT NULL DEFAULT 'en',
            state TEXT NOT NULL,
            rule_version TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS facts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            key TEXT NOT NULL,
            value_json TEXT NOT NULL,
            origin TEXT NOT NULL,
            status TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(session_id, key),
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_facts_session_id ON facts(session_id);

        CREATE TABLE IF NOT EXISTS sources (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            official_url TEXT,
            effective_date TEXT,
            clause TEXT NOT NULL,
            text TEXT NOT NULL
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS sources_fts USING fts5(
            source_id UNINDEXED,
            title,
            clause,
            text
        );

        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            requirement_id TEXT NOT NULL,
            status TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(session_id, requirement_id),
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_documents_session_id ON documents(session_id);

        CREATE TABLE IF NOT EXISTS evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            pathway TEXT NOT NULL,
            results_json TEXT NOT NULL,
            rule_version TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_evaluations_session_id ON evaluations(session_id);

        CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            event TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_audit_session_id ON audit(session_id);
        """
    )
    conn.commit()


def create_session(
    conn: sqlite3.Connection,
    session_id: str,
    language: str,
    state: str,
    rule_version: str,
) -> dict[str, Any]:
    now = utc_now_iso()
    conn.execute(
        "INSERT INTO sessions (id, language, state, rule_version, created_at) VALUES (?, ?, ?, ?, ?)",
        (session_id, language, state, rule_version, now),
    )
    record_audit(conn, session_id, "session_created", {"language": language, "rule_version": rule_version})
    conn.commit()
    return {
        "id": session_id,
        "language": language,
        "state": state,
        "rule_version": rule_version,
        "created_at": now,
    }


def get_session(conn: sqlite3.Connection, session_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, language, state, rule_version, created_at FROM sessions WHERE id = ?",
        (session_id,),
    ).fetchone()
    return dict(row) if row else None


def update_session_state(conn: sqlite3.Connection, session_id: str, state: str) -> None:
    conn.execute(
        "UPDATE sessions SET state = ? WHERE id = ?",
        (state, session_id),
    )
    conn.commit()


def upsert_fact(
    conn: sqlite3.Connection,
    session_id: str,
    key: str,
    value: Any,
    origin: str,
    status: str,
) -> dict[str, Any]:
    now = utc_now_iso()
    previous = conn.execute(
        "SELECT value_json, origin, status FROM facts WHERE session_id = ? AND key = ?",
        (session_id, key),
    ).fetchone()

    value_json = json.dumps(value)
    conn.execute(
        """
        INSERT INTO facts (session_id, key, value_json, origin, status, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(session_id, key) DO UPDATE SET
            value_json = excluded.value_json,
            origin = excluded.origin,
            status = excluded.status,
            updated_at = excluded.updated_at
        """,
        (session_id, key, value_json, origin, status, now),
    )

    event_name = "fact_confirmed" if status == "confirmed" else "fact_updated"
    payload: dict[str, Any] = {
        "key": key,
        "new_value": value,
        "origin": origin,
        "status": status,
    }
    if previous is not None:
        payload["previous_value"] = json.loads(previous["value_json"])
        payload["previous_status"] = previous["status"]
    record_audit(conn, session_id, event_name, payload)
    conn.commit()
    return {"key": key, "value": value, "origin": origin, "status": status, "updated_at": now}


def list_facts(conn: sqlite3.Connection, session_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT key, value_json, origin, status, updated_at FROM facts WHERE session_id = ? ORDER BY key ASC",
        (session_id,),
    ).fetchall()
    return [
        {
            "key": row["key"],
            "value": json.loads(row["value_json"]),
            "origin": row["origin"],
            "status": row["status"],
            "updated_at": row["updated_at"],
        }
        for row in rows
    ]


def record_evaluation(
    conn: sqlite3.Connection,
    session_id: str,
    pathway: str,
    results: dict[str, Any],
    rule_version: str,
) -> dict[str, Any]:
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO evaluations (session_id, pathway, results_json, rule_version, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (session_id, pathway, json.dumps(results), rule_version, now),
    )
    record_audit(
        conn,
        session_id,
        "evaluation_recorded",
        {
            "pathway": pathway,
            "rule_version": rule_version,
            "matched_rule_ids": results.get("matched_rule_ids", []),
            "source_ids": results.get("source_ids", []),
        },
    )
    conn.commit()
    return {"session_id": session_id, "pathway": pathway, "rule_version": rule_version, "created_at": now}


def get_latest_evaluation(conn: sqlite3.Connection, session_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT pathway, results_json, rule_version, created_at
        FROM evaluations
        WHERE session_id = ?
        ORDER BY id DESC
        LIMIT 1
        """,
        (session_id,),
    ).fetchone()
    if not row:
        return None
    return {
        "pathway": row["pathway"],
        "results": json.loads(row["results_json"]),
        "rule_version": row["rule_version"],
        "created_at": row["created_at"],
    }


def record_audit(
    conn: sqlite3.Connection,
    session_id: str,
    event: str,
    payload: dict[str, Any],
) -> None:
    now = utc_now_iso()
    conn.execute(
        "INSERT INTO audit (session_id, event, payload_json, created_at) VALUES (?, ?, ?, ?)",
        (session_id, event, json.dumps(payload), now),
    )


def list_audit_events(conn: sqlite3.Connection, session_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT session_id, event, payload_json, created_at FROM audit WHERE session_id = ? ORDER BY id ASC",
        (session_id,),
    ).fetchall()
    return [
        {
            "session_id": row["session_id"],
            "event": row["event"],
            "payload": json.loads(row["payload_json"]),
            "created_at": row["created_at"],
        }
        for row in rows
    ]


def delete_session(conn: sqlite3.Connection, session_id: str) -> bool:
    cursor = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    conn.commit()
    return cursor.rowcount > 0
