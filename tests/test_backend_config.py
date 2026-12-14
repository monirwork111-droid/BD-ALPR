import pytest

from bdalpr.backend.config import DatabaseConfig, DatabaseConfigurationError


def test_database_config_requires_environment_url() -> None:
    with pytest.raises(DatabaseConfigurationError, match="not configured"):
        DatabaseConfig.from_environment({})


def test_database_config_normalizes_postgresql_driver_and_hides_password() -> None:
    config = DatabaseConfig.from_environment(
        {"BDALPR_DATABASE_URL": "postgresql://bduser:top-secret@127.0.0.1:5432/bdalpr"}
    )

    assert config.url.drivername == "postgresql+psycopg"
    assert config.url.host == "127.0.0.1"
    assert config.url.database == "bdalpr"
    assert "top-secret" not in repr(config)
    assert "top-secret" not in config.safe_url
    assert "***" in config.safe_url


def test_database_config_accepts_explicit_psycopg_url() -> None:
    config = DatabaseConfig.from_environment(
        {"BDALPR_DATABASE_URL": "postgresql+psycopg://user@localhost:5432/appdb"}
    )
    assert config.url.drivername == "postgresql+psycopg"


@pytest.mark.parametrize(
    "value",
    [
        "sqlite:///bdalpr.db",
        "mysql://user:pass@localhost/appdb",
        "postgresql://user@/appdb",
        "not-a-url",
    ],
)
def test_database_config_rejects_unsupported_or_incomplete_urls(value: str) -> None:
    with pytest.raises(DatabaseConfigurationError):
        DatabaseConfig.from_environment({"BDALPR_DATABASE_URL": value})
