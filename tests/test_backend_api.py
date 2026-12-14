from fastapi.testclient import TestClient

from bdalpr.backend.api import create_app


def test_liveness_does_not_require_database() -> None:
    client = TestClient(create_app(database_probe=lambda: False))
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "bd-alpr"}


def test_readiness_reports_database_available() -> None:
    client = TestClient(create_app(database_probe=lambda: True))
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


def test_readiness_fails_closed_without_database() -> None:
    client = TestClient(create_app(database_probe=lambda: False))
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == "Database is not configured or is unavailable."


def test_default_readiness_does_not_assume_database_credentials(monkeypatch) -> None:
    monkeypatch.delenv("BDALPR_DATABASE_URL", raising=False)
    client = TestClient(create_app())
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert "database" in response.json()["detail"].lower()
