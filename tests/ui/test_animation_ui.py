import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage
from pytestqt.qtbot import QtBot

from duskit.core.animation import (
    BLINK_DURATION,
    BLINK_MIN_GAP,
    BREATH_AMPLITUDE,
    Animator,
    Pose,
)
from duskit.ui.blob import EYE_COLOR, PUPIL_COLOR, BlobWindow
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
def blob(qtbot: QtBot) -> BlobWindow:
    window = BlobWindow()
    qtbot.addWidget(window)
    return window


def render(blob: BlobWindow) -> QImage:
    image = QImage(blob.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    blob.render(image)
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
]


@pytest.mark.parametrize("pose", POSES)
def test_every_pose_stays_inside_the_mask(blob: BlobWindow, pose: Pose) -> None:
    mask = blob.mask()
    blob.clearMask()  # render unclipped, so the check is not tautological
    blob.set_pose(pose)
    image = render(blob)
    painted = 0
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > 0:
                painted += 1
                assert mask.contains(QPoint(x, y)), (x, y)
    assert painted > 0


def test_stretch_keeps_base_and_grows_upwards(blob: BlobWindow) -> None:
    rest = blob.body_rect(Pose())
    tall = blob.body_rect(Pose(scale_x=1 - A, scale_y=1 + A))
    assert tall.bottom() == pytest.approx(rest.bottom())
    assert tall.top() < rest.top()
    assert tall.width() < rest.width()
    assert tall.center().x() == pytest.approx(rest.center().x())


def test_closed_eyes_show_no_eye_white(blob: BlobWindow) -> None:
    assert count_color(render(blob), EYE_COLOR) > 0
    blob.set_pose(Pose(eye_open=0.0))
    assert count_color(render(blob), EYE_COLOR) == 0


def pupil_centroid_x(blob: BlobWindow) -> float:
    image = render(blob)
    xs = [
        x
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y) == PUPIL_COLOR
    ]
    assert xs
    return sum(xs) / len(xs)


def test_pupils_move_towards_look_direction(blob: BlobWindow) -> None:
    blob.set_pose(Pose(look_x=-1.0))
    left = pupil_centroid_x(blob)
    blob.set_pose(Pose(look_x=1.0))
    right = pupil_centroid_x(blob)
    assert right > left + 2


def test_set_pose_only_replaces_on_change(blob: BlobWindow) -> None:
    pose = Pose(eye_open=0.5)
    blob.set_pose(pose)
    assert blob.pose is pose
    blob.set_pose(Pose(eye_open=0.5))
    assert blob.pose is pose


def test_frame_driver_feeds_cursor_offset_and_time(blob: BlobWindow) -> None:
    clock = FakeClock()
    eyes = blob.mapToGlobal(blob.eyes_center().toPoint())
    cursor = eyes + QPoint(1000, 0)
    driver = FrameDriver(blob, Animator(clock, FakeRng()), cursor_pos=lambda: cursor)
    driver.step()
    assert blob.pose.look_x == pytest.approx(1.0)
    assert blob.pose.look_y == pytest.approx(0.0)
    assert blob.pose.eye_open == 1.0
    clock.t = BLINK_MIN_GAP + BLINK_DURATION / 2
    cursor = eyes + QPoint(0, -1000)
    driver.step()
    assert blob.pose.look_y == pytest.approx(-1.0)
    assert blob.pose.eye_open == pytest.approx(0.0)


def test_frame_driver_timer_runs_at_modest_rate(qtbot: QtBot, blob: BlobWindow) -> None:
    clock = FakeClock()
    driver = FrameDriver(blob, Animator(clock, FakeRng()), cursor_pos=QPoint)
    assert driver.timer.interval() == FRAME_MS >= 30
    driver.start()
    assert driver.timer.isActive()
    clock.t = 0.9
    qtbot.waitUntil(lambda: blob.pose.scale_y > 1.0, timeout=1000)
