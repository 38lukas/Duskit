"""All wiring: builds the Qt app and Duskit's window."""

import sys
from pathlib import Path

from PySide6.QtCore import QPoint
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from duskit.core.animation import Animator
from duskit.core.behavior import Behavior
from duskit.core.throwing import ThrowTracker
from duskit.sensors.mouse import primary_button_down
from duskit.system import SystemClock, system_rng
from duskit.ui.creature_window import FEET_BELOW, CreatureWindow
from duskit.ui.drag_controller import DragController
from duskit.ui.frame_driver import FrameDriver
from duskit.ui.screen_tracker import ScreenTracker


def start_position(window: CreatureWindow, app: QApplication) -> QPoint:
    """Top of the primary screen's work area, near its right edge, where he drops
    in from. A work area too short for him starts on the ground instead, so no
    frame ever shows him over the taskbar."""
    screen = app.primaryScreen()
    if screen is None:  # no screen yet; the tracker places him when one appears
        return QPoint(0, 0)
    area = screen.availableGeometry()
    margin = 24
    ground = area.y() + area.height() + FEET_BELOW - window.height()
    return QPoint(area.right() - window.width() - margin, min(area.y(), ground))


def build(app: QApplication) -> CreatureWindow:
    window = CreatureWindow()
    window.quit_requested.connect(app.quit)
    window.move(start_position(window, app))
    tracker = ScreenTracker(app, window)
    tracker.set_airborne(True)  # refresh keeps the drop height, only fixes x
    tracker.refresh()
    clock, rng = SystemClock(), system_rng()
    behavior = Behavior(clock, rng, window.x(), window.y())
    behavior.drop(window.x(), window.y())
    driver = FrameDriver(
        window,
        Animator(clock, rng),
        behavior=behavior,
        walk_range=tracker.walk_range,
        move_to=tracker.move_to,
        position=lambda: tracker.settled,
        floor=tracker.floor_y,
        set_airborne=tracker.set_airborne,
        air_range=tracker.air_range,
        drag_range=tracker.drag_range,
        skip_gaps=tracker.skip_gaps,
        terrain=tracker.terrain,
    )
    DragController(window, behavior, tracker, ThrowTracker(clock), primary_button_down)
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
