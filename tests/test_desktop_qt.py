import threading

import pytest

from bdalpr.desktop.window import MainWindow


_QT_APPLICATION = None


def _application():
    """Keep one QApplication alive for the full Qt test module."""
    global _QT_APPLICATION
    from PySide6.QtWidgets import QApplication

    if _QT_APPLICATION is None:
        _QT_APPLICATION = QApplication([])
    return _QT_APPLICATION


def test_qt_desktop_window_creates_navigation_and_honest_placeholders(tmp_path, monkeypatch) -> None:
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import (
        QApplication,
        QComboBox,
        QDialog,
        QLabel,
        QPushButton,
        QTabWidget,
        QTableWidget,
    )

    from bdalpr.desktop import diagnostics
    from bdalpr.desktop.logging_config import configure_logging
    from bdalpr.desktop.paths import AppPaths
    from bdalpr.desktop.settings import load_settings
    from bdalpr.environment.windows_prerequisites import (
        PortListener,
        RuntimeCommand,
        WindowsPrerequisiteInventory,
        WindowsService,
    )

    root = tmp_path / "BD-ALPR"
    app_paths = AppPaths(
        root=root,
        config=root / "config",
        data=root / "data",
        logs=root / "logs",
        cache=root / "cache",
        models=root / "models",
        datasets=root / "datasets",
        backups=root / "backups",
    )
    logger = configure_logging(app_paths)
    inventory = WindowsPrerequisiteInventory(
        runtimes=(RuntimeCommand("python", "C:/Python/python.exe"),),
        services=(WindowsService("postgresql", "PostgreSQL", "Running", "Auto"),),
        listeners=(PortListener("127.0.0.1", 5432, 1234, "postgres"),),
    )
    release_probe = threading.Event()

    def fake_inventory():
        if not release_probe.wait(3):
            raise TimeoutError("test inventory probe was not released")
        return inventory

    monkeypatch.setattr(diagnostics, "get_windows_prerequisites", fake_inventory)
    application = _application()
    window = MainWindow(paths=app_paths)
    tabs = window.findChild(QTabWidget)

    assert window.windowTitle() == "BD-ALPR Autonomous Learning AI"
    assert tabs is not None
    assert tabs.count() == 8
    live_page = tabs.widget(2)
    assert live_page is not None
    assert any(
        button.text() == "Upload and run pipeline"
        for button in live_page.findChildren(QPushButton)
    )
    sample_button = next(
        button
        for button in live_page.findChildren(QPushButton)
        if button.text() == "Sample video frames"
    )
    assert not sample_button.isEnabled()
    assert any(
        table.columnCount() == 5
        for table in live_page.findChildren(QTableWidget)
    )
    assert any(
        "select a sampled frame" in label.text().lower()
        for label in live_page.findChildren(QLabel)
    )
    assert any(
        "does not recognize a plate yet" in label.text().lower()
        for label in live_page.findChildren(QLabel)
    )
    assert [tabs.tabText(index) for index in range(tabs.count())] == [
        "Overview",
        "AI Pipeline",
        "Live Recognition",
        "Training",
        "Human Review",
        "Model & Dataset Hub",
        "Diagnostics",
        "Settings",
    ]
    pipeline_table = window.findChild(QTableWidget)
    assert pipeline_table is not None
    assert pipeline_table.rowCount() == 14
    assert pipeline_table.item(0, 1).text() == "NOT IMPLEMENTED"
    assert pipeline_table.item(11, 1).text() == "RULE HANDLER READY"
    view_buttons = [
        button for button in window.findChildren(QPushButton) if button.text() == "View"
    ]
    assert len(view_buttons) == 14
    view_buttons[0].click()
    application.processEvents()
    dialogs = window.findChildren(QDialog)
    assert any(dialog.windowTitle() == "Vehicle Detection AI — View" for dialog in dialogs)
    for dialog in dialogs:
        dialog.close()

    labels = [label.text() for label in window.findChildren(QLabel)]
    assert any("AI pipeline status: PARTIAL" in label for label in labels)
    assert "trained ai inference is not implemented" in window.statusBar().currentMessage().lower()

    settings_combos = window.findChildren(QComboBox)
    assert len(settings_combos) == 2
    settings_combos[0].setCurrentText("dark")
    settings_combos[1].setCurrentText("DEBUG")
    save_button = next(
        button
        for button in window.findChildren(QPushButton)
        if button.text() == "Save settings"
    )
    save_button.click()
    assert load_settings(app_paths).theme == "dark"
    assert load_settings(app_paths).log_level == "DEBUG"
    assert any(
        "saved successfully" in label.text().lower()
        for label in window.findChildren(QLabel)
    )

    diagnostics_button = next(
        button
        for button in window.findChildren(QPushButton)
        if button.text() == "Run read-only diagnostics"
    )
    diagnostics_button.click()
    worker = window._diagnostics_worker
    assert worker is not None
    assert "background" in window._diagnostics_status.text().lower()
    release_probe.set()
    assert worker.wait(3000)
    application.processEvents()
    assert "inventory completed" in window._diagnostics_status.text().lower()
    assert "python" in window._diagnostics_output.toPlainText().lower()
    assert "postgresql" in window._diagnostics_output.toPlainText().lower()
    assert "127.0.0.1:5432" in window._diagnostics_output.toPlainText()

    release_live_task = threading.Event()
    live_page._start_task(
        lambda: (release_live_task.wait(3), {"finished": True})[1],
        lambda _result: None,
        "Simulated background workflow for shutdown test...",
    )
    assert live_page.is_busy()
    window.close()
    assert window.isVisible()
    assert not window.isEnabled()
    release_live_task.set()
    live_task = live_page._task
    assert live_task is not None
    assert live_task.wait(3000)
    application.processEvents()
    assert not window.isVisible()

    for handler in logger.handlers:
        handler.flush()
    assert "Desktop window close requested" in (app_paths.logs / "bdalpr.log").read_text(
        encoding="utf-8"
    )
    for handler in list(logger.handlers):
        if getattr(handler, "_bdalpr_handler", False):
            logger.removeHandler(handler)
            handler.close()


