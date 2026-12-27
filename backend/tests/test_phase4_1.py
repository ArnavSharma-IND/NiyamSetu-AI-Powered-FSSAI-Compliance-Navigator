"""Phase 4.1 tests: individual extraction review, delete reconciliation, and scanned-PDF OCR fallback."""

from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.ocr import get_tesseract_capabilities
from app.retrieval import seed_sources
from app.routes import get_conn


def _make_pdf_bytes(text: str) -> bytes:
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    if text:
        c.drawString(72, 720, text)
    else:
        c.showPage()
    c.save()
    return buf.getvalue()


def _setup_client(tmp_path: Path, monkeypatch) -> TestClient:
    db_file = tmp_path / "p41_test.db"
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


def test_individual_candidate_review_lifecycle_and_isolation(tmp_path: Path, monkeypatch) -> None:
    client = _setup_client(tmp_path, monkeypatch)
    try:
        s1 = client.post("/sessions", json={"language": "en"}).json()["id"]
        s2 = client.post("/sessions", json={"language": "en"}).json()["id"]

        pdf = _make_pdf_bytes("Packaged snacks turnover 1.2 crore capacity 0.5 MT/day")
        doc_id = client.post(
            f"/sessions/{s1}/documents",
            files={"file": ("doc.pdf", pdf, "application/pdf")},
        ).json()["id"]
        proc = client.post(f"/sessions/{s1}/documents/{doc_id}/process").json()
        exts = {e["key"]: e for e in proc["extracted_facts"]}
        t_id = exts["annual_turnover_inr"]["id"]
        c_id = exts["daily_capacity_mt"]["id"]
        a_id = exts["business_activity"]["id"]

        # Invalid ID and cross-session access rejected with 404
        assert client.post(f"/sessions/{s1}/extractions/999999/review", json={"action": "confirm"}).status_code == 404
        assert client.post(f"/sessions/{s2}/extractions/{t_id}/review", json={"action": "confirm"}).status_code == 404

        # Leave activity unresolved -> stays non-confirmed
        u_res = client.post(
            f"/sessions/{s1}/extractions/{a_id}/review",
            json={"action": "leave_unresolved"},
        )
        assert u_res.status_code == 200
        assert u_res.json()["extraction"]["review_status"] == "unresolved"

        # Reject capacity -> removes proposed capacity only, leaves turnover intact
        r_res = client.post(
            f"/sessions/{s1}/extractions/{c_id}/review",
            json={"action": "reject"},
        )
        assert r_res.status_code == 200
        assert r_res.json()["extraction"]["review_status"] == "rejected"
        keys_after_reject = {f["key"] for f in r_res.json()["updated_facts"]}
        assert "daily_capacity_mt" not in keys_after_reject
        assert "annual_turnover_inr" in keys_after_reject

        # Edit and confirm turnover individually
        c_res = client.post(
            f"/sessions/{s1}/extractions/{t_id}/review",
            json={"action": "confirm", "value": 15_000_000},
        )
        assert c_res.status_code == 200
        t_fact = next(f for f in c_res.json()["updated_facts"] if f["key"] == "annual_turnover_inr")
        assert t_fact["value"] == 15_000_000
        assert t_fact["status"] == "confirmed"

        # Evaluating uses confirmed turnover (1.5 Cr -> REGISTRATION)
        ev = client.post(f"/sessions/{s1}/evaluate").json()
        assert ev["pathway"] == "REGISTRATION"
    finally:
        app.dependency_overrides.clear()


def test_conflict_requires_explicit_resolution_and_doc_delete_reconciles(tmp_path: Path, monkeypatch) -> None:
    client = _setup_client(tmp_path, monkeypatch)
    try:
        sid = client.post("/sessions", json={"language": "en"}).json()["id"]

        # Doc 1 proposes turnover 1.2 Cr & capacity 0.5 MT/day
        doc1 = client.post(
            f"/sessions/{sid}/documents",
            files={"file": ("d1.pdf", _make_pdf_bytes("turnover 1.2 crore capacity 0.5 MT/day"), "application/pdf")},
        ).json()["id"]
        proc1 = client.post(f"/sessions/{sid}/documents/{doc1}/process").json()
        t1_id = next(e["id"] for e in proc1["extracted_facts"] if e["key"] == "annual_turnover_inr")

        # Doc 2 proposes conflicting turnover 3.5 Cr
        doc2 = client.post(
            f"/sessions/{sid}/documents",
            files={"file": ("d2.pdf", _make_pdf_bytes("turnover 3.5 crore"), "application/pdf")},
        ).json()["id"]
        proc2 = client.post(f"/sessions/{sid}/documents/{doc2}/process").json()
        t2_id = next(e["id"] for e in proc2["extracted_facts"] if e["key"] == "annual_turnover_inr")

        # Confirming without resolve_conflict returns 409
        blocked = client.post(
            f"/sessions/{sid}/extractions/{t2_id}/review",
            json={"action": "confirm"},
        )
        assert blocked.status_code == 409

        # Deleting doc2 removes one side of conflict -> doc1 remains PROPOSED (never auto-confirmed!)
        assert client.delete(f"/sessions/{sid}/documents/{doc2}").status_code == 204
        facts_after_del = {f["key"]: f for f in client.get(f"/sessions/{sid}/facts").json()}
        assert facts_after_del["annual_turnover_inr"]["status"] == "proposed"
        assert facts_after_del["annual_turnover_inr"]["value"] == 12_000_000

        # Confirm turnover from doc1 -> now deleting doc1 preserves CONFIRMED turnover, removes proposed capacity
        client.post(f"/sessions/{sid}/extractions/{t1_id}/review", json={"action": "confirm"})
        assert client.delete(f"/sessions/{sid}/documents/{doc1}").status_code == 204
        final_facts = {f["key"]: f for f in client.get(f"/sessions/{sid}/facts").json()}
        assert "daily_capacity_mt" not in final_facts
        assert final_facts["annual_turnover_inr"]["status"] == "confirmed"
        assert final_facts["annual_turnover_inr"]["value"] == 12_000_000
    finally:
        app.dependency_overrides.clear()


def test_scanned_pdf_and_tesseract_capability_detection(tmp_path: Path, monkeypatch) -> None:
    client = _setup_client(tmp_path, monkeypatch)
    try:
        caps = get_tesseract_capabilities()
        assert "tesseract_available" in caps
        assert "languages" in caps

        sid = client.post("/sessions", json={"language": "en"}).json()["id"]
        blank_pdf = _make_pdf_bytes("")
        doc_id = client.post(
            f"/sessions/{sid}/documents",
            files={"file": ("scanned.pdf", blank_pdf, "application/pdf")},
        ).json()["id"]
        proc = client.post(f"/sessions/{sid}/documents/{doc_id}/process").json()
        assert proc["document"]["status"] in {"ocr_unavailable", "empty"}
    finally:
        app.dependency_overrides.clear()
