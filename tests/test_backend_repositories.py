from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from bdalpr.backend.models import (
    AuditEvent,
    Base,
    MediaAsset,
    ReviewDecision,
)
from bdalpr.backend.repositories import (
    AssetConflictError,
    AssetValidationError,
    RecordNotFoundError,
    RepositoryError,
    append_audit_event,
    create_processing_run,
    normalize_relative_asset_path,
    record_review_decision,
    record_stage_execution,
    register_asset,
)


@pytest.fixture
def session():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as selected:
        yield selected
        selected.rollback()
    engine.dispose()


def register_sample_asset(session: Session) -> MediaAsset:
    return register_asset(
        session,
        sha256="a" * 64,
        relative_path="originals/camera-01/frame-0001.jpg",
        media_type="image/jpeg",
        size_bytes=4096,
        width=1920,
        height=1080,
        metadata={"source": "test"},
    )


@pytest.mark.parametrize(
    "value",
    [
        "",
        "/absolute/file.jpg",
        "../outside.jpg",
        "images/../../outside.jpg",
        "C:/outside.jpg",
        "C:\\outside.jpg",
        "images//empty-segment.jpg",
        "images/./dot-segment.jpg",
        "images/" + chr(0) + "bad.jpg",
        "CON",
        "folder/NUL.txt",
        "folder/LPT1.csv",
        "folder/trailing. ",
    ],
)
def test_relative_asset_path_rejects_absolute_and_traversal(value: str) -> None:
    with pytest.raises(AssetValidationError):
        normalize_relative_asset_path(value)


def test_relative_asset_path_normalizes_windows_separators() -> None:
    assert normalize_relative_asset_path("images\\camera-1\\frame.jpg") == (
        "images/camera-1/frame.jpg"
    )


def test_asset_registration_is_idempotent_and_transaction_scoped(session: Session) -> None:
    asset = register_sample_asset(session)
    duplicate = register_sample_asset(session)

    assert duplicate.id == asset.id
    assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
    assert session.in_transaction()
    session.rollback()
    assert session.scalar(select(func.count()).select_from(MediaAsset)) == 0


def test_asset_hash_and_path_conflicts_are_rejected(session: Session) -> None:
    register_sample_asset(session)

    with pytest.raises(AssetConflictError, match="another path"):
        register_asset(
            session,
            sha256="a" * 64,
            relative_path="originals/other.jpg",
            media_type="image/jpeg",
            size_bytes=100,
        )

    with pytest.raises(AssetConflictError, match="another asset"):
        register_asset(
            session,
            sha256="b" * 64,
            relative_path="originals/camera-01/frame-0001.jpg",
            media_type="image/jpeg",
            size_bytes=100,
        )


def test_asset_metadata_validation_rejects_invalid_hash_and_dimensions(session: Session) -> None:
    with pytest.raises(AssetValidationError):
        register_asset(
            session,
            sha256="ABC",
            relative_path="originals/file.jpg",
            media_type="image/jpeg",
            size_bytes=10,
        )
    with pytest.raises(AssetValidationError):
        register_asset(
            session,
            sha256="c" * 64,
            relative_path="originals/file.jpg",
            media_type="image/jpeg",
            size_bytes=10,
            width=0,
        )


def test_processing_run_and_stage_evidence_are_recorded(session: Session) -> None:
    asset = register_sample_asset(session)
    run = create_processing_run(
        session,
        asset_id=asset.id,
        pipeline_version="0.1.0",
        metadata={"source": "unit-test"},
    )
    stage = record_stage_execution(
        session,
        run_id=run.id,
        stage_index=0,
        module_key="vehicle_detection",
        status="completed",
        confidence=0.98,
        quality=0.92,
        processing_ms=25,
        warnings=[{"code": "LOW_LIGHT", "message": "Image is dim."}],
    )

    assert run.status == "queued"
    assert stage.confidence == 0.98
    assert stage.warnings_json[0]["code"] == "LOW_LIGHT"


def test_repository_rejects_missing_parent_and_invalid_stage_metrics(session: Session) -> None:
    with pytest.raises(RecordNotFoundError):
        create_processing_run(
            session,
            asset_id=uuid4(),
            pipeline_version="0.1.0",
        )

    asset = register_sample_asset(session)
    run = create_processing_run(session, asset_id=asset.id, pipeline_version="0.1.0")
    with pytest.raises(RepositoryError, match="confidence"):
        record_stage_execution(
            session,
            run_id=run.id,
            stage_index=0,
            module_key="plate_detection",
            status="completed",
            confidence=1.5,
        )


