"""Phase 4.2 tests: atomic review rollback, durable provenance, and OCR language selection."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.ocr import select_ocr_language
from app.retrieval import seed_sources
from app.routes import get_conn


def _make_pdf_bytes(text: str) -> bytes:
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, text)
    c.save()
    return buf.getvalue()


def _setup_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, Path]:
    db_file = tmp_path / "p42_test.db"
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
    return TestClient(app), db_file


def test_review_extraction_atomic_rollback_on_failure(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "rollback.db"
    conn = db.connect_db(db_file)
    try:
        db.init_db(conn)
        # Idempotent re-init
        db.init_db(conn)
        db.create_session(conn, "s1", "en", "CONFIRM", "2026.04.01-v1")
        db.upsert_fact(conn, "s1", "annual_turnover_inr", 12_000_000, "ocr", "proposed")
        ext_id = db.record_extraction(
            conn, "s1", None, "annual_turnover_inr", 12_000_000, "ocr", "proposed", "1.2 crore", "high", None
        )

        # Simulate failure inside record_audit AFTER facts & extractions updates run
        def boom(*_args, **_kwargs):
            raise RuntimeError("simulated audit failure")

        monkeypatch.setattr(db, "record_audit", boom)
        with pytest.raises(RuntimeError, match="simulated audit failure"):
            db.review_extraction_atomic(
                conn=conn,
                session_id="s1",
                extraction_id=ext_id,
                fact_key="annual_turnover_inr",
                origin="ocr",
                action="confirm",
                final_value=12_000_000,
                existing_status="proposed",
                resolve_conflict=False,
                current_ext_status="proposed",
                current_ext_value=12_000_000,
            )

        # Both tables must have rolled back cleanly!
        fact = db.list_facts(conn, "s1")[0]
        ext = db.get_extraction(conn, "s1", ext_id)
        assert fact["status"] == "proposed"
        assert ext is not None and ext["review_status"] == "pending"
    finally:
        conn.close()


def test_durable_provenance_survives_document_deletion(tmp_path: Path, monkeypatch) -> None:
    client, _ = _setup_client(tmp_path, monkeypatch)
    try:
        sid = client.post("/sessions", json={"language": "en"}).json()["id"]
        doc1 = client.post(
            f"/sessions/{sid}/documents",
            files={"file": ("d1.pdf", _make_pdf_bytes("turnover 1.2 crore"), "application/pdf")},
        ).json()["id"]
        doc2 = client.post(
            f"/sessions/{sid}/documents",
            files={"file": ("d2.pdf", _make_pdf_bytes("turnover 3.5 crore"), "application/pdf")},
        ).json()["id"]

        p1 = client.post(f"/sessions/{sid}/documents/{doc1}/process").json()
        client.post(f"/sessions/{sid}/documents/{doc2}/process")
        t1_id = next(e["id"] for e in p1["extracted_facts"] if e["key"] == "annual_turnover_inr")

        # Confirm doc1's turnover explicitly
        assert (
            client.post(
                f"/sessions/{sid}/extractions/{t1_id}/review",
                json={"action": "confirm", "resolve_conflict": True},
            ).status_code
            == 200
        )

        # Delete doc1 -> confirmed fact survives; doc1 provenance marked historical_source_deleted; doc2 stays active
        assert client.delete(f"/sessions/{sid}/documents/{doc1}").status_code == 204
        facts = {f["key"]: f for f in client.get(f"/sessions/{sid}/facts").json()}
        assert facts["annual_turnover_inr"]["status"] == "confirmed"
        assert facts["annual_turnover_inr"]["value"] == 12_000_000

        prov = client.get(f"/sessions/{sid}/provenance").json()
        by_doc = {p["document_id"]: p for p in prov}
        assert by_doc[doc1]["provenance_status"] == "historical_source_deleted"
        assert by_doc[doc1]["invalidated_at"] is not None
        assert by_doc[doc1]["document_name"] == "d1.pdf"
        assert by_doc[doc2]["provenance_status"] == "active"
        assert by_doc[doc2]["invalidated_at"] is None
    finally:
        app.dependency_overrides.clear()


def test_select_ocr_language_never_assumes_uninstalled_packs() -> None:
    assert select_ocr_language({"languages": ["eng", "hin"]}) == "eng+hin"
    assert select_ocr_language({"languages": ["eng"]}) == "eng"
    assert select_ocr_language({"languages": ["hin"]}) == "hin"
    assert select_ocr_language({"languages": ["mar"]}) == "mar"
    assert select_ocr_language({"languages": ["osd"]}) is None
    assert select_ocr_language({"languages": ["osd", "mar"]}) == "mar"
    assert select_ocr_language({"languages": ["osd", "hin"]}) == "hin"
    assert select_ocr_language({"languages": ["osd", "eng"]}) == "eng"
    assert select_ocr_language({"languages": []}) is None
    assert select_ocr_language({}) is None
