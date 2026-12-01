"""Throws across screens of different heights and offsets, at 33 ms frames.

Every frame is bounded by the speed he had (a teleport shows up at once), and a
hop over a true gap between screens is the only allowed exception."""

import itertools
import math
import random

import pytest
from PySide6.QtCore import QRect
from pytestqt.qtbot import QtBot

from duskit.core.behavior import Mode
from duskit.core.physics import FLOOR_BOUNCE, GRAVITY

from .test_drag import Rig
from .test_screen_tracker import feet_bottom

DT = 0.033
Gap = tuple[int, int]  # window x values strictly between are not standable


def screen(x: int, y: int, w: int, h: int, bar: int = 40) -> tuple[QRect, QRect]:
    return QRect(x, y, w, h), QRect(x, y, w, h - bar)


Frame = tuple[int, int, float, float]  # x, y and the velocity after the frame
TOLERANCE = 2  # px he may sit below the floor of the column he is in


def below_floor(rig: Rig, x: int, y: int) -> bool:
    """True if he is more than TOLERANCE below every ground in his column."""
    cx = x + rig.window.width() / 2
    floors = [
        s.availableGeometry().bottom() + 1 + 3 - rig.window.height()
        for s in rig.screens
        if s.availableGeometry().x() <= cx < s.availableGeometry().right() + 1
    ]
    return bool(floors) and all(y > f + TOLERANCE for f in floors)


def check_step(prev: Frame, now: tuple[int, int], dt: float) -> str | None:
    """Why the move from ``prev`` to ``now`` is not a flight step, else None."""
    px, py, ovx, ovy = prev
    dx, dy = now[0] - px, now[1] - py
    if abs(dx) > abs(ovx) * dt + 10:  # speed * dt plus the ease off a seam
        return f"x moved {dx} at vx {ovx:.0f}"
    fall = (abs(ovy) + GRAVITY * dt) * dt + 4
    if ovy > 0:  # falling: down by speed, up only by a bounce off the floor
        if dy > fall or -dy > FLOOR_BOUNCE * fall + 4:
            return f"y moved {dy} at vy {ovy:.0f} (falling)"
    elif -dy > abs(ovy) * dt + 4 or dy > GRAVITY * dt * dt + 4:  # rising
        return f"y moved {dy} at vy {ovy:.0f} (rising)"
    return None


def fly(
    rig: Rig,
    x: int,
    y: int,
    vx: float,
    vy: float,
    frames: int = 500,
    gap: Gap | None = None,
    until_landed: bool = False,
    dt: float = DT,
) -> list[Frame]:
    """Throw from ``x, y`` and check every frame; returns the settled positions."""
    rig.tracker.move_to(x, y)
    rig.tracker.set_airborne(True)
    rig.behavior.drop(x, y, vx, vy)
    path: list[Frame] = [(x, y, vx, vy)]
    for i in range(frames):
        px, py, _, _ = path[-1]
        rig.clock.t += dt
        rig.driver.step()
        nx, ny = rig.tracker.settled
        hop = gap is not None and (
            (px <= gap[0] and nx >= gap[1]) or (px >= gap[1] and nx <= gap[0])
        )
        if gap is not None:
            assert not gap[0] < nx < gap[1], f"frame {i}: inside the gap at {nx}"
        if not hop:
            why = check_step(path[-1], (nx, ny), dt)
            assert why is None, (i, (px, py), (nx, ny), why)
        # Sitting below his column's floor is only fine if he already was.
        assert not (below_floor(rig, nx, ny) and not below_floor(rig, px, py)), (
            i,
            (px, py),
            (nx, ny),
        )
        path.append((nx, ny, rig.behavior.vx, rig.behavior.vy))  # velocity going in
        if until_landed and rig.mode() is not Mode.FALL:
            break
    return path


def test_falling_onto_a_screen_with_a_higher_floor_is_a_wall_not_a_teleport(
    qtbot: QtBot,
) -> None:
    tall, land = screen(0, 0, 1080, 1920), screen(1080, 0, 1920, 1080)
    rig = Rig(qtbot, tall, land)
    path = fly(rig, 800, 1600, 2000, -400)
    assert max(p[0] for p in path) <= 1080 - 112  # never entered the landscape
    assert feet_bottom(rig.window) == 1880  # back on the portrait floor


