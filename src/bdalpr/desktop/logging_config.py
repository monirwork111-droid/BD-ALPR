"""Rotating file logging for the desktop application."""

from __future__ import annotations

from logging import INFO, Formatter, Logger, getLogger
from logging.handlers import RotatingFileHandler

from bdalpr.desktop.paths import AppPaths, ensure_app_directories


_LOGGER_NAME = "bdalpr"
_MAX_LOG_BYTES = 5 * 1024 * 1024
_BACKUP_COUNT = 3


def configure_logging(paths: AppPaths | None = None) -> Logger:
    """Configure a bounded UTF-8 log file in the current user's app data folder."""
    selected = ensure_app_directories(paths)
    logger = getLogger(_LOGGER_NAME)
    logger.setLevel(INFO)
    logger.propagate = False

    if not any(getattr(handler, "_bdalpr_handler", False) for handler in logger.handlers):
        handler = RotatingFileHandler(
            selected.logs / "bdalpr.log",
            maxBytes=_MAX_LOG_BYTES,
            backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
        handler._bdalpr_handler = True
        handler.setFormatter(
            Formatter(
                "%(asctime)s %(levelname)s %(name)s %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S",
            )
        )
        logger.addHandler(handler)

    return logger
