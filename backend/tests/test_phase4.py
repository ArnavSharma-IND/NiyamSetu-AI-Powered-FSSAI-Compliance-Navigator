"""Phase 4 tests: structured extraction, document upload, PDF/OCR adapter, and confirmation gate."""

from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient

from app import db
from app.extract import extract_candidate_facts
from app.main import app
from app.models import FactOrigin, FactStatus
from app.retrieval import seed_sources
from app.routes import get_conn


def _make_pdf_bytes(text: str) -> bytes:
    """Create a real minimal PDF containing embedded text using reportlab."""
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, text)
    c.save()
    return buf.getvalue()


def _make_png_bytes() -> bytes:
    """Create a valid minimal 16x16 PNG image using Pillow."""
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (16, 16), color=(240, 162, 76)).save(buf, format="PNG")
    return buf.getvalue()


def _setup_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, Path]:
    db_file = tmp_path / "p4_test.db"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("MAX_UPLOAD_BYTES", str(1024 * 1024))  # 1 MB for fast oversize test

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
    return TestClient(app), upload_dir


def test_extract_ambiguous_ranged_turnover_does_not_guess() -> None:
    facts = extract_candidate_facts("Our snack unit turnover is between 1 and 2 crore.", origin=FactOrigin.SPEECH)
    turnover = next(f for f in facts if f.key == "annual_turnover_inr")
    assert turnover.value is None
    assert turnover.status == FactStatus.PROPOSED
    assert turnover.ambiguity_note is not None
    assert turnover.evidence


def test_pdf_upload_process_conflict_isolation_and_delete(tmp_path: Path, monkeypatch) -> None:
    client, upload_dir = _setup_client(tmp_path, monkeypatch)
    try:
        s1 = client.post("/sessions", json={"language": "en"}).json()["id"]
        s2 = client.post("/sessions", json={"language": "en"}).json()["id"]

        # Valid PDF upload with embedded text
        pdf1 = _make_pdf_bytes("Packaged snacks manufacturing turnover 1.2 crore capacity 0.5 MT/day")
        up1 = client.post(
            f"/sessions/{s1}/documents",
            files={"file": ("../evil/turnover_doc.pdf", pdf1, "application/pdf")},
        )
        assert up1.status_code == 201
        doc1 = up1.json()
        assert doc1["filename"] == "turnover_doc.pdf"
        assert "storage_key" not in doc1
        assert str(upload_dir) not in str(doc1)

        # Duplicate SHA-256 rejected
        dup = client.post(
            f"/sessions/{s1}/documents",
            files={"file": ("copy.pdf", pdf1, "application/pdf")},
        )
        assert dup.status_code == 409

        # Session isolation: s2 cannot see or process s1's document
        assert client.get(f"/sessions/{s2}/documents").json() == []
        assert client.post(f"/sessions/{s2}/documents/{doc1['id']}/process").status_code == 404

        # Process PDF -> proposed facts ONLY (never auto-confirmed)
        proc1 = client.post(f"/sessions/{s1}/documents/{doc1['id']}/process")
        assert proc1.status_code == 200
        body1 = proc1.json()
        assert body1["document"]["status"] == "processed"
        assert any(f["key"] == "annual_turnover_inr" and f["value"] == 12_000_000 for f in body1["extracted_facts"])
        assert all(f["status"] == "proposed" for f in body1["extracted_facts"])

        # Evaluate before confirming -> NEEDS_CLARIFICATION (confirmation gate holds!)
        eval0 = client.post(f"/sessions/{s1}/evaluate")
        assert eval0.json()["pathway"] == "NEEDS_CLARIFICATION"

        # Upload second conflicting PDF -> turnover marked 'conflicting'
        pdf2 = _make_pdf_bytes("Revised statement turnover 3.5 crore")
        doc2_id = client.post(
            f"/sessions/{s1}/documents",
            files={"file": ("revised.pdf", pdf2, "application/pdf")},
        ).json()["id"]
        proc2 = client.post(f"/sessions/{s1}/documents/{doc2_id}/process")
        assert proc2.status_code == 200
        t_fact = next(f for f in proc2.json()["extracted_facts"] if f["key"] == "annual_turnover_inr")
        assert t_fact["status"] == "conflicting"

        # Extractions endpoint returns evidence from both documents
        extractions = client.get(f"/sessions/{s1}/extractions").json()
        assert len(extractions) >= 2

        # Delete document removes record & file
        assert client.delete(f"/sessions/{s1}/documents/{doc1['id']}").status_code == 204
        assert len(client.get(f"/sessions/{s1}/documents").json()) == 1
    finally:
        app.dependency_overrides.clear()


