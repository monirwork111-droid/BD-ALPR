"""Loopback-only FastAPI health and core workflow endpoints."""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
from collections.abc import Callable, Generator
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request

from bdalpr.backend.auth import (
    MINIMUM_API_TOKEN_LENGTH,
    ApiTokenStore,
    resolve_api_token,
    verify_bearer_token,
)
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
    AssetCleanupApproval,
    AssetCreate,
    AuditEventCreate,
    PipelineReportCreate,
    ProcessingRunCreate,
    ReviewDecisionCreate,
    StageExecutionCreate,
    ModelActivationCreate,
    ModelLicenseEvidenceCreate,
    ModelLicenseDecisionCreate,
    PublisherKeyInspect,
    PublisherKeyTrust,
)
from bdalpr.backend.services import BackendService, asset_registry_lock
from bdalpr.desktop.paths import get_app_paths
from bdalpr.hub.archive import PackageArchiveError, safe_extract_archive
from bdalpr.hub.model_package import ModelPackageError, verify_model_package
from bdalpr.hub.model_registry import ModelRegistry, ModelRegistryError
from bdalpr.hub.publisher_cli import inspect_publisher_public_key, trust_publisher_public_key
from bdalpr.hub.publisher_trust import PublisherSignatureError, verify_publisher_signature
from bdalpr.pipeline import PipelineContext, PipelineRunner, build_default_registry
from bdalpr.storage.asset_store import (
    DEFAULT_MAX_ASSET_BYTES,
    AssetSizeLimitError,
    AssetStorageConflictError,
    AssetStorageError,
    AssetStore,
)
from bdalpr.storage.cleanup import (
    AssetCleanupError,
    AssetCleanupService,
    AssetFileNotFoundError,
    AssetHashMismatchError,
    AssetNotOrphanError,
    CleanupApprovalRequiredError,
)
from bdalpr.storage.ingestion import (
    AssetIngestionError,
    AssetIngestionService,
    MediaDecoderUnavailableError,
    UnsupportedMediaTypeError,
    inspect_media,
)
from bdalpr.storage.reconciliation import AssetReconciliationService
from bdalpr.storage.video_frame_persistence import VideoFramePersistenceService
from bdalpr.storage.video_sampling import (
    DEFAULT_FRAME_STRIDE,
    DEFAULT_MAX_DECODED_FRAMES,
    DEFAULT_MAX_SAMPLED_FRAMES,
    sample_video_frames,
)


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


def _get_backend_service(request: Request) -> Generator[BackendService, None, None]:
    """Resolve an injected test service or a short-lived configured PostgreSQL engine."""
    injected_service = getattr(request.app.state, "backend_service", None)
    if injected_service is not None:
        yield injected_service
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