def test_review_and_audit_records_are_appended(session: Session) -> None:
    asset = register_sample_asset(session)
    run = create_processing_run(session, asset_id=asset.id, pipeline_version="0.1.0")
    review = record_review_decision(
        session,
        run_id=run.id,
        decision="correct",
        reviewer_id="operator-01",
        corrected_plate="ঢাকা-মেট্রো-গ",
    )
    audit = append_audit_event(
        session,
        actor_id="operator-01",
        action="review.corrected",
        target_type="processing_run",
        target_id=str(run.id),
        details={"review_id": str(review.id)},
    )

    assert review.corrected_plate == "ঢাকা-মেট্রো-গ"
    assert audit.action == "review.corrected"
    assert session.scalar(select(func.count()).select_from(ReviewDecision)) == 1
    assert session.scalar(select(func.count()).select_from(AuditEvent)) == 1


def test_review_correction_requires_corrected_plate(session: Session) -> None:
    asset = register_sample_asset(session)
    run = create_processing_run(session, asset_id=asset.id, pipeline_version="0.1.0")
    with pytest.raises(RepositoryError, match="corrected plate"):
        record_review_decision(
            session,
            run_id=run.id,
            decision="correct",
            reviewer_id="operator-01",
        )


def test_stage_visualization_requires_registered_image_and_matching_sha256(session: Session) -> None:
    asset = register_sample_asset(session)
    run = create_processing_run(session, asset_id=asset.id, pipeline_version="0.1.0")
    evidence = {
        "schema_version": 1,
        "coordinate_space": "normalized",
        "image_asset_id": str(asset.id),
        "image_sha256": asset.sha256,
        "boxes": [{"label": "plate", "x": 0.1, "y": 0.1, "width": 0.5, "height": 0.3}],
    }
    stage = record_stage_execution(
        session,
        run_id=run.id,
        stage_index=0,
        module_key="vehicle_detection",
        status="completed",
        data={"visualization": evidence},
    )
    assert stage.data_json["visualization"]["image_asset_id"] == str(asset.id)

    missing_asset = {**evidence, "image_asset_id": str(uuid4())}
    with pytest.raises(RecordNotFoundError, match="visualization image asset"):
        record_stage_execution(
            session,
            run_id=run.id,
            stage_index=1,
            module_key="vehicle_tracking",
            status="completed",
            data={"visualization": missing_asset},
        )

    mismatched_hash = {**evidence, "image_sha256": "b" * 64}
    with pytest.raises(AssetConflictError, match="SHA-256"):
        record_stage_execution(
            session,
            run_id=run.id,
            stage_index=2,
            module_key="plate_detection",
            status="completed",
            data={"visualization": mismatched_hash},
        )


def test_stage_visualization_must_be_linked_to_its_processing_run(session: Session) -> None:
    source = register_sample_asset(session)
    run = create_processing_run(session, asset_id=source.id, pipeline_version="0.1.0")
    unrelated = register_asset(
        session,
        sha256="c" * 64,
        relative_path="unrelated/other-image.png",
        media_type="image/png",
        size_bytes=256,
    )
    unrelated_evidence = {
        "schema_version": 1,
        "coordinate_space": "normalized",
        "image_asset_id": str(unrelated.id),
        "image_sha256": unrelated.sha256,
        "boxes": [],
    }
    with pytest.raises(RepositoryError, match="not provenance-linked"):
        record_stage_execution(
            session,
            run_id=run.id,
            stage_index=0,
            module_key="vehicle_detection",
            status="completed",
            data={"visualization": unrelated_evidence},
        )

    derived = register_asset(
        session,
        sha256="d" * 64,
        relative_path="derived/plate-crop.png",
        media_type="image/png",
        size_bytes=512,
        metadata={"source_asset_id": str(source.id)},
    )
    derived_evidence = {
        **unrelated_evidence,
        "image_asset_id": str(derived.id),
        "image_sha256": derived.sha256,
    }
    stage = record_stage_execution(
        session,
        run_id=run.id,
        stage_index=1,
        module_key="vehicle_tracking",
        status="completed",
        data={"visualization": derived_evidence},
    )
    assert stage.data_json["visualization"]["image_asset_id"] == str(derived.id)