def test_live_recognition_stage_viewer_never_fabricates_missing_overlays() -> None:
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QLabel

    from bdalpr.desktop.live_recognition import create_live_recognition_page

    application = QApplication.instance() or QApplication([])
    page = create_live_recognition_page()
    stages = [
        {
            "module_key": "vehicle_detection",
            "status": "not_implemented",
            "data": {},
        },
        {
            "module_key": "vehicle_tracking",
            "status": "skipped",
            "data": {},
        },
    ]
    page._show_run(
        {
            "id": "run-stage-preview",
            "status": "not_implemented",
            "stages": stages,
            "asset": {"relative_path": "desktop/source.png"},
            "created_at": "2026-12-14T00:00:00Z",
            "pipeline_version": "test",
        }
    )
    application.processEvents()

    assert page._stages.rowCount() == 2
    assert "no visual evidence" in page._stage_preview.text().lower()
    page._stages.setCurrentCell(1, 0)
    application.processEvents()
    assert "skipped" in page._stage_preview.text().lower()
    assert page._stage_preview.pixmap().isNull()
    page.close()


def test_live_recognition_renders_verified_stage_overlay_in_background(monkeypatch) -> None:
    pytest.importorskip("PySide6")
    import hashlib
    import io
    from uuid import uuid4

    from PIL import Image
    from PySide6.QtWidgets import QApplication

    from bdalpr.desktop.api_client import LocalApiClient
    from bdalpr.desktop.live_recognition import create_live_recognition_page

    application = QApplication.instance() or QApplication([])
    source = Image.new("RGB", (80, 60), "black")
    encoded = io.BytesIO()
    source.save(encoded, format="PNG")
    image_bytes = encoded.getvalue()
    digest = hashlib.sha256(image_bytes).hexdigest()
    monkeypatch.setattr(LocalApiClient, "get_asset_content", lambda self, asset_id: image_bytes)

    page = create_live_recognition_page()
    page._token.setText("t" * 40)
    page._show_run(
        {
            "id": "run-with-visual-evidence",
            "status": "completed",
            "stages": [
                {
                    "module_key": "plate_detection",
                    "status": "completed",
                    "data": {
                        "visualization": {
                            "schema_version": 1,
                            "coordinate_space": "normalized",
                            "image_asset_id": str(uuid4()),
                            "image_sha256": digest,
                            "boxes": [
                                {
                                    "label": "plate",
                                    "x": 0.1,
                                    "y": 0.1,
                                    "width": 0.6,
                                    "height": 0.4,
                                }
                            ],
                            "polygons": [],
                            "keypoints": [],
                        }
                    },
                }
            ],
            "asset": {"relative_path": "desktop/source.png"},
            "created_at": "2026-12-14T00:00:00Z",
            "pipeline_version": "test",
        }
    )
    task = page._task
    assert task is not None
    assert task.wait(5000)
    application.processEvents()

    assert not page._stage_preview.pixmap().isNull()
    page.close()


