import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from duskit.app import build
from duskit.core.animation import Animator
from duskit.core.behavior import Behavior, Mode
from duskit.core.throwing import ThrowTracker
from duskit.ui.creature_window import CreatureWindow
from duskit.ui.drag_controller import DragController
from duskit.ui.frame_driver import FrameDriver
from duskit.ui.screen_tracker import ScreenTracker

from .test_fall_ui import Clock, Rng
from .test_screen_tracker import LEFT, MAIN, FakeApp, FakeScreen, feet_bottom, make

LEFT_BUTTON = Qt.MouseButton.LeftButton


class Rig:
    def __init__(self, qtbot: QtBot, *rects: tuple[QRect, QRect]) -> None:
        self.app: FakeApp
        self.screens: list[FakeScreen]
        self.window: CreatureWindow
        self.tracker: ScreenTracker
        self.app, self.screens, self.window, self.tracker = make(qtbot, *rects)
        self.clock = Clock()
        self.down = True
        y = 1040 + 3 - self.window.height()
        self.tracker.move_to(300, y)  # standing on MAIN
        self.behavior = Behavior(self.clock, Rng(), 300, y)
        self.driver = FrameDriver(
            self.window,
            Animator(self.clock, Rng()),
            cursor_pos=QPoint,
            behavior=self.behavior,
            walk_range=self.tracker.walk_range,
            move_to=self.tracker.move_to,
            position=lambda: self.tracker.settled,
            floor=self.tracker.floor_y,
            set_airborne=self.tracker.set_airborne,
            air_range=self.tracker.air_range,
            drag_range=self.tracker.drag_range,
            skip_gaps=self.tracker.skip_gaps,
            terrain=self.tracker.terrain,
        )
        self.controller = DragController(
            self.window,
            self.behavior,
            self.tracker,
            ThrowTracker(self.clock),
            button_down=lambda: self.down,
            watchdog_ms=10,
        )

    def mode(self) -> Mode:
        return self.behavior.mode

    def frames(self, n: int) -> None:
        for _ in range(n):
            self.clock.t += 0.016
            self.driver.step()

    def event(
        self, kind: QEvent.Type, x: int, y: int, button: Qt.MouseButton, held: bool
    ) -> QMouseEvent:
        pos = QPointF(x, y)
        buttons = LEFT_BUTTON if held else Qt.MouseButton.NoButton
        local = pos - QPointF(self.window.pos())
        return QMouseEvent(
            kind, local, pos, button, buttons, Qt.KeyboardModifier.NoModifier
        )

    def press(self, x: int, y: int) -> None:
        self.window.mousePressEvent(
            self.event(QEvent.Type.MouseButtonPress, x, y, LEFT_BUTTON, True)
        )

    def move(self, x: int, y: int, held: bool = True) -> None:
        self.window.mouseMoveEvent(
            self.event(QEvent.Type.MouseMove, x, y, Qt.MouseButton.NoButton, held)
        )

    def release(self, x: int, y: int) -> None:
        self.window.mouseReleaseEvent(
            self.event(QEvent.Type.MouseButtonRelease, x, y, LEFT_BUTTON, False)
        )

    def drag(self, points: list[tuple[int, int]], dt: float = 0.01) -> None:
        for x, y in points:
            self.move(x, y)
            self.clock.t += dt


def standing(rig: Rig) -> tuple[int, int]:
    rig.frames(3)
    assert rig.mode() is Mode.IDLE
    return rig.tracker.settled


def test_click_without_passing_the_threshold_is_a_click_not_a_drag(
    qtbot: QtBot,
) -> None:
    rig = Rig(qtbot, MAIN)
    start = standing(rig)
    clicks: list[int] = []
    rig.window.clicked.connect(lambda: clicks.append(1))
    rig.press(330, 880)
    rig.move(333, 882)  # 3.6 px
    rig.release(333, 882)
    assert clicks == [1]
    assert rig.mode() is Mode.IDLE and rig.tracker.settled == start


def test_moving_past_the_threshold_starts_a_drag_that_follows_the_pointer(
    qtbot: QtBot,
) -> None:
    rig = Rig(qtbot, MAIN)
    standing(rig)
    clicks: list[int] = []
    rig.window.clicked.connect(lambda: clicks.append(1))
    ox, oy = rig.window.x(), rig.window.y()
    rig.press(ox + 30, oy + 40)
    rig.drag([(ox + 60, oy + 40), (ox + 200, oy - 100)])
    assert rig.mode() is Mode.DRAGGED and rig.tracker.airborne
    assert (rig.window.x(), rig.window.y()) == (ox + 170, oy - 140)
    rig.frames(5)  # frames while held: the driver must not pull him back
    assert (rig.window.x(), rig.window.y()) == (ox + 170, oy - 140)
    assert rig.tracker.airborne
    rig.release(ox + 200, oy - 100)
    assert clicks == []


