import io
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from bdalpr.backend.database import create_session_factory
from bdalpr.backend.models import (
    AuditEvent,
    Base,
    MediaAsset,
    ProcessingRun,
    ReviewDecision,
    StageExecution,
)
from bdalpr.backend.repositories import AssetConflictError, RecordNotFoundError, RepositoryError
from bdalpr.backend.services import BackendService
from bdalpr.storage.asset_store import AssetStorageError, AssetStore


def test_backend_service_commits_complete_workflow_records() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    try:
        asset = service.register_asset(
            sha256="e" * 64,
            relative_path="originals/asset-e.jpg",
            media_type="image/jpeg",
            size_bytes=512,
        )
        run = service.create_processing_run(
            asset_id=asset.id,
            pipeline_version="0.1.0",
        )
        stage = service.record_stage_execution(
            run_id=run.id,
            stage_index=0,
            module_key="plate_detection",
            status="completed",
            confidence=0.95,
            quality=0.90,
        )
        review = service.record_review_decision(
            run_id=run.id,
            decision="approve",
            reviewer_id="reviewer-01",
        )
        audit = service.append_audit_event(
            actor_id="reviewer-01",
            action="review.approved",
            target_type="processing_run",
            target_id=str(run.id),
            details={"review_id": str(review.id)},
        )

        assert asset.id is not None
        assert run.id is not None
        assert stage.run_id == run.id
        assert review.run_id == run.id
        assert audit.target_id == str(run.id)

        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
            assert session.scalar(select(func.count()).select_from(ProcessingRun)) == 1
            assert session.scalar(select(func.count()).select_from(StageExecution)) == 1
            assert session.scalar(select(func.count()).select_from(ReviewDecision)) == 1
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 1
    finally:
        engine.dispose()


def test_backend_service_rolls_back_failed_operation() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    try:
        with pytest.raises(RecordNotFoundError):
            service.create_processing_run(
                asset_id=uuid4(),
                pipeline_version="0.1.0",
            )
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(ProcessingRun)) == 0

        asset = service.register_asset(
            sha256="f" * 64,
            relative_path="originals/asset-f.jpg",
            media_type="image/jpeg",
            size_bytes=1,
        )
        with pytest.raises(RepositoryError):
            service.record_review_decision(
                run_id=uuid4(),
                decision="approve",
                reviewer_id="reviewer-01",
            )
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
            assert session.scalar(select(func.count()).select_from(ReviewDecision)) == 0
            assert session.get(MediaAsset, asset.id) is not None
    finally:
        engine.dispose()


def test_backend_service_rejects_expiring_session_factory() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    try:
        default_factory = sessionmaker(bind=engine)
        with pytest.raises(ValueError, match="create_session_factory"):
            BackendService(default_factory)
    finally:
        engine.dispose()



def test_review_and_audit_are_committed_in_one_transaction() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    try:
        asset = service.register_asset(
            sha256="9" * 64,
            relative_path="originals/asset-review.jpg",
            media_type="image/jpeg",
            size_bytes=128,
        )
        run = service.create_processing_run(
            asset_id=asset.id,
            pipeline_version="0.1.0",
        )

        review, audit = service.record_review_decision_with_audit(
            run_id=run.id,
            decision="correct",
            reviewer_id="reviewer-atomic",
            corrected_plate="ঢাকা মেট্রো-গ ১২৩৪",
        )

        assert audit.action == "review.correct"
        assert audit.actor_id == "local-user"
        assert audit.target_type == "processing_run"
        assert audit.target_id == str(run.id)
        assert audit.details_json["reviewer_id"] == "reviewer-atomic"
        assert audit.details_json["review_id"] == str(review.id)
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(ReviewDecision)) == 1
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 1
    finally:
        engine.dispose()



def test_ingest_asset_commits_metadata_and_file_together(tmp_path) -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    store = AssetStore(tmp_path / "assets")
    try:
        asset, audit = service.ingest_asset(
            asset_store=store,
            source=io.BytesIO(b"source-image-bytes"),
            relative_path="incoming/camera-01/frame-0001.jpg",
            media_type="image/jpeg",
            width=1920,
            height=1080,
            metadata={"camera": "camera-01"},
        )

        assert asset.sha256 == audit.details_json["sha256"]
        assert audit.action == "asset.ingested"
        with store.open_asset(asset.relative_path) as stored:
            assert stored.read() == b"source-image-bytes"
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 1
    finally:
        engine.dispose()


def test_ingest_asset_removes_file_when_database_registration_fails(tmp_path) -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    store = AssetStore(tmp_path / "assets")
    try:
        service.register_asset(
            sha256="9" * 64,
            relative_path="incoming/conflict.bin",
            media_type="application/octet-stream",
            size_bytes=1,
        )

        with pytest.raises(AssetConflictError, match="already assigned"):
            service.ingest_asset(
                asset_store=store,
                source=io.BytesIO(b"new-content"),
                relative_path="incoming/conflict.bin",
                media_type="application/octet-stream",
            )

        with pytest.raises(AssetStorageError):
            store.open_asset("incoming/conflict.bin")
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 0
    finally:
        engine.dispose()
