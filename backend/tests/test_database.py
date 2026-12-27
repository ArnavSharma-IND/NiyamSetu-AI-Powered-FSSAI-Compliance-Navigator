"""Tests for SQLite schema, persistence, audit history, and cascade deletion."""

from pathlib import Path

from app import db


def test_db_persistence_audit_and_cascade_delete(tmp_path: Path) -> None:
    conn = db.connect_db(tmp_path / "test.db")
    try:
        db.init_db(conn)
        created = db.create_session(conn, "sess-1", "en", "COLLECT", "2026.04.01-v1")
        assert created["id"] == "sess-1"

        db.upsert_fact(conn, "sess-1", "annual_turnover_inr", 10_000_000, "typed", "proposed")
        db.upsert_fact(conn, "sess-1", "annual_turnover_inr", 20_000_000, "typed", "confirmed")

        facts = db.list_facts(conn, "sess-1")
        assert len(facts) == 1
        assert facts[0]["value"] == 20_000_000
        assert facts[0]["status"] == "confirmed"

        db.record_evaluation(
            conn,
            "sess-1",
            "STATE",
            {"matched_rule_ids": ["RULE-002"], "source_ids": ["SRC-003"]},
            "2026.04.01-v1",
        )
        latest = db.get_latest_evaluation(conn, "sess-1")
        assert latest is not None
        assert latest["pathway"] == "STATE"
        assert latest["rule_version"] == "2026.04.01-v1"

        events = [e["event"] for e in db.list_audit_events(conn, "sess-1")]
        assert events == ["session_created", "fact_updated", "fact_confirmed", "evaluation_recorded"]

        assert db.delete_session(conn, "sess-1") is True
        assert db.get_session(conn, "sess-1") is None
        assert db.list_facts(conn, "sess-1") == []
        assert db.list_audit_events(conn, "sess-1") == []
        assert db.get_latest_evaluation(conn, "sess-1") is None
    finally:
        conn.close()
