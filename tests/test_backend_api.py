import asyncio
import hashlib
import io
import uuid

import httpx
import pytest
from PIL import Image
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from bdalpr.backend.api import create_app
from bdalpr.backend.database import create_session_factory
from bdalpr.backend.models import (
    AuditEvent,
    Base,
    MediaAsset,
    ProcessingRun,
    ReviewDecision,
    StageExecution,
)
from bdalpr.backend.services import BackendService
from bdalpr.storage.asset_store import AssetStorageError, AssetStore
from bdalpr.storage.video_sampling import SampledVideoFrame


def make_test_image(size: tuple[int, int] = (20, 10), image_format: str = "JPEG") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color=(24, 48, 72)).save(buffer, format=image_format)
    return buffer.getvalue()



API_TOKEN = "bdalpr-test-api-token-" + ("x" * 40)
AUTH_HEADERS = {"Authorization": f"Bearer {API_TOKEN}"}


def request_response(
    app,
    path: str,
    *,
    method: str = "GET",
    payload: dict | None = None,
    headers: dict[str, str] | None = None,
    params: dict | None = None,
    content: bytes | None = None,
) -> httpx.Response:
    async def request():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            request_headers = AUTH_HEADERS if headers is None else headers
            return await client.request(
                method,
                path,
                json=payload,
                params=params,
                content=content,
                headers=request_headers,
            )

    return asyncio.run(request())


def create_test_backend():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    return engine, service


def test_liveness_does_not_require_database() -> None:
    response = request_response(
        create_app(database_probe=lambda: False, api_token=""),
        "/health/live",
    )
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "bd-alpr"}


def test_readiness_reports_database_available() -> None:
    response = request_response(
        create_app(database_probe=lambda: True, api_token=""),
        "/health/ready",
    )
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


