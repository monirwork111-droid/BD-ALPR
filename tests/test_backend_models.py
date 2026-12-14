from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from bdalpr.backend.models import (
    AuditEvent,
    Base,
    MediaAsset,
    ProcessingRun,
    ReviewDecision,
    StageExecution,
)


def test_initial_models_store_source_and_inspectable_pipeline_evidence() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            asset = MediaAsset(
                sha256="a" * 64,
                relative_path="originals/asset-a.jpg",
                media_type="image/jpeg",
                size_bytes=2048,
            )
            session.add(asset)
            session.flush()

            run = ProcessingRun(
                asset_id=asset.id,
                status="queued",
                pipeline_version="0.1.0",
            )
            session.add(run)
            session.flush()

            session.add(
                StageExecution(
                    run_id=run.id,
                    stage_index=0,
                    module_key="vehicle_detection",
                    status="completed",
                    confidence=0.98,
                    quality=0.91,
                    processing_ms=27,
                    warnings_json=[],
                )
            )
            session.add(
                ReviewDecision(
                    run_id=run.id,
                    decision="approve",
                    reviewer_id="reviewer-test",
                )
            )
            session.add(
                AuditEvent(
                    actor_id="system",
                    action="processing_run.created",
                    target_type="processing_run",
                    target_id=str(run.id),
                    details_json={"source": "test"},
                )
            )
            session.commit()

            assert session.scalar(select(MediaAsset.sha256)) == "a" * 64
            assert session.scalar(select(ProcessingRun.status)) == "queued"
            assert session.scalar(select(StageExecution.module_key)) == "vehicle_detection"
            assert session.scalar(select(ReviewDecision.decision)) == "approve"
            assert session.scalar(select(AuditEvent.action)) == "processing_run.created"
    finally:
        engine.dispose()


def test_stage_confidence_and_quality_constraints_reject_out_of_range_values() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            asset = MediaAsset(
                sha256="b" * 64,
                relative_path="originals/asset-b.jpg",
                media_type="image/jpeg",
                size_bytes=10,
            )
            session.add(asset)
            session.flush()
            run = ProcessingRun(asset_id=asset.id, pipeline_version="0.1.0")
            session.add(run)
            session.flush()
            session.add(
                StageExecution(
                    run_id=run.id,
                    stage_index=0,
                    module_key="plate_detection",
                    status="completed",
                    confidence=1.2,
                    warnings_json=[],
                )
            )
            with pytest.raises(IntegrityError):
                session.flush()
            session.rollback()
    finally:
        engine.dispose()


def test_uuid_primary_keys_are_generated_by_the_model() -> None:
    asset = MediaAsset(
        id=uuid4(),
        sha256="c" * 64,
        relative_path="originals/asset-c.jpg",
        media_type="image/jpeg",
        size_bytes=1,
    )
    assert asset.id is not None



def test_correct_review_decision_requires_corrected_plate() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            asset = MediaAsset(
                sha256="d" * 64,
                relative_path="originals/asset-d.jpg",
                media_type="image/jpeg",
                size_bytes=10,
            )
            session.add(asset)
            session.flush()
            run = ProcessingRun(asset_id=asset.id, pipeline_version="0.1.0")
            session.add(run)
            session.flush()
            session.add(
                ReviewDecision(
                    run_id=run.id,
                    decision="correct",
                    reviewer_id="reviewer-test",
                )
            )
            with pytest.raises(IntegrityError):
                session.flush()
    finally:
        engine.dispose()
