import itertools
import math

import pytest

from duskit.core.behavior import Behavior, Mode
from duskit.core.flight import flight_view
from duskit.core.geometry import (
    Rect,
    ScreenInfo,
    air_range,
    keep_reachable,
    merged_spans,
    skip_gap,
)
from duskit.core.throwing import (
    DRAG_THRESHOLD,
    MAX_SPEED,
    STALE,
    ThrowTracker,
    past_threshold,
)


class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def now(self) -> float:
        return self.t


class Rng:
    def uniform(self, a: float, b: float) -> float:
        return a


def swipe(
    clock: Clock, tracker: ThrowTracker, vx: float, vy: float, n: int = 6
) -> None:
    for i in range(n):
        tracker.add(vx * 0.01 * i, vy * 0.01 * i)
        clock.t += 0.01
    tracker.add(vx * 0.01 * n, vy * 0.01 * n)


def test_threshold_is_strict_and_radial() -> None:
    assert not past_threshold(DRAG_THRESHOLD, 0)
    assert past_threshold(DRAG_THRESHOLD + 0.1, 0)
    assert not past_threshold(4, 4)  # 5.66 px
    assert past_threshold(5, 5)  # 7.07 px


def test_velocity_from_a_steady_swipe() -> None:
    clock = Clock()
    t = ThrowTracker(clock)
    swipe(clock, t, 800.0, -300.0)
    vx, vy = t.velocity()
    assert vx == pytest.approx(800.0, rel=0.01)
    assert vy == pytest.approx(-300.0, rel=0.01)


def test_no_samples_or_one_sample_is_no_throw() -> None:
    clock = Clock()
    t = ThrowTracker(clock)
    assert t.velocity() == (0.0, 0.0)
    t.add(5, 5)
    assert t.velocity() == (0.0, 0.0)


def test_pause_before_release_means_no_throw() -> None:
    clock = Clock()
    t = ThrowTracker(clock)
    swipe(clock, t, 1000.0, 0.0)
    assert t.velocity()[0] > 0
    clock.t += STALE + 0.01
    assert t.velocity() == (0.0, 0.0)


def test_old_motion_is_forgotten_after_a_pause_then_a_slow_move() -> None:
    clock = Clock()
    t = ThrowTracker(clock)
    swipe(clock, t, 2000.0, 0.0)
    clock.t += 0.5
    t.add(300, 0)
    clock.t += 0.02
    t.add(300.2, 0)
    assert abs(t.velocity()[0]) < 50


def test_speed_is_capped_keeping_direction() -> None:
    clock = Clock()
    t = ThrowTracker(clock)
    swipe(clock, t, 30000.0, -30000.0)
    vx, vy = t.velocity()
    assert math.hypot(vx, vy) == pytest.approx(MAX_SPEED)
    assert vx == pytest.approx(-vy)


def test_simultaneous_samples_and_bad_values_do_not_blow_up() -> None:
    clock = Clock()
    t = ThrowTracker(clock)
    t.add(0, 0)
    t.add(500, 0)  # same instant
    assert t.velocity() == (0.0, 0.0)
    t.add(math.nan, 0)
    t.add(0, math.inf)
    assert t.velocity() == (0.0, 0.0)


def test_reset_clears() -> None:
    clock = Clock()
    t = ThrowTracker(clock)
    swipe(clock, t, 500.0, 0.0)
    t.reset()
    assert t.velocity() == (0.0, 0.0)


def mode_of(b: Behavior) -> Mode:
    return b.mode


def test_behavior_grab_stops_everything_and_drop_throws() -> None:
    b = Behavior(Clock(), Rng(), 100, 50)
    b.drop(100, 50, 300, 400)
    b.grab()
    assert b.mode is Mode.DRAGGED and (b.vx, b.vy) == (0.0, 0.0)
    m = b.tick(100, 0, 500, 50, 900)  # dragged: nothing moves him
    assert (m.mode, m.x, m.y) == (Mode.DRAGGED, 100, 50)
    b.drop(100, 50, 600.0, -200.0)
    assert mode_of(b) is Mode.FALL and (b.vx, b.vy) == (600.0, -200.0)


