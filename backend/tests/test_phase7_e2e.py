"""Phase 7 end-to-end integration tests covering Journeys A through E against real FastAPI + SQLite."""

from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.retrieval import seed_sources
from app.routes import get_conn


def _make_pdf_bytes(text: str) -> bytes:
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, text)
    c.save()
    return buf.getvalue()


def _setup_client(tmp_path: Path, monkeypatch) -> TestClient:
    db_file = tmp_path / "p7_e2e.db"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))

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


def test_journey_a_standard_business_readiness(tmp_path: Path, monkeypatch) -> None:
    """Journey A: create -> text -> confirm -> evaluate -> summary -> plan -> checklist -> history."""
    client = _setup_client(tmp_path, monkeypatch)
    try:
        sid = client.post("/sessions", json={"language": "en"}).json()["id"]
        t = client.post(
            f"/sessions/{sid}/text",
            json={"text": "We manufacture packaged snacks with turnover 8 crore and capacity 1.2 MT/day."},
        )
        assert t.status_code == 200
        assert all(f["status"] == "proposed" for f in t.json()["proposed_facts"])

        client.patch(
            f"/sessions/{sid}/facts",
            json={
                "facts": [
                    {"key": "annual_turnover_inr", "value": 80_000_000, "status": "confirmed"},
                    {"key": "business_activity", "value": "general_manufacturing", "status": "confirmed"},
                    {"key": "daily_capacity_mt", "value": 1.2, "status": "confirmed"},
                ]
            },
        )
        ev = client.post(f"/sessions/{sid}/evaluate").json()
        assert ev["pathway"] == "STATE"
        assert "SRC-003" in ev["source_ids"]
        assert "SRC-001" in ev["source_ids"]

        summary = client.get(f"/sessions/{sid}/readiness").json()
        assert summary["readiness_status"] == "READY_FOR_PREPARATION"
        assert summary["pathway"] == "STATE"

        plan = client.get(f"/sessions/{sid}/action-plan").json()
        assert plan and [a["priority"] for a in plan] == sorted(a["priority"] for a in plan)

        cl = client.patch(f"/sessions/{sid}/checklist/FORM-B-08", json={"completed": True}).json()
        assert cl["completed_count"] == 1
        assert client.get(f"/sessions/{sid}/checklist").json()["completed_count"] == 1

        # Checklist completion does not alter deterministic verdict
        ev2 = client.post(f"/sessions/{sid}/evaluate").json()
        assert ev2["pathway"] == "STATE"

        events = [e["event"] for e in client.get(f"/sessions/{sid}/history").json()["events"]]
        for expected in ("session_created", "fact_confirmed", "evaluation_recorded", "checklist_task_updated"):
            assert expected in events
    finally:
        app.dependency_overrides.clear()


def test_journey_b_missing_information_and_clarification(tmp_path: Path, monkeypatch) -> None:
    """Journey B: incomplete info -> NEEDS_CLARIFICATION -> add & confirm -> re-evaluate with diff."""
    client = _setup_client(tmp_path, monkeypatch)
    try:
        sid = client.post("/sessions", json={"language": "en"}).json()["id"]
        client.patch(
            f"/sessions/{sid}/facts",
            json={"facts": [{"key": "business_activity", "value": "dairy", "status": "confirmed"}]},
        )
        ev1 = client.post(f"/sessions/{sid}/evaluate").json()
        assert ev1["pathway"] == "NEEDS_CLARIFICATION"
        assert ev1["next_question"] is not None

        # Provide turnover only -> still NEEDS_CLARIFICATION for missing dairy capacities (UQ-003)
        client.patch(
            f"/sessions/{sid}/facts",
            json={"facts": [{"key": "annual_turnover_inr", "value": 9_500_000, "status": "confirmed"}]},
        )
        ev2 = client.post(f"/sessions/{sid}/evaluate").json()
        assert ev2["pathway"] == "NEEDS_CLARIFICATION"
        assert "UQ-003" in ev2["unresolved_questions"]

        # Confirm explicit dairy capacities -> REGISTRATION with diff from NEEDS_CLARIFICATION
        client.patch(
            f"/sessions/{sid}/facts",
            json={
                "facts": [
                    {"key": "daily_milk_litres", "value": 200, "status": "confirmed"},
                    {"key": "annual_milk_solids_mt", "value": 10, "status": "confirmed"},
                ]
            },
        )
        ev3 = client.post(f"/sessions/{sid}/evaluate").json()
        assert ev3["pathway"] == "REGISTRATION"
        assert ev3["diff"]["previous_pathway"] == "NEEDS_CLARIFICATION"
        assert ev3["diff"]["changed"] is True
    finally:
        app.dependency_overrides.clear()


