"""Phase 6 security and reliability regression tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app import db
from app.main import app


def test_security_headers_present_on_responses() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["referrer-policy"] == "no-referrer"


def test_unhandled_exception_returns_sanitized_500() -> None:
    def boom() -> None:
        raise RuntimeError("sensitive_internal_path=/secret/db.sqlite")

    app.add_api_route("/_test_boom_p6", boom, methods=["GET"])
    try:
        client = TestClient(app, raise_server_exceptions=False)
        res = client.get("/_test_boom_p6")
        assert res.status_code == 500
        assert res.json() == {"detail": "Internal server error."}
        assert "sensitive_internal_path" not in res.text
    finally:
        app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != "/_test_boom_p6"]


def test_sqlite_pragmas_foreign_keys_and_busy_timeout(tmp_path: Path) -> None:
    conn = db.connect_db(tmp_path / "pragmas.db")
    try:
        fk = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        bt = conn.execute("PRAGMA busy_timeout;").fetchone()[0]
        assert fk == 1
        assert bt == 5000
    finally:
        conn.close()
