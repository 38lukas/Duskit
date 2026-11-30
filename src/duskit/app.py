"""All wiring: builds the Qt app and Duskit's window."""

import sys
from pathlib import Path

from PySide6.QtCore import QPoint
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from duskit.core.animation import Animator
from duskit.core.behavior import Behavior
from duskit.system import SystemClock, system_rng
from duskit.ui.creature_window import CreatureWindow
from duskit.ui.frame_driver import FrameDriver
from duskit.ui.screen_tracker import ScreenTracker


def start_position(window: CreatureWindow, app: QApplication) -> QPoint:
    """Bottom-right of the primary screen's work area, just above the taskbar."""
    screen = app.primaryScreen()
    if screen is None:  # no screen yet; the tracker places him when one appears
        return QPoint(0, 0)
    area = screen.availableGeometry()
    margin = 24
    return QPoint(
        area.right() - window.width() - margin,
        area.bottom() - window.height() + 1,
    )


def build(app: QApplication) -> CreatureWindow:
    window = CreatureWindow()
    window.quit_requested.connect(app.quit)
    window.move(start_position(window, app))
    tracker = ScreenTracker(app, window)
    tracker.refresh()
    clock, rng = SystemClock(), system_rng()
    driver = FrameDriver(
        window,
        Animator(clock, rng),
        behavior=Behavior(clock, rng, window.x()),
        walk_range=tracker.walk_range,
        move_to=tracker.move_to,
        position=lambda: tracker.settled,
    )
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
