import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QLabel, QTabWidget

from bdalpr.desktop.window import MainWindow


def test_qt_desktop_window_creates_navigation_and_honest_placeholders() -> None:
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
