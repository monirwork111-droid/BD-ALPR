import asyncio

import httpx

from bdalpr.backend.api import create_app


def get_response(app, path: str) -> httpx.Response:
    async def request():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get(path)

    return asyncio.run(request())


def test_liveness_does_not_require_database() -> None:
    response = get_response(create_app(database_probe=lambda: False), "/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "bd-alpr"}


def test_readiness_reports_database_available() -> None:
    response = get_response(create_app(database_probe=lambda: True), "/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


def test_readiness_fails_closed_without_database() -> None:
    response = get_response(create_app(database_probe=lambda: False), "/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == "Database is not configured or is unavailable."


def test_default_readiness_does_not_assume_database_credentials(monkeypatch) -> None:
    monkeypatch.delenv("BDALPR_DATABASE_URL", raising=False)
    response = get_response(create_app(), "/health/ready")
    assert response.status_code == 503
    assert "database" in response.json()["detail"].lower()
