import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from bdalpr.backend.config import DatabaseConfig
from bdalpr.backend.database import create_database_engine, create_session_factory, probe_database
from bdalpr.backend.models import (
    AuditEvent,
    MediaAsset,
    ProcessingRun,
    ReviewDecision,
    StageExecution,
)
from bdalpr.backend.services import BackendService


_APPLICATION_TABLES = {
    "media_assets",
    "processing_runs",
    "stage_executions",
    "review_decisions",
    "audit_events",
}


def test_postgresql_connection_schema_and_service_transactions() -> None:
    if not os.environ.get("BDALPR_DATABASE_URL"):
        pytest.skip("A disposable PostgreSQL integration database is not configured.")

    config = DatabaseConfig.from_environment()
    engine = create_database_engine(config)
    try:
        assert probe_database(engine) is True

        alembic_config = Config("alembic.ini")
        command.upgrade(alembic_config, "head")
        assert _APPLICATION_TABLES <= set(inspect(engine).get_table_names())

        service = BackendService(create_session_factory(engine))
        asset = service.register_asset(
            sha256="1" * 64,
            relative_path="integration/source-001.jpg",
            media_type="image/jpeg",
            size_bytes=4096,
            width=1920,
            height=1080,
        )
        run = service.create_processing_run(
            asset_id=asset.id,
            pipeline_version="integration-test",
        )
        stage = service.record_stage_execution(
            run_id=run.id,
            stage_index=0,
            module_key="plate_detection",
            status="completed",
            confidence=0.97,
            quality=0.93,
            processing_ms=15,
        )
        review = service.record_review_decision(
            run_id=run.id,
            decision="approve",
            reviewer_id="ci-integration",
        )
        audit = service.append_audit_event(
            actor_id="ci-integration",
            action="review.approved",
            target_type="processing_run",
            target_id=str(run.id),
            details={"stage_id": str(stage.id), "review_id": str(review.id)},
        )

        assert asset.id is not None
        assert run.id is not None
        assert audit.target_id == str(run.id)
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
            assert session.scalar(select(func.count()).select_from(ProcessingRun)) == 1
            assert session.scalar(select(func.count()).select_from(StageExecution)) == 1
            assert session.scalar(select(func.count()).select_from(ReviewDecision)) == 1
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 1

        command.downgrade(alembic_config, "base")
        assert not (_APPLICATION_TABLES & set(inspect(engine).get_table_names()))
    finally:
        engine.dispose()
