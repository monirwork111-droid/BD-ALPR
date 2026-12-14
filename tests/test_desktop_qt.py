import pytest

from bdalpr.desktop.window import MainWindow


def test_qt_desktop_window_creates_navigation_and_honest_placeholders(tmp_path) -> None:
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QLabel, QTabWidget

    from bdalpr.desktop.logging_config import configure_logging
    from bdalpr.desktop.paths import AppPaths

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
    application = QApplication.instance() or QApplication([])
    window = MainWindow()
    tabs = window.findChild(QTabWidget)

    assert window.windowTitle() == "BD-ALPR Autonomous Learning AI"
    assert tabs is not None
    assert tabs.count() == 7
    assert [tabs.tabText(index) for index in range(tabs.count())] == [
        "Overview",
        "Live Recognition",
        "Training",
        "Human Review",
        "Model & Dataset Hub",
        "Diagnostics",
        "Settings",
    ]
    labels = [label.text() for label in window.findChildren(QLabel)]
    assert any("AI pipeline status: NOT IMPLEMENTED" in label for label in labels)
    assert "no camera or image is processed" in window.statusBar().currentMessage().lower()

    window.close()
    application.processEvents()
    for handler in logger.handlers:
        handler.flush()
    assert "Desktop window close requested" in (app_paths.logs / "bdalpr.log").read_text(
        encoding="utf-8"
    )
    for handler in list(logger.handlers):
        if getattr(handler, "_bdalpr_handler", False):
            logger.removeHandler(handler)
            handler.close()