@pytest.mark.parametrize("dt", [DT, 0.1])
@pytest.mark.parametrize(
    ("start", "velocity"),
    [
        ((1020, 926), (961.0, 1580.0)),  # one frame before crossing the seam
        ((200, 500), (900.0, -600.0)),  # an ordinary sideways throw
        ((100, 300), (1500.0, 0.0)),
    ],
)
def test_crossing_into_a_higher_floor_screen_lands_on_it_without_a_snap(
    qtbot: QtBot, dt: float, start: tuple[int, int], velocity: tuple[float, float]
) -> None:
    # Floor and walls change mid-frame as he crosses x=1080 and y=931.
    tall, land = screen(0, 0, 1080, 1920), screen(1080, 0, 1920, 1080)
    rig = Rig(qtbot, tall, land)
    fly(rig, *start, *velocity, dt=dt)
    assert feet_bottom(rig.window) in (1040, 1880)


@pytest.mark.parametrize("dt", [DT, 0.1])
def test_offset_screen_crossing_does_not_snap_up(qtbot: QtBot, dt: float) -> None:
    rig = Rig(qtbot, screen(0, 0, 1920, 1080), screen(1920, -400, 1920, 1080))
    for start in ((1880, 500), (1840, 575), (1800, 520)):
        fly(rig, *start, 900.0, -300.0, dt=dt)
        assert feet_bottom(rig.window) in (1040, 640)


GRID = {
    "step56": (
        [
            screen(0, 0, 1920, 1080),
            (QRect(1920, 0, 1920, 1080), QRect(1920, 0, 1920, 984)),
        ],
        range(1100, 1800, 50),
        (300, 700),
    ),
    "portrait": (
        [screen(0, 0, 1080, 1920), screen(1080, 0, 1920, 1080)],
        range(100, 900, 50),
        (200, 800),
    ),
    "offset": (
        [screen(0, 0, 1920, 1080), screen(1920, -400, 1920, 1080)],
        range(1100, 1800, 50),
        (0, 400),
    ),
}


@pytest.mark.parametrize("name", GRID)
def test_grid_of_sideways_throws_has_no_snaps(qtbot: QtBot, name: str) -> None:
    rects, xs, ys = GRID[name]
    for x in xs:
        for y in ys:
            for vx in (400.0, 1100.0, 2200.0):
                fly(Rig(qtbot, *rects), x, y, vx, -300.0, frames=300, until_landed=True)


def test_throw_high_enough_clears_the_edge_and_lands_on_the_other_floor(
    qtbot: QtBot,
) -> None:
    tall, land = screen(0, 0, 1080, 1920), screen(1080, 0, 1920, 1080)
    rig = Rig(qtbot, tall, land)
    fly(rig, 100, 1300, 1000, -2400)
    assert rig.window.x() >= 1080
    assert feet_bottom(rig.window) == 1040


def test_three_screens_a_blocked_middle_one_is_a_wall_not_a_gap(
    qtbot: QtBot,
) -> None:
    tall1 = screen(0, 0, 1080, 1920)
    land = screen(1080, 0, 1920, 1080)
    tall2 = screen(3000, 0, 1080, 1920)
    rig = Rig(qtbot, tall1, land, tall2)
    path = fly(rig, 700, 1700, 2300, -300)
    assert max(p[0] for p in path) <= 1080 - 112  # never over the landscape
    assert feet_bottom(rig.window) == 1880 and rig.window.x() <= 1080 - 112


def test_three_screens_high_throw_passes_over_the_middle_one(qtbot: QtBot) -> None:
    tall1 = screen(0, 0, 1080, 1920)
    land = screen(1080, 0, 1920, 1080)
    tall2 = screen(3000, 0, 1080, 1920)
    rig = Rig(qtbot, tall1, land, tall2)
    fly(rig, 100, 1500, 1500, -2400)
    assert feet_bottom(rig.window) in (1040, 1880)
    assert rig.window.x() >= 1080  # got over the edge, landed on the landscape


def test_offset_screen_low_throw_stays_high_throw_crosses(qtbot: QtBot) -> None:
    rig = Rig(qtbot, screen(0, 0, 1920, 1080), screen(1920, -400, 1920, 1080))
    fly(rig, 1700, 931, 900, -300)  # too low for the higher floor: a wall
    assert rig.window.x() < 1920 and feet_bottom(rig.window) == 1040
    fly(rig, 1000, 931, 1000, -2400)  # high enough to clear it
    assert rig.window.x() >= 1920 and feet_bottom(rig.window) == 640


def test_stacked_screen_rise_continues_past_the_upper_floor(qtbot: QtBot) -> None:
    rig = Rig(qtbot, screen(0, 0, 1920, 1080), screen(0, -1080, 1920, 1080))
    path = fly(rig, 800, 800, 0, -2400)
    upper_floor = -40 + 3 - 112  # window y on the upper screen's ground
    assert min(p[1] for p in path) < upper_floor - 150  # rose through, no snap
    ys = [p[1] for p in path]
    apex = ys.index(min(ys))
    assert all(a > b for a, b in itertools.pairwise(ys[: apex + 1]))
    assert feet_bottom(rig.window) == -40  # then came down on the upper floor


