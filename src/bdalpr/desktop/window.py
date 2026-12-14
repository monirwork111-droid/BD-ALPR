"""Initial native desktop shell. Product features remain explicit placeholders."""

from __future__ import annotations

import logging

from bdalpr.desktop.diagnostics import create_diagnostics_worker
from bdalpr.desktop.health import DesktopHealthSnapshot, get_desktop_health_snapshot
from bdalpr.desktop.live_recognition import create_live_recognition_page
from bdalpr.desktop.model_hub import create_model_hub_page
from bdalpr.desktop.paths import AppPaths, get_app_paths
from bdalpr.desktop.settings import DesktopSettings, SettingsError, save_settings
from bdalpr.environment.windows_prerequisites import WindowsPrerequisiteInventory
from bdalpr.pipeline import StageDefinition, build_default_registry


class MainWindow:
    """Create the PySide6 main window with honest, non-functional feature placeholders."""

    def __new__(cls, settings: DesktopSettings | None = None, paths: AppPaths | None = None):
        try:
            from PySide6.QtCore import Qt
            from PySide6.QtWidgets import (
                QAbstractItemView,
                QComboBox,
                QDialog,
                QHeaderView,
                QLabel,
                QMainWindow,
                QPushButton,
                QTabWidget,
                QTableWidget,
                QTableWidgetItem,
                QTextEdit,
                QVBoxLayout,
                QWidget,
            )
        except ImportError as exc:
            raise RuntimeError(
                "The desktop UI requires PySide6. Install with: pip install -e '.[desktop]'"
            ) from exc

        class _MainWindow(QMainWindow):
            def __init__(
                self,
                initial_settings: DesktopSettings | None = None,
                app_paths: AppPaths | None = None,
            ) -> None:
                super().__init__()
                self._settings = initial_settings or DesktopSettings()
                self._app_paths = app_paths or get_app_paths()
                self._diagnostics_worker = None
                self._close_after_diagnostics = False
                self._close_after_live_task = False
                self._live_recognition_page = None
                self._model_hub_page = None
                self._stage_dialogs = []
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

                pipeline_page = QWidget()
                pipeline_layout = QVBoxLayout(pipeline_page)
                pipeline_notice = QLabel(
                    "Fourteen independent module slots are registered. A rule-based plate "
                    "format validator is wired; trained detection/OCR models are not installed. "
                    "No full image inference is run."
                )
                pipeline_notice.setWordWrap(True)
                pipeline_layout.addWidget(pipeline_notice)
                self._pipeline_table = QTableWidget()
                self._pipeline_table.setColumnCount(4)
                self._pipeline_table.setHorizontalHeaderLabels(
                    ["AI Module", "Readiness", "Dependencies", "Action"]
                )
                self._pipeline_table.setRowCount(14)
                self._pipeline_table.setEditTriggers(
                    QAbstractItemView.EditTrigger.NoEditTriggers
                )
                self._pipeline_table.setSelectionBehavior(
                    QAbstractItemView.SelectionBehavior.SelectRows
                )
                self._pipeline_table.horizontalHeader().setSectionResizeMode(
                    0, QHeaderView.ResizeMode.Stretch
                )
                self._pipeline_table.horizontalHeader().setSectionResizeMode(
                    2, QHeaderView.ResizeMode.Stretch
                )
                pipeline_registry = build_default_registry()
                for row, stage in enumerate(pipeline_registry.stages):
                    self._pipeline_table.setItem(row, 0, QTableWidgetItem(stage.name))
                    readiness = (
                        "RULE HANDLER READY"
                        if pipeline_registry.handler_for(stage.key) is not None
                        else "NOT IMPLEMENTED"
                    )
                    self._pipeline_table.setItem(
                        row, 1, QTableWidgetItem(readiness)
                    )
                    self._pipeline_table.setItem(
                        row,
                        2,
                        QTableWidgetItem(", ".join(stage.dependencies) or "Source input"),
                    )
                    view_button = QPushButton("View")
                    view_button.clicked.connect(
                        lambda checked=False, definition=stage: self._show_stage_details(
                            definition
                        )
                    )
                    self._pipeline_table.setCellWidget(row, 3, view_button)
                pipeline_layout.addWidget(self._pipeline_table)
                self._tabs.addTab(pipeline_page, "AI Pipeline")

                live_page = create_live_recognition_page()
                self._live_recognition_page = live_page
                live_page.task_finished.connect(self._finish_close_if_idle)
                self._tabs.addTab(live_page, "Live Recognition")

                placeholders = (
                    ("Training", "Training jobs, datasets and checkpoints are not implemented in this build."),
                    ("Human Review", "Review queues and verified corrections are not implemented in this build."),
                )
                for title, message in placeholders:
                    page = QWidget()
                    page_layout = QVBoxLayout(page)
                    label = QLabel(f"{title}\\n\\n{message}\\n\\nNo background processing is performed.")
                    label.setWordWrap(True)
                    page_layout.addWidget(label)
                    page_layout.addStretch(1)
                    self._tabs.addTab(page, title)

                model_hub_page = create_model_hub_page()
                self._model_hub_page = model_hub_page
                model_hub_page.task_finished.connect(self._finish_close_if_idle)
                self._tabs.addTab(model_hub_page, "Model & Dataset Hub")

                diagnostics_page = QWidget()
                diagnostics_layout = QVBoxLayout(diagnostics_page)
                diagnostics_layout.addWidget(
                    QLabel("Read-only Windows runtime, service and TCP listener inventory")
                )
                self._diagnostics_button = QPushButton("Run read-only diagnostics")
                self._diagnostics_button.clicked.connect(self._start_diagnostics)
                diagnostics_layout.addWidget(self._diagnostics_button)
                self._diagnostics_status = QLabel(
                    "Diagnostics have not been run. No services or network settings will be changed."
                )
                self._diagnostics_status.setWordWrap(True)
                diagnostics_layout.addWidget(self._diagnostics_status)
                self._diagnostics_output = QTextEdit()
                self._diagnostics_output.setReadOnly(True)
                self._diagnostics_output.setPlaceholderText(
                    "Runtime commands, selected service metadata and TCP listeners will appear here."
                )
                diagnostics_layout.addWidget(self._diagnostics_output)
                self._tabs.addTab(diagnostics_page, "Diagnostics")

                settings_page = QWidget()
                settings_layout = QVBoxLayout(settings_page)
                settings_layout.addWidget(QLabel("Application preferences"))
                settings_layout.addWidget(QLabel("Theme"))
                self._theme_combo = QComboBox()
                self._theme_combo.addItems(["system", "light", "dark"])
                self._theme_combo.setCurrentText(self._settings.theme)
                settings_layout.addWidget(self._theme_combo)
                settings_layout.addWidget(QLabel("Log level"))
                self._log_level_combo = QComboBox()
                self._log_level_combo.addItems(["DEBUG", "INFO", "WARNING", "ERROR"])
                self._log_level_combo.setCurrentText(self._settings.log_level)
                settings_layout.addWidget(self._log_level_combo)
                save_button = QPushButton("Save settings")
                save_button.clicked.connect(self._save_settings)
                settings_layout.addWidget(save_button)
                self._settings_status = QLabel(
                    "Preferences are stored in the current user's BD-ALPR config folder."
                )
                self._settings_status.setWordWrap(True)
                settings_layout.addWidget(self._settings_status)
                settings_layout.addStretch(1)
                self._tabs.addTab(settings_page, "Settings")
                self._apply_theme()

                self.statusBar().showMessage(
                    "Desktop shell active — media workflow is available; trained AI inference is not implemented."
                )
                self._refresh_health()

            def _show_stage_details(self, stage: StageDefinition) -> None:
                dialog = QDialog(self)
                dialog.setWindowTitle(f"{stage.name} — View")
                dialog.resize(520, 320)
                layout = QVBoxLayout(dialog)
                readiness = (
                    "RULE HANDLER READY"
                    if build_default_registry().handler_for(stage.key) is not None
                    else "NOT IMPLEMENTED"
                )
                details = QLabel(
                    f"Module: {stage.name}\n"
                    f"Key: {stage.key}\n"
                    f"Stage index: {stage.index}\n"
                    f"Dependencies: {', '.join(stage.dependencies) or 'Source input'}\n\n"
                    f"Readiness: {readiness}\n"
                    "Model version: None\n"
                    "Confidence: None\n"
                    "Quality: None\n"
                    "Processing time: Not available\n"
                    "No trained neural model is loaded. This view does not fabricate "
                    "predictions, confidence scores or training history."
                )
                details.setWordWrap(True)
                layout.addWidget(details)
                close_button = QPushButton("Close")
                close_button.clicked.connect(dialog.close)
                layout.addWidget(close_button)
                self._stage_dialogs.append(dialog)
                dialog.show()

            def _start_diagnostics(self) -> None:
                if self._diagnostics_worker is not None and self._diagnostics_worker.isRunning():
                    self._diagnostics_status.setText("Diagnostics are already running.")
                    return

                self._diagnostics_button.setEnabled(False)
                self._diagnostics_status.setText(
                    "Collecting read-only Windows inventory in the background..."
                )
                self._diagnostics_output.clear()
                worker = create_diagnostics_worker()
                self._diagnostics_worker = worker
                worker.completed.connect(self._show_diagnostics)
                worker.failed.connect(self._show_diagnostics_error)
                worker.finished.connect(self._diagnostics_finished)
                worker.start()

            def _show_diagnostics(self, inventory: WindowsPrerequisiteInventory | None) -> None:
                if inventory is None:
                    self._diagnostics_status.setText(
                        "Windows inventory is unavailable on this host or the bounded PowerShell probe failed."
                    )
                    self._diagnostics_output.setPlainText(
                        "No diagnostic data was returned. This probe does not install runtimes, "
                        "start/stop services, or change firewall/network configuration."
                    )
                    return

                lines = [
                    f"Runtime/tool commands found: {len(inventory.runtimes)}",
                    *(
                        f"  {item.name}: {item.path}"
                        for item in inventory.runtimes
                    ),
                    "",
                    f"Selected services found: {len(inventory.services)}",
                    *(
                        f"  {item.name} | {item.status or 'Unknown'} | "
                        f"start: {item.start_type or 'Unknown'} | "
                        f"{item.display_name or 'No display name'}"
                        for item in inventory.services
                    ),
                    "",
                    f"TCP listeners found: {len(inventory.listeners)}",
                ]
                lines.extend(
                    f"  {item.address}:{item.port} | PID {item.process_id or 'Unknown'} | "
                    f"{item.process_name or 'Unknown process'}"
                    for item in inventory.listeners[:50]
                )
                if len(inventory.listeners) > 50:
                    lines.append(
                        f"  ... {len(inventory.listeners) - 50} additional listeners omitted from display."
                    )
                self._diagnostics_status.setText(
                    "Read-only inventory completed. Presence does not certify runtime compatibility."
                )
                self._diagnostics_output.setPlainText("\n".join(lines))

            def _show_diagnostics_error(self, message: str) -> None:
                self._diagnostics_status.setText(message)

            def _diagnostics_finished(self) -> None:
                worker = self._diagnostics_worker
                self._diagnostics_worker = None
                self._diagnostics_button.setEnabled(True)
                if worker is not None:
                    worker.deleteLater()
                self._finish_close_if_idle()

            def _finish_close_if_idle(self) -> None:
                if not (self._close_after_diagnostics or self._close_after_live_task):
                    return
                diagnostics_worker = self._diagnostics_worker
                if diagnostics_worker is not None and diagnostics_worker.isRunning():
                    return
                live_page = self._live_recognition_page
                if live_page is not None and live_page.is_busy():
                    return
                model_hub_page = self._model_hub_page
                if model_hub_page is not None and model_hub_page.is_busy():
                    return
                self._close_after_diagnostics = False
                self._close_after_live_task = False
                self.close()

            def _apply_theme(self) -> None:
                from PySide6.QtWidgets import QApplication

                application = QApplication.instance()
                if application is None:
                    return
                theme = self._settings.theme
                if theme == "dark":
                    application.setStyleSheet(
                        "QWidget { background: #202124; color: #f1f3f4; }"
                        "QLineEdit, QComboBox, QPushButton { padding: 5px; }"
                    )
                elif theme == "light":
                    application.setStyleSheet(
                        "QWidget { background: #ffffff; color: #202124; }"
                        "QLineEdit, QComboBox, QPushButton { padding: 5px; }"
                    )
                else:
                    application.setStyleSheet("")

            def _save_settings(self) -> None:
                candidate = DesktopSettings(
                    theme=self._theme_combo.currentText(),
                    log_level=self._log_level_combo.currentText(),
                )
                try:
                    save_settings(candidate, self._app_paths)
                except SettingsError as exc:
                    self._settings_status.setText(f"Settings were not saved: {exc}")
                    logging.getLogger("bdalpr").exception("Could not save desktop settings")
                    return

                self._settings = candidate
                logging.getLogger("bdalpr").setLevel(
                    getattr(logging, candidate.log_level)
                )
                self._apply_theme()
                self._settings_status.setText("Settings saved successfully.")

            def _refresh_health(self) -> None:
                snapshot = get_desktop_health_snapshot()
                self._health_label.setText(_format_health(snapshot))

            def closeEvent(self, event) -> None:
                worker = self._diagnostics_worker
                diagnostics_busy = worker is not None and worker.isRunning()
                live_page = self._live_recognition_page
                live_busy = live_page is not None and live_page.is_busy()
                model_hub_page = self._model_hub_page
                model_hub_busy = model_hub_page is not None and model_hub_page.is_busy()
                if diagnostics_busy or live_busy or model_hub_busy:
                    self._close_after_diagnostics = diagnostics_busy
                    self._close_after_live_task = live_busy or model_hub_busy
                    self.setEnabled(False)
                    event.ignore()
                    return
                logging.getLogger("bdalpr").info("Desktop window close requested")
                super().closeEvent(event)

        return _MainWindow(settings, paths)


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
