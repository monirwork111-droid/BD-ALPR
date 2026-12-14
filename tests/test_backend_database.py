from sqlalchemy import create_engine

from bdalpr.backend.config import DatabaseConfig
from bdalpr.backend import database


def test_create_database_engine_uses_bounded_pool_and_connect_timeout(monkeypatch) -> None:
    config = DatabaseConfig.from_environment(
        {"BDALPR_DATABASE_URL": "postgresql+psycopg://user:pass@localhost:5432/appdb"}
    )
    captured = {}

    def fake_create_engine(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return "engine-sentinel"

    monkeypatch.setattr(database, "create_engine", fake_create_engine)
    assert database.create_database_engine(config) == "engine-sentinel"
    assert captured["url"] == config.url
    assert captured["kwargs"]["pool_pre_ping"] is True
    assert captured["kwargs"]["pool_size"] == 5
    assert captured["kwargs"]["max_overflow"] == 5
    assert captured["kwargs"]["pool_timeout"] == 5
    assert captured["kwargs"]["connect_args"] == {"connect_timeout": 5}


def test_database_probe_executes_select_one() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    try:
        assert database.probe_database(engine) is True
    finally:
        engine.dispose()
