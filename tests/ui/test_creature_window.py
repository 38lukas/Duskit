import sys

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from duskit.app import build, start_position
from duskit.core.animation import Pose
from duskit.ui.creature_art import (
    BELLY_COLOR,
    BODY_COLOR,
    FIN_COLOR,
    GLOW_COLOR,
)
from duskit.ui.creature_window import CREATURE_SIZE, CreatureWindow
from duskit.ui.frame_driver import FrameDriver
from duskit.ui.screen_tracker import ScreenTracker
from duskit.ui.win32_style import (
    WS_EX_NOACTIVATE,
    WS_EX_TOOLWINDOW,
    make_no_activate,
    no_activate_style,
)

from .feet import painted_bottom


@pytest.fixture
def creature(qtbot: QtBot) -> CreatureWindow:
    window = CreatureWindow()
    qtbot.addWidget(window)
    return window


def test_window_is_frameless_topmost_tool_without_focus(
    creature: CreatureWindow,
) -> None:
    flags = creature.windowFlags()
    for flag in (
        Qt.WindowType.Tool,
        Qt.WindowType.FramelessWindowHint,
        Qt.WindowType.WindowStaysOnTopHint,
        Qt.WindowType.WindowDoesNotAcceptFocus,
    ):
        assert flags & flag == flag
    assert creature.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert creature.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert creature.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert creature.width() == creature.height() == CREATURE_SIZE


def test_showing_does_not_steal_focus(qtbot: QtBot, creature: CreatureWindow) -> None:
    creature.show()
    qtbot.waitExposed(creature)
    assert not creature.isActiveWindow()
    assert QApplication.activeWindow() is not creature


def test_mask_covers_body_but_not_corners(creature: CreatureWindow) -> None:
    mask = creature.mask()
    centre = creature.rect().center()
    assert mask.contains(centre)
    assert mask.contains(QPoint(centre.x(), creature.height() - 6))
    for corner in (
        QPoint(0, 0),
        QPoint(creature.width() - 1, 0),
        QPoint(0, creature.height() - 1),
        QPoint(creature.width() - 1, creature.height() - 1),
    ):
        assert not mask.contains(corner)


