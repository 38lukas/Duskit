import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage
from pytestqt.qtbot import QtBot

from duskit.core.animation import (
    BLINK_DURATION,
    BLINK_MIN_GAP,
    BREATH_AMPLITUDE,
    WALK_TILT,
    Animator,
    Pose,
)
from duskit.core.behavior import Behavior, Mode
from duskit.ui.creature_art import EYE_COLOR, PUPIL_COLOR
from duskit.ui.creature_window import CreatureWindow
from duskit.ui.frame_driver import FRAME_MS, FrameDriver


class FakeClock:
    def __init__(self, t: float = 0.0) -> None:
        self.t = t

    def now(self) -> float:
        return self.t


class FakeRng:
    def uniform(self, a: float, b: float) -> float:
        return a


@pytest.fixture
def creature(qtbot: QtBot) -> CreatureWindow:
    window = CreatureWindow()
    qtbot.addWidget(window)
    return window


def render(creature: CreatureWindow) -> QImage:
    image = QImage(creature.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    creature.render(image)
    return image


def count_color(image: QImage, color: QColor) -> int:
    return sum(
        image.pixelColor(x, y) == color
        for y in range(image.height())
        for x in range(image.width())
    )


A = BREATH_AMPLITUDE
POSES = [
    Pose(),
    Pose(scale_x=1 - A, scale_y=1 + A),
    Pose(scale_x=1 + A, scale_y=1 - A),
    Pose(scale_x=1 - A * 0.7, scale_y=1 + A * 0.7, look_x=0.7, look_y=-0.7),
    Pose(scale_x=1 + A * 0.3, scale_y=1 - A * 0.3, eye_open=0.0, look_x=-1.0),
    Pose(scale_x=1 - A, scale_y=1 + A, facing=1, tilt=WALK_TILT),
    Pose(scale_x=1 + A, scale_y=1 - A, facing=1, tilt=-WALK_TILT),
    Pose(scale_x=1 + A, scale_y=1 - A, facing=-1, tilt=WALK_TILT),
    Pose(scale_x=1 - A, scale_y=1 + A, facing=-1, tilt=-WALK_TILT),
    Pose(scale_x=1 - A, scale_y=1 + A, facing=1, tilt=WALK_TILT / 2, look_x=1.0),
]


@pytest.mark.parametrize("pose", POSES)
def test_every_pose_stays_inside_the_mask(creature: CreatureWindow, pose: Pose) -> None:
    creature.set_pose(pose)
    mask = creature.mask()  # the mask for this pose's facing
    creature.clearMask()  # render unclipped, so the check is not tautological
    image = render(creature)
    painted = 0
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > 0:
                painted += 1
                assert mask.contains(QPoint(x, y)), (x, y)
    assert painted > 0


def test_stretch_keeps_base_and_grows_upwards(creature: CreatureWindow) -> None:
    rest = creature.body_rect(Pose())
    tall = creature.body_rect(Pose(scale_x=1 - A, scale_y=1 + A))
    assert tall.bottom() == pytest.approx(rest.bottom())
    assert tall.top() < rest.top()
    assert tall.width() < rest.width()
    assert tall.center().x() == pytest.approx(rest.center().x())


def test_closed_eyes_show_no_eye_white(creature: CreatureWindow) -> None:
    assert count_color(render(creature), EYE_COLOR) > 0
    creature.set_pose(Pose(eye_open=0.0))
    assert count_color(render(creature), EYE_COLOR) == 0


def pupil_centroid_x(creature: CreatureWindow) -> float:
    image = render(creature)
    xs = [
        x
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y) == PUPIL_COLOR
    ]
    assert xs
    return sum(xs) / len(xs)


def test_pupils_move_towards_look_direction(creature: CreatureWindow) -> None:
    creature.set_pose(Pose(look_x=-1.0))
    left = pupil_centroid_x(creature)
    creature.set_pose(Pose(look_x=1.0))
    right = pupil_centroid_x(creature)
    assert right > left + 2


def test_set_pose_only_replaces_on_change(creature: CreatureWindow) -> None:
    pose = Pose(eye_open=0.5)
    creature.set_pose(pose)
    assert creature.pose is pose
    creature.set_pose(Pose(eye_open=0.5))
    assert creature.pose is pose


def test_frame_driver_feeds_cursor_offset_and_time(creature: CreatureWindow) -> None:
    clock = FakeClock()
    eyes = creature.mapToGlobal(creature.eyes_center().toPoint())
    cursor = eyes + QPoint(1000, 0)
    driver = FrameDriver(
        creature, Animator(clock, FakeRng()), cursor_pos=lambda: cursor
    )
    driver.step()
    assert creature.pose.look_x == pytest.approx(1.0)
    assert creature.pose.look_y == pytest.approx(0.0)
    assert creature.pose.eye_open == 1.0
    clock.t = BLINK_MIN_GAP + BLINK_DURATION / 2
    cursor = eyes + QPoint(0, -1000)
    driver.step()
    assert creature.pose.look_y == pytest.approx(-1.0)
    assert creature.pose.eye_open == pytest.approx(0.0)


