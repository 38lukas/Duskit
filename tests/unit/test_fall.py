import itertools

import pytest

from duskit.core.animation import (
    BREATH_AMPLITUDE,
    SQUASH_DEPTH,
    SQUASH_HOLD,
    SQUASH_TIME,
    Animator,
    deform,
    fall_stretch,
    landing_squash,
)
from duskit.core.behavior import (
    IDLE_MIN,
    MAX_DT,
    MIN_SQUASH,
    RISE_CLEARANCE,
    Behavior,
    Mode,
    Motion,
)

LOW, HIGH, FLOOR = 0, 1000, 600


class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def now(self) -> float:
        return self.t


class Rng:
    def uniform(self, a: float, b: float) -> float:
        return a


def dropped(y: int = 0, vx: float = 0.0, vy: float = 0.0) -> tuple[Behavior, Clock]:
    clock = Clock()
    b = Behavior(clock, Rng(), 500, y)
    b.drop(500, y, vx, vy)
    return b, clock


def advance(
    b: Behavior, clock: Clock, m: Motion, dt: float, floor: int = FLOOR
) -> Motion:
    clock.t += dt
    return b.tick(m.x, LOW, HIGH, m.y, floor)


def first(b: Behavior, floor: int = FLOOR) -> Motion:
    return b.tick(round(b.x), LOW, HIGH, round(b.y), floor)


def test_drop_starts_a_fall_that_ends_idle_on_the_floor() -> None:
    b, clock = dropped()
    m = first(b)
    assert m.mode is Mode.FALL
    for _ in range(600):
        m = advance(b, clock, m, 1 / 30)
        assert m.y <= FLOOR
        if m.mode is not Mode.FALL:
            break
    assert (m.mode, m.y, m.x) == (Mode.IDLE, FLOOR, 500)


def test_falls_straight_down_and_gets_faster() -> None:
    b, clock = dropped()
    m = first(b)
    ys = []
    for _ in range(5):
        m = advance(b, clock, m, 0.05)
        ys.append(m.y)
    steps = [b - a for a, b in itertools.pairwise(ys)]
    assert all(s2 > s1 for s1, s2 in itertools.pairwise(steps))
    assert m.x == 500


def test_never_walks_mid_air_and_idles_a_while_after_landing() -> None:
    b, clock = dropped()
    m = first(b)
    while m.mode is Mode.FALL:
        m = advance(b, clock, m, 1 / 30)
        assert m.phase == 0.0
    landed = clock.t
    clock.t = landed + IDLE_MIN - 0.2
    assert b.tick(m.x, LOW, HIGH, m.y, FLOOR).mode is Mode.IDLE
    clock.t = landed + IDLE_MIN + 0.2
    assert b.tick(m.x, LOW, HIGH, m.y, FLOOR).mode is Mode.WALK


def test_thrown_sideways_bounces_off_the_wall_and_turns() -> None:
    b, clock = dropped(y=300, vx=900.0)
    m = first(b)
    seen = set()
    while m.mode is Mode.FALL:
        m = advance(b, clock, m, 1 / 30)
        seen.add(m.facing)
        assert LOW <= m.x <= HIGH
    assert seen == {1, -1}


def test_a_long_gap_moves_at_most_one_capped_step() -> None:
    b, clock = dropped()
    m = first(b)
    m = advance(b, clock, m, 3600.0)
    assert m.y <= 0.5 * 2400 * MAX_DT**2 * 1.01 + 1  # one 0.1 s step of gravity


def test_impact_squashes_then_settles() -> None:
    b, clock = dropped(y=590)
    m = first(b)
    m = advance(b, clock, m, 0.1)  # hits the floor at ~ 220 px/s
    assert m.squash > 0.0
    assert m.squash <= 1.0
    assert advance(b, clock, m, SQUASH_TIME + 0.01).squash == 0.0


def test_squash_strength_follows_impact_speed() -> None:
    soft, c1 = dropped(y=590)
    hard, c2 = dropped(y=0)
    ms = first(soft)
    mh = first(hard)
    ms = advance(soft, c1, ms, 0.1)
    while mh.mode is Mode.FALL and mh.squash <= 0.0:
        mh = advance(hard, c2, mh, 1 / 60)
    assert mh.squash > ms.squash > 0.0
    assert mh.squash <= 1.0


def test_stretches_while_falling_fast() -> None:
    b, clock = dropped(vy=1400.0)
    m = first(b)
    m = advance(b, clock, m, 0.01)
    assert m.squash < 0.0


def test_standing_idle_has_no_deformation_and_does_not_fall() -> None:
    clock = Clock()
    b = Behavior(clock, Rng(), 500, 600)
    m = b.tick(500, LOW, HIGH, 600, 600)
    assert (m.mode, m.squash, m.y) == (Mode.IDLE, 0.0, 600)
    m = b.tick(500, LOW, HIGH, 400, 400)  # M06 moved the window; follow it
    assert (m.mode, m.y) == (Mode.IDLE, 400)
    clock.t += 0.05
    m = b.tick(500, LOW, HIGH, 400, 900)  # floor dropped: tracker, not gravity
    assert (m.mode, m.y) == (Mode.IDLE, 400)


