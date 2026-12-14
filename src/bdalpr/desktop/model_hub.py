"""Desktop Model Hub lifecycle UI backed by the authenticated local API."""
from __future__ import annotations


def create_model_hub_page(parent=None):
    """Build a background-worker UI for registered versions, activation and rollback."""
    try:
        from PySide6.QtCore import QThread, Signal
        from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget
    except ImportError as exc:
        raise RuntimeError("The Model Hub page requires PySide6.") from exc
    from bdalpr.desktop.api_client import LocalApiClient

    class _Task(QThread):
        succeeded = Signal(object)
        failed = Signal(str)
        def __init__(self, operation, parent=None):
            super().__init__(parent)
            self.operation = operation
        def run(self):
            try:
                self.succeeded.emit(self.operation())
            except Exception as exc:
                self.failed.emit(str(exc))

    class ModelHubPage(QWidget):
        task_finished = Signal()
        def __init__(self, page_parent=None):
            super().__init__(page_parent)
            self._task = None
            self._active = None
            self._history = []
            layout = QVBoxLayout(self)
            heading = QLabel("Model Hub — Registered Model Versions")
            heading.setStyleSheet("font-size: 18px; font-weight: 600;")
            layout.addWidget(heading)
            notice = QLabel("Manage already-registered model versions. Package hashes are re-verified before activation. ZIP imports require a trusted Ed25519 publisher signature. A valid signature does not approve legal licensing; activation does not load a model into inference.")
            notice.setWordWrap(True)
            layout.addWidget(notice)
            row = QHBoxLayout()
            row.addWidget(QLabel("Local API"))
            self._endpoint = QLineEdit("http://127.0.0.1:8765")
            row.addWidget(self._endpoint, 1)
            row.addWidget(QLabel("API token"))
            self._token = QLineEdit()
            self._token.setEchoMode(QLineEdit.EchoMode.Password)
            self._token.setPlaceholderText("Credential Manager token if blank")
            self._token.setToolTip("Session-only token; never saved in settings.")
            row.addWidget(self._token, 1)
            layout.addLayout(row)
            row = QHBoxLayout()
            row.addWidget(QLabel("Package ID"))
            self._package_id = QLineEdit()
            self._package_id.setPlaceholderText("e.g. vehicle-detector")
            row.addWidget(self._package_id, 1)
            self._refresh_button = QPushButton("Refresh versions")
            self._refresh_button.clicked.connect(self._refresh)
            row.addWidget(self._refresh_button)
            self._import_button = QPushButton("Import model ZIP...")
            self._import_button.clicked.connect(self._import_package)
            row.addWidget(self._import_button)
            layout.addLayout(row)
            self._table = QTableWidget(0, 4)
            self._table.setHorizontalHeaderLabels(["Version", "Integrity", "SHA-256 files", "Active"])
            self._table.horizontalHeader().setStretchLastSection(True)
            self._table.itemSelectionChanged.connect(self._update_actions)
            layout.addWidget(self._table, 1)
            row = QHBoxLayout()
            self._activate_button = QPushButton("Activate selected version")
            self._activate_button.setEnabled(False)
            self._activate_button.clicked.connect(self._activate)
            row.addWidget(self._activate_button)
            self._rollback_button = QPushButton("Rollback active version")
            self._rollback_button.setEnabled(False)
            self._rollback_button.clicked.connect(self._rollback)
            row.addWidget(self._rollback_button)
            row.addStretch(1)
            layout.addLayout(row)
            self._status = QLabel("Enter a package ID and refresh. Local API and PostgreSQL must be running.")
            self._status.setWordWrap(True)
            layout.addWidget(self._status)

        def is_busy(self):
            return self._task is not None and self._task.isRunning()
        def _client(self):
            return LocalApiClient(base_url=self._endpoint.text().strip(), token=self._token.text().strip() or None)
        def _package(self):
            value = self._package_id.text().strip()
            if not value:
                self._status.setText("Enter a package ID before requesting model versions.")
            return value
        def _selected_version(self):
            row = self._table.currentRow()
            item = self._table.item(row, 0) if row >= 0 else None
            return item.text() if item else None
        def _update_actions(self):
            version = self._selected_version()
            self._activate_button.setEnabled(not self.is_busy() and version is not None and version != self._active)
            self._rollback_button.setEnabled(not self.is_busy() and self._active is not None and bool(self._history))
        def _start(self, operation, success, message):
            if self.is_busy():
                return
            for control in (self._endpoint, self._token, self._package_id, self._refresh_button, self._import_button):
                control.setEnabled(False)
            self._activate_button.setEnabled(False)
            self._rollback_button.setEnabled(False)
            self._status.setText(message)
            self._task = _Task(operation, self)
            self._task.succeeded.connect(success)
            self._task.failed.connect(lambda message: self._status.setText(f"Model Hub request failed: {message}"))
            self._task.finished.connect(self._finished)
            self._task.start()
        def _import_package(self):
            path, _ = QFileDialog.getOpenFileName(self, "Select model package ZIP", "", "ZIP archives (*.zip)")
            if not path:
                return
            base_url = self._endpoint.text().strip()
            token = self._token.text().strip() or None
            self._start(
                lambda: LocalApiClient(base_url=base_url, token=token).upload_model_package(path),
                self._import_succeeded,
                "Uploading, verifying and registering model package... Do not close the application.",
            )
        def _import_succeeded(self, result):
            self._package_id.setText(result["package_id"])
            self._status.setText(
                f"Imported {result['package_id']} version {result['version']}. "
                f"{len(result.get('file_hashes', {}))} artifact hash(es) verified. "
                f"Publisher signature verified for {result.get('publisher_id', 'unknown publisher')}; legal license approval is not verified; model is not activated."
            )
        def _refresh(self):
            package = self._package()
            if package:
                base_url = self._endpoint.text().strip()
                token = self._token.text().strip() or None
                self._start(lambda: LocalApiClient(base_url=base_url, token=token).list_model_versions(package), self._show_versions, f"Loading versions for {package}...")
        def _show_versions(self, result):
            if result.get("package_id") != self._package_id.text().strip():
                self._status.setText("API returned a different package ID; results discarded.")
                return
            self._active = result.get("active_version")
            self._history = list(result.get("history", []))
            versions = [item for item in result.get("versions", []) if isinstance(item, dict) and isinstance(item.get("version"), str)]
            self._table.setRowCount(len(versions))
            for row, item in enumerate(sorted(versions, key=lambda value: value["version"])):
                version = item["version"]
                self._table.setItem(row, 0, QTableWidgetItem(version))
                self._table.setItem(row, 1, QTableWidgetItem("SHA-256 verified" if item.get("integrity_verified") is True else "Unverified"))
                hashes = item.get("file_hashes", {})
                self._table.setItem(row, 2, QTableWidgetItem(f"{len(hashes) if isinstance(hashes, dict) else 0} file(s)"))
                self._table.setItem(row, 3, QTableWidgetItem("Yes" if version == self._active else ""))
            publisher = "signature verification enforced" if result.get("publisher_authenticated") is True else ("not authenticated" if result.get("publisher_authenticated") is False else "status unknown")
            self._status.setText(f"{len(versions)} registered version(s). Active: {self._active or 'None'}. Publisher: {publisher}. Hash verification is not a publisher signature.")
            self._update_actions()
        def _confirm(self, title, message):
            answer = QMessageBox.question(self, title, message, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            return answer == QMessageBox.StandardButton.Yes
        def _activate(self):
            package, version = self._package(), self._selected_version()
            if package and version and self._confirm("Confirm model activation", f"Activate {package} version {version}? This changes the registry pointer but does not load the model into inference."):
                base_url = self._endpoint.text().strip()
                token = self._token.text().strip() or None
                self._start(lambda: LocalApiClient(base_url=base_url, token=token).activate_model_version(package, version), self._operation_succeeded, f"Activating {version}...")
        def _rollback(self):
            package = self._package()
            if package and self._active and self._history and self._confirm("Confirm model rollback", f"Roll back {package} from {self._active} to its previous version?"):
                base_url = self._endpoint.text().strip()
                token = self._token.text().strip() or None
                self._start(lambda: LocalApiClient(base_url=base_url, token=token).rollback_model_version(package), self._operation_succeeded, "Rolling back model version...")
        def _operation_succeeded(self, result):
            self._active = result.get("active_version")
            self._history = list(result.get("history", self._history))
            for row in range(self._table.rowCount()):
                version = self._table.item(row, 0).text()
                self._table.setItem(row, 3, QTableWidgetItem("Yes" if version == self._active else ""))
            self._status.setText(f"Registry operation completed. Active version: {self._active or 'None'}. Inference runtime was not reloaded.")
        def _finished(self):
            task = self._task
            self._task = None
            if task is not None:
                task.deleteLater()
            for control in (self._endpoint, self._token, self._package_id, self._refresh_button, self._import_button):
                control.setEnabled(True)
            self._update_actions()
            self.task_finished.emit()
    return ModelHubPage(parent)
