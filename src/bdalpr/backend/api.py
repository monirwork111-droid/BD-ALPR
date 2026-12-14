"""Loopback-only FastAPI health and core workflow endpoints."""

from __future__ import annotations

import os
from collections.abc import Callable, Generator
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.requests import Request

from bdalpr.backend.auth import MINIMUM_API_TOKEN_LENGTH, verify_bearer_token
from bdalpr.backend.config import (
    DatabaseConfig,
    DatabaseConfigurationError,
)
from bdalpr.backend.database import (
    create_database_engine,
    create_session_factory,
    probe_database,
)
from bdalpr.backend.repositories import (
    AssetConflictError,
    RecordNotFoundError,
    RepositoryError,
)
from bdalpr.backend.schemas import (
    AssetCreate,
    AuditEventCreate,
    ProcessingRunCreate,
    ReviewDecisionCreate,
    StageExecutionCreate,
)
from bdalpr.backend.services import BackendService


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


def _timestamp(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def create_app(
    database_probe: Callable[[], bool] | None = None,
    backend_service: BackendService | None = None,
    api_token: str | None = None,
) -> FastAPI:
    """Create the local API; tests may inject a deterministic probe and service."""
    app = FastAPI(
        title="BD-ALPR Local API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
    )
    check_database = database_probe or _default_database_probe
    configured_api_token = (
        api_token if api_token is not None else os.environ.get("BDALPR_API_TOKEN")
    )

    def require_api_token(
        authorization: Annotated[str | None, Header()] = None,
    ) -> None:
        if (
            configured_api_token is None
            or len(configured_api_token) < MINIMUM_API_TOKEN_LENGTH
        ):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Local API authentication is not configured.",
            )
        if not verify_bearer_token(authorization, configured_api_token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    workflow_router = APIRouter(
        prefix="/api/v1",
        dependencies=[Depends(require_api_token)],
    )

    def get_backend_service() -> Generator[BackendService, None, None]:
        if backend_service is not None:
            yield backend_service
            return
        try:
            config = DatabaseConfig.from_environment()
        except DatabaseConfigurationError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database is not configured or is unavailable.",
            ) from exc

        engine = create_database_engine(config)
        try:
            if not probe_database(engine):
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Database is not configured or is unavailable.",
                )
            yield BackendService(create_session_factory(engine))
        finally:
            engine.dispose()

    @app.exception_handler(AssetConflictError)
    async def asset_conflict_handler(
        request: Request, exc: AssetConflictError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(RecordNotFoundError)
    async def record_not_found_handler(
        request: Request, exc: RecordNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(RepositoryError)
    async def repository_error_handler(
        request: Request, exc: RepositoryError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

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

    @app.post(
        "/api/v1/assets",
        status_code=201,
        tags=["assets"],
        dependencies=[Depends(require_api_token)],
    )
    def create_asset(
        payload: AssetCreate,
        service: Annotated[BackendService, Depends(get_backend_service)],
    ) -> dict[str, Any]:
        asset = service.register_asset(
            sha256=payload.sha256,
            relative_path=payload.relative_path,
            media_type=payload.media_type,
            size_bytes=payload.size_bytes,
            width=payload.width,
            height=payload.height,
            duration_ms=payload.duration_ms,
            metadata=payload.metadata,
        )
        return {
            "id": str(asset.id),
            "sha256": asset.sha256,
            "relative_path": asset.relative_path,
            "media_type": asset.media_type,
            "size_bytes": asset.size_bytes,
            "width": asset.width,
            "height": asset.height,
            "duration_ms": asset.duration_ms,
            "created_at": _timestamp(asset.created_at),
        }

    @app.post(
        "/api/v1/runs",
        status_code=201,
        tags=["processing"],
        dependencies=[Depends(require_api_token)],
    )
    def create_run(
        payload: ProcessingRunCreate,
        service: Annotated[BackendService, Depends(get_backend_service)],
    ) -> dict[str, Any]:
        run = service.create_processing_run(
            asset_id=payload.asset_id,
            pipeline_version=payload.pipeline_version,
            metadata=payload.metadata,
        )
        return {
            "id": str(run.id),
            "asset_id": str(run.asset_id),
            "status": run.status,
            "pipeline_version": run.pipeline_version,
            "created_at": _timestamp(run.created_at),
        }

    @workflow_router.post(
        "/runs/{run_id}/stages",
        status_code=201,
        tags=["processing"],
        dependencies=[Depends(require_api_token)],
    )
    def create_stage(
        run_id: UUID,
        payload: StageExecutionCreate,
        auth: Annotated[None, Depends(require_api_token)],
        service: Annotated[BackendService, Depends(get_backend_service)],
    ) -> dict[str, Any]:
        stage = service.record_stage_execution(
            run_id=run_id,
            stage_index=payload.stage_index,
            module_key=payload.module_key,
            status=payload.status,
            input_ref=payload.input_ref,
            output_ref=payload.output_ref,
            model_version=payload.model_version,
            confidence=payload.confidence,
            quality=payload.quality,
            processing_ms=payload.processing_ms,
            warnings=payload.warnings,
            error=payload.error,
        )
        return {
            "id": str(stage.id),
            "run_id": str(stage.run_id),
            "stage_index": stage.stage_index,
            "module_key": stage.module_key,
            "status": stage.status,
            "confidence": float(stage.confidence) if stage.confidence is not None else None,
            "quality": float(stage.quality) if stage.quality is not None else None,
            "processing_ms": stage.processing_ms,
            "created_at": _timestamp(stage.created_at),
        }

    @workflow_router.post(
        "/runs/{run_id}/reviews",
        status_code=201,
        tags=["review"],
        dependencies=[Depends(require_api_token)],
    )
    def create_review(
        run_id: UUID,
        payload: ReviewDecisionCreate,
        auth: Annotated[None, Depends(require_api_token)],
        service: Annotated[BackendService, Depends(get_backend_service)],
    ) -> dict[str, Any]:
        review, audit = service.record_review_decision_with_audit(
            run_id=run_id,
            decision=payload.decision,
            reviewer_id=payload.reviewer_id,
            corrected_plate=payload.corrected_plate,
            comment=payload.comment,
        )
        return {
            "id": str(review.id),
            "run_id": str(review.run_id),
            "decision": review.decision,
            "reviewer_id": review.reviewer_id,
            "corrected_plate": review.corrected_plate,
            "audit_event_id": str(audit.id),
            "created_at": _timestamp(review.created_at),
        }

    @app.post(
        "/api/v1/audit-events",
        status_code=201,
        tags=["audit"],
        dependencies=[Depends(require_api_token)],
    )
    def create_audit_event(
        payload: AuditEventCreate,
        auth: Annotated[None, Depends(require_api_token)],
        service: Annotated[BackendService, Depends(get_backend_service)],
    ) -> dict[str, Any]:
        event = service.append_audit_event(
            actor_id="local-user",
            action=payload.action,
            target_type=payload.target_type,
            target_id=payload.target_id,
            details=payload.details,
        )
        return {
            "id": str(event.id),
            "actor_id": event.actor_id,
            "action": event.action,
            "target_type": event.target_type,
            "target_id": event.target_id,
            "created_at": _timestamp(event.created_at),
        }

    app.include_router(workflow_router)
    return app


def run() -> None:
    """Run the optional local API on loopback only; never expose it to the LAN."""
    import uvicorn

    token = os.environ.get("BDALPR_API_TOKEN", "").strip()
    if len(token) < MINIMUM_API_TOKEN_LENGTH:
        raise RuntimeError(
            "BDALPR_API_TOKEN must contain at least 32 characters before starting the local API."
        )
    uvicorn.run(
        create_app(api_token=token),
        host="127.0.0.1",
        port=8765,
        log_config=None,
    )
