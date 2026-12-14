"""BD-ALPR desktop application entry point."""

from __future__ import annotations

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

    from bdalpr.desktop.window import MainWindow

    arguments = [sys.argv[0], *(argv if argv is not None else sys.argv[1:])]
    application = QApplication(arguments)
    window = MainWindow()
    window.show()
    return application.exec()