A = ScreenInfo(Rect(0, 0, 1920, 1080), Rect(0, 0, 1920, 1040))
# Left, higher up, shorter, negative coordinates, and a 100 px gap to A.
B = ScreenInfo(Rect(-1380, -300, 1280, 800), Rect(-1380, -300, 1280, 760))


def test_keep_reachable_inside_is_unchanged() -> None:
    assert keep_reachable(500, 400, 112, 112, 3, [A, B]) == (500, 400)


def test_keep_reachable_clamps_to_work_area_of_nearest_screen() -> None:
    assert keep_reachable(3000, 400, 112, 112, 3, [A, B]) == (1920 - 112, 400)
    assert keep_reachable(500, 5000, 112, 112, 3, [A, B]) == (500, 1040 + 3 - 112)
    assert keep_reachable(500, -500, 112, 112, 3, [A, B]) == (500, 0)
    assert keep_reachable(-5000, -5000, 112, 112, 3, [A, B]) == (-1380, -300)


def test_keep_reachable_in_the_gap_picks_a_side() -> None:
    x, y = keep_reachable(-60, 100, 112, 112, 3, [A, B])  # centre -4: nearer A
    assert (x, y) == (0, 100)
    x, y = keep_reachable(-200, 100, 112, 112, 3, [A, B])  # centre -144: B
    assert x == -212 and y == 100  # pulled in from B's right edge (-100)


def test_keep_reachable_without_screens() -> None:
    assert keep_reachable(7, 9, 112, 112, 3, []) == (7, 9)


def test_air_range_spans_all_screens() -> None:
    assert air_range(112, [A, B]) == (-1380, 1920 - 112)
    assert air_range(112, []) is None
    tiny = ScreenInfo(Rect(0, 0, 50, 50), Rect(0, 0, 50, 50))
    assert air_range(112, [tiny]) == (0, 0)


def test_release_after_a_pause_is_no_throw_even_with_a_release_sample() -> None:
    for pause in (0.085, 0.1, 0.115):
        clock = Clock()
        t = ThrowTracker(clock)
        swipe(clock, t, 1000.0, 0.0)
        clock.t += pause
        assert t.release(500.0, 0.0) == (0.0, 0.0), pause


def test_release_right_after_movement_throws() -> None:
    clock = Clock()
    t = ThrowTracker(clock)
    swipe(clock, t, 1000.0, 0.0)
    clock.t += 0.05
    vx, _ = t.release(80.0, 0.0)
    assert vx > 0
    assert ThrowTracker(clock).release(1.0, 1.0) == (0.0, 0.0)  # nothing recorded


def test_skip_gap_goes_to_the_next_screen_in_the_direction_of_travel() -> None:
    # 150% screen (logical 1707 wide) next to a 100% one starting at 2560.
    s1 = ScreenInfo(Rect(0, 0, 1707, 1067), Rect(0, 0, 1707, 1027))
    s2 = ScreenInfo(Rect(2560, 0, 1920, 1080), Rect(2560, 0, 1920, 1040))
    screens = [s1, s2]
    assert skip_gap(1000, 1.0, 112, screens) == 1000
    assert skip_gap(2000, 5.0, 112, screens) == 2560
    assert skip_gap(2000, -5.0, 112, screens) == 1707 - 112
    assert skip_gap(1700, 0.0, 112, screens) == 1707 - 112  # nearest edge
    assert skip_gap(9000, 1.0, 112, screens) == 9000  # beyond all: a wall's job
    assert skip_gap(5, 1.0, 112, []) == 5


def test_touching_screens_are_one_span_so_a_seam_is_not_a_gap() -> None:
    a = ScreenInfo(Rect(0, 0, 1920, 1080), Rect(0, 0, 1920, 1040))
    b = ScreenInfo(Rect(1920, 0, 1920, 1080), Rect(1920, 0, 1920, 1040))
    assert merged_spans([b, a]) == [(0, 3840)]
    assert skip_gap(1863, 1.0, 112, [a, b]) == 1863


def test_keep_reachable_lets_him_straddle_a_flat_seam_while_dragged() -> None:
    b = ScreenInfo(Rect(1920, 0, 1920, 1080), Rect(1920, 0, 1920, 1040))
    assert keep_reachable(1863, 500, 112, 112, 3, [A, b]) == (1863, 500)
    assert keep_reachable(3900, 500, 112, 112, 3, [A, b]) == (3840 - 112, 500)
    # A neighbour that shares no rows with him does not widen the span.
    above = ScreenInfo(Rect(1920, -2000, 1920, 1000), Rect(1920, -2000, 1920, 960))
    assert keep_reachable(1900, 500, 112, 112, 3, [A, above]) == (1808, 500)