def test_painted_pixels_stay_inside_mask(creature: CreatureWindow) -> None:
    image = QImage(creature.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    mask = creature.mask()
    creature.clearMask()  # render unclipped, so the check is not tautological
    creature.render(image)
    painted = 0
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > 0:
                painted += 1
                assert mask.contains(QPoint(x, y)), (x, y)
    assert painted > 0
    for x, y, color in (
        (50, 34, BODY_COLOR),
        (50, 85, BELLY_COLOR),
        (18, 17, FIN_COLOR),
        (82, 17, FIN_COLOR),
        (93, 71, GLOW_COLOR),
    ):
        spot = creature.art_transform().map(QPointF(x, y)).toPoint()
        assert image.pixelColor(spot) == color, (x, y)


def test_context_menu_quit_emits_quit_requested(
    qtbot: QtBot, creature: CreatureWindow
) -> None:
    menu = creature.build_menu()
    actions = menu.actions()
    assert [a.text() for a in actions] == ["Quit"]
    with qtbot.waitSignal(creature.quit_requested, timeout=1000):
        actions[0].trigger()


def test_build_wires_quit_and_places_window_on_screen(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    quits: list[bool] = []
    monkeypatch.setattr(app, "quit", lambda: quits.append(True))
    window = build(app)
    qtbot.addWidget(window)
    window.build_menu().actions()[0].trigger()
    assert quits == [True]
    area = app.primaryScreen().availableGeometry()
    assert window.x() == start_position(window, app).x()
    # Hit mask stays inside the work area; he drops in from its top edge.
    assert area.contains(window.mask().boundingRect().translated(window.pos()))
    assert window.y() == start_position(window, app).y() == area.y()
    driver = window.findChild(FrameDriver)
    assert driver is not None
    assert driver.timer.isActive()


def area_bottom(app: QApplication) -> int:
    area = app.primaryScreen().availableGeometry()
    return area.y() + area.height()


def test_no_activate_style_adds_bits() -> None:
    style = no_activate_style(0x100)
    assert style & WS_EX_NOACTIVATE
    assert style & WS_EX_TOOLWINDOW
    assert style & 0x100


def test_make_no_activate_ignores_null_handle() -> None:
    assert make_no_activate(0) is False


@pytest.mark.skipif(sys.platform != "win32", reason="Win32 only")
def test_shown_window_has_no_activate_style(
    qtbot: QtBot, creature: CreatureWindow
) -> None:
    import ctypes

    creature.show()
    qtbot.waitExposed(creature)
    user32 = ctypes.WinDLL("user32")
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    ex_style = int(user32.GetWindowLongPtrW(int(creature.winId()), -20))
    assert ex_style & WS_EX_NOACTIVATE
    assert ex_style & WS_EX_TOOLWINDOW


def test_gaps_in_the_silhouette_pass_clicks(creature: CreatureWindow) -> None:
    # Facing left: beside the body below the fin, and between head and tail glow.
    for x, y in ((8, 75), (95, 56)):
        spot = creature.art_transform().map(QPointF(x, y)).toPoint()
        assert not creature.mask().contains(spot), (x, y)
    creature.set_pose(Pose(facing=1))  # mirrored art, mirrored gaps
    for x, y in ((92, 75), (5, 56)):
        spot = creature.art_transform().map(QPointF(x, y)).toPoint()
        assert not creature.mask().contains(spot), (x, y)


def test_start_position_without_primary_screen(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    window = CreatureWindow()
    qtbot.addWidget(window)
    monkeypatch.setattr(app, "primaryScreen", lambda: None)
    assert start_position(window, app) == QPoint(0, 0)


@pytest.mark.skipif(sys.platform != "win32", reason="Win32 only")
def test_dpr_change_reapplies_the_native_mask(
    qtbot: QtBot, creature: CreatureWindow
) -> None:
    import ctypes

    creature.show()
    qtbot.waitExposed(creature)
    user32 = ctypes.WinDLL("user32")
    gdi32 = ctypes.WinDLL("gdi32")
    user32.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    user32.GetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi32.CreateRectRgn.restype = ctypes.c_void_p
    gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    hwnd = int(creature.winId())
    region = gdi32.CreateRectRgn(0, 0, 0, 0)
    no_region = 0  # GetWindowRgn: the window has no region
    try:
        user32.SetWindowRgn(hwnd, None, 0)  # simulate a lost or stale region
        assert user32.GetWindowRgn(hwnd, region) == no_region
        QApplication.sendEvent(creature, QEvent(QEvent.Type.DevicePixelRatioChange))
        assert user32.GetWindowRgn(hwnd, region) != no_region
    finally:
        gdi32.DeleteObject(region)


def test_build_walks_and_keeps_the_settled_position(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Clock:
        t = 0.0

        def now(self) -> float:
            return self.t

    class Rng:
        def uniform(self, a: float, b: float) -> float:
            return a  # walks right as soon as the idle spell is over

    clock = Clock()
    monkeypatch.setattr("duskit.app.SystemClock", lambda: clock)
    monkeypatch.setattr("duskit.app.system_rng", lambda: Rng())
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    window = build(app)
    qtbot.addWidget(window)
    driver = window.findChild(FrameDriver)
    tracker = window.findChild(ScreenTracker)
    assert driver is not None and tracker is not None
    for _ in range(600):  # he drops in first; walking starts after landing
        if not tracker.airborne:
            break
        clock.t += 0.033
        driver.step()
    assert not tracker.airborne
    assert window.y() + painted_bottom(window) == area_bottom(app)
    start = window.x()
    clock.t += 3.0
    driver.step()
    clock.t += 0.1
    driver.step()
    assert window.x() > start
    assert tracker.settled == (window.x(), window.y())
    moved = window.x()
    tracker.refresh()  # a screen change must not undo the walk
    assert window.x() == moved
    window.move(moved - 200, window.y())  # the OS shoves the window sideways
    clock.t += 0.1
    driver.step()
    assert tracker.settled[0] >= moved  # the driver went by the settled position


def test_dpr_change_keeps_the_mask_of_the_current_facing(
    creature: CreatureWindow,
) -> None:
    creature.set_pose(Pose(facing=1))
    right = creature.mask()
    assert right != creature.hit_region(-1)
    QApplication.sendEvent(creature, QEvent(QEvent.Type.DevicePixelRatioChange))
    assert creature.mask() == right
