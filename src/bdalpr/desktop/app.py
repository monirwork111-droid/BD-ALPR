"""BD-ALPR desktop application entry point."""

from __future__ import annotations

import logging
import sys
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    """Launch the native desktop shell."""
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError as exc:
        raise RuntimeError(
            "PySide6 is required for the desktop app. Install with: pip install -e '.[desktop]'"
        ) from exc

    from bdalpr.desktop.logging_config import configure_logging
    from bdalpr.desktop.settings import DesktopSettings, SettingsError, load_settings
    from bdalpr.desktop.window import MainWindow

    logger = configure_logging()
    try:
        settings = load_settings()
    except SettingsError:
        logger.exception("Persisted settings are invalid; defaults will be used without overwriting them")
        settings = DesktopSettings()
    logger.setLevel(getattr(logging, settings.log_level))
    logger.info("Starting BD-ALPR desktop shell")
    arguments = [sys.argv[0], *(argv if argv is not None else sys.argv[1:])]
    application = QApplication(arguments)
    application.setApplicationName("BD-ALPR")
    window = MainWindow(settings=settings)
    window.show()
    try:
        return application.exec()
    finally:
        logger.info("BD-ALPR desktop shell stopped")
