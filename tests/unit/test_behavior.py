import pytest

from duskit.core.animation import WALK_TILT, Animator, walk_cycle
from duskit.core.behavior import (
    IDLE_MIN,
    MAX_DT,
    WALK_MAX,
    WALK_SPEED,
    Behavior,
    Mode,
)
from duskit.core.geometry import Rect, ScreenInfo, walk_range


class FakeClock:
    def __init__(self, t: float = 100.0) -> None:
        self.t = t

    def now(self) -> float:
        return self.t


class FakeRng:
    """Returns ``fraction`` of the way from a to b."""

    def __init__(self, fraction: float = 0.0) -> None:
        self.fraction = fraction

    def uniform(self, a: float, b: float) -> float:
        return a + (b - a) * self.fraction


def walking(x: float = 500.0, fraction: float = 0.0) -> tuple[Behavior, FakeClock]:
    """Behavior that just started walking. fraction 0.0 -> facing right,
    0.6 -> facing left (both pass the walk chance)."""
    clock = FakeClock()
    rng = FakeRng(0.0)
    b = Behavior(clock, rng, x)
    rng.fraction = fraction
    clock.t += 100
    b.tick(round(x), 0, 1000)
    return b, clock


def test_starts_idle_and_stays_until_timer_ends() -> None:
    clock = FakeClock()
    b = Behavior(clock, FakeRng(), 50)
    clock.t += IDLE_MIN - 0.01
    m = b.tick(50, 0, 1000)
    assert (m.mode, m.x) == (Mode.IDLE, 50)


def test_idle_ends_in_walk_and_picks_facing() -> None:
    b, _ = walking(fraction=0.0)
    assert (b.mode, b.facing) == (Mode.WALK, 1)
    b, _ = walking(fraction=0.6)
    assert (b.mode, b.facing) == (Mode.WALK, -1)


def test_idle_can_decide_not_to_walk() -> None:
    b, clock = walking(fraction=0.9)  # 0.9 is above WALK_CHANCE
    assert b.mode is Mode.IDLE
    clock.t += 100
    assert b.tick(500, 0, 1000).mode is Mode.IDLE


def test_walk_moves_then_stops_after_its_duration() -> None:
    b, clock = walking(fraction=0.6)
    clock.t += 0.05
    m = b.tick(round(b.x), 0, 1000)
    assert m.x < 500 and m.mode is Mode.WALK
    for _ in range(int(WALK_MAX * 20) + 2):
        clock.t += 0.05
        m = b.tick(m.x, 0, 1000)
    assert m.mode is Mode.IDLE and m.phase == 0.0
    stopped = m.x
    clock.t += 0.05
    assert b.tick(stopped, 0, 1000).x == stopped


def test_fractional_steps_accumulate() -> None:
    b, clock = walking(fraction=0.6)  # walking left
    start = b.x
    pos = round(start)
    for _ in range(40):  # 40 * 0.01 s * 45 px/s = 18 px, 0.45 px per frame
        clock.t += 0.01
        pos = b.tick(pos, 0, 1000).x
    assert pos == round(start - 40 * 0.01 * WALK_SPEED)


def test_long_gap_does_not_teleport() -> None:
    b, clock = walking(fraction=0.0)  # walking right
    x0 = b.x
    clock.t += 1.5  # a stall shorter than the walk: 1.5 s * 45 px/s would be 67 px
    b.tick(round(x0), 0, 1000)
    assert 0 < b.x - x0 <= WALK_SPEED * MAX_DT + 1e-9
    assert b.mode is Mode.WALK
    clock.t += 3600  # a long sleep ends the walk without jumping either
    b.tick(round(b.x), 0, 1000)
    assert b.x - x0 <= 2 * WALK_SPEED * MAX_DT + 1e-9


def test_turns_at_left_and_right_edge() -> None:
    b, clock = walking(x=3, fraction=0.6)  # facing left near left edge
    pos = 3
    for _ in range(10):
        clock.t += 0.05
        pos = b.tick(pos, 0, 1000).x
    assert b.facing == 1 and b.mode is Mode.WALK and pos >= 0
    b, clock = walking(x=997, fraction=0.0)
    pos = 997
    for _ in range(10):
        clock.t += 0.05
        pos = b.tick(pos, 0, 1000).x
    assert b.facing == -1 and pos <= 1000


def test_external_move_is_adopted_and_clamped() -> None:
    b, clock = walking(fraction=0.0)
    clock.t += 0.01
    m = b.tick(200, 0, 1000)  # screen change moved the window
    assert abs(m.x - 200) <= 1
    clock.t += 0.01
    m = b.tick(200, 0, 150)  # work area shrank
    assert m.x <= 150


def test_degenerate_range_stops_walking() -> None:
    b, clock = walking(fraction=0.0)
    clock.t += 0.01
    m = b.tick(10, 10, 10)
    assert (m.mode, m.x) == (Mode.IDLE, 10)
    clock.t += 100
    assert b.tick(10, 10, 10).mode is Mode.IDLE  # never starts walking


def test_phase_wraps() -> None:
    b, clock = walking(fraction=0.0)
    for _ in range(30):
        clock.t += 0.09
        m = b.tick(round(b.x), 0, 1000)
        assert 0.0 <= m.phase < 1.0


def test_walk_cycle_stays_within_breath_shape() -> None:
    for i in range(20):
        sx, sy, tilt = walk_cycle(i / 20)
        assert 0.96 < sx < 1.04 and 0.96 < sy < 1.04
        assert abs(tilt) <= WALK_TILT


def test_animator_uses_walk_cycle_and_facing() -> None:
    a = Animator(FakeClock(), FakeRng())
    pose = a.tick(0, 0, facing=1, walk_phase=0.25)
    assert pose.facing == 1
    assert pose.tilt == pytest.approx(WALK_TILT)
    assert a.tick(0, 0).tilt == 0.0


def test_walk_range_uses_nearest_screens_work_area() -> None:
    a = ScreenInfo(Rect(0, 0, 1000, 800), Rect(0, 0, 1000, 760))
    b = ScreenInfo(Rect(1000, 0, 500, 800), Rect(1000, 0, 500, 760))
    assert walk_range(1100, 600, 100, 100, [a, b]) == (1000, 1400)
    assert walk_range(0, 0, 100, 100, []) is None
