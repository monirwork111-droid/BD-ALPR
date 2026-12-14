"""Initial native desktop shell. Product features remain explicit placeholders."""

from __future__ import annotations

import logging

from bdalpr.desktop.health import DesktopHealthSnapshot, get_desktop_health_snapshot


class MainWindow:
    """Create the PySide6 main window with honest, non-functional feature placeholders."""

    def __new__(cls):
        try:
            from PySide6.QtCore import Qt
            from PySide6.QtWidgets import (
                QLabel,
                QMainWindow,
                QPushButton,
                QTabWidget,
                QVBoxLayout,
                QWidget,
            )
        except ImportError as exc:
            raise RuntimeError(
                "The desktop UI requires PySide6. Install with: pip install -e '.[desktop]'"
            ) from exc

        class _MainWindow(QMainWindow):
            def __init__(self) -> None:
                super().__init__()
                self.setWindowTitle("BD-ALPR Autonomous Learning AI")
                self.resize(1120, 760)
                self._tabs = QTabWidget()
                self.setCentralWidget(self._tabs)

                overview = QWidget()
                layout = QVBoxLayout(overview)
                heading = QLabel("BD-ALPR — Windows Desktop")
                heading.setStyleSheet("font-size: 22px; font-weight: 600;")
                layout.addWidget(heading)

                self._health_label = QLabel()
                self._health_label.setWordWrap(True)
                self._health_label.setTextInteractionFlags(
                    Qt.TextInteractionFlag.TextSelectableByMouse
                )
                layout.addWidget(self._health_label)

                refresh = QPushButton("Refresh system information")
                refresh.clicked.connect(self._refresh_health)
                layout.addWidget(refresh)
                layout.addStretch(1)
                self._tabs.addTab(overview, "Overview")

                placeholders = (
                    ("Live Recognition", "Image/video capture and ALPR processing are not implemented in this build."),
                    ("Training", "Training jobs, datasets and checkpoints are not implemented in this build."),
                    ("Human Review", "Review queues and verified corrections are not implemented in this build."),
                    ("Model & Dataset Hub", "Model and dataset import, validation and versioning are not implemented in this build."),
                    ("Diagnostics", "Detailed runtime compatibility and service diagnostics are not yet connected to this UI."),
                    ("Settings", "Persistent application settings are not implemented in this build."),
                )
                for title, message in placeholders:
                    page = QWidget()
                    page_layout = QVBoxLayout(page)
                    label = QLabel(f"{title}\n\n{message}\n\nNo background processing is performed.")
                    label.setWordWrap(True)
                    page_layout.addWidget(label)
                    page_layout.addStretch(1)
                    self._tabs.addTab(page, title)

                self.statusBar().showMessage(
                    "Desktop shell active — AI pipeline is not implemented; no camera or image is processed."
                )
                self._refresh_health()

            def _refresh_health(self) -> None:
                snapshot = get_desktop_health_snapshot()
                self._health_label.setText(_format_health(snapshot))

            def closeEvent(self, event) -> None:
                logging.getLogger("bdalpr").info("Desktop window close requested")
                super().closeEvent(event)

        return _MainWindow()


def _format_health(snapshot: DesktopHealthSnapshot) -> str:
    """Format diagnostic facts without implying production readiness."""
    memory_gib = (
        f"{snapshot.total_memory_bytes / (1024 ** 3):.1f} GiB"
        if snapshot.total_memory_bytes is not None
        else "Unknown"
    )
    storage_gib = (
        f"{snapshot.storage_free_bytes / (1024 ** 3):.1f} GiB free"
        if snapshot.storage_free_bytes is not None
        else "Unknown"
    )
    cpu_count = (
        str(snapshot.logical_cpu_count)
        if snapshot.logical_cpu_count is not None
        else "Unknown"
    )
    return (
        f"Application version: {snapshot.application_version}\n"
        f"Operating system: {snapshot.operating_system} {snapshot.os_release}\n"
        f"Architecture: {snapshot.architecture}\n"
        f"Processor: {snapshot.processor}\n"
        f"Logical processors: {cpu_count}\n"
        f"Visible memory: {memory_gib}\n"
        f"Current filesystem: {storage_gib}\n"
        f"Environment: {snapshot.platform_environment}\n\n"
        "Shell status: available\n"
        "AI pipeline status: NOT IMPLEMENTED — this screen is diagnostic only."
    )