def test_release_after_a_pause_just_drops(qtbot: QtBot) -> None:
    rig = Rig(qtbot, MAIN)
    standing(rig)
    ox, oy = rig.window.x(), rig.window.y()
    rig.press(ox + 30, oy + 40)
    rig.drag([(ox + 30 + 50 * i, oy - 100) for i in range(1, 8)])
    rig.clock.t += 0.5
    rig.release(ox + 380, oy - 100)
    assert rig.mode() is Mode.FALL
    assert (rig.behavior.vx, rig.behavior.vy) == (0.0, 0.0)


def test_fast_release_throws_and_he_lands_on_the_ground(qtbot: QtBot) -> None:
    rig = Rig(qtbot, MAIN)
    standing(rig)
    ox, oy = rig.window.x(), rig.window.y()
    rig.press(ox + 30, oy + 40)
    rig.drag([(ox + 30 + 12 * i, oy - 50 - 2 * i) for i in range(1, 8)])
    rig.release(ox + 30 + 12 * 8, oy - 50 - 16)
    assert rig.mode() is Mode.FALL
    assert rig.behavior.vx > 800 and rig.behavior.vy < 0
    rig.frames(300)
    assert rig.mode() is Mode.IDLE and feet_bottom(rig.window) == 1040
    assert not rig.tracker.airborne


def test_throw_across_monitors_lands_on_the_other_screens_floor(
    qtbot: QtBot,
) -> None:
    # The left screen is shorter: its floor is above his. He must throw high
    # enough to clear that edge (a low throw meets it as a wall, see test_flight).
    rig = Rig(qtbot, MAIN, LEFT)
    standing(rig)
    ox, oy = rig.window.x(), rig.window.y()
    rig.press(ox + 30, oy + 40)
    rig.drag([(ox + 30 - 25 * i, oy + 40 - 14 * i) for i in range(1, 9)])
    rig.release(ox + 30 - 25 * 9, oy + 40 - 14 * 9)
    assert rig.behavior.vx < -1000
    rig.frames(600)
    assert rig.mode() in (Mode.IDLE, Mode.WALK)
    assert rig.window.x() < 0  # on the left screen
    assert feet_bottom(rig.window) == 984


def test_dragging_into_a_gap_or_off_screen_stays_reachable(qtbot: QtBot) -> None:
    gap = (QRect(2020, 0, 1000, 1000), QRect(2020, 0, 1000, 960))  # 100 px gap
    rig = Rig(qtbot, MAIN, gap)
    standing(rig)
    ox, oy = rig.window.x(), rig.window.y()
    rig.press(ox + 30, oy + 40)
    rig.drag([(ox + 100, oy), (1970, 300)])  # pointer in the gap
    x = rig.window.x()
    assert 0 <= x <= 1920 - 112 or 2020 <= x <= 3020 - 112
    rig.drag([(-9000, -9000)])
    assert (rig.window.x(), rig.window.y()) == (0, 0)
    rig.drag([(9000, 9000)])
    assert rig.window.x() == 3020 - 112 and rig.window.y() == 960 + 3 - 112


def test_lost_mouse_events_do_not_leave_him_stuck(qtbot: QtBot) -> None:
    rig = Rig(qtbot, MAIN)
    standing(rig)
    ox, oy = rig.window.x(), rig.window.y()
    rig.press(ox + 30, oy + 40)
    rig.drag([(ox + 30, oy - 80), (ox + 30, oy - 160)])
    assert rig.mode() is Mode.DRAGGED
    rig.move(ox + 30, oy - 200, held=False)  # a move with the button up
    assert rig.mode() is Mode.FALL
    assert (rig.behavior.vx, rig.behavior.vy) == (0.0, 0.0)
    rig.frames(300)
    assert feet_bottom(rig.window) == 1040


def test_watchdog_releases_a_drag_when_no_event_arrives(qtbot: QtBot) -> None:
    rig = Rig(qtbot, MAIN)
    standing(rig)
    ox, oy = rig.window.x(), rig.window.y()
    rig.press(ox + 30, oy + 40)
    rig.drag([(ox + 30, oy - 80)])
    assert rig.mode() is Mode.DRAGGED
    rig.down = False
    qtbot.waitUntil(lambda: rig.mode() is Mode.FALL, timeout=1000)