def test_journey_c_regulatory_ambiguity_uq003(tmp_path: Path, monkeypatch) -> None:
    """Journey C: UQ-003 high capacity with low turnover escalates citing both SRC-001 & SRC-003."""
    client = _setup_client(tmp_path, monkeypatch)
    try:
        sid = client.post("/sessions", json={"language": "en"}).json()["id"]
        client.patch(
            f"/sessions/{sid}/facts",
            json={
                "facts": [
                    {"key": "business_activity", "value": "general_manufacturing", "status": "confirmed"},
                    {"key": "annual_turnover_inr", "value": 12_000_000, "status": "confirmed"},
                    {"key": "daily_capacity_mt", "value": 2.5, "status": "confirmed"},
                ]
            },
        )
        ev = client.post(f"/sessions/{sid}/evaluate").json()
        assert ev["pathway"] == "ESCALATE"
        assert ev["verdict_decided"] is False
        assert "UQ-003" in ev["unresolved_questions"]
        assert "SRC-001" in ev["source_ids"]
        assert "SRC-003" in ev["source_ids"]
        assert "approval" in ev["guidance_disclaimer"].lower()
    finally:
        app.dependency_overrides.clear()


def test_journey_d_document_processing_and_provenance(tmp_path: Path, monkeypatch) -> None:
    """Journey D: upload -> process -> review -> conflict -> delete -> durable provenance & isolation."""
    client = _setup_client(tmp_path, monkeypatch)
    try:
        s1 = client.post("/sessions", json={"language": "en"}).json()["id"]
        s2 = client.post("/sessions", json={"language": "en"}).json()["id"]

        d1 = client.post(
            f"/sessions/{s1}/documents",
            files={"file": ("e2e1.pdf", _make_pdf_bytes("Packaged snacks turnover 1.2 crore"), "application/pdf")},
        ).json()["id"]
        p1 = client.post(f"/sessions/{s1}/documents/{d1}/process").json()
        t1_id = next(e["id"] for e in p1["extracted_facts"] if e["key"] == "annual_turnover_inr")

        # Session isolation
        assert client.get(f"/sessions/{s2}/documents").json() == []
        assert client.get(f"/sessions/{s2}/provenance").json() == []

        # Confirm turnover from d1, then delete d1 -> confirmed fact survives & provenance is historical
        assert client.post(f"/sessions/{s1}/extractions/{t1_id}/review", json={"action": "confirm"}).status_code == 200
        assert client.delete(f"/sessions/{s1}/documents/{d1}").status_code == 204

        facts = {f["key"]: f for f in client.get(f"/sessions/{s1}/facts").json()}
        assert facts["annual_turnover_inr"]["status"] == "confirmed"
        prov = client.get(f"/sessions/{s1}/provenance").json()
        assert any(p["document_id"] == d1 and p["provenance_status"] == "historical_source_deleted" for p in prov)
    finally:
        app.dependency_overrides.clear()


def test_journey_e_failure_recovery_and_isolation(tmp_path: Path, monkeypatch) -> None:
    """Journey E: invalid input / bad uploads / missing session never corrupt valid session state."""
    client = _setup_client(tmp_path, monkeypatch)
    try:
        sid = client.post("/sessions", json={"language": "en"}).json()["id"]
        client.patch(
            f"/sessions/{sid}/facts",
            json={"facts": [{"key": "annual_turnover_inr", "value": 10_000_000, "status": "confirmed"}]},
        )

        # Invalid mutations must fail cleanly without corrupting confirmed turnover
        assert client.post(f"/sessions/{sid}/text", json={"text": ""}).status_code == 422
        assert (
            client.patch(
                f"/sessions/{sid}/facts",
                json={"facts": [{"key": "annual_turnover_inr", "value": -1}]},
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"/sessions/{sid}/documents",
                files={"file": ("bad.txt", b"hello", "text/plain")},
            ).status_code
            == 415
        )
        assert client.delete("/sessions/nonexistent").status_code == 404

        facts = {f["key"]: f for f in client.get(f"/sessions/{sid}/facts").json()}
        assert facts["annual_turnover_inr"]["value"] == 10_000_000
        assert facts["annual_turnover_inr"]["status"] == "confirmed"
    finally:
        app.dependency_overrides.clear()
