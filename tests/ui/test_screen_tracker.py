import pytest
from PySide6.QtCore import QObject, QPoint, QRect, Signal
from pytestqt.qtbot import QtBot

from duskit.core.animation import Animator
from duskit.core.behavior import Behavior
from duskit.ui.creature_window import FEET_BELOW, CreatureWindow
from duskit.ui.frame_driver import FrameDriver
from duskit.ui.screen_tracker import SCREEN_SIGNALS, ScreenTracker


class FakeScreen(QObject):
    availableGeometryChanged = Signal(QRect)
    geometryChanged = Signal(QRect)
    logicalDotsPerInchChanged = Signal(float)
    physicalDotsPerInchChanged = Signal(float)

    def __init__(self, geometry: QRect, available: QRect) -> None:
        super().__init__()
        self._geometry = geometry
        self._available = available

    def geometry(self) -> QRect:
        return self._geometry

    def availableGeometry(self) -> QRect:
        return self._available


class FakeApp(QObject):
    screenAdded = Signal(object)
    screenRemoved = Signal(object)
    primaryScreenChanged = Signal(object)

    def __init__(self, screens: list[FakeScreen]) -> None:
        super().__init__()
        self._screens = screens

    def screens(self) -> list[FakeScreen]:
        return list(self._screens)


MAIN = (QRect(0, 0, 1920, 1080), QRect(0, 0, 1920, 1040))
LEFT = (QRect(-1280, 0, 1280, 1024), QRect(-1280, 0, 1280, 984))


def make(
    qtbot: QtBot, *rects: tuple[QRect, QRect]
) -> tuple[FakeApp, list[FakeScreen], CreatureWindow, ScreenTracker]:
    screens = [FakeScreen(g, a) for g, a in rects]
    app = FakeApp(screens)
    window = CreatureWindow()
    qtbot.addWidget(window)
    window.move(300, 0)
    tracker = ScreenTracker(app, window, coalesce_ms=5)
    return app, screens, window, tracker


def feet_bottom(window: CreatureWindow) -> int:
    return window.y() + window.height() - FEET_BELOW


def test_refresh_puts_feet_on_work_area_bottom(qtbot: QtBot) -> None:
    _, _, window, tracker = make(qtbot, MAIN)
    tracker.refresh()
    assert feet_bottom(window) == 1040
    assert window.x() == 300


def test_work_area_change_keeps_x_and_clamps(qtbot: QtBot) -> None:
    _, (screen,), window, tracker = make(qtbot, MAIN)
    tracker.refresh()
    screen._available = QRect(0, 0, 1920, 1000)
    screen.availableGeometryChanged.emit(screen._available)
    qtbot.waitUntil(lambda: feet_bottom(window) == 1000, timeout=1000)
    assert window.x() == 300
    screen._available = QRect(0, 0, 200, 1000)
    screen.availableGeometryChanged.emit(screen._available)
    qtbot.waitUntil(lambda: window.x() == 200 - window.width(), timeout=1000)


def test_bursts_are_coalesced(qtbot: QtBot) -> None:
    _, (screen,), _, tracker = make(qtbot, MAIN)
    moves: list[int] = []
    tracker.move_to = lambda x, y: moves.append(1)  # type: ignore[method-assign]
    for _ in range(5):
        screen.geometryChanged.emit(MAIN[0])
        screen.logicalDotsPerInchChanged.emit(144.0)
    qtbot.waitUntil(lambda: len(moves) >= 1, timeout=1000)
    qtbot.wait(40)
    assert moves == [1]


def test_tracked_screen_signals_include_dpi_geometry_and_work_area() -> None:
    required = {
        "availableGeometryChanged",
        "geometryChanged",
        "logicalDotsPerInchChanged",
    }
    assert required <= set(SCREEN_SIGNALS)


def test_every_signal_schedules_an_update(qtbot: QtBot) -> None:
    app, (screen,), _, tracker = make(qtbot, MAIN)
    signals = [
        app.primaryScreenChanged,
        app.screenAdded,
        app.screenRemoved,
        *[getattr(screen, name) for name in SCREEN_SIGNALS],
    ]
    for signal in signals:
        tracker._timer.stop()
        signal.emit(screen if signal in signals[:3] else 1)
        assert tracker._timer.isActive()


def test_unplugged_screen_moves_to_nearest_and_unhooks(qtbot: QtBot) -> None:
    app, screens, window, tracker = make(qtbot, MAIN, LEFT)
    tracker.move_to(-600, 800)
    tracker.refresh()
    assert feet_bottom(window) == 984
    gone = screens.pop(1)
    app.screenRemoved.emit(gone)
    qtbot.waitUntil(lambda: feet_bottom(window) == 1040, timeout=1000)
    assert window.x() == 0
    assert tracker._connected == screens
    tracker._timer.stop()
    for name in SCREEN_SIGNALS:  # stale signals must not schedule anything
        getattr(gone, name).emit(1)
        assert not tracker._timer.isActive()


def test_os_moving_the_window_first_does_not_change_the_target(
    qtbot: QtBot,
) -> None:
    """The OS may shove the window onto another screen before the timer fires."""
    app, screens, window, tracker = make(qtbot, MAIN, LEFT)
    tracker.move_to(-600, 0)
    tracker.refresh()
    gone = screens.pop(0)  # MAIN unplugged; LEFT stays
    app.screenRemoved.emit(gone)
    window.move(1800, 900)  # OS relocates the window before the timer fires
    qtbot.waitUntil(lambda: feet_bottom(window) == 984, timeout=1000)
    assert window.x() == -600  # decided from the settled position, kept on LEFT


def test_added_screen_is_tracked(qtbot: QtBot) -> None:
    app, screens, _, tracker = make(qtbot, MAIN)
    extra = FakeScreen(*LEFT)
    screens.append(extra)
    app.screenAdded.emit(extra)
    assert extra in tracker._connected


def test_no_screens_does_not_crash(qtbot: QtBot) -> None:
    _, _, window, tracker = make(qtbot)
    tracker.refresh()
    assert window.pos().x() == 300


RIGHT = (QRect(1920, 0, 1920, 1080), QRect(1920, 0, 1920, 1040))


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t


class Rng:
    def uniform(self, a: float, b: float) -> float:
        return a


@pytest.mark.parametrize("now", [0.5, 3.0], ids=["idle", "walking"])
def test_frame_before_refresh_does_not_overwrite_settled_position(
    qtbot: QtBot, now: float
) -> None:
    """Unplug the screen he walks on; the OS shoves the window to the far left
    and a frame runs inside the coalesce window before the tracker refreshes."""
    app, screens, window, tracker = make(qtbot, LEFT, MAIN, RIGHT)
    tracker.move_to(2500, 0)
    tracker.refresh()
    clock = Clock()
    driver = FrameDriver(
        window,
        Animator(clock, Rng()),
        cursor_pos=QPoint,
        behavior=Behavior(clock, Rng(), 2500),
        walk_range=tracker.walk_range,
        move_to=tracker.move_to,
        position=lambda: tracker.settled,
    )
    clock.t = now
    driver.step()
    gone = screens.pop(2)
    app.screenRemoved.emit(gone)
    window.move(-900, 200)  # OS relocates the window onto LEFT
    clock.t = now + 0.033
    driver.step()  # before the coalesced refresh
    qtbot.waitUntil(lambda: feet_bottom(window) == 1040, timeout=1000)
    assert window.x() == 1920 - window.width()  # right edge of MAIN, not far left