def test_confirmed_fact_not_silently_overwritten_by_document(tmp_path: Path, monkeypatch) -> None:
    client, _ = _setup_client(tmp_path, monkeypatch)
    try:
        sid = client.post("/sessions", json={"language": "en"}).json()["id"]
        client.patch(
            f"/sessions/{sid}/facts",
            json={"facts": [{"key": "annual_turnover_inr", "value": 10_000_000, "status": "confirmed"}]},
        )
        pdf = _make_pdf_bytes("Turnover statement: 4 crore")
        doc_id = client.post(
            f"/sessions/{sid}/documents",
            files={"file": ("statement.pdf", pdf, "application/pdf")},
        ).json()["id"]
        proc = client.post(f"/sessions/{sid}/documents/{doc_id}/process").json()
        t_fact = next(f for f in proc["extracted_facts"] if f["key"] == "annual_turnover_inr")
        assert t_fact["status"] == "conflicting"

        # Evaluate must halt with NEEDS_CLARIFICATION because conflict exists
        ev = client.post(f"/sessions/{sid}/evaluate").json()
        assert ev["pathway"] == "NEEDS_CLARIFICATION"
    finally:
        app.dependency_overrides.clear()


def test_upload_validation_and_corrupt_and_image_ocr_status(tmp_path: Path, monkeypatch) -> None:
    client, _ = _setup_client(tmp_path, monkeypatch)
    try:
        sid = client.post("/sessions", json={"language": "en"}).json()["id"]

        # Invalid session
        assert (
            client.post(
                "/sessions/missing-id/documents",
                files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")},
            ).status_code
            == 404
        )
        # Unsupported MIME
        assert (
            client.post(
                f"/sessions/{sid}/documents",
                files={"file": ("a.txt", b"hello", "text/plain")},
            ).status_code
            == 415
        )
        # Empty file
        assert (
            client.post(
                f"/sessions/{sid}/documents",
                files={"file": ("empty.pdf", b"", "application/pdf")},
            ).status_code
            == 400
        )
        # Spoofed magic bytes
        assert (
            client.post(
                f"/sessions/{sid}/documents",
                files={"file": ("fake.pdf", b"not really a pdf", "application/pdf")},
            ).status_code
            == 415
        )
        # Oversized file (> 1 MB configured for test)
        big = b"%PDF-1.4" + b"x" * (1024 * 1024 + 10)
        assert (
            client.post(
                f"/sessions/{sid}/documents",
                files={"file": ("big.pdf", big, "application/pdf")},
            ).status_code
            == 413
        )
        # Corrupted PDF
        bad_pdf_id = client.post(
            f"/sessions/{sid}/documents",
            files={"file": ("corrupt.pdf", b"%PDF-1.4 garbage bytes", "application/pdf")},
        ).json()["id"]
        bad_proc = client.post(f"/sessions/{sid}/documents/{bad_pdf_id}/process").json()
        assert bad_proc["document"]["status"] == "failed"

        # Valid PNG image -> honest ocr_unavailable (since Tesseract is not installed here)
        png_bytes = _make_png_bytes()
        png_id = client.post(
            f"/sessions/{sid}/documents",
            files={"file": ("photo.png", png_bytes, "image/png")},
        ).json()["id"]
        png_proc = client.post(f"/sessions/{sid}/documents/{png_id}/process").json()
        assert png_proc["document"]["status"] in {"ocr_unavailable", "empty"}
    finally:
        app.dependency_overrides.clear()