def create_app(
    database_probe: Callable[[], bool] | None = None,
    backend_service: BackendService | None = None,
    api_token: str | None = None,
    asset_store: AssetStore | None = None,
    max_upload_bytes: int = DEFAULT_MAX_ASSET_BYTES,
    api_token_store: ApiTokenStore | None = None,
    model_registry: ModelRegistry | None = None,
    max_model_package_bytes: int = 4 * 1024**3,
) -> FastAPI:
    """Create the local API; tests may inject a deterministic probe and service."""
    app = FastAPI(
        title="BD-ALPR Local API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
    )
    if type(max_upload_bytes) is not int or max_upload_bytes <= 0:
        raise ValueError("max_upload_bytes must be a positive integer.")
    if type(max_model_package_bytes) is not int or max_model_package_bytes <= 0:
        raise ValueError("max_model_package_bytes must be a positive integer.")
    check_database = database_probe or _default_database_probe
    app.state.backend_service = backend_service
    app.state.asset_store = asset_store
    app.state.model_registry = model_registry
    if api_token is not None:
        configured_api_token = api_token or None
    else:
        try:
            configured_api_token = resolve_api_token(credential_store=api_token_store)
        except RuntimeError:
            if api_token_store is not None or os.environ.get("BDALPR_API_TOKEN") or os.name == "nt":
                raise
            configured_api_token = None

    def require_api_token(request: Request) -> None:
        authorization = request.headers.get("authorization")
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

    @app.exception_handler(AssetSizeLimitError)
    async def asset_size_limit_handler(
        request: Request, exc: AssetSizeLimitError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=413,
            content={"detail": "Uploaded asset exceeds the size limit."},
        )

    @app.exception_handler(AssetStorageConflictError)
    async def asset_storage_conflict_handler(
        request: Request, exc: AssetStorageConflictError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "Asset path already exists."})

    @app.exception_handler(AssetStorageError)
    async def asset_storage_error_handler(
        request: Request, exc: AssetStorageError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(UnsupportedMediaTypeError)
    async def unsupported_media_type_handler(
        request: Request, exc: UnsupportedMediaTypeError
    ) -> JSONResponse:
        return JSONResponse(status_code=415, content={"detail": str(exc)})

    @app.exception_handler(MediaDecoderUnavailableError)
    async def media_decoder_unavailable_handler(
        request: Request, exc: MediaDecoderUnavailableError
    ) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(AssetIngestionError)
    async def asset_ingestion_error_handler(
        request: Request, exc: AssetIngestionError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={
                "detail": "Asset registration failed and cleanup needs manual reconciliation.",
                "orphan": {
                    "relative_path": exc.stored_asset.relative_path,
                    "sha256": exc.stored_asset.sha256,
                    "size_bytes": exc.stored_asset.size_bytes,
                },
            },
        )

    @app.exception_handler(CleanupApprovalRequiredError)
    async def cleanup_approval_required_handler(
        request: Request, exc: CleanupApprovalRequiredError
    ) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(AssetNotOrphanError)
    async def asset_not_orphan_handler(
        request: Request, exc: AssetNotOrphanError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(AssetFileNotFoundError)
    async def asset_file_not_found_handler(
        request: Request, exc: AssetFileNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(AssetHashMismatchError)
    async def asset_hash_mismatch_handler(
        request: Request, exc: AssetHashMismatchError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(AssetCleanupError)
    async def asset_cleanup_error_handler(
        request: Request, exc: AssetCleanupError
    ) -> JSONResponse:
        return JSONResponse(status_code=500, content={"detail": str(exc)})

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
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        store = app.state.asset_store or AssetStore(get_app_paths().data / "assets")
        with asset_registry_lock():
            try:
                stored = store.inspect_asset(payload.relative_path)
            except AssetStorageError as exc:
                raise HTTPException(
                    status_code=404,
                    detail="The referenced asset file is missing or unsafe.",
                ) from exc
            if stored.sha256 != payload.sha256 or stored.size_bytes != payload.size_bytes:
                raise HTTPException(
                    status_code=409,
                    detail="Asset metadata does not match the stored file.",
                )
            with store.open_asset(payload.relative_path) as source:
                inspection = inspect_media(source)
            if inspection.media_type != payload.media_type:
                raise HTTPException(
                    status_code=409,
                    detail="Asset media type does not match its file signature.",
                )
            asset = service.register_asset(
                sha256=payload.sha256,
                relative_path=payload.relative_path,
                media_type=inspection.media_type,
                size_bytes=payload.size_bytes,
                width=inspection.width,
                height=inspection.height,
                duration_ms=inspection.duration_ms,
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

    @workflow_router.get("/pipeline/modules", tags=["pipeline"])
    def list_pipeline_modules() -> dict[str, Any]:
        """Return the canonical 14-stage catalogue and honest handler readiness."""
        registry = build_default_registry()
        return {
            "module_count": len(registry.stages),
            "modules": [
                {
                    "key": stage.key,
                    "name": stage.name,
                    "index": stage.index,
                    "dependencies": list(stage.dependencies),
                    "status": (
                        "handler_registered"
                        if registry.handler_for(stage.key) is not None
                        else "not_implemented"
                    ),
                    "readiness": (
                        "awaiting_upstream_modules"
                        if registry.handler_for(stage.key) is not None
                        else "model_handler_not_registered"
                    ),
                }
                for stage in registry.stages
            ],
        }

    @workflow_router.get("/assets/reconciliation", tags=["assets"])
    async def reconcile_assets(
        service: Annotated[BackendService, Depends(_get_backend_service)],
        limit: Annotated[int, Query(ge=1, le=500)] = 100,
    ) -> dict[str, Any]:
        store = app.state.asset_store or AssetStore(get_app_paths().data / "assets")
        report = await run_in_threadpool(
            AssetReconciliationService(store, service).reconcile
        )
        return {
            "is_clean": not report.has_issues,
            "scanned_files": (
                len(report.matched_paths)
                + len(report.orphan_files)
                + len(report.hash_mismatches)
            ),
            "registered_assets": (
                len(report.matched_paths)
                + len(report.missing_assets)
                + len(report.hash_mismatches)
            ),
            "matched_paths_count": len(report.matched_paths),
            "matched_paths": list(report.matched_paths[:limit]),
            "orphan_files_count": len(report.orphan_files),
            "orphan_files": [
                {
                    "relative_path": item.relative_path,
                    "sha256": item.sha256,
                    "size_bytes": item.size_bytes,
                }
                for item in report.orphan_files[:limit]
            ],
            "missing_assets_count": len(report.missing_assets),
            "missing_assets": [
                {
                    "asset_id": item.id,
                    "relative_path": item.relative_path,
                    "sha256": item.sha256,
                    "size_bytes": item.size_bytes,
                }
                for item in report.missing_assets[:limit]
            ],
            "hash_mismatches_count": len(report.hash_mismatches),
            "hash_mismatches": [
                {
                    "relative_path": item.relative_path,
                    "database_sha256": item.database_sha256,
                    "stored_sha256": item.stored_sha256,
                    "database_size_bytes": item.database_size_bytes,
                    "stored_size_bytes": item.stored_size_bytes,
                }
                for item in report.hash_mismatches[:limit]
            ],
            "temporary_paths_count": len(report.temporary_paths),
            "temporary_paths": list(report.temporary_paths[:limit]),
            "unsafe_paths_count": len(report.unsafe_paths),
            "unsafe_paths": list(report.unsafe_paths[:limit]),
            "scan_errors_count": len(report.scan_errors),
            "scan_errors": list(report.scan_errors[:limit]),
            "limit": limit,
        }

    @workflow_router.post(
        "/assets/reconciliation/cleanup",
        status_code=200,
        tags=["assets"],
    )
    def cleanup_orphan(
        payload: AssetCleanupApproval,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        store = app.state.asset_store or AssetStore(get_app_paths().data / "assets")
        removed = AssetCleanupService(store, service).cleanup_orphan(
            relative_path=payload.relative_path,
            expected_sha256=payload.expected_sha256,
            approved=payload.approved,
            reason=payload.reason,
        )
        return {
            "deleted": True,
            "relative_path": removed.relative_path,
            "sha256": removed.sha256,
            "size_bytes": removed.size_bytes,
        }

    @workflow_router.post(
        "/assets/upload",
        status_code=201,
        tags=["assets"],
    )
    async def upload_asset(
        request: Request,
        relative_path: Annotated[str, Query(min_length=1, max_length=1024)],
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                declared_size = int(content_length)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Invalid Content-Length header.") from exc
            if declared_size > max_upload_bytes:
                raise HTTPException(status_code=413, detail="Uploaded asset exceeds the size limit.")

        store = app.state.asset_store or AssetStore(get_app_paths().data / "assets")
        ingestion = AssetIngestionService(store, service)
        with tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b") as spool:
            received_size = 0
            async for chunk in request.stream():
                received_size += len(chunk)
                if received_size > max_upload_bytes:
                    raise HTTPException(status_code=413, detail="Uploaded asset exceeds the size limit.")
                await run_in_threadpool(spool.write, chunk)
            await run_in_threadpool(spool.seek, 0)
            result = await run_in_threadpool(
                ingestion.ingest_stream,
                relative_path,
                spool,
                max_bytes=max_upload_bytes,
            )

        return {
            "id": str(result.asset.id),
            "sha256": result.stored.sha256,
            "relative_path": result.stored.relative_path,
            "media_type": result.asset.media_type,
            "size_bytes": result.stored.size_bytes,
            "width": result.asset.width,
            "height": result.asset.height,
            "duration_ms": result.asset.duration_ms,
            "created_at": _timestamp(result.asset.created_at),
        }

    @workflow_router.get(
        "/assets/{asset_id}/content",
        tags=["assets"],
    )
    def get_asset_content(
        asset_id: UUID,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> StreamingResponse:
        """Stream a registered image asset for authenticated desktop evidence preview."""
        matches = [
            item for item in service.list_asset_metadata() if item.id == str(asset_id)
        ]
        if not matches:
            raise HTTPException(status_code=404, detail="Asset was not found.")
        asset = matches[0]
        if not asset.media_type.startswith("image/"):
            raise HTTPException(status_code=415, detail="Only registered image assets can be previewed.")

        store = app.state.asset_store or AssetStore(get_app_paths().data / "assets")
        try:
            stored = store.inspect_asset(asset.relative_path)
            if stored.sha256 != asset.sha256 or stored.size_bytes != asset.size_bytes:
                raise HTTPException(status_code=409, detail="Stored asset does not match its registered metadata.")
            with store.open_asset(asset.relative_path) as source:
                inspection = inspect_media(source)
            if inspection.media_type != asset.media_type:
                raise HTTPException(status_code=409, detail="Stored image signature does not match its registered media type.")
        except AssetStorageError as exc:
            raise HTTPException(status_code=404, detail="Asset content is unavailable or unsafe.") from exc

        def stream_content():
            with store.open_asset(asset.relative_path) as source:
                while chunk := source.read(1024 * 1024):
                    yield chunk

        return StreamingResponse(
            stream_content(),
            media_type=asset.media_type,
            headers={
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Length": str(asset.size_bytes),
            },
        )

    @workflow_router.post(
        "/assets/{asset_id}/sample-frames",
        status_code=201,
        tags=["assets"],
    )
    async def sample_asset_video_frames(
        asset_id: UUID,
        service: Annotated[BackendService, Depends(_get_backend_service)],
        frame_stride: Annotated[int, Query(ge=1, le=10000)] = DEFAULT_FRAME_STRIDE,
        max_decoded_frames: Annotated[int, Query(ge=1, le=10000)] = DEFAULT_MAX_DECODED_FRAMES,
        max_sampled_frames: Annotated[int, Query(ge=1, le=100)] = DEFAULT_MAX_SAMPLED_FRAMES,
    ) -> dict[str, Any]:
        """Sample a registered video and persist its derived frames as media assets."""
        matches = [
            item for item in service.list_asset_metadata() if item.id == str(asset_id)
        ]
        if not matches:
            raise HTTPException(status_code=404, detail="Source asset was not found.")
        source_asset = matches[0]
        if source_asset.media_type not in {"video/mp4", "video/x-msvideo"}:
            raise HTTPException(status_code=415, detail="The source asset is not a supported video.")

        store = app.state.asset_store or AssetStore(get_app_paths().data / "assets")
        try:
            with store.open_asset(source_asset.relative_path) as source:
                frames = await run_in_threadpool(
                    sample_video_frames,
                    source,
                    source_asset.media_type,
                    frame_stride=frame_stride,
                    max_decoded_frames=max_decoded_frames,
                    max_sampled_frames=max_sampled_frames,
                )
            persisted = await run_in_threadpool(
                VideoFramePersistenceService(store, service).persist,
                asset_id,
                frames,
                sampling_metadata={
                    "frame_stride": frame_stride,
                    "max_decoded_frames": max_decoded_frames,
                    "max_sampled_frames": max_sampled_frames,
                    "source_sha256": source_asset.sha256,
                },
            )
        except AssetStorageError as exc:
            raise HTTPException(status_code=404, detail="The source video file is unavailable or unsafe.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        return {
            "source_asset_id": str(asset_id),
            "frame_count": len(persisted),
            "sampling": {
                "frame_stride": frame_stride,
                "max_decoded_frames": max_decoded_frames,
                "max_sampled_frames": max_sampled_frames,
                "source_sha256": source_asset.sha256,
            },
            "frames": [
                {
                    "frame_index": item.frame_index,
                    "timestamp_ms": item.timestamp_ms,
                    "asset_id": str(item.asset.id),
                    "relative_path": item.stored.relative_path,
                    "sha256": item.stored.sha256,
                    "size_bytes": item.stored.size_bytes,
                    "width": item.asset.width,
                    "height": item.asset.height,
                }
                for item in persisted
            ],
        }

    @app.post(
        "/api/v1/runs",
        status_code=201,
        tags=["processing"],
        dependencies=[Depends(require_api_token)],
    )
    def create_run(
        payload: ProcessingRunCreate,
        service: Annotated[BackendService, Depends(_get_backend_service)],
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

    @workflow_router.get("/runs", tags=["processing"])
    def list_runs(
        service: Annotated[BackendService, Depends(_get_backend_service)],
        limit: Annotated[int, Query(ge=1, le=500)] = 50,
    ) -> dict[str, Any]:
        records = service.list_processing_runs(limit=limit)
        return {
            "count": len(records),
            "runs": [
                {
                    "id": str(run.id),
                    "asset_id": str(asset.id),
                    "asset_sha256": asset.sha256,
                    "relative_path": asset.relative_path,
                    "media_type": asset.media_type,
                    "status": run.status,
                    "pipeline_version": run.pipeline_version,
                    "created_at": _timestamp(run.created_at),
                    "started_at": _timestamp(run.started_at),
                    "finished_at": _timestamp(run.finished_at),
                }
                for run, asset in records
            ],
        }

    @workflow_router.get("/runs/{run_id}", tags=["processing"])
    def get_run(
        run_id: UUID,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        detail = service.get_processing_run(run_id)
        run = detail.run
        asset = detail.asset
        return {
            "id": str(run.id),
            "status": run.status,
            "pipeline_version": run.pipeline_version,
            "metadata": run.metadata_json,
            "error_code": run.error_code,
            "error_message": run.error_message,
            "created_at": _timestamp(run.created_at),
            "started_at": _timestamp(run.started_at),
            "finished_at": _timestamp(run.finished_at),
            "asset": {
                "id": str(asset.id),
                "sha256": asset.sha256,
                "relative_path": asset.relative_path,
                "media_type": asset.media_type,
                "size_bytes": asset.size_bytes,
                "width": asset.width,
                "height": asset.height,
                "duration_ms": asset.duration_ms,
            },
            "stage_count": len(detail.stages),
            "stages": [
                {
                    "id": str(stage.id),
                    "stage_index": stage.stage_index,
                    "module_key": stage.module_key,
                    "status": stage.status,
                    "input_ref": stage.input_ref,
                    "output_ref": stage.output_ref,
                    "model_version": stage.model_version,
                    "confidence": float(stage.confidence) if stage.confidence is not None else None,
                    "quality": float(stage.quality) if stage.quality is not None else None,
                    "processing_ms": stage.processing_ms,
                    "warnings": stage.warnings_json,
                    "error": stage.error_json,
                    "data": stage.data_json,
                    "metrics": stage.metrics_json,
                    "created_at": _timestamp(stage.created_at),
                }
                for stage in detail.stages
            ],
        }

    @workflow_router.post(
        "/runs/{run_id}/execute",
        status_code=200,
        tags=["processing"],
    )
    def execute_pipeline(
        run_id: UUID,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        """Run the registered stages for an asset and persist their honest results."""
        detail = service.get_processing_run(run_id)
        registry = build_default_registry()
        report = PipelineRunner(registry).run(
            PipelineContext(
                asset_ref=detail.asset.relative_path,
                metadata={
                    "asset_id": str(detail.asset.id),
                    "sha256": detail.asset.sha256,
                    "media_type": detail.asset.media_type,
                },
                correlation_id=str(run_id),
            )
        )
        results_by_key = report.by_stage
        stages = [
            {
                "stage_index": definition.index,
                "module_key": definition.key,
                "status": results_by_key[definition.key].status.value,
                "input_ref": results_by_key[definition.key].input_ref,
                "output_ref": results_by_key[definition.key].output_ref,
                "model_version": results_by_key[definition.key].model_version,
                "confidence": results_by_key[definition.key].confidence,
                "quality": results_by_key[definition.key].quality,
                "processing_ms": results_by_key[definition.key].processing_ms,
                "warnings": list(results_by_key[definition.key].warnings),
                "error": (
                    {
                        "code": results_by_key[definition.key].error_code,
                        "message": results_by_key[definition.key].error_message,
                    }
                    if results_by_key[definition.key].error_code
                    or results_by_key[definition.key].error_message
                    else None
                ),
                "data": dict(results_by_key[definition.key].data),
                "metrics": dict(results_by_key[definition.key].metrics),
            }
            for definition in registry.stages
        ]
        persisted = service.persist_pipeline_report(run_id=run_id, stages=stages)
        return {
            "id": str(persisted.id),
            "status": persisted.status,
            "stage_count": len(stages),
            "completed_count": report.completed_count,
            "not_implemented_count": report.not_implemented_count,
            "failed_count": sum(item.status.value == "failed" for item in report.results),
            "review_required_count": sum(
                item.status.value == "review_required" for item in report.results
            ),
            "skipped_count": sum(item.status.value == "skipped" for item in report.results),
            "finished_at": _timestamp(persisted.finished_at),
        }

    @workflow_router.post(
        "/runs/{run_id}/report",
        status_code=201,
        tags=["processing"],
    )
    def persist_run_report(
        run_id: UUID,
        payload: PipelineReportCreate,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        stages = [item.model_dump() for item in payload.stages]
        run = service.persist_pipeline_report(run_id=run_id, stages=stages)
        return {
            "id": str(run.id),
            "status": run.status,
            "stage_count": len(stages),
            "finished_at": _timestamp(run.finished_at),
        }

    @workflow_router.post(
        "/runs/{run_id}/stages",
        status_code=201,
        tags=["processing"],
    )
    def create_stage(
        run_id: UUID,
        payload: StageExecutionCreate,
        service: Annotated[BackendService, Depends(_get_backend_service)],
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
            data=payload.data,
            metrics=payload.metrics,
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
            "data": stage.data_json,
            "metrics": stage.metrics_json,
            "created_at": _timestamp(stage.created_at),
        }

    @workflow_router.post(
        "/runs/{run_id}/reviews",
        status_code=201,
        tags=["review"],
    )
    def create_review(
        run_id: UUID,
        payload: ReviewDecisionCreate,
        service: Annotated[BackendService, Depends(_get_backend_service)],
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
        service: Annotated[BackendService, Depends(_get_backend_service)],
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


    def resolve_model_registry() -> ModelRegistry:
        registry = app.state.model_registry
        if registry is None:
            models_root = get_app_paths().models
            registry = ModelRegistry(
                models_root / "registry",
                trusted_publishers_dir=models_root / "trusted_publishers",
                require_signatures=True,
            )
            app.state.model_registry = registry
        return registry

    @workflow_router.post("/models/publishers/inspect", tags=["models"])
    def inspect_publisher_key(payload: PublisherKeyInspect) -> dict[str, Any]:
        """Inspect a PEM key fingerprint without adding it to the trusted store."""
        try:
            key_id = inspect_publisher_public_key(payload.public_key_pem.encode("ascii"))
        except (UnicodeEncodeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "publisher_id": payload.publisher_id,
            "key_id": key_id,
            "algorithm": "Ed25519",
            "trusted": (
                (get_app_paths().models / "trusted_publishers" / f"{key_id}.json").is_file()
                and not (get_app_paths().models / "trusted_publishers" / f"{key_id}.json").is_symlink()
            ),
        }

    @workflow_router.post("/models/publishers/trust", status_code=201, tags=["models"])
    def trust_publisher_key(
        payload: PublisherKeyTrust,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        """Persist a public key only after explicit fingerprint confirmation."""
        if payload.confirmed is not True:
            raise HTTPException(status_code=400, detail="Explicit publisher-key confirmation is required.")
        service.append_audit_event(
            actor_id="local-user",
            action="model.publisher_trust_requested",
            target_type="model_publisher",
            target_id=payload.publisher_id,
            details={"expected_key_id": payload.expected_key_id},
        )
        try:
            key_id = trust_publisher_public_key(
                payload.publisher_id,
                payload.public_key_pem.encode("ascii"),
                get_app_paths().models / "trusted_publishers",
                expected_key_id=payload.expected_key_id,
            )
        except (UnicodeEncodeError, OSError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        service.append_audit_event(
            actor_id="local-user",
            action="model.publisher_trusted",
            target_type="model_publisher",
            target_id=payload.publisher_id,
            details={"key_id": key_id, "algorithm": "Ed25519"},
        )
        return {"publisher_id": payload.publisher_id, "key_id": key_id, "algorithm": "Ed25519", "trusted": True}


    def license_review_payload(record) -> dict[str, Any]:
        return {
            "package_id": record.package_id,
            "version": record.version,
            "license_id": record.license_id,
            "license_name": record.license_name,
            "license_url": record.license_url,
            "rights_summary": record.rights_summary,
            "commercial_use_allowed": record.commercial_use_allowed,
            "redistribution_allowed": record.redistribution_allowed,
            "attribution_required": record.attribution_required,
            "evidence_reference": record.evidence_reference,
            "evidence_sha256": record.evidence_sha256,
            "status": record.status,
            "submitted_by": record.submitted_by,
            "submitted_at": _timestamp(record.submitted_at),
            "reviewed_by": record.reviewed_by,
            "reviewed_at": _timestamp(record.reviewed_at),
            "review_comment": record.review_comment,
        }

    @workflow_router.post("/models/{package_id}/{version}/license-evidence/document", status_code=201, tags=["models"])
    async def upload_model_license_evidence_document(
        package_id: str,
        version: str,
        request: Request,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        """Store a bounded evidence document and return its server-computed SHA-256."""
        registry = resolve_model_registry()
        try:
            registered = await run_in_threadpool(registry.list_versions, package_id)
        except ModelRegistryError as exc:
            raise HTTPException(status_code=404, detail="Registered model package was not found.") from exc
        if not any(item.version == version for item in registered):
            raise HTTPException(status_code=404, detail="Registered model version was not found.")

        media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        extensions = {
            "application/pdf": ".pdf",
            "text/plain": ".txt",
            "image/png": ".png",
            "image/jpeg": ".jpg",
        }
        extension = extensions.get(media_type)
        if extension is None:
            raise HTTPException(status_code=415, detail="Evidence must be a PDF, UTF-8 text, PNG or JPEG document.")

        max_evidence_bytes = 25 * 1024 * 1024
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                declared_size = int(content_length)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Invalid Content-Length header.") from exc
            if declared_size < 1 or declared_size > max_evidence_bytes:
                raise HTTPException(status_code=413, detail="License evidence document exceeds the 25 MiB limit.")

        evidence_root = get_app_paths().models / "license_evidence"
        try:
            evidence_root.mkdir(parents=True, exist_ok=True)
            if evidence_root.is_symlink() or not evidence_root.is_dir():
                raise OSError("Evidence storage root is not a safe directory.")
            with tempfile.TemporaryDirectory(prefix="license-evidence-", dir=evidence_root) as temporary:
                temporary_path = Path(temporary)
                staged = temporary_path / "document"
                digest = hashlib.sha256()
                received = 0
                prefix = bytearray()
                with staged.open("xb") as output:
                    async for chunk in request.stream():
                        received += len(chunk)
                        if received > max_evidence_bytes:
                            raise HTTPException(status_code=413, detail="License evidence document exceeds the 25 MiB limit.")
                        if len(prefix) < 16:
                            prefix.extend(chunk[: 16 - len(prefix)])
                        digest.update(chunk)
                        output.write(chunk)
                if received == 0:
                    raise HTTPException(status_code=400, detail="The license evidence document is empty.")
                if media_type == "application/pdf" and not prefix.startswith(b"%PDF-"):
                    raise HTTPException(status_code=415, detail="The uploaded document is not a valid PDF signature.")
                if media_type == "image/png" and not prefix.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise HTTPException(status_code=415, detail="The uploaded document is not a valid PNG signature.")
                if media_type == "image/jpeg" and not prefix.startswith(b"\xff\xd8\xff"):
                    raise HTTPException(status_code=415, detail="The uploaded document is not a valid JPEG signature.")
                if media_type == "text/plain":
                    try:
                        staged.read_text(encoding="utf-8")
                    except UnicodeDecodeError as exc:
                        raise HTTPException(status_code=415, detail="Text evidence must be valid UTF-8.") from exc

                sha256 = digest.hexdigest()
                filename = f"{sha256}{extension}"
                destination = evidence_root / filename
                if destination.exists() or destination.is_symlink():
                    if destination.is_symlink() or not destination.is_file():
                        raise HTTPException(status_code=409, detail="Evidence storage contains an unsafe existing entry.")
                    existing_digest = hashlib.sha256(destination.read_bytes()).hexdigest()
                    if existing_digest != sha256:
                        raise HTTPException(status_code=409, detail="Existing evidence storage entry failed integrity verification.")
                else:
                    os.replace(staged, destination)
                service.append_audit_event(
                    actor_id="local-user",
                    action="model.license_evidence_document_uploaded",
                    target_type="model_package_version",
                    target_id=f"{package_id}@{version}",
                    details={"evidence_sha256": sha256, "size_bytes": received, "media_type": media_type},
                )
                return {
                    "evidence_reference": f"license-evidence://sha256/{filename}",
                    "evidence_sha256": sha256,
                    "size_bytes": received,
                    "media_type": media_type,
                }
        except HTTPException:
            raise
        except OSError as exc:
            raise HTTPException(status_code=507, detail="Unable to store the license evidence document.") from exc

    @workflow_router.get("/models/license-evidence/{filename}", tags=["models"])
    def get_model_license_evidence_document(filename: str) -> FileResponse:
        """Serve only content-addressed evidence files after verifying their digest."""
        import re

        if not re.fullmatch(r"[0-9a-f]{64}\.(pdf|txt|png|jpg)", filename):
            raise HTTPException(status_code=404, detail="License evidence document was not found.")
        evidence_root = get_app_paths().models / "license_evidence"
        path = evidence_root / filename
        if evidence_root.is_symlink() or path.is_symlink() or not path.is_file():
            raise HTTPException(status_code=404, detail="License evidence document was not found.")
        expected = filename.split(".", 1)[0]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != expected:
            raise HTTPException(status_code=409, detail="License evidence document failed integrity verification.")
        media_type = {
            ".pdf": "application/pdf",
            ".txt": "text/plain; charset=utf-8",
            ".png": "image/png",
            ".jpg": "image/jpeg",
        }[path.suffix]
        return FileResponse(path, media_type=media_type, filename=filename)

    @workflow_router.post("/models/{package_id}/{version}/license-evidence", status_code=201, tags=["models"])
    def submit_model_license_evidence(
        package_id: str,
        version: str,
        payload: ModelLicenseEvidenceCreate,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        """Attach license evidence to one registered package version."""
        try:
            registry = resolve_model_registry()
            registered = registry.list_versions(package_id)
        except ModelRegistryError as exc:
            raise HTTPException(status_code=404, detail="Registered model package was not found.") from exc
        registered_version = next((item for item in registered if item.version == version), None)
        if registered_version is None:
            raise HTTPException(status_code=404, detail="Registered model version was not found.")
        if registered_version.license_id != payload.license_id:
            raise HTTPException(status_code=409, detail="Submitted license ID does not match the trusted signed model manifest.")
        if payload.evidence_reference.startswith("license-evidence://"):
            filename = payload.evidence_reference.removeprefix("license-evidence://sha256/")
            if not re.fullmatch(r"[0-9a-f]{64}\\.(pdf|txt|png|jpg)", filename):
                raise HTTPException(status_code=422, detail="License evidence reference is invalid.")
            evidence_path = get_app_paths().models / "license_evidence" / filename
            if evidence_path.is_symlink() or not evidence_path.is_file():
                raise HTTPException(status_code=422, detail="Uploaded license evidence document is missing.")
            actual_digest = hashlib.sha256(evidence_path.read_bytes()).hexdigest()
            if actual_digest != payload.evidence_sha256 or filename.split(".", 1)[0] != actual_digest:
                raise HTTPException(status_code=409, detail="Uploaded license evidence document does not match its declared SHA-256.")
        try:
            record = service.submit_model_license_evidence(
                package_id=package_id,
                version=version,
                **payload.model_dump(),
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return license_review_payload(record)

    @workflow_router.get("/models/{package_id}/{version}/license-review", tags=["models"])
    def get_model_license_review(
        package_id: str,
        version: str,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        record = service.get_model_license_review(package_id=package_id, version=version)
        if record is None:
            return {"package_id": package_id, "version": version, "status": "missing", "license_approved": False}
        return {**license_review_payload(record), "license_approved": record.status == "approved"}

    @workflow_router.post("/models/{package_id}/{version}/license-review", tags=["models"])
    def decide_model_license_review(
        package_id: str,
        version: str,
        payload: ModelLicenseDecisionCreate,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        try:
            record = service.decide_model_license_review(
                package_id=package_id,
                version=version,
                decision=payload.decision,
                reviewer_id=payload.reviewer_id,
                comment=payload.comment,
            )
        except RecordNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {**license_review_payload(record), "license_approved": record.status == "approved"}

    @workflow_router.get("/models/{package_id}/versions", tags=["models"])
    async def list_model_versions(
        package_id: str,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        """List hash-verified registered versions and the persisted active pointer."""
        registry = resolve_model_registry()
        try:
            versions = await run_in_threadpool(registry.list_versions, package_id)
            activation = await run_in_threadpool(registry.get_activation, package_id)
        except ModelRegistryError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "package_id": package_id,
            "active_version": activation.active_version,
            "history": list(activation.history),
            "publisher_authenticated": bool(registry.require_signatures),
            "versions": [
                {
                    "version": item.version,
                    "license_id": item.license_id,
                    "file_hashes": dict(item.file_hashes),
                    "integrity_verified": True,
                    "license_status": (
                        review.status if (review := service.get_model_license_review(package_id=package_id, version=item.version)) is not None
                        else "missing"
                    ),
                }
                for item in versions
            ],
        }

    @workflow_router.post("/models/import", status_code=201, tags=["models"])
    async def import_model_package(
        request: Request,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        """Stream, safely extract, verify and immutably register an uploaded model ZIP."""
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                declared_size = int(content_length)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Invalid Content-Length header.") from exc
            if declared_size < 0 or declared_size > max_model_package_bytes:
                raise HTTPException(status_code=413, detail="Model package upload exceeds the configured size limit.")

        models_root = get_app_paths().models
        try:
            models_root.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="model-import-", dir=models_root) as temporary:
                temporary_root = Path(temporary)
                archive_path = temporary_root / "upload.zip"
                received = 0
                with archive_path.open("xb") as output:
                    async for chunk in request.stream():
                        received += len(chunk)
                        if received > max_model_package_bytes:
                            raise HTTPException(status_code=413, detail="Model package upload exceeds the configured size limit.")
                        output.write(chunk)
                if received == 0:
                    raise HTTPException(status_code=400, detail="The uploaded model package is empty.")

                extracted_path = temporary_root / "extracted"
                def install_package() -> dict[str, Any]:
                    safe_extract_archive(
                        archive_path,
                        extracted_path,
                        max_files=100_000,
                        max_total_bytes=4 * 1024**3,
                        max_file_bytes=4 * 1024**3,
                        max_compression_ratio=200,
                    )
                    verified = verify_model_package(extracted_path)
                    publisher = verify_publisher_signature(
                        verified,
                        models_root / "trusted_publishers",
                    )
                    registered = resolve_model_registry().install(extracted_path)
                    return {
                        "package_id": registered.package_id,
                        "version": registered.version,
                        "file_hashes": dict(registered.file_hashes),
                        "license_id": verified.manifest.license_id,
                        "publisher_id": publisher.publisher_id,
                        "publisher_key_id": publisher.key_id,
                    }
                try:
                    result = await run_in_threadpool(install_package)
                except (PackageArchiveError, ModelPackageError, PublisherSignatureError, ModelRegistryError, OSError, ValueError) as exc:
                    service.append_audit_event(
                        actor_id="local-user",
                        action="model.import_failed",
                        target_type="model_package_upload",
                        target_id="unregistered",
                        details={"reason": str(exc)[:500], "received_bytes": received},
                    )
                    raise HTTPException(status_code=422, detail=f"Model package import rejected: {exc}") from exc

            service.append_audit_event(
                actor_id="local-user",
                action="model.imported",
                target_type="model_package",
                target_id=result["package_id"],
                details={"version": result["version"], "publisher_id": result["publisher_id"], "publisher_key_id": result["publisher_key_id"], "file_count": len(result["file_hashes"]), "received_bytes": received},
            )
            return {
                **result,
                "integrity_verified": True,
                "publisher_authenticated": True,
                "license_approved": False,
                "inference_runtime_reloaded": False,
            }
        except HTTPException:
            raise
        except OSError as exc:
            raise HTTPException(status_code=507, detail="Unable to stage model package on local storage.") from exc

    @workflow_router.post("/models/{package_id}/activate", tags=["models"])
    async def activate_model_version(
        package_id: str,
        payload: ModelActivationCreate,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        """Activate a verified package version; this does not load it into inference."""
        registry = resolve_model_registry()
        license_review = service.get_model_license_review(package_id=package_id, version=payload.version)
        if license_review is None or license_review.status != "approved":
            raise HTTPException(status_code=409, detail="Model activation is blocked until this exact version has approved license evidence.")
        service.append_audit_event(
            actor_id="local-user",
            action="model.activation_requested",
            target_type="model_package",
            target_id=package_id,
            details={"version": payload.version},
        )
        try:
            activation = await run_in_threadpool(registry.activate, package_id, payload.version)
        except ModelRegistryError as exc:
            service.append_audit_event(
                actor_id="local-user",
                action="model.activation_failed",
                target_type="model_package",
                target_id=package_id,
                details={"version": payload.version, "reason": str(exc)[:500]},
            )
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        service.append_audit_event(
            actor_id="local-user",
            action="model.activated",
            target_type="model_package",
            target_id=package_id,
            details={"active_version": activation.active_version},
        )
        return {
            "package_id": activation.package_id,
            "active_version": activation.active_version,
            "history": list(activation.history),
            "inference_runtime_reloaded": False,
        }

    @workflow_router.post("/models/{package_id}/rollback", tags=["models"])
    async def rollback_model_version(
        package_id: str,
        service: Annotated[BackendService, Depends(_get_backend_service)],
    ) -> dict[str, Any]:
        """Roll back the active pointer after recording an append-only audit intent."""
        registry = resolve_model_registry()
        current_activation = await run_in_threadpool(registry.get_activation, package_id)
        rollback_target = current_activation.history[-1] if current_activation.history else None
        license_review = (
            service.get_model_license_review(package_id=package_id, version=rollback_target)
            if rollback_target is not None else None
        )
        if license_review is None or license_review.status != "approved":
            raise HTTPException(status_code=409, detail="Model rollback is blocked because the previous version lacks approved license evidence.")
        service.append_audit_event(
            actor_id="local-user",
            action="model.rollback_requested",
            target_type="model_package",
            target_id=package_id,
        )
        try:
            activation = await run_in_threadpool(registry.rollback, package_id)
        except ModelRegistryError as exc:
            service.append_audit_event(
                actor_id="local-user",
                action="model.rollback_failed",
                target_type="model_package",
                target_id=package_id,
                details={"reason": str(exc)[:500]},
            )
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        service.append_audit_event(
            actor_id="local-user",
            action="model.rolled_back",
            target_type="model_package",
            target_id=package_id,
            details={"active_version": activation.active_version},
        )
        return {
            "package_id": activation.package_id,
            "active_version": activation.active_version,
            "history": list(activation.history),
            "inference_runtime_reloaded": False,
        }

    app.include_router(workflow_router)
    return app


def run() -> None:
    """Run the optional local API on loopback only; never expose it to the LAN."""
    import uvicorn

    token = resolve_api_token()
    uvicorn.run(
        create_app(api_token=token),
        host="127.0.0.1",
        port=8765,
        log_config=None,
    )
