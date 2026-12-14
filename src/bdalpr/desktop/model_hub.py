"""Desktop Model Hub lifecycle UI backed by the authenticated local API."""
from __future__ import annotations

from pathlib import Path


def create_model_hub_page(parent=None):
    """Build a background-worker UI for registered versions, activation and rollback."""
    try:
        from PySide6.QtCore import QThread, Signal
        from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget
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
            self._versions_by_version = {}
            self._pending_publisher_trust = None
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
            self._trust_button = QPushButton("Trust publisher key...")
            self._trust_button.clicked.connect(self._trust_publisher)
            row.addWidget(self._trust_button)
            layout.addLayout(row)
            self._table = QTableWidget(0, 5)
            self._table.setHorizontalHeaderLabels(["Version", "Integrity", "SHA-256 files", "License", "Active"])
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
            self._license_submit_button = QPushButton("Submit license evidence...")
            self._license_submit_button.setEnabled(False)
            self._license_submit_button.clicked.connect(self._submit_license_evidence)
            row.addWidget(self._license_submit_button)
            self._license_review_button = QPushButton("Review license...")
            self._license_review_button.setEnabled(False)
            self._license_review_button.clicked.connect(self._review_license)
            row.addWidget(self._license_review_button)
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
            self._license_submit_button.setEnabled(not self.is_busy() and version is not None)
            self._license_review_button.setEnabled(not self.is_busy() and version is not None)
        def _start(self, operation, success, message):
            if self.is_busy():
                return
            for control in (self._endpoint, self._token, self._package_id, self._refresh_button, self._import_button, self._trust_button, self._license_submit_button, self._license_review_button):
                control.setEnabled(False)
            self._activate_button.setEnabled(False)
            self._rollback_button.setEnabled(False)
            self._status.setText(message)
            self._task = _Task(operation, self)
            self._task.succeeded.connect(success)
            self._task.failed.connect(lambda message: self._status.setText(f"Model Hub request failed: {message}"))
            self._task.finished.connect(self._finished)
            self._task.start()
        def _trust_publisher(self):
            path, _ = QFileDialog.getOpenFileName(self, "Select publisher Ed25519 public key", "", "PEM public keys (*.pem)")
            if not path:
                return
            publisher_id, accepted = QInputDialog.getText(self, "Publisher identity", "Publisher ID (as provided by the publisher):")
            if not accepted or not publisher_id.strip():
                return
            try:
                key_path = Path(path)
                if key_path.is_symlink() or not key_path.is_file() or key_path.stat().st_size > 16 * 1024:
                    raise ValueError("Choose a regular PEM public-key file no larger than 16 KiB.")
                public_key_pem = key_path.read_bytes()
                public_key_pem.decode("ascii")
            except (OSError, UnicodeDecodeError, ValueError) as exc:
                QMessageBox.warning(self, "Invalid public key", str(exc))
                return
            base_url = self._endpoint.text().strip()
            token = self._token.text().strip() or None
            selected_publisher = publisher_id.strip()
            self._start(
                lambda: LocalApiClient(base_url=base_url, token=token).inspect_publisher_key(selected_publisher, public_key_pem),
                lambda result: self._publisher_key_inspected(result, selected_publisher, public_key_pem, base_url, token),
                "Inspecting publisher public key fingerprint...",
            )
        def _publisher_key_inspected(self, result, publisher_id, public_key_pem, base_url, token):
            key_id = result.get("key_id")
            if result.get("algorithm") != "Ed25519" or result.get("publisher_id") != publisher_id or not isinstance(key_id, str):
                self._status.setText("Publisher key inspection returned an unexpected response; key was not trusted.")
                return
            if result.get("trusted") is True:
                self._status.setText(f"Publisher {publisher_id} key {key_id} is already trusted.")
                return
            message = (
                f"Publisher: {publisher_id}\n"
                f"Algorithm: Ed25519\n"
                f"SHA-256 key fingerprint: {key_id}\n\n"
                "Compare this complete fingerprint with the publisher's fingerprint obtained through an independent trusted channel. "
                "Trust this key only if they match."
            )
            if self._confirm("Confirm publisher public key", message):
                self._pending_publisher_trust = (publisher_id, public_key_pem, key_id, base_url, token)
                self._status.setText("Fingerprint confirmed. Saving the publisher key to the local trust store...")
            else:
                self._status.setText("Publisher key was not trusted; no trust-store change was made.")
        def _publisher_trusted(self, result):
            self._status.setText(
                f"Trusted publisher {result.get('publisher_id')}. Ed25519 key ID: {result.get('key_id')}. "
                "New imports signed by this key can now be verified."
            )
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
            self._versions_by_version = {item["version"]: item for item in versions}
            self._table.setRowCount(len(versions))
            for row, item in enumerate(sorted(versions, key=lambda value: value["version"])):
                version = item["version"]
                self._table.setItem(row, 0, QTableWidgetItem(version))
                self._table.setItem(row, 1, QTableWidgetItem("SHA-256 verified" if item.get("integrity_verified") is True else "Unverified"))
                hashes = item.get("file_hashes", {})
                self._table.setItem(row, 2, QTableWidgetItem(f"{len(hashes) if isinstance(hashes, dict) else 0} file(s)"))
                self._table.setItem(row, 3, QTableWidgetItem(item.get("license_status", "missing")))
                self._table.setItem(row, 4, QTableWidgetItem("Yes" if version == self._active else ""))
            publisher = "signature verification enforced" if result.get("publisher_authenticated") is True else ("not authenticated" if result.get("publisher_authenticated") is False else "status unknown")
            self._status.setText(f"{len(versions)} registered version(s). Active: {self._active or 'None'}. Publisher: {publisher}. Activation and rollback require approved version-specific license evidence.")
            self._update_actions()
        def _submit_license_evidence(self):
            package, version = self._package(), self._selected_version()
            if not package or not version:
                return
            license_id = self._versions_by_version.get(version, {}).get("license_id")
            if not license_id:
                QMessageBox.warning(self, "License evidence", "The signed manifest license identifier is unavailable.")
                return
            evidence_path, _ = QFileDialog.getOpenFileName(
                self, "Select license evidence document", "", "Evidence documents (*.pdf *.txt *.png *.jpg *.jpeg)"
            )
            if not evidence_path:
                return
            prompts = [
                ("License name", "License name:"),
                ("License URL", "Official HTTPS license URL:"),
                ("Rights summary", "Rights summary (include commercial use and redistribution scope):"),
                ("Submitter ID", "Submitter identity:"),
            ]
            values = []
            for _title, prompt in prompts:
                value, accepted = QInputDialog.getText(self, "Submit model license evidence", prompt)
                if not accepted or not value.strip():
                    return
                values.append(value.strip())
            license_name, license_url, rights_summary, submitted_by = values
            commercial = self._confirm("Commercial use", "Does the declared license explicitly permit commercial use?")
            redistribution = self._confirm("Redistribution", "Does the declared license explicitly permit redistribution?")
            attribution = self._confirm("Attribution", "Does the declared license require attribution?")
            payload = {
                "license_id": license_id, "license_name": license_name, "license_url": license_url,
                "rights_summary": rights_summary, "commercial_use_allowed": commercial,
                "redistribution_allowed": redistribution, "attribution_required": attribution,
                "submitted_by": submitted_by,
            }
            base_url, token = self._endpoint.text().strip(), self._token.text().strip() or None
            def upload_and_submit():
                client = LocalApiClient(base_url=base_url, token=token)
                document = client.upload_model_license_evidence(package, version, evidence_path)
                payload["evidence_reference"] = document["evidence_reference"]
                payload["evidence_sha256"] = document["evidence_sha256"]
                return client.submit_model_license_evidence(package, version, payload)
            self._start(
                upload_and_submit,
                self._license_operation_succeeded,
                f"Uploading evidence and submitting license declaration for {package} {version}...",
            )

        def _review_license(self):
            package, version = self._package(), self._selected_version()
            if not package or not version:
                return
            decision, accepted = QInputDialog.getItem(
                self, "Review model license", "Decision:", ["approved", "rejected"], 0, False
            )
            if not accepted:
                return
            reviewer_id, accepted = QInputDialog.getText(self, "Review model license", "Reviewer identity:")
            if not accepted or not reviewer_id.strip():
                return
            comment, accepted = QInputDialog.getText(self, "Review model license", "Review rationale (minimum 10 characters):")
            if not accepted or len(comment.strip()) < 10:
                return
            base_url, token = self._endpoint.text().strip(), self._token.text().strip() or None
            self._start(
                lambda: LocalApiClient(base_url=base_url, token=token).decide_model_license_review(
                    package, version, decision=decision, reviewer_id=reviewer_id.strip(), comment=comment.strip()
                ),
                self._license_operation_succeeded,
                f"Recording {decision} license review for {package} {version}...",
            )

        def _license_operation_succeeded(self, result):
            version = result.get("version")
            if isinstance(version, str) and version in self._versions_by_version:
                self._versions_by_version[version]["license_status"] = result.get("status", "unknown")
                for row in range(self._table.rowCount()):
                    if self._table.item(row, 0).text() == version:
                        self._table.setItem(row, 3, QTableWidgetItem(result.get("status", "unknown")))
                        break
            self._status.setText(
                f"License review status for {result.get('package_id')} {version}: "
                f"{result.get('status')}. Reviewer: {result.get('reviewed_by') or 'not reviewed'}. "
                "External evidence content is not fetched or legally validated automatically; reviewer must inspect it."
            )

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
                self._table.setItem(row, 4, QTableWidgetItem("Yes" if version == self._active else ""))
            self._status.setText(f"Registry operation completed. Active version: {self._active or 'None'}. Inference runtime was not reloaded.")
        def _finished(self):
            task = self._task
            self._task = None
            if task is not None:
                task.deleteLater()
            pending = self._pending_publisher_trust
            self._pending_publisher_trust = None
            for control in (self._endpoint, self._token, self._package_id, self._refresh_button, self._import_button, self._trust_button, self._license_submit_button, self._license_review_button):
                control.setEnabled(True)
            self._update_actions()
            if pending is not None:
                publisher_id, public_key_pem, key_id, base_url, token = pending
                self._start(
                    lambda: LocalApiClient(base_url=base_url, token=token).trust_publisher_key(publisher_id, public_key_pem, key_id),
                    self._publisher_trusted,
                    f"Trusting publisher {publisher_id}...",
                )
                return
            self.task_finished.emit()
    return ModelHubPage(parent)
