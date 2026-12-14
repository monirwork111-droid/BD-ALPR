"""Loopback-only FastAPI health endpoints for the optional local backend."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import FastAPI, HTTPException

from bdalpr.backend.config import DatabaseConfig, DatabaseConfigurationError
from bdalpr.backend.database import create_database_engine, probe_database


def _default_database_probe() -> bool:
    try:
        config = DatabaseConfig.from_environment()
    except DatabaseConfigurationError:
        return False

    engine = create_database_engine(config)
    try:
        return probe_database(engine)
    finally:
        engine.dispose()


def create_app(database_probe: Callable[[], bool] | None = None) -> FastAPI:
    """Create the API app; tests can inject a deterministic database probe."""
    app = FastAPI(
        title="BD-ALPR Local API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
    )
    check_database = database_probe or _default_database_probe

    @app.get("/health/live", tags=["health"])
    def liveness() -> dict[str, str]:
        return {"status": "ok", "service": "bd-alpr"}

    @app.get("/health/ready", tags=["health"])
    def readiness() -> dict[str, str]:
        if not check_database():
            raise HTTPException(
                status_code=503,
                detail="Database is not configured or is unavailable.",
            )
        return {"status": "ready", "database": "connected"}

    return app


def run() -> None:
    """Run the optional local API on loopback only; never expose it to the LAN."""
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=8765, log_config=None)
