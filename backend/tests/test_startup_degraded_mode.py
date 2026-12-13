from fastapi.testclient import TestClient

from app.db.pool import DatabaseRuntime
from app.main import app


def test_database_outage_keeps_liveness_available_and_readiness_false(monkeypatch):
    async def fail_database_open(self, settings):
        raise ConnectionError("simulated database outage")

    monkeypatch.setattr(DatabaseRuntime, "open", fail_database_open)

    with TestClient(app) as client:
        health = client.get("/health")
        ready = client.get("/ready")
        config = client.get("/config/status")

    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert ready.status_code == 503
    assert ready.json() == {
        "status": "not_ready",
        "database": "unavailable",
    }
    assert config.status_code == 200
