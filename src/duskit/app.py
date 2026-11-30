"""All wiring: builds the Qt app and Duskit's window."""

import sys
from pathlib import Path

from PySide6.QtCore import QPoint
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from duskit.core.animation import Animator
from duskit.system import SystemClock, system_rng
from duskit.ui.creature_window import CreatureWindow
from duskit.ui.frame_driver import FrameDriver


def start_position(window: CreatureWindow, app: QApplication) -> QPoint:
    """Bottom-right of the primary screen's work area, just above the taskbar."""
    area = app.primaryScreen().availableGeometry()
    margin = 24
    return QPoint(
        area.right() - window.width() - margin,
        area.bottom() - window.height() + 1,
    )


def build(app: QApplication) -> CreatureWindow:
    window = CreatureWindow()
    window.quit_requested.connect(app.quit)
    window.move(start_position(window, app))
    driver = FrameDriver(window, Animator(SystemClock(), system_rng()))
    driver.start()
    return window


ICON_PATH = Path(__file__).parent / "assets" / "duskit.ico"


def run() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    assert isinstance(app, QApplication)
    app.setWindowIcon(QIcon(str(ICON_PATH)))
    app.setQuitOnLastWindowClosed(False)
    window = build(app)
    window.show()
    return app.exec()