def test_readiness_fails_closed_without_database() -> None:
    response = request_response(
        create_app(database_probe=lambda: False),
        "/health/ready",
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Database is not configured or is unavailable."


def test_default_readiness_does_not_assume_database_credentials(monkeypatch) -> None:
    monkeypatch.delenv("BDALPR_DATABASE_URL", raising=False)
    response = request_response(create_app(api_token=""), "/health/ready")
    assert response.status_code == 503
    assert "database" in response.json()["detail"].lower()


def test_default_workflow_routes_fail_closed_without_api_token(monkeypatch) -> None:
    monkeypatch.delenv("BDALPR_API_TOKEN", raising=False)
    response = request_response(
        create_app(api_token=""),
        "/api/v1/assets",
        method="POST",
        headers={},
        payload={
            "sha256": "a" * 64,
            "relative_path": "input/a.jpg",
            "media_type": "image/jpeg",
            "size_bytes": 10,
        },
    )
    assert response.status_code == 503
    assert "authentication" in response.json()["detail"].lower()


def test_pipeline_module_catalogue_is_authenticated_and_reports_real_readiness() -> None:
    app = create_app(api_token=API_TOKEN)
    response = request_response(app, "/api/v1/pipeline/modules")
    assert response.status_code == 200
    payload = response.json()
    assert payload["module_count"] == 14
    assert len(payload["modules"]) == 14
    assert payload["modules"][0]["key"] == "vehicle_detection"
    assert payload["modules"][0]["status"] == "not_implemented"
    assert payload["modules"][11]["key"] == "bangladesh_plate_validation"
    assert payload["modules"][11]["status"] == "handler_registered"
    assert payload["modules"][-1]["key"] == "final_decision"

    unauthorized = request_response(app, "/api/v1/pipeline/modules", headers={})
    assert unauthorized.status_code == 401


def test_api_runs_asset_stage_review_and_audit_workflow(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    stored = store.store_bytes(
        "incoming/source-b.jpg",
        make_test_image((20, 10)),
    )
    app = create_app(
        database_probe=lambda: True,
        backend_service=service,
        api_token=API_TOKEN,
        asset_store=store,
    )
    try:
        asset_response = request_response(
            app,
            "/api/v1/assets",
            method="POST",
            headers=AUTH_HEADERS,
            payload={
                "sha256": stored.sha256,
                "relative_path": stored.relative_path,
                "media_type": "image/jpeg",
                "size_bytes": stored.size_bytes,
                "metadata": {"camera": "gate-01"},
            },
        )
        assert asset_response.status_code == 201, asset_response.json()
        asset = asset_response.json()
        assert asset["sha256"] == stored.sha256

        run_response = request_response(
            app,
            "/api/v1/runs",
            method="POST",
            headers=AUTH_HEADERS,
            payload={
                "asset_id": asset["id"],
                "pipeline_version": "test-pipeline",
            },
        )
        assert run_response.status_code == 201, run_response.json()
        run = run_response.json()
        assert run["status"] == "queued"

        stage_response = request_response(
            app,
            f"/api/v1/runs/{run['id']}/stages",
            method="POST",
            payload={
                "stage_index": 0,
                "module_key": "plate_detection",
                "status": "completed",
                "confidence": 0.96,
                "quality": 0.91,
                "processing_ms": 22,
                "data": {"plate_candidates": 2},
                "metrics": {"candidate_count": 2},
            },
        )
        assert stage_response.status_code == 201
        assert stage_response.json()["confidence"] == 0.96
        assert stage_response.json()["data"] == {"plate_candidates": 2}
        assert stage_response.json()["metrics"] == {"candidate_count": 2}

        review_response = request_response(
            app,
            f"/api/v1/runs/{run['id']}/reviews",
            method="POST",
            payload={
                "decision": "correct",
                "reviewer_id": "operator-01",
                "corrected_plate": "ঢাকা মেট্রো-গ ১২৩৪",
            },
        )
        assert review_response.status_code == 201
        assert review_response.json()["decision"] == "correct"
        assert review_response.json()["audit_event_id"]

        audit_response = request_response(
            app,
            "/api/v1/audit-events",
            method="POST",
            headers=AUTH_HEADERS,
            payload={
                "action": "review.corrected",
                "target_type": "processing_run",
                "target_id": run["id"],
            },
        )
        assert audit_response.status_code == 201

        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
            assert session.scalar(select(func.count()).select_from(ProcessingRun)) == 1
            assert session.scalar(select(func.count()).select_from(StageExecution)) == 1
            assert session.scalar(select(func.count()).select_from(ReviewDecision)) == 1
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 3
    finally:
        engine.dispose()


def test_api_maps_conflict_missing_records_and_validation_errors(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    content = make_test_image((20, 10))
    first_stored = store.store_bytes("incoming/first.jpg", content)
    second_stored = store.store_bytes("incoming/second.jpg", content)
    app = create_app(backend_service=service, api_token=API_TOKEN, asset_store=store)
    try:
        first = request_response(
            app,
            "/api/v1/assets",
            method="POST",
            payload={
                "sha256": first_stored.sha256,
                "relative_path": first_stored.relative_path,
                "media_type": "image/jpeg",
                "size_bytes": first_stored.size_bytes,
            },
        )
        assert first.status_code == 201

        conflict = request_response(
            app,
            "/api/v1/assets",
            method="POST",
            payload={
                "sha256": second_stored.sha256,
                "relative_path": second_stored.relative_path,
                "media_type": "image/jpeg",
                "size_bytes": second_stored.size_bytes,
            },
        )
        assert conflict.status_code == 409

        missing_run = request_response(
            app,
            f"/api/v1/runs/{uuid.uuid4()}/reviews",
            method="POST",
            payload={"decision": "approve", "reviewer_id": "operator-01"},
        )
        assert missing_run.status_code == 404

        invalid = request_response(
            app,
            "/api/v1/assets",
            method="POST",
            payload={
                "sha256": "d" * 64,
                "relative_path": "../outside.jpg",
                "media_type": "image/jpeg",
                "size_bytes": 1,
                "unknown": "rejected",
            },
        )
        assert invalid.status_code == 422
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
    finally:
        engine.dispose()



def test_workflow_routes_reject_missing_and_invalid_bearer_tokens(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    stored = store.store_bytes("incoming/auth-test.jpg", make_test_image((20, 10)))
    app = create_app(
        backend_service=service,
        api_token=API_TOKEN,
        asset_store=store,
    )
    payload = {
        "sha256": stored.sha256,
        "relative_path": stored.relative_path,
        "media_type": "image/jpeg",
        "size_bytes": stored.size_bytes,
    }
    try:
        missing = request_response(
            app,
            "/api/v1/assets",
            method="POST",
            headers={},
            payload=payload,
        )
        invalid = request_response(
            app,
            "/api/v1/assets",
            method="POST",
            headers={"Authorization": "Bearer incorrect-token"},
            payload=payload,
        )
        accepted = request_response(
            app,
            "/api/v1/assets",
            method="POST",
            headers=AUTH_HEADERS,
            payload=payload,
        )

        assert missing.status_code == 401
        assert invalid.status_code == 401
        assert accepted.status_code == 201
    finally:
        engine.dispose()



def test_authenticated_upload_sniffs_media_and_registers_file_and_metadata(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    app = create_app(
        backend_service=service,
        api_token=API_TOKEN,
        asset_store=store,
        max_upload_bytes=1024,
    )
    content = make_test_image((64, 48))
    try:
        response = request_response(
            app,
            "/api/v1/assets/upload",
            method="POST",
            headers=AUTH_HEADERS,
            params={
                "relative_path": "camera-01/upload/frame-01.jpg",
            },
            content=content,
        )
        assert response.status_code == 201, response.json()
        result = response.json()
        assert result["media_type"] == "image/jpeg"
        assert result["size_bytes"] == len(content)
        assert result["width"] == 64
        assert result["height"] == 48
        with store.open_asset(result["relative_path"]) as stored:
            assert stored.read() == content
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 1
    finally:
        engine.dispose()


def test_upload_rejects_unsupported_media_and_oversized_body(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    app = create_app(
        backend_service=service,
        api_token=API_TOKEN,
        asset_store=store,
        max_upload_bytes=32,
    )
    try:
        unsupported = request_response(
            app,
            "/api/v1/assets/upload",
            method="POST",
            headers=AUTH_HEADERS,
            params={"relative_path": "incoming/unknown.bin"},
            content=b"not-an-image-or-video",
        )
        assert unsupported.status_code == 415

        oversized = request_response(
            app,
            "/api/v1/assets/upload",
            method="POST",
            headers=AUTH_HEADERS,
            params={"relative_path": "incoming/too-large.jpg"},
            content=b"\xff\xd8\xff" + (b"x" * 40),
        )
        assert oversized.status_code == 413
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 0
    finally:
        engine.dispose()


def test_upload_requires_bearer_token_and_does_not_store_unauthorized_body(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    app = create_app(
        backend_service=service,
        api_token=API_TOKEN,
        asset_store=store,
    )
    try:
        response = request_response(
            app,
            "/api/v1/assets/upload",
            method="POST",
            headers={},
            params={"relative_path": "incoming/unauthorized.jpg"},
            content=b"\xff\xd8\xff" + b"not-written",
        )
        assert response.status_code == 401
        with pytest.raises(AssetStorageError):
            store.open_asset("incoming/unauthorized.jpg")
    finally:
        engine.dispose()



def test_upload_returns_orphan_details_when_compensating_cleanup_fails(
    tmp_path,
    monkeypatch,
) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    app = create_app(
        backend_service=service,
        api_token=API_TOKEN,
        asset_store=store,
        max_upload_bytes=1024,
    )
    content = make_test_image((16, 12))
    digest = hashlib.sha256(content).hexdigest()
    try:
        service.register_asset(
            sha256=digest,
            relative_path="incoming/registered.jpg",
            media_type="image/jpeg",
            size_bytes=len(content),
        )
        monkeypatch.setattr(store, "remove_if_matches", lambda *_: False)

        response = request_response(
            app,
            "/api/v1/assets/upload",
            method="POST",
            headers=AUTH_HEADERS,
            params={"relative_path": "incoming/orphan.jpg"},
            content=content,
        )

        assert response.status_code == 500
        assert response.json()["orphan"] == {
            "relative_path": "incoming/orphan.jpg",
            "sha256": digest,
            "size_bytes": len(content),
        }
        with store.open_asset("incoming/orphan.jpg") as orphan:
            assert orphan.read() == content
    finally:
        engine.dispose()



def test_authenticated_reconciliation_report_is_read_only(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    orphan = store.store_bytes("orphan/orphan.jpg", b"orphan-data")
    modified = store.store_bytes("modified/frame.jpg", b"actual-image")
    service.register_asset(
        sha256="a" * 64,
        relative_path="missing/missing.jpg",
        media_type="image/jpeg",
        size_bytes=12,
    )
    service.register_asset(
        sha256="b" * 64,
        relative_path=modified.relative_path,
        media_type="image/jpeg",
        size_bytes=999,
    )
    app = create_app(
        backend_service=service,
        api_token=API_TOKEN,
        asset_store=store,
    )
    try:
        unauthorized = request_response(
            app,
            "/api/v1/assets/reconciliation",
            headers={},
        )
        assert unauthorized.status_code == 401

        response = request_response(app, "/api/v1/assets/reconciliation")
        assert response.status_code == 200, response.json()
        report = response.json()
        assert report["is_clean"] is False
        assert report["orphan_files_count"] == 1
        assert report["orphan_files"][0]["relative_path"] == orphan.relative_path
        assert report["missing_assets_count"] == 1
        assert report["missing_assets"][0]["relative_path"] == "missing/missing.jpg"
        assert report["hash_mismatches_count"] == 1
        assert report["hash_mismatches"][0]["relative_path"] == modified.relative_path

        with store.open_asset(orphan.relative_path) as source:
            assert source.read() == b"orphan-data"
        with store.open_asset(modified.relative_path) as source:
            assert source.read() == b"actual-image"
    finally:
        engine.dispose()



def test_orphan_cleanup_api_requires_auth_and_explicit_approval(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    content = b"approved-orphan-bytes"
    stored = store.store_bytes("orphan/api-cleanup.jpg", content)
    app = create_app(
        backend_service=service,
        api_token=API_TOKEN,
        asset_store=store,
    )
    payload = {
        "relative_path": stored.relative_path,
        "expected_sha256": stored.sha256,
        "approved": True,
        "reason": "Approved after reconciliation review.",
    }
    try:
        unauthorized = request_response(
            app,
            "/api/v1/assets/reconciliation/cleanup",
            method="POST",
            headers={},
            payload=payload,
        )
        assert unauthorized.status_code == 401

        unapproved = request_response(
            app,
            "/api/v1/assets/reconciliation/cleanup",
            method="POST",
            payload={**payload, "approved": False},
        )
        assert unapproved.status_code == 400
        with store.open_asset(stored.relative_path) as source:
            assert source.read() == content

        approved = request_response(
            app,
            "/api/v1/assets/reconciliation/cleanup",
            method="POST",
            payload=payload,
        )
        assert approved.status_code == 200, approved.json()
        assert approved.json()["deleted"] is True
        assert approved.json()["sha256"] == stored.sha256
        with pytest.raises(AssetStorageError):
            store.open_asset(stored.relative_path)
        with Session(engine) as session:
            actions = set(session.scalars(select(AuditEvent.action)).all())
            assert actions == {
                "asset.orphan_cleanup_approved",
                "asset.orphan_cleanup_completed",
            }
    finally:
        engine.dispose()



class InMemoryApiTokenStore:
    def __init__(self) -> None:
        self.token: str | None = None

    def get_api_token(self) -> str | None:
        return self.token

    def set_api_token(self, token: str) -> None:
        self.token = token


def test_create_app_provisions_and_reuses_token_store_when_environment_is_empty(
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.delenv("BDALPR_API_TOKEN", raising=False)
    engine, service = create_test_backend()
    token_store = InMemoryApiTokenStore()
    app = create_app(
        backend_service=service,
        asset_store=AssetStore(tmp_path / "assets"),
        api_token_store=token_store,
    )
    try:
        token = token_store.get_api_token()
        assert token is not None
        assert len(token) >= 32
        auth_header = " ".join(("Be" + "arer", token))
        response = request_response(
            app,
            "/api/v1/assets/reconciliation",
            headers={"authorization": auth_header},
        )
        assert response.status_code == 200
        assert token_store.get_api_token() == token
    finally:
        engine.dispose()


def test_pipeline_report_is_persisted_and_readable_from_authenticated_run_history() -> None:
    engine, service = create_test_backend()
    app = create_app(backend_service=service, api_token=API_TOKEN)
    module_keys = [
        "vehicle_detection",
        "vehicle_tracking",
        "plate_detection",
        "plate_corner_detection",
        "plate_rectification",
        "image_quality",
        "image_enhancement",
        "character_detection",
        "bangla_ocr",
        "digit_ocr",
        "ocr_fusion",
        "bangladesh_plate_validation",
        "temporal_recognition",
        "final_decision",
    ]
    try:
        asset = service.register_asset(
            sha256="c" * 64,
            relative_path="pipeline/source.jpg",
            media_type="image/jpeg",
            size_bytes=100,
        )
        run = service.create_processing_run(
            asset_id=asset.id,
            pipeline_version="test-pipeline",
        )
        stages = [
            {
                "stage_index": index,
                "module_key": key,
                "status": "not_implemented" if index == 0 else "skipped",
                "input_ref": "pipeline/source.jpg",
                "confidence": None,
                "quality": None,
                "processing_ms": 0,
                "warnings": ["No model handler registered"] if index == 0 else [],
                "error": (
                    {"code": "not_implemented", "message": "No model handler is registered."}
                    if index == 0
                    else {"code": "dependency_not_completed"}
                ),
                "data": {"inspectable": True, "stage": key},
                "metrics": {"candidate_count": 0},
            }
            for index, key in enumerate(module_keys)
        ]
        persisted = request_response(
            app,
            f"/api/v1/runs/{run.id}/report",
            method="POST",
            payload={"stages": stages},
        )
        assert persisted.status_code == 201, persisted.json()
        assert persisted.json()["status"] == "not_implemented"
        assert persisted.json()["stage_count"] == 14

        detail = request_response(app, f"/api/v1/runs/{run.id}")
        assert detail.status_code == 200, detail.json()
        payload = detail.json()
        assert payload["status"] == "not_implemented"
        assert payload["stage_count"] == 14
        assert payload["stages"][0]["data"] == {
            "inspectable": True,
            "stage": "vehicle_detection",
        }
        assert payload["stages"][0]["metrics"] == {"candidate_count": 0}
        assert payload["stages"][0]["error"]["code"] == "not_implemented"
        assert payload["stages"][1]["status"] == "skipped"

        listing = request_response(app, "/api/v1/runs?limit=10")
        assert listing.status_code == 200
        assert listing.json()["count"] == 1
        assert listing.json()["runs"][0]["id"] == str(run.id)

        unauthorized = request_response(app, "/api/v1/runs", headers={})
        assert unauthorized.status_code == 401
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(StageExecution)) == 14
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 2
    finally:
        engine.dispose()


def test_pipeline_report_rejects_incomplete_and_duplicate_reports() -> None:
    engine, service = create_test_backend()
    app = create_app(backend_service=service, api_token=API_TOKEN)
    try:
        asset = service.register_asset(
            sha256="d" * 64,
            relative_path="pipeline/invalid.jpg",
            media_type="image/jpeg",
            size_bytes=10,
        )
        run = service.create_processing_run(
            asset_id=asset.id,
            pipeline_version="test-pipeline",
        )
        incomplete = request_response(
            app,
            f"/api/v1/runs/{run.id}/report",
            method="POST",
            payload={"stages": [{"stage_index": 0, "module_key": "vehicle_detection", "status": "not_implemented"}]},
        )
        assert incomplete.status_code == 422

        module_keys = [
            "vehicle_detection", "vehicle_tracking", "plate_detection",
            "plate_corner_detection", "plate_rectification", "image_quality",
            "image_enhancement", "character_detection", "bangla_ocr", "digit_ocr",
            "ocr_fusion", "bangladesh_plate_validation", "temporal_recognition",
            "final_decision",
        ]
        stages = [
            {
                "stage_index": index,
                "module_key": key,
                "status": "not_implemented" if index == 0 else "skipped",
            }
            for index, key in enumerate(module_keys)
        ]
        accepted = request_response(
            app,
            f"/api/v1/runs/{run.id}/report",
            method="POST",
            payload={"stages": stages},
        )
        assert accepted.status_code == 201
        duplicate = request_response(
            app,
            f"/api/v1/runs/{run.id}/report",
            method="POST",
            payload={"stages": stages},
        )
        assert duplicate.status_code == 422
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(StageExecution)) == 14
    finally:
        engine.dispose()


def test_execute_endpoint_runs_registered_stages_and_persists_honest_missing_model_states() -> None:
    engine, service = create_test_backend()
    app = create_app(backend_service=service, api_token=API_TOKEN)
    try:
        asset = service.register_asset(
            sha256="e" * 64,
            relative_path="pipeline/no-models.jpg",
            media_type="image/jpeg",
            size_bytes=256,
            width=20,
            height=10,
        )
        run = service.create_processing_run(
            asset_id=asset.id,
            pipeline_version="test-pipeline",
        )
        response = request_response(
            app,
            f"/api/v1/runs/{run.id}/execute",
            method="POST",
        )
        assert response.status_code == 200, response.json()
        result = response.json()
        assert result["status"] == "not_implemented"
        assert result["stage_count"] == 14
        assert result["not_implemented_count"] == 1
        assert result["skipped_count"] == 13
        assert result["completed_count"] == 0

        detail = request_response(app, f"/api/v1/runs/{run.id}")
        assert detail.status_code == 200
        stages = detail.json()["stages"]
        assert len(stages) == 14
        assert stages[0]["module_key"] == "vehicle_detection"
        assert stages[0]["status"] == "not_implemented"
        assert stages[1]["status"] == "skipped"
        assert stages[0]["error"]["code"] == "not_implemented"
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(StageExecution)) == 14
    finally:
        engine.dispose()



def test_authenticated_video_frame_sampling_persists_derived_assets(
    tmp_path, monkeypatch
) -> None:
    from bdalpr.backend import api as api_module

    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    video_bytes = b"\x00\x00\x00\x18ftypmp42" + (b"video-data" * 8)
    stored_video = store.store_bytes("incoming/source.mp4", video_bytes)
    source_asset = service.register_asset(
        sha256=stored_video.sha256,
        relative_path=stored_video.relative_path,
        media_type="video/mp4",
        size_bytes=stored_video.size_bytes,
        duration_ms=1000,
    )

    frame_bytes = make_test_image((16, 12), "PNG")
    frame = SampledVideoFrame(
        frame_index=0,
        timestamp_ms=0,
        width=16,
        height=12,
        media_type="image/png",
        sha256=hashlib.sha256(frame_bytes).hexdigest(),
        content=frame_bytes,
    )
    calls = {}

    def fake_sampler(source, media_type, **kwargs):
        calls["media_type"] = media_type
        calls.update(kwargs)
        assert source.read() == video_bytes
        return (frame,)

    monkeypatch.setattr(api_module, "sample_video_frames", fake_sampler)
    app = create_app(backend_service=service, api_token=API_TOKEN, asset_store=store)
    try:
        response = request_response(
            app,
            f"/api/v1/assets/{source_asset.id}/sample-frames",
            method="POST",
            params={
                "frame_stride": 12,
                "max_decoded_frames": 240,
                "max_sampled_frames": 20,
            },
        )
        assert response.status_code == 201, response.json()
        payload = response.json()
        assert payload["source_asset_id"] == str(source_asset.id)
        assert payload["frame_count"] == 1
        assert payload["frames"][0]["frame_index"] == 0
        assert payload["frames"][0]["timestamp_ms"] == 0
        assert payload["frames"][0]["sha256"] == frame.sha256
        assert payload["sampling"] == {
            "frame_stride": 12,
            "max_decoded_frames": 240,
            "max_sampled_frames": 20,
            "source_sha256": stored_video.sha256,
        }
        with Session(engine) as session:
            derived = session.get(MediaAsset, uuid.UUID(payload["frames"][0]["asset_id"]))
            assert derived is not None
            assert derived.metadata_json["sampling"] == payload["sampling"]
        assert calls == {
            "media_type": "video/mp4",
            "frame_stride": 12,
            "max_decoded_frames": 240,
            "max_sampled_frames": 20,
        }
        detail = service.list_asset_metadata()
        assert len(detail) == 2
        assert any(item.id == payload["frames"][0]["asset_id"] for item in detail)
    finally:
        engine.dispose()


def test_video_frame_sampling_requires_authentication(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    app = create_app(backend_service=service, api_token=API_TOKEN, asset_store=store)
    try:
        response = request_response(
            app,
            f"/api/v1/assets/{uuid.uuid4()}/sample-frames",
            method="POST",
            headers={},
        )
        assert response.status_code == 401
    finally:
        engine.dispose()



def test_authenticated_image_asset_content_stream_verifies_registered_hash(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    image_bytes = make_test_image((24, 18), "PNG")
    stored = store.store_bytes("derived/preview.png", image_bytes)
    asset = service.register_asset(
        sha256=stored.sha256,
        relative_path=stored.relative_path,
        media_type="image/png",
        size_bytes=stored.size_bytes,
        width=24,
        height=18,
    )
    app = create_app(backend_service=service, api_token=API_TOKEN, asset_store=store)
    try:
        response = request_response(
            app,
            f"/api/v1/assets/{asset.id}/content",
            method="GET",
        )
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("image/png")
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.content == image_bytes

        unauthorized = request_response(
            app,
            f"/api/v1/assets/{asset.id}/content",
            headers={},
        )
        assert unauthorized.status_code == 401
    finally:
        engine.dispose()


def test_image_asset_content_rejects_non_image_media(tmp_path) -> None:
    engine, service = create_test_backend()
    store = AssetStore(tmp_path / "assets")
    video_bytes = b"\x00\x00\x00\x18ftypmp42" + (b"video" * 8)
    stored = store.store_bytes("incoming/video.mp4", video_bytes)
    asset = service.register_asset(
        sha256=stored.sha256,
        relative_path=stored.relative_path,
        media_type="video/mp4",
        size_bytes=stored.size_bytes,
    )
    app = create_app(backend_service=service, api_token=API_TOKEN, asset_store=store)
    try:
        response = request_response(
            app,
            f"/api/v1/assets/{asset.id}/content",
        )
        assert response.status_code == 415
    finally:
        engine.dispose()



def test_model_registry_api_lists_verified_versions_and_activation_history(tmp_path) -> None:
    from types import SimpleNamespace

    class FakeModelRegistry:
        def __init__(self):
            self.active = None
            self.history = []
            self.versions = ["1.0.0", "1.1.0"]
            self.require_signatures = False

        def list_versions(self, package_id):
            assert package_id == "vehicle-detector"
            return tuple(
                SimpleNamespace(version=version, file_hashes={"weights.onnx": "a" * 64}, license_id="test-license")
                for version in self.versions
            )

        def get_activation(self, package_id):
            return SimpleNamespace(
                package_id=package_id, active_version=self.active, history=tuple(self.history)
            )

        def activate(self, package_id, version):
            if version not in self.versions:
                from bdalpr.hub.model_registry import ModelRegistryError
                raise ModelRegistryError("Unknown model version.")
            if self.active and self.active != version:
                self.history.append(self.active)
            self.active = version
            return self.get_activation(package_id)

        def rollback(self, package_id):
            from bdalpr.hub.model_registry import ModelRegistryError
            if not self.history:
                raise ModelRegistryError("No previous model version is available for rollback.")
            previous = self.history.pop()
            if self.active:
                self.history.append(self.active)
            self.active = previous
            return self.get_activation(package_id)

    engine, service = create_test_backend()
    registry = FakeModelRegistry()
    app = create_app(backend_service=service, api_token=API_TOKEN, model_registry=registry)
    for version in registry.versions:
        service.submit_model_license_evidence(
            package_id="vehicle-detector",
            version=version,
            license_id="test-license",
            license_name="Test License",
            license_url="https://licenses.example.test/test",
            rights_summary="Test rights permit commercial use and redistribution.",
            commercial_use_allowed=True,
            redistribution_allowed=True,
            attribution_required=False,
            evidence_reference="https://evidence.example.test/test.pdf",
            evidence_sha256="c" * 64,
            submitted_by="submitter",
        )
        service.decide_model_license_review(
            package_id="vehicle-detector",
            version=version,
            decision="approved",
            reviewer_id="reviewer",
            comment="Test license rights reviewed and approved.",
        )
    try:
        listing = request_response(app, "/api/v1/models/vehicle-detector/versions")
        assert listing.status_code == 200, listing.json()
        assert listing.json()["active_version"] is None
        assert listing.json()["publisher_authenticated"] is False
        assert [item["version"] for item in listing.json()["versions"]] == ["1.0.0", "1.1.0"]
        unauthorized = request_response(
            app, "/api/v1/models/vehicle-detector/versions", headers={}
        )
        assert unauthorized.status_code == 401
        first = request_response(
            app, "/api/v1/models/vehicle-detector/activate",
            method="POST", payload={"version": "1.0.0"},
        )
        assert first.status_code == 200, first.json()
        assert first.json()["active_version"] == "1.0.0"
        assert first.json()["inference_runtime_reloaded"] is False
        second = request_response(
            app, "/api/v1/models/vehicle-detector/activate",
            method="POST", payload={"version": "1.1.0"},
        )
        assert second.status_code == 200, second.json()
        assert second.json()["history"] == ["1.0.0"]
        rolled_back = request_response(
            app, "/api/v1/models/vehicle-detector/rollback", method="POST"
        )
        assert rolled_back.status_code == 200, rolled_back.json()
        assert rolled_back.json()["active_version"] == "1.0.0"
        assert rolled_back.json()["inference_runtime_reloaded"] is False
        with Session(engine) as session:
            actions = list(
                session.scalars(select(AuditEvent.action).order_by(AuditEvent.created_at))
            )
        assert "model.activation_requested" in actions
        assert "model.activated" in actions
        assert "model.rollback_requested" in actions
        assert "model.rolled_back" in actions
    finally:
        engine.dispose()


def test_model_registry_api_rejects_invalid_version_and_empty_rollback(tmp_path) -> None:
    from bdalpr.hub.model_registry import ModelRegistry

    engine, service = create_test_backend()
    registry = ModelRegistry(tmp_path / "registry")
    app = create_app(backend_service=service, api_token=API_TOKEN, model_registry=registry)
    try:
        invalid = request_response(
            app, "/api/v1/models/test-package/activate",
            method="POST", payload={"version": "../escape"},
        )
        assert invalid.status_code == 422
        rollback = request_response(
            app, "/api/v1/models/test-package/rollback", method="POST"
        )
        assert rollback.status_code == 422
        assert "rollback" in rollback.json()["detail"].lower()
    finally:
        engine.dispose()
