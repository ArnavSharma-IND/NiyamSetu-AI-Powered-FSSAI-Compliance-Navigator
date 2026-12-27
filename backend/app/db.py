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
    conn = sqlite3.connect(str(path), timeout=5.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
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

        CREATE TABLE IF NOT EXISTS uploaded_documents (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            content_type TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            sha256 TEXT NOT NULL,
            storage_key TEXT NOT NULL,
            status TEXT NOT NULL,
            text_preview TEXT,
            error_message TEXT,
            created_at TEXT NOT NULL,
            UNIQUE(session_id, sha256),
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_uploaded_documents_session_id ON uploaded_documents(session_id);

        CREATE TABLE IF NOT EXISTS extractions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            document_id TEXT,
            fact_key TEXT NOT NULL,
            value_json TEXT NOT NULL,
            origin TEXT NOT NULL,
            status TEXT NOT NULL,
            review_status TEXT NOT NULL DEFAULT 'pending',
            evidence TEXT NOT NULL,
            confidence TEXT NOT NULL,
            ambiguity_note TEXT,
            extraction_method TEXT,
            page_number INTEGER,
            reviewed_at TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
            FOREIGN KEY (document_id) REFERENCES uploaded_documents(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_extractions_session_id ON extractions(session_id);

        CREATE TABLE IF NOT EXISTS fact_provenance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            fact_key TEXT NOT NULL,
            document_id TEXT,
            document_name TEXT,
            origin TEXT NOT NULL,
            value_json TEXT NOT NULL,
            evidence TEXT NOT NULL,
            extraction_method TEXT,
            page_number INTEGER,
            provenance_status TEXT NOT NULL DEFAULT 'active',
            recorded_at TEXT NOT NULL,
            invalidated_at TEXT,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_fact_provenance_session_id ON fact_provenance(session_id);

        CREATE TABLE IF NOT EXISTS checklist_tasks (
            session_id TEXT NOT NULL,
            requirement_id TEXT NOT NULL,
            completed INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (session_id, requirement_id),
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        """
    )
    # Safe idempotent migration for pre-4.1 SQLite files.
    existing_cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(extractions)").fetchall()
    }
    migrations = {
        "review_status": "TEXT NOT NULL DEFAULT 'pending'",
        "extraction_method": "TEXT",
        "page_number": "INTEGER",
        "reviewed_at": "TEXT",
    }
    for col, col_def in migrations.items():
        if col not in existing_cols:
            conn.execute(f"ALTER TABLE extractions ADD COLUMN {col} {col_def}")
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


def list_completed_checklist_tasks(conn: sqlite3.Connection, session_id: str) -> set[str]:
    rows = conn.execute(
        "SELECT requirement_id FROM checklist_tasks WHERE session_id = ? AND completed = 1",
        (session_id,),
    ).fetchall()
    return {str(row["requirement_id"]) for row in rows}


def set_checklist_task_completed(
    conn: sqlite3.Connection,
    session_id: str,
    requirement_id: str,
    completed: bool,
) -> None:
    """Persist user preparation-task completion without touching facts or evaluations."""
    now = utc_now_iso()
    with conn:
        conn.execute(
            """
            INSERT INTO checklist_tasks (session_id, requirement_id, completed, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(session_id, requirement_id) DO UPDATE SET
                completed = excluded.completed,
                updated_at = excluded.updated_at
            """,
            (session_id, requirement_id, 1 if completed else 0, now),
        )
        record_audit(
            conn,
            session_id,
            "checklist_task_updated",
            {"requirement_id": requirement_id, "completed": completed},
        )


def create_uploaded_document(
    conn: sqlite3.Connection,
    doc_id: str,
    session_id: str,
    filename: str,
    content_type: str,
    size_bytes: int,
    sha256: str,
    storage_key: str,
) -> dict[str, Any]:
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO uploaded_documents
            (id, session_id, filename, content_type, size_bytes, sha256, storage_key, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'uploaded', ?)
        """,
        (doc_id, session_id, filename, content_type, size_bytes, sha256, storage_key, now),
    )
    record_audit(
        conn,
        session_id,
        "document_uploaded",
        {"document_id": doc_id, "filename": filename, "size_bytes": size_bytes, "content_type": content_type},
    )
    conn.commit()
    return {
        "id": doc_id,
        "session_id": session_id,
        "filename": filename,
        "content_type": content_type,
        "size_bytes": size_bytes,
        "sha256": sha256,
        "storage_key": storage_key,
        "status": "uploaded",
        "text_preview": None,
        "error_message": None,
        "created_at": now,
    }


def get_uploaded_document_by_sha(
    conn: sqlite3.Connection,
    session_id: str,
    sha256: str,
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM uploaded_documents WHERE session_id = ? AND sha256 = ?",
        (session_id, sha256),
    ).fetchone()
    return dict(row) if row else None


def get_uploaded_document(
    conn: sqlite3.Connection,
    session_id: str,
    doc_id: str,
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM uploaded_documents WHERE session_id = ? AND id = ?",
        (session_id, doc_id),
    ).fetchone()
    return dict(row) if row else None


def list_uploaded_documents(conn: sqlite3.Connection, session_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM uploaded_documents WHERE session_id = ? ORDER BY created_at ASC",
        (session_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def update_uploaded_document(
    conn: sqlite3.Connection,
    session_id: str,
    doc_id: str,
    status: str,
    text_preview: str | None,
    error_message: str | None,
) -> dict[str, Any] | None:
    conn.execute(
        """
        UPDATE uploaded_documents
        SET status = ?, text_preview = ?, error_message = ?
        WHERE session_id = ? AND id = ?
        """,
        (status, text_preview, error_message, session_id, doc_id),
    )
    record_audit(
        conn,
        session_id,
        "document_processed",
        {"document_id": doc_id, "status": status},
    )
    conn.commit()
    return get_uploaded_document(conn, session_id, doc_id)


def delete_uploaded_document(conn: sqlite3.Connection, session_id: str, doc_id: str) -> str | None:
    row = get_uploaded_document(conn, session_id, doc_id)
    if not row:
        return None
    storage_key = str(row["storage_key"])
    conn.execute("DELETE FROM uploaded_documents WHERE session_id = ? AND id = ?", (session_id, doc_id))
    record_audit(conn, session_id, "document_deleted", {"document_id": doc_id})
    conn.commit()
    return storage_key


def delete_uploaded_document_and_reconcile(
    conn: sqlite3.Connection,
    session_id: str,
    doc_id: str,
) -> tuple[str | None, list[str]]:
    """Atomically delete an uploaded document and reconcile dependent facts.

    - Confirmed facts are NEVER silently deleted; audit records source removal.
    - Proposed/conflicting facts sourced exclusively from this document are removed.
    - Multi-source facts recalculate remaining non-rejected evidence without auto-confirming.
    """
    row = get_uploaded_document(conn, session_id, doc_id)
    if not row:
        return None, []

    storage_key = str(row["storage_key"])
    reconciled_keys: list[str] = []

    with conn:
        affected_rows = conn.execute(
            "SELECT DISTINCT fact_key FROM extractions WHERE session_id = ? AND document_id = ?",
            (session_id, doc_id),
        ).fetchall()
        affected_keys = [r["fact_key"] for r in affected_rows]

        conn.execute(
            "DELETE FROM uploaded_documents WHERE session_id = ? AND id = ?",
            (session_id, doc_id),
        )
        conn.execute(
            """
            UPDATE fact_provenance
            SET provenance_status = 'historical_source_deleted', invalidated_at = ?
            WHERE session_id = ? AND document_id = ? AND provenance_status = 'active'
            """,
            (utc_now_iso(), session_id, doc_id),
        )

        for key in affected_keys:
            existing_fact = conn.execute(
                "SELECT value_json, origin, status FROM facts WHERE session_id = ? AND key = ?",
                (session_id, key),
            ).fetchone()
            if existing_fact is None:
                continue

            if existing_fact["status"] == "confirmed":
                record_audit(
                    conn,
                    session_id,
                    "fact_provenance_updated",
                    {"key": key, "removed_document_id": doc_id, "preserved_status": "confirmed"},
                )
                reconciled_keys.append(key)
                continue

            remaining = conn.execute(
                """
                SELECT value_json, origin
                FROM extractions
                WHERE session_id = ? AND fact_key = ? AND review_status != 'rejected'
                ORDER BY id ASC
                """,
                (session_id, key),
            ).fetchall()

            non_null_remaining = [
                (r["value_json"], r["origin"])
                for r in remaining
                if json.loads(r["value_json"]) is not None
            ]
            if not non_null_remaining:
                conn.execute(
                    "DELETE FROM facts WHERE session_id = ? AND key = ?",
                    (session_id, key),
                )
                record_audit(
                    conn,
                    session_id,
                    "fact_removed_with_document",
                    {"key": key, "removed_document_id": doc_id},
                )
            else:
                distinct_vals = {v for v, _ in non_null_remaining}
                if len(distinct_vals) == 1:
                    next_val_json, next_origin = non_null_remaining[-1]
                    # Never auto-confirm; keep proposed.
                    conn.execute(
                        """
                        UPDATE facts
                        SET value_json = ?, origin = ?, status = 'proposed', updated_at = ?
                        WHERE session_id = ? AND key = ?
                        """,
                        (next_val_json, next_origin, utc_now_iso(), session_id, key),
                    )
                    record_audit(
                        conn,
                        session_id,
                        "fact_reconciled",
                        {"key": key, "removed_document_id": doc_id, "new_status": "proposed"},
                    )
                else:
                    conn.execute(
                        "UPDATE facts SET status = 'conflicting', updated_at = ? WHERE session_id = ? AND key = ?",
                        (utc_now_iso(), session_id, key),
                    )
                    record_audit(
                        conn,
                        session_id,
                        "fact_reconciled",
                        {"key": key, "removed_document_id": doc_id, "new_status": "conflicting"},
                    )
            reconciled_keys.append(key)

        record_audit(
            conn,
            session_id,
            "document_deleted",
            {"document_id": doc_id, "reconciled_keys": reconciled_keys},
        )

    return storage_key, reconciled_keys


def record_extraction(
    conn: sqlite3.Connection,
    session_id: str,
    document_id: str | None,
    fact_key: str,
    value: Any,
    origin: str,
    status: str,
    evidence: str,
    confidence: str,
    ambiguity_note: str | None,
    extraction_method: str | None = None,
    page_number: int | None = None,
    document_name: str | None = None,
) -> int:
    now = utc_now_iso()
    with conn:
        cursor = conn.execute(
            """
            INSERT INTO extractions
                (session_id, document_id, fact_key, value_json, origin, status, review_status,
                 evidence, confidence, ambiguity_note, extraction_method, page_number, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                document_id,
                fact_key,
                json.dumps(value),
                origin,
                status,
                evidence,
                confidence,
                ambiguity_note,
                extraction_method,
                page_number,
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO fact_provenance
                (session_id, fact_key, document_id, document_name, origin, value_json,
                 evidence, extraction_method, page_number, provenance_status, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)
            """,
            (
                session_id,
                fact_key,
                document_id,
                document_name,
                origin,
                json.dumps(value),
                evidence,
                extraction_method,
                page_number,
                now,
            ),
        )
    return int(cursor.lastrowid)


def list_fact_provenance(conn: sqlite3.Connection, session_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, session_id, fact_key, document_id, document_name, origin, value_json,
               evidence, extraction_method, page_number, provenance_status, recorded_at, invalidated_at
        FROM fact_provenance
        WHERE session_id = ?
        ORDER BY id ASC
        """,
        (session_id,),
    ).fetchall()
    return [
        {
            "id": row["id"],
            "fact_key": row["fact_key"],
            "document_id": row["document_id"],
            "document_name": row["document_name"],
            "origin": row["origin"],
            "value": json.loads(row["value_json"]),
            "evidence": row["evidence"],
            "extraction_method": row["extraction_method"],
            "page_number": row["page_number"],
            "provenance_status": row["provenance_status"],
            "recorded_at": row["recorded_at"],
            "invalidated_at": row["invalidated_at"],
        }
        for row in rows
    ]


def review_extraction_atomic(
    conn: sqlite3.Connection,
    session_id: str,
    extraction_id: int,
    fact_key: str,
    origin: str,
    action: str,
    final_value: Any,
    existing_status: str | None,
    resolve_conflict: bool,
    current_ext_status: str,
    current_ext_value: Any,
) -> dict[str, Any]:
    """Atomically apply fact update, extraction review update, and audit event in ONE transaction."""
    now = utc_now_iso()
    value_json = json.dumps(final_value)
    with conn:
        if action == "confirm":
            conn.execute(
                """
                INSERT INTO facts (session_id, key, value_json, origin, status, updated_at)
                VALUES (?, ?, ?, ?, 'confirmed', ?)
                ON CONFLICT(session_id, key) DO UPDATE SET
                    value_json = excluded.value_json,
                    origin = excluded.origin,
                    status = 'confirmed',
                    updated_at = excluded.updated_at
                """,
                (session_id, fact_key, value_json, origin, now),
            )
            conn.execute(
                """
                UPDATE extractions
                SET review_status = 'confirmed', status = 'confirmed', value_json = ?, reviewed_at = ?
                WHERE session_id = ? AND id = ?
                """,
                (value_json, now, session_id, extraction_id),
            )
            record_audit(
                conn,
                session_id,
                "extraction_confirmed",
                {
                    "extraction_id": extraction_id,
                    "key": fact_key,
                    "value": final_value,
                    "resolve_conflict": resolve_conflict,
                },
            )
        elif action == "reject":
            conn.execute(
                """
                UPDATE extractions
                SET review_status = 'rejected', status = ?, value_json = ?, reviewed_at = ?
                WHERE session_id = ? AND id = ?
                """,
                (current_ext_status, json.dumps(current_ext_value), now, session_id, extraction_id),
            )
            if existing_status is not None and existing_status != "confirmed":
                other_active = conn.execute(
                    """
                    SELECT id FROM extractions
                    WHERE session_id = ? AND fact_key = ? AND id != ? AND review_status != 'rejected'
                    """,
                    (session_id, fact_key, extraction_id),
                ).fetchall()
                if not other_active:
                    conn.execute("DELETE FROM facts WHERE session_id = ? AND key = ?", (session_id, fact_key))
            record_audit(
                conn,
                session_id,
                "extraction_rejected",
                {"extraction_id": extraction_id, "key": fact_key},
            )
        else:  # leave_unresolved
            conn.execute(
                """
                UPDATE extractions
                SET review_status = 'unresolved', status = 'proposed', value_json = ?, reviewed_at = ?
                WHERE session_id = ? AND id = ?
                """,
                (json.dumps(current_ext_value), now, session_id, extraction_id),
            )
            record_audit(
                conn,
                session_id,
                "extraction_left_unresolved",
                {"extraction_id": extraction_id, "key": fact_key},
            )

    updated = get_extraction(conn, session_id, extraction_id)
    assert updated is not None
    return updated


def get_extraction(
    conn: sqlite3.Connection,
    session_id: str,
    extraction_id: int,
) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT e.*, d.filename AS document_name
        FROM extractions e
        LEFT JOIN uploaded_documents d ON d.id = e.document_id
        WHERE e.session_id = ? AND e.id = ?
        """,
        (session_id, extraction_id),
    ).fetchone()
    if not row:
        return None
    return _row_to_extraction(row)


def update_extraction_review(
    conn: sqlite3.Connection,
    session_id: str,
    extraction_id: int,
    review_status: str,
    status: str,
    value: Any,
) -> dict[str, Any] | None:
    now = utc_now_iso()
    conn.execute(
        """
        UPDATE extractions
        SET review_status = ?, status = ?, value_json = ?, reviewed_at = ?
        WHERE session_id = ? AND id = ?
        """,
        (review_status, status, json.dumps(value), now, session_id, extraction_id),
    )
    conn.commit()
    return get_extraction(conn, session_id, extraction_id)


def _row_to_extraction(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "key": row["fact_key"],
        "value": json.loads(row["value_json"]),
        "origin": row["origin"],
        "status": row["status"],
        "review_status": row["review_status"],
        "evidence": row["evidence"],
        "confidence": row["confidence"],
        "ambiguity_note": row["ambiguity_note"],
        "extraction_method": row["extraction_method"],
        "page_number": row["page_number"],
        "document_id": row["document_id"],
        "document_name": row["document_name"],
        "created_at": row["created_at"],
    }


def list_extractions(conn: sqlite3.Connection, session_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT e.*, d.filename AS document_name
        FROM extractions e
        LEFT JOIN uploaded_documents d ON d.id = e.document_id
        WHERE e.session_id = ?
        ORDER BY e.id ASC
        """,
        (session_id,),
    ).fetchall()
    return [_row_to_extraction(row) for row in rows]
