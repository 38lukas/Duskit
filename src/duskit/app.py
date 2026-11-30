"""All wiring: builds the Qt app and Duskit's window."""

import sys

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication

from duskit.core.animation import Animator
from duskit.system import SystemClock, system_rng
from duskit.ui.blob import BlobWindow
from duskit.ui.frame_driver import FrameDriver


def start_position(window: BlobWindow, app: QApplication) -> QPoint:
    """Bottom-right of the primary screen's work area, just above the taskbar."""
    area = app.primaryScreen().availableGeometry()
    margin = 24
    return QPoint(
        area.right() - window.width() - margin,
        area.bottom() - window.height() + 1,
    )


def build(app: QApplication) -> BlobWindow:
    window = BlobWindow()
    window.quit_requested.connect(app.quit)
    window.move(start_position(window, app))
    driver = FrameDriver(window, Animator(SystemClock(), system_rng()))
    driver.start()
    return window


def run() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    assert isinstance(app, QApplication)
    app.setQuitOnLastWindowClosed(False)
    window = build(app)
    window.show()
    return app.exec()
