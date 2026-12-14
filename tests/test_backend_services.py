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
from bdalpr.backend.repositories import RecordNotFoundError, RepositoryError
from bdalpr.backend.services import BackendService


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
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 2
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
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 2
    finally:
        engine.dispose()


def test_pipeline_report_persists_all_stage_payloads_and_finalizes_run_atomically() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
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
            sha256="1" * 64,
            relative_path="pipeline/asset.jpg",
            media_type="image/jpeg",
            size_bytes=42,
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
                "data": {"module": key},
                "metrics": {"observations": 0},
                "warnings": [],
                "error": {"code": "not_implemented"} if index == 0 else None,
            }
            for index, key in enumerate(module_keys)
        ]
        completed = service.persist_pipeline_report(run_id=run.id, stages=stages)
        assert completed.status == "not_implemented"
        assert completed.finished_at is not None

        detail = service.get_processing_run(run.id)
        assert len(detail.stages) == 14
        assert detail.stages[0].data_json == {"module": "vehicle_detection"}
        assert detail.stages[0].metrics_json == {"observations": 0}
        assert detail.stages[0].status == "not_implemented"
        assert detail.stages[-1].status == "skipped"
        assert service.list_processing_runs(limit=10)[0][0].id == run.id

        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(StageExecution)) == 14
            actions = list(session.scalars(select(AuditEvent.action)).all())
            assert actions.count("pipeline.report_persisted") == 1
    finally:
        engine.dispose()


def test_pipeline_report_and_audit_roll_back_together_on_invalid_actor() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    module_keys = [
        "vehicle_detection", "vehicle_tracking", "plate_detection",
        "plate_corner_detection", "plate_rectification", "image_quality",
        "image_enhancement", "character_detection", "bangla_ocr", "digit_ocr",
        "ocr_fusion", "bangladesh_plate_validation", "temporal_recognition",
        "final_decision",
    ]
    try:
        asset = service.register_asset(
            sha256="2" * 64,
            relative_path="pipeline/rollback.jpg",
            media_type="image/jpeg",
            size_bytes=12,
        )
        run = service.create_processing_run(asset_id=asset.id, pipeline_version="test")
        stages = [
            {
                "stage_index": index,
                "module_key": key,
                "status": "not_implemented" if index == 0 else "skipped",
            }
            for index, key in enumerate(module_keys)
        ]
        with pytest.raises(RepositoryError):
            service.persist_pipeline_report(
                run_id=run.id,
                stages=stages,
                actor_id="",
            )
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(StageExecution)) == 0
            assert session.get(ProcessingRun, run.id).status == "queued"
            actions = list(session.scalars(select(AuditEvent.action)).all())
            assert "pipeline.report_persisted" not in actions
    finally:
        engine.dispose()



def test_identical_derived_frame_tracks_each_source_video_provenance() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    try:
        first_source = str(uuid4())
        second_source = str(uuid4())
        sampling = {"frame_stride": 30, "source_sha256": "a" * 64}
        first = service.register_asset(
            sha256="b" * 64,
            relative_path="derived/video-frames/frame-" + ("b" * 64) + ".png",
            media_type="image/png",
            size_bytes=128,
            width=16,
            height=12,
            metadata={
                "asset_kind": "derived_video_frame",
                "source_asset_id": first_source,
                "frame_index": 0,
                "timestamp_ms": 0,
                "sampling": sampling,
            },
        )
        second = service.register_asset(
            sha256="b" * 64,
            relative_path="derived/video-frames/frame-" + ("b" * 64) + ".png",
            media_type="image/png",
            size_bytes=128,
            width=16,
            height=12,
            metadata={
                "asset_kind": "derived_video_frame",
                "source_asset_id": second_source,
                "frame_index": 12,
                "timestamp_ms": 400,
                "sampling": {"frame_stride": 12, "source_sha256": "c" * 64},
            },
        )

        assert first.id == second.id
        assert set(second.metadata_json["source_asset_ids"]) == {
            first_source,
            second_source,
        }
        assert len(second.metadata_json["derivations"]) == 2
        assert {item["source_asset_id"] for item in second.metadata_json["derivations"]} == {
            first_source,
            second_source,
        }
        with Session(engine) as session:
            actions = list(session.scalars(select(AuditEvent.action)).all())
            assert actions.count("asset.registered") == 1
            assert actions.count("asset.derived_frame_linked") == 1
    finally:
        engine.dispose()


def test_pipeline_report_rejects_unregistered_stage_visualization_asset_atomically() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    module_keys = [
        "vehicle_detection", "vehicle_tracking", "plate_detection",
        "plate_corner_detection", "plate_rectification", "image_quality",
        "image_enhancement", "character_detection", "bangla_ocr", "digit_ocr",
        "ocr_fusion", "bangladesh_plate_validation", "temporal_recognition",
        "final_decision",
    ]
    try:
        asset = service.register_asset(
            sha256="3" * 64,
            relative_path="pipeline/evidence-source.jpg",
            media_type="image/jpeg",
            size_bytes=24,
        )
        run = service.create_processing_run(asset_id=asset.id, pipeline_version="test")
        stages = [
            {
                "stage_index": index,
                "module_key": key,
                "status": "completed",
                "data": {},
            }
            for index, key in enumerate(module_keys)
        ]
        stages[0]["data"] = {
            "visualization": {
                "schema_version": 1,
                "coordinate_space": "normalized",
                "image_asset_id": str(uuid4()),
                "image_sha256": "4" * 64,
                "boxes": [],
                "polygons": [],
                "keypoints": [],
            }
        }
        with pytest.raises(RecordNotFoundError, match="visualization image asset"):
            service.persist_pipeline_report(run_id=run.id, stages=stages)

        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(StageExecution)) == 0
            assert session.get(ProcessingRun, run.id).status == "queued"
    finally:
        engine.dispose()



def test_model_license_approval_requires_commercial_redistribution_rights_and_audits() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    try:
        service.submit_model_license_evidence(
            package_id="vehicle-detector",
            version="1.0.0",
            license_id="restricted",
            license_name="Research Only",
            license_url="https://licenses.example.test/research",
            rights_summary="Research-only permission without commercial redistribution rights.",
            commercial_use_allowed=False,
            redistribution_allowed=False,
            attribution_required=True,
            evidence_reference="https://evidence.example.test/research.pdf",
            evidence_sha256="d" * 64,
            submitted_by="submitter-01",
        )
        with pytest.raises(ValueError, match="commercial-use and redistribution"):
            service.decide_model_license_review(
                package_id="vehicle-detector",
                version="1.0.0",
                decision="approved",
                reviewer_id="reviewer-01",
                comment="Reviewed but rights do not cover distribution.",
            )
        pending = service.get_model_license_review(package_id="vehicle-detector", version="1.0.0")
        assert pending is not None and pending.status == "pending"
        rejected = service.decide_model_license_review(
            package_id="vehicle-detector",
            version="1.0.0",
            decision="rejected",
            reviewer_id="reviewer-01",
            comment="Rights do not permit commercial redistribution.",
        )
        assert rejected.status == "rejected"
        with Session(engine) as session:
            actions = list(session.scalars(select(AuditEvent.action)))
        assert "model.license_rejected" in actions
        assert "model.license_approved" not in actions
    finally:
        engine.dispose()