def test_ungrab_deactivate_and_hide_cancel_a_drag(qtbot: QtBot) -> None:
    rig = Rig(qtbot, MAIN)
    standing(rig)
    ox, oy = rig.window.x(), rig.window.y()
    for kind in (QEvent.Type.UngrabMouse, QEvent.Type.WindowDeactivate):
        rig.press(ox + 30, oy + 40)
        rig.drag([(ox + 30, oy - 80)])
        assert rig.mode() is Mode.DRAGGED
        rig.window.event(QEvent(kind))
        assert rig.mode() is Mode.FALL
    rig.press(ox + 30, oy + 40)
    rig.drag([(ox + 30, oy - 80)])
    assert rig.mode() is Mode.DRAGGED
    rig.window.show()
    rig.window.hide()
    assert rig.mode() is Mode.FALL


def test_screen_removed_mid_drag_pulls_him_onto_a_remaining_screen(
    qtbot: QtBot,
) -> None:
    rig = Rig(qtbot, MAIN, LEFT)
    standing(rig)
    ox, oy = rig.window.x(), rig.window.y()
    rig.press(ox + 30, oy + 40)
    rig.drag([(-600, 100), (-700, 120)])
    assert rig.window.x() < 0
    gone = rig.screens.pop(1)
    rig.app.screenRemoved.emit(gone)
    rig.window.move(-700, 100)  # the OS shoves the window
    rig.frames(2)
    assert rig.mode() is Mode.DRAGGED
    rig.release(-700, 120)  # release with the left screen gone
    assert rig.mode() is Mode.FALL
    assert 0 <= rig.window.x() <= 1920 - 112
    rig.frames(400)
    assert rig.mode() is Mode.IDLE and feet_bottom(rig.window) == 1040


def test_right_button_does_not_start_a_drag(qtbot: QtBot) -> None:
    rig = Rig(qtbot, MAIN)
    standing(rig)
    rig.window.mousePressEvent(
        rig.event(
            QEvent.Type.MouseButtonPress, 330, 880, Qt.MouseButton.RightButton, False
        )
    )
    rig.move(500, 500)
    assert rig.mode() is Mode.IDLE


def test_grab_offset_is_taken_at_press_not_at_drag_start(qtbot: QtBot) -> None:
    rig = Rig(qtbot, MAIN)
    rig.tracker.move_to(300, 100)
    rig.tracker.set_airborne(True)
    rig.behavior.drop(300, 100)
    rig.press(350, 150)  # on his body at offset (50, 50), while he falls
    rig.frames(8)
    fallen = rig.window.y()
    assert fallen > 100
    rig.move(362, 150)  # past the threshold: drag starts now
    assert (rig.window.x(), rig.window.y()) == (312, 100)  # pointer on the same spot
    rig.move(500, 400)
    assert (rig.window.x(), rig.window.y()) == (450, 350)


def test_a_pause_before_release_means_no_throw_through_the_controller(
    qtbot: QtBot,
) -> None:
    for pause, thrown in ((0.05, True), (0.085, False), (0.1, False), (0.115, False)):
        rig = Rig(qtbot, MAIN)
        standing(rig)
        ox, oy = rig.window.x(), rig.window.y()
        rig.press(ox + 30, oy + 40)
        rig.drag([(ox + 30 + 25 * i, oy - 100) for i in range(1, 10)], 0.01)
        rig.clock.t += pause - 0.01
        rig.release(ox + 30 + 25 * 10, oy - 100)
        assert rig.mode() is Mode.FALL
        assert (rig.behavior.vx != 0.0) is thrown, pause


def test_build_wires_the_physical_button_into_the_drag_watchdog(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Clock()
    held = [True]
    monkeypatch.setattr("duskit.app.SystemClock", lambda: clock)
    monkeypatch.setattr("duskit.app.system_rng", lambda: Rng())
    monkeypatch.setattr("duskit.app.primary_button_down", lambda: held[0])
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    window = build(app)
    qtbot.addWidget(window)
    driver = window.findChild(FrameDriver)
    assert driver is not None and driver._behavior is not None
    behavior = driver._behavior
    start = window.pos()

    def event(kind: QEvent.Type, dx: int, button: Qt.MouseButton) -> QMouseEvent:
        pos = QPointF(start.x() + 20 + dx, start.y() + 20)
        held_buttons = LEFT_BUTTON if held[0] else Qt.MouseButton.NoButton
        return QMouseEvent(
            kind, QPointF(20 + dx, 20), pos, button, held_buttons,
            Qt.KeyboardModifier.NoModifier,
        )  # fmt: skip

    window.mousePressEvent(event(QEvent.Type.MouseButtonPress, 0, LEFT_BUTTON))
    window.mouseMoveEvent(event(QEvent.Type.MouseMove, 30, Qt.MouseButton.NoButton))
    assert behavior.mode is Mode.DRAGGED
    qtbot.wait(300)
    assert behavior.mode is Mode.DRAGGED  # button still physically down
    held[0] = False  # the release never reached Qt (lock screen, UAC)
    qtbot.waitUntil(lambda: behavior.mode is Mode.FALL, timeout=2000)
