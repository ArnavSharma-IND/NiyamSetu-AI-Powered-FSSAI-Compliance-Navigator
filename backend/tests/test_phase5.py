"""Phase 5 tests: readiness summary, checklist persistence/reversal, action plan, and history."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.retrieval import seed_sources
from app.routes import get_conn


def _setup_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "p5_test.db"
    conn = db.connect_db(db_file)
    db.init_db(conn)
    seed_sources(conn)
    conn.close()

    def override_conn():
        c = db.connect_db(db_file)
        try:
            yield c
        finally:
            c.close()

    app.dependency_overrides[get_conn] = override_conn
    return TestClient(app)


def test_readiness_checklist_toggle_does_not_alter_facts_or_verdict(tmp_path: Path) -> None:
    client = _setup_client(tmp_path)
    try:
        sid = client.post("/sessions", json={"language": "en"}).json()["id"]
        other = client.post("/sessions", json={"language": "en"}).json()["id"]

        # Confirm facts for STATE licence (18 Form B requirements)
        client.patch(
            f"/sessions/{sid}/facts",
            json={
                "facts": [
                    {"key": "annual_turnover_inr", "value": 60_000_000, "status": "confirmed"},
                    {"key": "business_activity", "value": "general_manufacturing", "status": "confirmed"},
                    {"key": "daily_capacity_mt", "value": 1.0, "status": "confirmed"},
                ]
            },
        )
        ev1 = client.post(f"/sessions/{sid}/evaluate").json()
        assert ev1["pathway"] == "STATE"

        # Readiness summary
        summary = client.get(f"/sessions/{sid}/readiness").json()
        assert summary["readiness_status"] == "READY_FOR_PREPARATION"
        assert summary["pathway"] == "STATE"
        assert summary["business_activity"] == "general_manufacturing"
        assert any(s["source_id"] == "SRC-003" for s in summary["sources"])

        # Checklist retrieval & completion persistence
        cl0 = client.get(f"/sessions/{sid}/checklist").json()
        assert cl0["total_count"] == 18
        assert cl0["completed_count"] == 0

        cl1 = client.patch(f"/sessions/{sid}/checklist/FORM-B-08", json={"completed": True}).json()
        assert cl1["completed_count"] == 1
        assert any(i["requirement_id"] == "FORM-B-08" and i["completed"] for i in cl1["items"])

        # Session isolation: other session cannot mutate sid's checklist
        assert client.patch(f"/sessions/{other}/checklist/FORM-B-08", json={"completed": True}).status_code == 404
        assert client.patch(f"/sessions/{sid}/checklist/NONEXISTENT", json={"completed": True}).status_code == 404

        # Reverse completion
        cl2 = client.patch(f"/sessions/{sid}/checklist/FORM-B-08", json={"completed": False}).json()
        assert cl2["completed_count"] == 0

        # Facts and deterministic evaluation remain unchanged
        ev2 = client.post(f"/sessions/{sid}/evaluate").json()
        assert ev2["pathway"] == "STATE"
        assert ev2["matched_rule_ids"] == ev1["matched_rule_ids"]

        # Action plan prioritizes applicable (4) before conditional (5)
        plan = client.get(f"/sessions/{sid}/action-plan").json()
        assert plan
        priorities = [a["priority"] for a in plan]
        assert priorities == sorted(priorities)
        assert 4 in priorities and 5 in priorities

        # History is readable and records checklist_task_updated
        hist = client.get(f"/sessions/{sid}/history").json()
        events = [e["event"] for e in hist["events"]]
        assert "session_created" in events
        assert "evaluation_recorded" in events
        assert "checklist_task_updated" in events

        # Missing session returns 404
        assert client.get("/sessions/does-not-exist/readiness").status_code == 404
        assert client.get("/sessions/does-not-exist/history").status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_readiness_clarification_and_escalation_states(tmp_path: Path) -> None:
    client = _setup_client(tmp_path)
    try:
        # Clarification state (missing turnover)
        s1 = client.post("/sessions", json={"language": "en"}).json()["id"]
        client.post(f"/sessions/{s1}/evaluate")
        r1 = client.get(f"/sessions/{s1}/readiness").json()
        assert r1["readiness_status"] == "NEEDS_CLARIFICATION"
        assert r1["next_question"] is not None
        p1 = client.get(f"/sessions/{s1}/action-plan").json()
        assert p1[0]["priority"] == 1

        # Escalation state (UQ-003 dairy missing/high capacity)
        s2 = client.post("/sessions", json={"language": "en"}).json()["id"]
        client.patch(
            f"/sessions/{s2}/facts",
            json={
                "facts": [
                    {"key": "annual_turnover_inr", "value": 9_500_000, "status": "confirmed"},
                    {"key": "business_activity", "value": "dairy", "status": "confirmed"},
                    {"key": "daily_milk_litres", "value": 60_000, "status": "confirmed"},
                ]
            },
        )
        client.post(f"/sessions/{s2}/evaluate")
        r2 = client.get(f"/sessions/{s2}/readiness").json()
        assert r2["readiness_status"] == "ESCALATE"
        assert "UQ-003" in r2["unresolved_questions"]
        p2 = client.get(f"/sessions/{s2}/action-plan").json()
        assert p2[0]["priority"] == 3
    finally:
        app.dependency_overrides.clear()