def test_without_height_info_he_just_stands() -> None:
    clock = Clock()
    b = Behavior(clock, Rng(), 50)
    clock.t += 1
    assert b.tick(50, 0, 100).y == 0


def test_floor_dropping_mid_fall_keeps_him_falling_to_the_new_floor() -> None:
    b, clock = dropped(y=500)
    m = first(b, floor=600)
    m = advance(b, clock, m, 0.03, floor=900)
    assert m.mode is Mode.FALL
    while m.mode is Mode.FALL:
        m = advance(b, clock, m, 1 / 30, floor=900)
    assert m.y == 900


def test_floor_rising_mid_fall_lands_on_it() -> None:
    b, clock = dropped(y=500)
    m = first(b, floor=600)
    m = advance(b, clock, m, 0.03, floor=300)
    while m.mode is Mode.FALL:
        m = advance(b, clock, m, 1 / 30, floor=300)
    assert m.y == 300


def test_external_move_mid_fall_is_followed_without_losing_speed() -> None:
    b, clock = dropped()
    m = first(b)
    m = advance(b, clock, m, 0.1)
    vy = b.vy
    m2 = b.tick(200, LOW, HIGH, m.y, FLOOR)  # x clamped by a refresh
    assert m2.x == 200 and b.vy == pytest.approx(vy)


def test_zero_height_start_lands_at_once() -> None:
    b, clock = dropped(y=FLOOR)
    m = first(b)
    m = advance(b, clock, m, 0.033)
    assert (m.mode, m.y) == (Mode.IDLE, FLOOR)


def test_deform_stays_within_the_window_headroom() -> None:
    for i in range(-10, 11):
        sx, sy = deform(i / 10)
        assert sx <= 1 + BREATH_AMPLITUDE and sy <= 1 + BREATH_AMPLITUDE
    assert deform(0.0) == (1.0, 1.0)
    assert deform(1.0)[1] < 1.0 < deform(1.0)[0]
    assert deform(-1.0)[0] < 1.0 < deform(-1.0)[1]
    assert deform(5.0) == deform(1.0)


def test_landing_squash_curve() -> None:
    assert landing_squash(0.0, 0.8) == pytest.approx(0.8)
    assert landing_squash(SQUASH_TIME, 0.8) == 0.0
    assert landing_squash(-0.1, 0.8) == 0.0
    samples = [landing_squash(i * 0.01, 1.0) for i in range(45)]
    assert min(samples) < 0.0  # rebounds into a stretch
    assert all(-1.0 <= s <= 1.0 for s in samples)


def test_fall_stretch_grows_with_speed() -> None:
    assert fall_stretch(0.0) == 0.0
    assert fall_stretch(300.0) > fall_stretch(800.0) >= -1.0
    assert fall_stretch(-800.0) == fall_stretch(800.0)
    assert fall_stretch(1e9) == -1.0


def test_animator_uses_squash_instead_of_breathing() -> None:
    animator = Animator(Clock(), Rng())
    pose = animator.tick(0.0, 0.0, squash=1.0)
    assert (pose.scale_x, pose.scale_y) == deform(1.0)
    assert animator.tick(0.0, 0.0, walk_phase=0.25, squash=-1.0).tilt == 0.0
    assert animator.tick(0.0, 0.0).scale_x == 1.0  # squash 0: back to breathing


def play(
    y: float, fps: float = 30.0, seconds: float = 6.0
) -> list[tuple[Motion, float]]:
    """Drop from ``y``; returns (motion, scale_y of the pose) per frame."""
    b, clock = dropped(y=int(y))
    animator = Animator(clock, Rng())
    m = first(b)
    frames = []
    for _ in range(int(seconds * fps)):
        m = advance(b, clock, m, 1 / fps)
        frames.append((m, animator.tick(0.0, 0.0, squash=m.squash).scale_y))
    return frames


def test_a_full_impact_visibly_squashes_the_body() -> None:
    frames = play(0)
    assert min(sy for _, sy in frames) <= 1 - SQUASH_DEPTH * 0.9


def test_a_soft_final_landing_still_squashes_more_than_breathing() -> None:
    frames = play(590)  # lands from a 10 px drop
    assert min(sy for _, sy in frames) <= 1 - SQUASH_DEPTH * MIN_SQUASH * 0.9
    assert 1 - SQUASH_DEPTH * MIN_SQUASH < 1 - BREATH_AMPLITUDE


def test_squash_is_held_for_a_moment() -> None:
    assert landing_squash(0.1, 1.0) == 1.0  # still fully squashed after 0.1 s
    assert landing_squash(0.3, 1.0) < 0.8
    assert SQUASH_HOLD >= 0.1


FLOORS = (650, 771, 931, 1291, 1331, 2051)


