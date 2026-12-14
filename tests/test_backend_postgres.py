import os

import pytest

from bdalpr.backend.config import DatabaseConfig
from bdalpr.backend.database import create_database_engine, probe_database


def test_postgresql_connection_and_select_one() -> None:
    if not os.environ.get("BDALPR_DATABASE_URL"):
        pytest.skip("A disposable PostgreSQL integration database is not configured.")

    config = DatabaseConfig.from_environment()
    engine = create_database_engine(config)
    try:
        assert probe_database(engine) is True
    finally:
        engine.dispose()