def test_flight_floor_ignores_a_higher_floor_until_he_is_above_it() -> None:
    low = ScreenInfo(Rect(0, 0, 1920, 1080), Rect(0, 0, 1920, 1040))
    up = ScreenInfo(Rect(0, -1080, 1920, 1080), Rect(0, -1080, 1920, 1040))
    # floors (window y): low 931, up -149
    assert flight_view(800, 500, 112, 112, 3, [low, up]) == (931, [low])
    floor, enterable = flight_view(800, -300, 112, 112, 3, [low, up]) or (0, [])
    assert floor == -149 and up in enterable and low in enterable
    # Side by side: a higher floor to the right is a wall below its line.
    right = ScreenInfo(Rect(1920, 0, 1920, 800), Rect(1920, 0, 1920, 760))
    assert flight_view(1000, 900, 112, 112, 3, [low, right]) == (931, [low])
    assert flight_view(1000, 600, 112, 112, 3, [low, right]) == (931, [low, right])
    assert flight_view(0, 0, 112, 112, 3, []) is None


def test_flight_floor_when_the_ground_rose_above_him_is_the_screen_under_him() -> None:
    low = ScreenInfo(Rect(0, 0, 1920, 1080), Rect(0, 0, 1920, 700))
    other = ScreenInfo(Rect(1920, 0, 1920, 1080), Rect(1920, 0, 1920, 1040))
    view = flight_view(500, 800, 112, 112, 3, [low, other])
    assert view is not None and view[0] == 700 + 3 - 112
    assert low in view[1]  # his own screen stays enterable


def test_landing_across_a_seam_slides_off_it_not_a_snap() -> None:
    clock = Clock()
    b = Behavior(clock, Rng(), 1863, 931)
    b.drop(1863, 900, 0.0, 0.0)
    for _ in range(200):
        clock.t += 0.01
        b.tick(rounded_int(b.x), 0, 3728, rounded_int(b.y), 931)  # flight walls
        if mode_of(b) is Mode.IDLE:
            break
    xs = []
    for _ in range(40):
        clock.t += 0.033
        xs.append(b.tick(rounded_int(b.x), 0, 1808, 931, 931).x)
    assert xs[0] >= 1863 - 9 and xs[-1] == 1808  # at most 8 px a frame, then home
    assert all(a - c <= 9 for a, c in itertools.pairwise(xs))


def rounded_int(v: float) -> int:
    return round(v)


def test_external_moves_still_clamp_at_once() -> None:
    clock = Clock()
    b = Behavior(clock, Rng(), 100, 931)
    assert b.tick(5000, 0, 1808, 931, 931).x == 1808


def test_a_big_miss_clamps_at_once_a_small_one_eases() -> None:
    clock = Clock()
    b = Behavior(clock, Rng(), 3000, 100)
    b.drop(3000, 100)
    clock.t += 0.033
    assert b.tick(3000, 0, 1808, 100, 931).x == 1808  # a screen was unplugged
    b = Behavior(clock, Rng(), 1830, 100)
    b.drop(1830, 100)
    clock.t += 0.033
    x = b.tick(1830, 0, 1808, 100, 931).x
    assert 1808 < x < 1830  # eased: 240 px/s is 8 px a frame
    b = Behavior(clock, Rng(), 1950, 100)
    b.drop(1950, 100)
    clock.t += 0.033
    assert b.tick(1950, 0, 1808, 100, 931).x > 1808  # 142 px: still eased


def test_a_big_miss_on_the_ground_clamps_at_once_too() -> None:
    clock = Clock()
    b = Behavior(clock, Rng(), 1000, 931)
    b.drop(1000, 930)
    for _ in range(40):
        clock.t += 0.033
        b.tick(round(b.x), 0, 1808, round(b.y), 931)
        if mode_of(b) is Mode.IDLE:
            break
    clock.t += 0.033
    assert b.tick(5000, 0, 1808, 931, 931).x == 1808