def test_frame_driver_timer_runs_at_modest_rate(
    qtbot: QtBot, creature: CreatureWindow
) -> None:
    clock = FakeClock()
    driver = FrameDriver(creature, Animator(clock, FakeRng()), cursor_pos=QPoint)
    assert driver.timer.interval() == FRAME_MS >= 30
    driver.start()
    assert driver.timer.isActive()
    clock.t = 0.9
    qtbot.waitUntil(lambda: creature.pose.scale_y > 1.0, timeout=1000)


def pupil_centroid_y(creature: CreatureWindow) -> float:
    image = render(creature)
    ys = [
        y
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y) == PUPIL_COLOR
    ]
    assert ys
    return sum(ys) / len(ys)


def test_pupils_move_up_and_down(creature: CreatureWindow) -> None:
    creature.set_pose(Pose(look_y=-1.0))
    up = pupil_centroid_y(creature)
    creature.set_pose(Pose(look_y=1.0))
    assert pupil_centroid_y(creature) > up + 2


def painted_centroid_x(creature: CreatureWindow) -> float:
    image = render(creature)
    xs = [
        x
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() > 0
    ]
    return sum(xs) / len(xs)


def test_facing_mirrors_the_body(creature: CreatureWindow) -> None:
    creature.set_pose(Pose(facing=-1))
    left = painted_centroid_x(creature)  # tail trails to the right
    creature.set_pose(Pose(facing=1))
    assert painted_centroid_x(creature) < left - 1


def test_gaze_is_in_screen_space_for_both_facings(creature: CreatureWindow) -> None:
    for facing in (-1, 1):
        creature.set_pose(Pose(look_x=-1.0, facing=facing))
        left = pupil_centroid_x(creature)
        creature.set_pose(Pose(look_x=1.0, facing=facing))
        assert pupil_centroid_x(creature) > left + 2


def test_blink_works_facing_right(creature: CreatureWindow) -> None:
    creature.set_pose(Pose(facing=1))
    assert count_color(render(creature), EYE_COLOR) > 0
    creature.set_pose(Pose(facing=1, eye_open=0.0))
    assert count_color(render(creature), EYE_COLOR) == 0


def test_tilt_pivots_around_the_feet_and_never_sinks(creature: CreatureWindow) -> None:
    rest = creature.art_transform(Pose()).map(QPointF(50, 100))
    tilted = creature.art_transform(Pose(tilt=WALK_TILT)).map(QPointF(50, 100))
    assert tilted.x() == pytest.approx(rest.x())
    assert rest.y() - 2 < tilted.y() <= rest.y()  # lifted a little, never lower


class Spy:
    def __init__(self, window: CreatureWindow) -> None:
        self.window = window
        self.calls: list[tuple[int, int]] = []

    def __call__(self, x: int, y: int) -> None:
        self.calls.append((x, y))
        self.window.move(x, y)


def test_frame_driver_walks_window_through_move_to(creature: CreatureWindow) -> None:
    clock = FakeClock()
    creature.move(500, 300)
    spy = Spy(creature)
    behavior = Behavior(clock, FakeRng(), 500)
    driver = FrameDriver(
        creature,
        Animator(clock, FakeRng()),
        cursor_pos=QPoint,
        behavior=behavior,
        walk_range=lambda: (0, 1000),
        move_to=spy,
    )
    clock.t = 3.0  # idle over; FakeRng walks right
    driver.step()
    clock.t += 0.1
    driver.step()
    assert behavior.mode is Mode.WALK
    assert spy.calls and all(y == 300 for _, y in spy.calls)
    assert creature.x() > 500
    assert creature.pose.facing == 1
    assert creature.pose.tilt != 0.0 or creature.pose.scale_x != 1.0


def test_frame_driver_stands_still_without_a_screen(creature: CreatureWindow) -> None:
    clock = FakeClock()
    creature.move(500, 300)
    driver = FrameDriver(
        creature,
        Animator(clock, FakeRng()),
        cursor_pos=QPoint,
        behavior=Behavior(clock, FakeRng(), 500),
        walk_range=lambda: None,
    )
    clock.t = 10.0
    driver.step()
    assert creature.x() == 500


def test_mask_follows_facing_only_when_it_changes(creature: CreatureWindow) -> None:
    left = creature.mask()
    creature.set_pose(Pose(facing=1))
    right = creature.mask()
    assert right != left
    creature.set_pose(Pose(facing=1, tilt=1.0))
    assert creature.mask() == right
    creature.set_pose(Pose(facing=-1))
    assert creature.mask() == left
