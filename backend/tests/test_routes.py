"""End-to-end API tests for Phase 2 session, fact confirmation, evaluation, and deletion."""

from pathlib import Path

from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.retrieval import seed_sources
from app.routes import get_conn


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "api_test.db"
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


def test_full_typed_lifecycle_with_diff_and_delete(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    try:
        # 1. Start session
        s_res = client.post("/sessions", json={"language": "en"})
        assert s_res.status_code == 201
        session_id = s_res.json()["id"]
        assert s_res.json()["state"] == "COLLECT"

        # 2. Submit text -> facts are PROPOSED only
        t_res = client.post(
            f"/sessions/{session_id}/text",
            json={"text": "I manufacture packaged snacks with turnover 1.2 crore."},
        )
        assert t_res.status_code == 200
        assert t_res.json()["state"] == "CONFIRM"
        assert all(f["status"] == "proposed" for f in t_res.json()["proposed_facts"])

        # 3. Evaluate BEFORE confirming -> NEEDS_CLARIFICATION (no verdict)
        e0 = client.post(f"/sessions/{session_id}/evaluate")
        assert e0.status_code == 200
        assert e0.json()["pathway"] == "NEEDS_CLARIFICATION"
        assert e0.json()["verdict_decided"] is False

        # 4. Confirm facts
        p_res = client.patch(
            f"/sessions/{session_id}/facts",
            json={
                "facts": [
                    {"key": "annual_turnover_inr", "value": 12_000_000, "status": "confirmed"},
                    {"key": "business_activity", "value": "general_manufacturing", "status": "confirmed"},
                ]
            },
        )
        assert p_res.status_code == 200

        # 5. Evaluate -> REGISTRATION with verified source reference
        e1 = client.post(f"/sessions/{session_id}/evaluate")
        assert e1.status_code == 200
        body1 = e1.json()
        assert body1["pathway"] == "REGISTRATION"
        assert "SRC-003" in body1["source_ids"]
        assert any(s["source_id"] == "SRC-003" for s in body1["sources"])

        # 6. Edit turnover upward -> re-evaluate shows diff REGISTRATION -> STATE
        client.patch(
            f"/sessions/{session_id}/facts",
            json={"facts": [{"key": "annual_turnover_inr", "value": 25_000_000, "status": "confirmed"}]},
        )
        e2 = client.post(f"/sessions/{session_id}/evaluate")
        assert e2.status_code == 200
        body2 = e2.json()
        assert body2["pathway"] == "STATE"
        assert body2["diff"]["previous_pathway"] == "REGISTRATION"
        assert body2["diff"]["new_pathway"] == "STATE"
        assert body2["diff"]["changed"] is True

        # 7. Delete session
        d_res = client.delete(f"/sessions/{session_id}")
        assert d_res.status_code == 204

        # 8. Subsequent calls return 404
        assert client.post(f"/sessions/{session_id}/evaluate").status_code == 404
        assert client.delete(f"/sessions/{session_id}").status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_invalid_inputs_return_422(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    try:
        sid = client.post("/sessions", json={"language": "en"}).json()["id"]
        assert client.post("/sessions", json={"language": "de"}).status_code == 422
        assert client.post(f"/sessions/{sid}/text", json={"text": ""}).status_code == 422
        assert (
            client.patch(
                f"/sessions/{sid}/facts",
                json={"facts": [{"key": "annual_turnover_inr", "value": -500}]},
            ).status_code
            == 422
        )
    finally:
        app.dependency_overrides.clear()
