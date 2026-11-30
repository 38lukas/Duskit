import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from duskit.app import build, start_position
from duskit.core.animation import SQUASH_DEPTH, Animator, Pose, deform
from duskit.core.behavior import Behavior, Mode
from duskit.ui.creature_window import FEET_BELOW, CreatureWindow
from duskit.ui.frame_driver import FrameDriver
from duskit.ui.screen_tracker import ScreenTracker

from .feet import painted_bottom
from .test_screen_tracker import MAIN, FakeApp, FakeScreen, feet_bottom, make

DEFORMS = [-1.0, -0.5, 0.5, 1.0]


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t


class Rng:
    def uniform(self, a: float, b: float) -> float:
        return a


def deformed(q: float, facing: int) -> Pose:
    sx, sy = deform(q)
    return Pose(scale_x=sx, scale_y=sy, facing=facing)


def render(window: CreatureWindow) -> QImage:
    image = QImage(window.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    window.render(image)
    return image


def painted_pixels(image: QImage) -> set[tuple[int, int]]:
    return {
        (x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() > 0
    }


@pytest.fixture
def creature(qtbot: QtBot) -> CreatureWindow:
    window = CreatureWindow()
    qtbot.addWidget(window)
    return window


@pytest.mark.parametrize("facing", [-1, 1])
@pytest.mark.parametrize("q", DEFORMS)
def test_squash_and_stretch_paint_inside_the_mask(
    creature: CreatureWindow, q: float, facing: int
) -> None:
    creature.set_pose(deformed(q, facing))
    mask = creature.mask()
    creature.clearMask()
    painted = painted_pixels(render(creature))
    assert painted
    assert all(mask.contains(QPoint(x, y)) for x, y in painted)


@pytest.mark.parametrize("facing", [-1, 1])
@pytest.mark.parametrize("q", DEFORMS)
def test_squash_and_stretch_keep_the_feet_on_the_ground_line(
    creature: CreatureWindow, q: float, facing: int
) -> None:
    creature.set_pose(Pose(facing=facing))
    rest = painted_bottom(creature)
    creature.set_pose(deformed(q, facing))
    assert painted_bottom(creature) == pytest.approx(rest, abs=1.0)
    assert rest == creature.height() - FEET_BELOW


@pytest.mark.parametrize("facing", [-1, 1])
def test_mask_does_not_swallow_visibly_empty_areas(
    creature: CreatureWindow, facing: int
) -> None:
    """Every mask pixel is near paint of some pose he can take (rest, walk,
    squash, stretch), so the mask is not just a big blob."""
    painted: set[tuple[int, int]] = set()
    poses = [deformed(q / 6, facing) for q in range(-6, 7)]
    poses += [Pose(facing=facing, tilt=t) for t in (-3.0, 3.0)]
    for pose in poses:
        creature.set_pose(pose)
        mask = creature.mask()
        creature.clearMask()
        painted |= painted_pixels(render(creature))
        creature.setMask(mask)
    reach = 5
    mask = creature.hit_region(facing)
    stray = [
        (x, y)
        for y in range(creature.height())
        for x in range(creature.width())
        if mask.contains(QPoint(x, y))
        and not any(
            (x + dx, y + dy) in painted
            for dx in range(-reach, reach + 1)
            for dy in range(-reach, reach + 1)
        )
    ]
    assert stray == []


def drop_driver(
    qtbot: QtBot, *rects: tuple[QRect, QRect], y: int = 0, x: int = 300
) -> tuple[
    FakeApp, list[FakeScreen], CreatureWindow, ScreenTracker, FrameDriver, Clock
]:
    app, screens, window, tracker = make(qtbot, *rects)
    tracker.move_to(x, y)
    tracker.set_airborne(True)
    clock = Clock()
    behavior = Behavior(clock, Rng(), x, y)
    behavior.drop(x, y)
    driver = FrameDriver(
        window,
        Animator(clock, Rng()),
        cursor_pos=QPoint,
        behavior=behavior,
        walk_range=tracker.walk_range,
        move_to=tracker.move_to,
        position=lambda: tracker.settled,
        floor=tracker.floor_y,
        set_airborne=tracker.set_airborne,
    )
    return app, screens, window, tracker, driver, clock


def run_frames(driver: FrameDriver, clock: Clock, n: int) -> None:
    for _ in range(n):
        clock.t += 0.033
        driver.step()


def test_driver_drops_him_to_the_ground_and_lands(qtbot: QtBot) -> None:
    _, _, window, tracker, driver, clock = drop_driver(qtbot, MAIN)
    run_frames(driver, clock, 3)
    assert 0 < window.y() < 1040 - window.height()
    assert tracker.airborne
    assert window.pose.scale_y > 1.0  # stretched while falling
    run_frames(driver, clock, 200)
    assert feet_bottom(window) == 1040
    assert not tracker.airborne
    assert tracker.settled == (window.x(), window.y())


def test_refresh_mid_fall_keeps_height_but_clamps_x(qtbot: QtBot) -> None:
    _, (screen,), window, tracker, driver, clock = drop_driver(qtbot, MAIN)
    run_frames(driver, clock, 3)
    y = window.y()
    tracker.refresh()
    assert window.y() == y and tracker.settled == (300, y)
    screen._available = QRect(0, 0, 200, 1040)
    tracker.refresh()
    assert (window.x(), window.y()) == (200 - window.width(), y)


def test_work_area_change_mid_fall_falls_on_to_the_new_floor(qtbot: QtBot) -> None:
    _, (screen,), window, tracker, driver, clock = drop_driver(qtbot, MAIN)
    run_frames(driver, clock, 3)
    y = window.y()
    screen._available = QRect(0, 0, 1920, 700)  # taskbar grew while he falls
    tracker.refresh()
    assert window.y() == y  # not snapped
    run_frames(driver, clock, 200)
    assert feet_bottom(window) == 700 and not tracker.airborne


def test_floor_rising_above_him_mid_fall_lands_him_on_it(qtbot: QtBot) -> None:
    _, (screen,), window, tracker, driver, clock = drop_driver(qtbot, MAIN, y=500)
    run_frames(driver, clock, 2)
    screen._available = QRect(0, 0, 1920, 560)
    tracker.refresh()
    run_frames(driver, clock, 100)
    assert feet_bottom(window) == 560 and not tracker.airborne


def test_screen_he_is_falling_on_unplugged_mid_fall(qtbot: QtBot) -> None:
    """He falls on the right screen; it goes away, the OS shoves the window, a
    frame runs before the coalesced refresh (D18), then the tracker catches up."""
    other = (QRect(1920, 0, 1920, 1080), QRect(1920, 0, 1920, 900))
    app, screens, window, tracker, driver, clock = drop_driver(
        qtbot, MAIN, other, x=2500
    )
    run_frames(driver, clock, 3)
    assert window.x() == 2500 and feet_bottom(window) < 900  # on the right screen
    y = window.y()
    gone = screens.pop(1)
    app.screenRemoved.emit(gone)
    window.move(-900, 10)  # the OS relocates the window before the refresh
    run_frames(driver, clock, 1)  # a frame before the refresh: settled position rules
    assert window.x() >= 0 and window.y() >= y
    tracker.refresh()
    assert window.y() >= y and tracker.airborne  # not snapped to the ground
    run_frames(driver, clock, 200)
    assert feet_bottom(window) == 1040  # the floor of the screen that is left
    assert 0 <= window.x() <= 1920 - window.width()


def test_standing_on_the_ground_still_snaps_when_the_floor_moves(
    qtbot: QtBot,
) -> None:
    _, (screen,), window, tracker, driver, clock = drop_driver(qtbot, MAIN)
    run_frames(driver, clock, 200)
    behavior = driver._behavior
    assert behavior is not None and behavior.mode is Mode.IDLE
    for bottom in (900, 1040):  # floor drops away, then rises again
        screen._available = QRect(0, 0, 1920, bottom)
        tracker.refresh()
        assert feet_bottom(window) == bottom
        run_frames(driver, clock, 3)
        assert feet_bottom(window) == bottom and behavior.mode is Mode.IDLE


def test_landing_squash_reaches_the_window(qtbot: QtBot) -> None:
    _, _, window, _, driver, clock = drop_driver(qtbot, MAIN, y=900)
    seen = []
    for _ in range(40):
        run_frames(driver, clock, 1)
        seen.append(window.pose.scale_y)
    assert min(seen) <= 1 - SQUASH_DEPTH * 0.6 * 0.9  # a soft landing, clearly visible
    assert max(seen) > 1.0
    assert window.pose.scale_y == pytest.approx(1.0, abs=0.05)  # settled


def test_build_drops_him_in_from_the_top_and_he_lands_on_the_ground(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Clock()
    monkeypatch.setattr("duskit.app.SystemClock", lambda: clock)
    monkeypatch.setattr("duskit.app.system_rng", lambda: Rng())
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    window = build(app)
    qtbot.addWidget(window)
    tracker = window.findChild(ScreenTracker)
    driver = window.findChild(FrameDriver)
    assert tracker is not None and driver is not None
    area = app.primaryScreen().availableGeometry()
    assert window.y() == area.y() and tracker.airborne  # first frame: at the top
    run_frames(driver, clock, 3)
    assert window.y() > area.y()
    tracker.refresh()  # a screen event mid-fall must not snap him down
    floor = tracker.floor_y()
    assert floor is not None and area.y() < window.y() < floor
    run_frames(driver, clock, 300)
    assert not tracker.airborne
    assert window.y() == floor
    assert feet_bottom(window) == area.y() + area.height()


class _Screen:
    def __init__(self, area: QRect) -> None:
        self.area = area

    def availableGeometry(self) -> QRect:
        return self.area


class _App:
    def __init__(self, area: QRect) -> None:
        self.screen = _Screen(area)

    def primaryScreen(self) -> _Screen:
        return self.screen


def test_start_position_tops_out_at_work_area_and_never_over_the_taskbar(
    creature: CreatureWindow,
) -> None:
    def top(area: QRect) -> int:
        return start_position(creature, _App(area)).y()  # type: ignore[arg-type]

    h = creature.height()
    assert top(QRect(0, 30, 1920, 1000)) == 30
    assert top(QRect(0, 30, 1920, h - FEET_BELOW)) == 30
    # Too short for him: start on the ground (feet on the bottom edge), no drop.
    assert top(QRect(0, 30, 1920, 50)) == 30 + 50 + FEET_BELOW - h
    assert top(QRect(0, 30, 1920, 0)) == 30 + FEET_BELOW - h


@pytest.mark.parametrize("facing", [-1, 1])
def test_squash_blended_with_breathing_stays_inside_the_mask(
    creature: CreatureWindow, facing: int
) -> None:
    clock = Clock()
    animator = Animator(clock, Rng())
    for t in (0.0, 0.45, 0.9, 1.35, 1.8, 2.7):  # breath phases
        clock.t = t
        for q in (-1.0, -0.5, -0.2, -0.1, 0.1, 0.2, 0.5, 1.0):
            creature.set_pose(animator.tick(0.0, 0.0, facing, squash=q))
            mask = creature.mask()
            creature.clearMask()
            painted = painted_pixels(render(creature))
            creature.setMask(mask)
            assert all(mask.contains(QPoint(x, y)) for x, y in painted), (t, q)


class _NarrowApp(FakeApp):
    def __init__(self, screens: list[FakeScreen]) -> None:
        super().__init__(screens)
        self.quit = lambda: None

    def primaryScreen(self) -> FakeScreen:
        return self._screens[0]


def test_build_keeps_him_inside_a_work_area_narrower_than_window_and_margin(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Clock()
    monkeypatch.setattr("duskit.app.SystemClock", lambda: clock)
    monkeypatch.setattr("duskit.app.system_rng", lambda: Rng())
    narrow = FakeScreen(QRect(500, 0, 100, 800), QRect(500, 0, 100, 760))
    app = _NarrowApp([narrow])
    window = build(app)  # type: ignore[arg-type]
    qtbot.addWidget(window)
    # start_position alone would put him left of the screen (x = 599 - 112 - 24)
    assert window.x() == 500
    assert window.y() == 0