def test_stacked_throw_that_stays_below_lands_back_below(qtbot: QtBot) -> None:
    rig = Rig(qtbot, screen(0, 0, 1920, 1080), screen(0, -1080, 1920, 1080))
    fly(rig, 800, 900, 0, -500)
    assert feet_bottom(rig.window) == 1040


GAP_LAYOUT = (screen(0, 0, 1707, 1067), screen(2560, 0, 1920, 1080))
GAP = (1707 - 112, 2560)  # 150% 2560 px screen is 1707 logical px wide


def test_mixed_dpi_gap_is_hopped_never_stood_in(qtbot: QtBot) -> None:
    rig = Rig(qtbot, *GAP_LAYOUT)
    path = fly(rig, 1500, 800, 900, -700, gap=GAP)
    assert rig.window.x() >= 2560
    hops = [b for a, b in itertools.pairwise(path) if b[0] - a[0] > 400]
    assert len(hops) == 1  # one hop over the gap, nothing else big


def test_gap_hop_goes_in_the_direction_of_travel(qtbot: QtBot) -> None:
    rig = Rig(qtbot, *GAP_LAYOUT)
    fly(rig, 1500, 900, 1500, -300, frames=300, gap=GAP)
    assert rig.window.x() >= 2560
    fly(rig, 2700, 900, -1500, -300, frames=300, gap=GAP)
    assert rig.window.x() <= 1707 - 112


def test_landing_across_a_flat_seam_slides_instead_of_snapping(
    qtbot: QtBot,
) -> None:
    for x in (1830, 1863, 1870, 1900):
        rig = Rig(qtbot, screen(0, 0, 1920, 1080), screen(1920, 0, 1920, 1080))
        fly(rig, x, 700, 0, 0)
        assert rig.window.x() <= 1808 or rig.window.x() >= 1920


@pytest.mark.parametrize("step", [8, 56])
def test_straddling_a_seam_with_unequal_floors_does_not_snap_in_the_air(
    qtbot: QtBot, step: int
) -> None:
    left = screen(0, 0, 1920, 1080)
    right = (QRect(1920, 0, 1920, 1080), QRect(1920, 0, 1920, 1040 - step))
    for x in (1840, 1850, 1880, 1900):
        rig = Rig(qtbot, left, right)
        fly(rig, x, 600, 0, 0)  # steps are bounded inside fly()
        assert rig.window.x() <= 1808 or rig.window.x() >= 1920
        assert rig.mode() in (Mode.IDLE, Mode.WALK)


LAYOUTS = {
    "flat": [screen(0, 0, 1920, 1080)],
    "side by side": [screen(0, 0, 1920, 1080), screen(1920, 0, 1920, 1080)],
    "offset": [screen(0, 0, 1920, 1080), screen(1920, -400, 1920, 1080)],
    "left negative": [screen(-1280, 0, 1280, 1024), screen(0, 0, 1920, 1080)],
    "portrait": [screen(0, 0, 1080, 1920), screen(1080, 0, 1920, 1080)],
    "three": [
        screen(0, 0, 1080, 1920),
        screen(1080, 0, 1920, 1080),
        screen(3000, 0, 1080, 1920),
    ],
    "stacked": [screen(0, 0, 1920, 1080), screen(0, -1080, 1920, 1080)],
    "gap": list(GAP_LAYOUT),
}


@pytest.mark.parametrize("name", LAYOUTS)
def test_random_throws_are_smooth_land_and_end_on_a_screen(
    qtbot: QtBot, name: str
) -> None:
    rects = LAYOUTS[name]
    rng = random.Random(f"duskit-{name}")
    gap = GAP if name == "gap" else None
    for n in range(12):
        rig = Rig(qtbot, *rects)
        _, area = rects[rng.randrange(len(rects))]
        w = rig.window.width()
        x = rng.randint(area.x(), area.x() + area.width() - w)
        floor = area.bottom() + 1 + 3 - rig.window.height()
        y = rng.randint(max(area.y(), floor - 600), floor)
        angle, speed = rng.uniform(0, math.tau), rng.uniform(0, 2400)
        fly(
            rig, x, y, speed * math.cos(angle), speed * math.sin(angle),
            frames=700, gap=gap, until_landed=True,
        )  # fmt: skip
        assert rig.mode() is not Mode.FALL, (name, n, "never landed")
        for _ in range(40):  # let a seam slide finish
            rig.clock.t += DT
            rig.driver.step()
        on_a_floor = any(
            a.x() <= rig.window.x() <= a.right() + 1 - w
            and feet_bottom(rig.window) == a.bottom() + 1
            for _, a in rects
        )
        assert on_a_floor, (name, n, rig.window.pos(), "not on a screen")
