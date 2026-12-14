"""Database configuration loaded from the process environment only."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from collections.abc import Mapping

from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


class DatabaseConfigurationError(ValueError):
    """Raised when a safe PostgreSQL connection cannot be configured."""


@dataclass(frozen=True)
class DatabaseConfig:
    """PostgreSQL connection settings; the credential-bearing URL is never repr'd."""

    url: URL = field(repr=False)
    connect_timeout_seconds: int = 5

    @classmethod
    def from_environment(
        cls,
        environment: Mapping[str, str] | None = None,
    ) -> DatabaseConfig:
        """Read BDALPR_DATABASE_URL without persisting or logging its credentials."""
        source = os.environ if environment is None else environment
        raw_url = source.get("BDALPR_DATABASE_URL", "").strip()
        if not raw_url:
            raise DatabaseConfigurationError(
                "BDALPR_DATABASE_URL is not configured."
            )

        try:
            url = make_url(raw_url)
        except ArgumentError as exc:
            raise DatabaseConfigurationError("Database URL is invalid.") from exc

        if url.drivername == "postgresql":
            url = url.set(drivername="postgresql+psycopg")
        if url.drivername != "postgresql+psycopg":
            raise DatabaseConfigurationError(
                "Only PostgreSQL using the psycopg 3 driver is supported."
            )
        if not url.host or not url.database:
            raise DatabaseConfigurationError(
                "PostgreSQL URL must include a host and database name."
            )

        return cls(url=url)

    @property
    def safe_url(self) -> str:
        """Return a diagnostic-safe URL with the password hidden."""
        return self.url.render_as_string(hide_password=True)
