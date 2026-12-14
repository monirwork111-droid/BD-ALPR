"""Background execution for bounded, read-only Windows prerequisite diagnostics."""

from __future__ import annotations

from bdalpr.environment.windows_prerequisites import get_windows_prerequisites


def create_diagnostics_worker():
    """Create a QThread worker lazily so PySide6 remains an optional dependency."""
    try:
        from PySide6.QtCore import QThread, Signal
    except ImportError as exc:
        raise RuntimeError(
            "The diagnostics worker requires PySide6. Install with: pip install -e '.[desktop]'"
        ) from exc

    class _DiagnosticsWorker(QThread):
        completed = Signal(object)
        failed = Signal(str)

        def run(self) -> None:
            try:
                self.completed.emit(get_windows_prerequisites())
            except (OSError, RuntimeError, TypeError, ValueError):
                self.failed.emit("Read-only prerequisite diagnostics failed.")

    return _DiagnosticsWorker()
