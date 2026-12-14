import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from bdalpr.backend.config import DatabaseConfig
from bdalpr.backend.database import create_database_engine, probe_database


_APPLICATION_TABLES = {
    "media_assets",
    "processing_runs",
    "stage_executions",
    "review_decisions",
    "audit_events",
}


def test_postgresql_connection_and_schema_migration() -> None:
    if not os.environ.get("BDALPR_DATABASE_URL"):
        pytest.skip("A disposable PostgreSQL integration database is not configured.")

    config = DatabaseConfig.from_environment()
    engine = create_database_engine(config)
    try:
        assert probe_database(engine) is True

        alembic_config = Config("alembic.ini")
        command.upgrade(alembic_config, "head")
        assert _APPLICATION_TABLES <= set(inspect(engine).get_table_names())

        command.downgrade(alembic_config, "base")
        assert not (_APPLICATION_TABLES & set(inspect(engine).get_table_names()))
    finally:
        engine.dispose()
