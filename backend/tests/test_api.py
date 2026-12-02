from __future__ import annotations

from fastapi.testclient import TestClient

from strategy_lab.api.app import app


def test_health_reports_simulation_only() -> None:
    # given
    client = TestClient(app)

    # when
    response = client.get("/api/health")

    # then
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "ok"
    assert body["simulationOnly"] is True


def test_health_never_leaks_the_key_value() -> None:
    # given
    client = TestClient(app)

    # when
    response = client.get("/api/health")

    # then
    assert "CG-" not in response.text
    assert "api_key" not in response.text.lower()