def play_floor(floor: int, fps: float) -> list[tuple[Motion, float, bool]]:
    """Drop from y=0 onto ``floor``; (motion, scale_y, is_hit_frame) per frame."""
    b, clock = dropped()
    animator = Animator(clock, Rng())
    m = first(b, floor)
    frames = []
    for _ in range(int(6 * fps)):
        vy, mode = b.vy, m.mode
        m = advance(b, clock, m, 1 / fps, floor)
        hit = mode is Mode.FALL and vy > 0 and (b.vy < 0 or m.mode is Mode.IDLE)
        frames.append((m, animator.tick(0.0, 0.0, squash=m.squash).scale_y, hit))
    return frames


def settled_deltas(frames: list[tuple[Motion, float, bool]]) -> list[float]:
    """Per-frame scale_y changes, leaving out each hit frame and the one after."""
    skip = set()
    for i, (_, _, hit) in enumerate(frames):
        if hit:
            skip |= {i, i + 1}
    return [
        abs(frames[i][1] - frames[i - 1][1])
        for i in range(1, len(frames))
        if i not in skip
    ]


@pytest.mark.parametrize("fps", [30, 60])
@pytest.mark.parametrize("floor", FLOORS)
def test_body_scale_is_smooth_in_the_air_and_after_landing(
    floor: int, fps: int
) -> None:
    frames = play_floor(floor, fps)
    assert sum(hit for _, _, hit in frames) >= 2  # it really bounced
    # A squash that fades over ~0.1 s or a stretch that follows his speed changes
    # the scale by about 0.6 per second at most; a pop is 2.5 and more.
    assert max(settled_deltas(frames)) < 1.0 / fps


@pytest.mark.parametrize("fps", [30, 60])
@pytest.mark.parametrize("floor", FLOORS)
def test_no_squash_in_the_air_beyond_the_fade_height(floor: int, fps: int) -> None:
    frames = play_floor(floor, fps)
    since_hit = 99
    for m, _, hit in frames:
        since_hit = 0 if hit else since_hit + 1
        if m.mode is Mode.FALL and since_hit >= 2 and floor - m.y > RISE_CLEARANCE + 1:
            assert m.squash <= 0.0, (floor, fps)  # stretch only, never a squash


@pytest.mark.parametrize("floor", FLOORS)
def test_squash_fades_with_height_and_never_returns_before_the_next_hit(
    floor: int,
) -> None:
    b, clock = dropped()
    m = first(b, floor)
    gone = False
    for _ in range(1500):
        clock.t += 1 / 240
        vy = b.vy
        m = b.tick(m.x, LOW, HIGH, m.y, floor)
        if m.mode is not Mode.FALL:
            break
        if vy > 0 and b.vy < 0:  # a hit: the squash may play again
            gone = False
        elif b.vy < 0 and floor - b.y > RISE_CLEARANCE:
            gone = True
        if gone:
            assert m.squash <= 0.0


def test_scales_stay_within_the_window_headroom() -> None:
    for fps in (30, 60):
        for y in (0, 300, 590):
            for _m, sy in play(y, fps=fps):
                assert 1 - SQUASH_DEPTH - 1e-9 <= sy <= 1 + BREATH_AMPLITUDE + 1e-9


def test_drop_ignores_non_finite_numbers() -> None:
    b, clock = dropped()
    nan, inf = float("nan"), float("inf")
    b.drop(nan, nan, nan, inf)
    m = b.tick(500, LOW, HIGH, 0, FLOOR)
    assert (m.x, m.y) == (500, 0)
    clock.t += 0.05
    m = b.tick(m.x, LOW, HIGH, m.y, FLOOR)
    assert m.mode is Mode.FALL and m.y >= 0 and m.x == 500


def test_sub_pixel_progress_is_not_lost_to_rounding() -> None:
    """Many tiny frames: feeding the rounded window y back must not freeze him."""
    b, clock = dropped()
    m = first(b)
    for _ in range(60):
        m = advance(b, clock, m, 1 / 240)
    assert abs(m.y - 0.5 * 2400 * 0.25**2) <= 1.5  # = 75 px, rounding aside


def test_floor_friction_applies_through_the_behavior() -> None:
    b, clock = dropped(y=300, vx=400.0)
    m = first(b)
    while b.vy >= 0 and m.mode is Mode.FALL:
        m = advance(b, clock, m, 1 / 60)
    assert 0 < abs(b.vx) < 400.0 * 0.9


def test_drop_resets_the_walk_phase() -> None:
    clock = Clock()
    b = Behavior(clock, Rng(), 500, 600)
    clock.t += 3.0
    m = b.tick(500, LOW, HIGH, 600, 600)
    clock.t += 0.1
    m = b.tick(m.x, LOW, HIGH, 600, 600)
    assert m.mode is Mode.WALK and m.phase > 0.0
    b.drop(m.x, 300)
    clock.t += 0.01
    m = b.tick(m.x, LOW, HIGH, 300, 600)
    assert (m.mode, m.phase) == (Mode.FALL, 0.0)