def test_model_hub_page_lists_versions_and_confirms_activation(monkeypatch) -> None:
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton, QTableWidget
    from bdalpr.desktop.api_client import LocalApiClient
    from bdalpr.desktop.model_hub import create_model_hub_page
    application = QApplication.instance() or QApplication([])
    calls = []
    monkeypatch.setattr(LocalApiClient, "list_model_versions", lambda self, package: {
        "package_id": package, "active_version": "1.0.0", "publisher_authenticated": True,
            "publisher_id": "test-publisher",
        "versions": [
            {"version": "1.0.0", "file_hashes": {"weights.onnx": "a" * 64}, "integrity_verified": True},
            {"version": "1.1.0", "file_hashes": {"weights.onnx": "b" * 64}, "integrity_verified": True},
        ],
    })
    monkeypatch.setattr(LocalApiClient, "activate_model_version", lambda self, package, version: calls.append((package, version)) or {"active_version": version, "inference_runtime_reloaded": False})
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    page = create_model_hub_page()
    page._token.setText("m" * 40)
    page._package_id.setText("vehicle-detector")
    page._refresh()
    task = page._task
    assert task is not None and task.wait(3000)
    application.processEvents()
    table = page.findChild(QTableWidget)
    assert table.rowCount() == 2
    assert table.item(0, 1).text() == "SHA-256 verified"
    assert "publisher: signature verification enforced" in page._status.text().lower()
    assert not page._rollback_button.isEnabled()
    table.setCurrentCell(1, 0)
    page._update_actions()
    button = next(b for b in page.findChildren(QPushButton) if b.text() == "Activate selected version")
    assert button.isEnabled()
    button.click()
    task = page._task
    assert task is not None and task.wait(3000)
    application.processEvents()
    assert calls == [("vehicle-detector", "1.1.0")]
    assert "not reloaded" in page._status.text().lower()
    page.close()


def test_model_hub_import_button_uses_background_api_worker(tmp_path, monkeypatch) -> None:
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton
    from bdalpr.desktop.api_client import LocalApiClient
    from bdalpr.desktop.model_hub import create_model_hub_page

    application = QApplication.instance() or QApplication([])
    package = tmp_path / "model.zip"
    package.write_bytes(b"PK\\x03\\x04test")
    calls = []
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(package), "ZIP archives (*.zip)"))
    monkeypatch.setattr(
        LocalApiClient,
        "upload_model_package",
        lambda self, path: calls.append(path) or {
            "package_id": "vehicle-detector",
            "version": "1.0.0",
            "file_hashes": {"weights/model.onnx": "a" * 64},
            "publisher_authenticated": True,
            "publisher_id": "test-publisher",
            "license_approved": False,
        },
    )
    page = create_model_hub_page()
    page._token.setText("u" * 40)
    button = next(item for item in page.findChildren(QPushButton) if item.text() == "Import model ZIP...")
    button.click()
    task = page._task
    assert task is not None and task.wait(3000)
    application.processEvents()

    assert calls == [str(package)]
    assert page._package_id.text() == "vehicle-detector"
    assert "version 1.0.0" in page._status.text()
    assert "publisher signature verified" in page._status.text().lower()
    assert button.isEnabled()
    page.close()


def test_model_hub_trusts_publisher_only_after_fingerprint_confirmation(tmp_path, monkeypatch) -> None:
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox, QPushButton
    from bdalpr.desktop.api_client import LocalApiClient
    from bdalpr.desktop.model_hub import create_model_hub_page

    application = QApplication.instance() or QApplication([])
    public_key = tmp_path / "publisher.pem"
    public_key.write_text("-----BEGIN PUBLIC KEY-----\\npublic-key\\n-----END PUBLIC KEY-----", encoding="ascii")
    calls = []
    key_id = "b" * 64
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(public_key), "PEM public keys (*.pem)"))
    monkeypatch.setattr(QInputDialog, "getText", lambda *args, **kwargs: ("publisher-one", True))
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(
        LocalApiClient,
        "inspect_publisher_key",
        lambda self, publisher, pem: calls.append(("inspect", publisher, pem)) or {
            "publisher_id": publisher, "key_id": key_id, "algorithm": "Ed25519", "trusted": False,
        },
    )
    monkeypatch.setattr(
        LocalApiClient,
        "trust_publisher_key",
        lambda self, publisher, pem, fingerprint: calls.append(("trust", publisher, fingerprint)) or {
            "publisher_id": publisher, "key_id": fingerprint, "trusted": True,
        },
    )
    page = create_model_hub_page()
    page._token.setText("v" * 40)
    button = next(item for item in page.findChildren(QPushButton) if item.text() == "Trust publisher key...")
    button.click()

    inspect_task = page._task
    assert inspect_task is not None and inspect_task.wait(3000)
    application.processEvents()
    trust_task = page._task
    assert trust_task is not None and trust_task is not inspect_task
    assert trust_task.wait(3000)
    application.processEvents()

    assert calls[0][0] == "inspect"
    assert calls[1] == ("trust", "publisher-one", key_id)
    assert "trusted publisher publisher-one" in page._status.text().lower()
    assert button.isEnabled()
    page.close()
