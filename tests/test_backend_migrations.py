from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

_APPLICATION_TABLES = {
    "media_assets",
    "processing_runs",
    "stage_executions",
    "review_decisions",
    "audit_events",
}


def test_migrations_upgrade_and_downgrade_sqlite_test_database() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    connection = engine.connect()
    try:
        config = Config("alembic.ini")
        config.attributes["connection"] = connection

        command.upgrade(config, "head")
        created_tables = set(inspect(connection).get_table_names())
        assert _APPLICATION_TABLES <= created_tables
        stage_columns = {column["name"] for column in inspect(connection).get_columns("stage_executions")}
        assert {"data_json", "metrics_json"} <= stage_columns
        assert inspect(connection).get_check_constraints("stage_executions")

        command.downgrade(config, "base")
        remaining_tables = set(inspect(connection).get_table_names())
        assert not (_APPLICATION_TABLES & remaining_tables)
    finally:
        connection.close()
        engine.dispose()
