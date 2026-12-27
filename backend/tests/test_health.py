"""Health endpoint smoke tests for Phase 1 foundation."""

from fastapi.testclient import TestClient

from app.main import APP_VERSION, app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "niyamsetu-api",
        "version": APP_VERSION,
    }
