"""PostgreSQL engine creation and bounded connectivity probe."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from bdalpr.backend.config import DatabaseConfig


def create_database_engine(config: DatabaseConfig | None = None) -> Engine:
    """Create a pooled PostgreSQL engine; callers own and must dispose the engine."""
    selected = config or DatabaseConfig.from_environment()
    return create_engine(
        selected.url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=5,
        pool_recycle=1800,
        connect_args={"connect_timeout": selected.connect_timeout_seconds},
    )


def probe_database(engine: Engine) -> bool:
    """Return whether SELECT 1 succeeds; never expose driver error details to callers."""
    try:
        with engine.connect() as connection:
            return connection.execute(text("SELECT 1")).scalar_one() == 1
    except SQLAlchemyError:
        return False



def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create sessions that retain loaded values after commit and require explicit flushes."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
