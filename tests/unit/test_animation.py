import math

import pytest

from duskit.core.animation import (
    BLINK_DURATION,
    BLINK_MAX_GAP,
    BLINK_MIN_GAP,
    BREATH_AMPLITUDE,
    BREATH_PERIOD,
    LOOK_REACH,
    Animator,
    BlinkScheduler,
    Pose,
    breath_scale,
    look_vector,
)


class FakeClock:
    def __init__(self, t: float = 100.0) -> None:
        self.t = t

    def now(self) -> float:
        return self.t


class FakeRng:
    """Returns ``fraction`` of the way from a to b, recording each call."""

    def __init__(self, fraction: float = 0.0) -> None:
        self.fraction = fraction
        self.calls: list[tuple[float, float]] = []

    def uniform(self, a: float, b: float) -> float:
        self.calls.append((a, b))
        return a + (b - a) * self.fraction


def test_breath_starts_at_rest_and_squashes_and_stretches() -> None:
    assert breath_scale(0.0) == (1.0, 1.0)
    sx, sy = breath_scale(BREATH_PERIOD / 4)
    assert sy == pytest.approx(1 + BREATH_AMPLITUDE)
    assert sx == pytest.approx(1 - BREATH_AMPLITUDE)
    sx, sy = breath_scale(BREATH_PERIOD * 3 / 4)
    assert sy == pytest.approx(1 - BREATH_AMPLITUDE)
    assert sx == pytest.approx(1 + BREATH_AMPLITUDE)


def test_breath_is_periodic_and_bounded() -> None:
    for i in range(50):
        t = i * 0.37
        sx, sy = breath_scale(t)
        assert abs(sx - 1) <= BREATH_AMPLITUDE + 1e-9
        assert abs(sy - 1) <= BREATH_AMPLITUDE + 1e-9
        assert breath_scale(t + BREATH_PERIOD) == pytest.approx((sx, sy))


def test_look_vector_is_zero_on_top_of_the_eyes() -> None:
    assert look_vector(0.0, 0.0) == (0.0, 0.0)


def test_look_vector_points_at_cursor_and_grows_with_distance() -> None:
    assert look_vector(LOOK_REACH / 2, 0.0) == pytest.approx((0.5, 0.0))
    assert look_vector(0.0, -LOOK_REACH / 4) == pytest.approx((0.0, -0.25))


def test_look_vector_is_clamped_to_unit_length() -> None:
    lx, ly = look_vector(3000.0, 4000.0)
    assert math.hypot(lx, ly) == pytest.approx(1.0)
    assert (lx, ly) == pytest.approx((0.6, 0.8))


def test_blink_waits_for_random_gap_then_closes_and_reopens() -> None:
    rng = FakeRng(0.5)
    blink = BlinkScheduler(rng, now=0.0)
    gap = (BLINK_MIN_GAP + BLINK_MAX_GAP) / 2
    assert rng.calls == [(BLINK_MIN_GAP, BLINK_MAX_GAP)]
    assert blink.next_blink == pytest.approx(gap)
    assert blink.openness(gap - 0.01) == 1.0
    assert blink.openness(gap) == pytest.approx(1.0)
    assert blink.openness(gap + BLINK_DURATION / 4) == pytest.approx(0.5)
    assert blink.openness(gap + BLINK_DURATION / 2) == pytest.approx(0.0)
    assert blink.openness(gap + BLINK_DURATION * 3 / 4) == pytest.approx(0.5)


def test_blink_reschedules_after_finishing() -> None:
    rng = FakeRng(0.0)
    blink = BlinkScheduler(rng, now=0.0)
    end = BLINK_MIN_GAP + BLINK_DURATION
    assert blink.openness(end) == 1.0
    assert blink.next_blink == pytest.approx(end + BLINK_MIN_GAP)
    assert len(rng.calls) == 2


def test_blink_gap_follows_rng() -> None:
    late = BlinkScheduler(FakeRng(1.0), now=10.0)
    assert late.next_blink == pytest.approx(10.0 + BLINK_MAX_GAP)


def test_long_pause_skips_missed_blink() -> None:
    blink = BlinkScheduler(FakeRng(0.0), now=0.0)
    assert blink.openness(1000.0) == 1.0
    assert blink.next_blink == pytest.approx(1000.0 + BLINK_MIN_GAP)


def test_animator_starts_at_rest_pose() -> None:
    animator = Animator(FakeClock(), FakeRng(0.0))
    assert animator.tick(0.0, 0.0) == Pose()


def test_animator_combines_breath_blink_and_gaze() -> None:
    clock = FakeClock(50.0)
    animator = Animator(clock, FakeRng(0.0))
    clock.t = 50.0 + BLINK_MIN_GAP + BLINK_DURATION / 2
    pose = animator.tick(LOOK_REACH * 2, 0.0)
    expected_sx, expected_sy = breath_scale(clock.t - 50.0)
    assert pose.scale_x == pytest.approx(expected_sx)
    assert pose.scale_y == pytest.approx(expected_sy)
    assert pose.eye_open == pytest.approx(0.0)
    assert (pose.look_x, pose.look_y) == pytest.approx((1.0, 0.0))
