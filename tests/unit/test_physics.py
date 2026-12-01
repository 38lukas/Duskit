import math

import pytest

from duskit.core.physics import (
    FLOOR_BOUNCE,
    FLOOR_FRICTION,
    GRAVITY,
    MIN_BOUNCE_SPEED,
    WALL_BOUNCE,
    Body,
    Bounds,
    Outcome,
    step,
)

WIDE = Bounds(0.0, 1000.0, 500.0)


def simulate(
    body: Body, bounds: Bounds, fps: float, limit: float = 30.0
) -> tuple[float, Outcome, int]:
    """Run until landed; returns the landing time, outcome and floor hits."""
    t, hits, out = 0.0, 0, Outcome(body, False, 0.0)
    dt = min(1.0 / fps, 0.1)
    while t < limit:
        out = step(out.body, dt, bounds)
        t += dt
        hits += out.impact > 0
        if out.landed:
            return t, out, hits
    raise AssertionError("never landed")


def test_gravity_accelerates_downwards() -> None:
    out = step(Body(100.0, 0.0), 0.1, WIDE)
    assert out.body.vy == pytest.approx(GRAVITY * 0.1)
    assert out.body.y == pytest.approx(0.5 * GRAVITY * 0.01, rel=1e-6)
    assert out.body.x == 100.0
    assert not out.landed and out.impact == 0.0


def test_horizontal_speed_carries_on_in_the_air() -> None:
    out = step(Body(100.0, 0.0, vx=200.0), 0.1, WIDE)
    assert out.body.x == pytest.approx(120.0)
    assert out.body.vx == 200.0


def test_hits_floor_bounces_up_with_less_speed() -> None:
    out = step(Body(100.0, 499.0, vy=1000.0), 0.05, WIDE)
    assert out.impact > 1000.0
    assert not out.landed
    assert out.body.vy < 0.0
    assert out.body.y <= 500.0
    assert -out.body.vy < out.impact * FLOOR_BOUNCE + 1e-9


def test_drop_ends_exactly_on_the_floor_and_rests() -> None:
    t, out, hits = simulate(Body(100.0, 0.0), WIDE, 60)
    assert out.landed
    assert (out.body.y, out.body.vx, out.body.vy) == (500.0, 0.0, 0.0)
    assert 2 <= hits <= 8  # bounces, but a finite number
    assert t < 5.0


def test_resting_body_lands_again_at_once() -> None:
    out = step(Body(100.0, 500.0), 0.033, WIDE)
    assert out.landed and out.body.y == 500.0


def test_slow_bounce_is_a_landing() -> None:
    v = MIN_BOUNCE_SPEED / FLOOR_BOUNCE * 0.9
    out = step(Body(0.0, 500.0 - 1e-6, vy=v), 0.01, WIDE)
    assert out.landed
    faster = step(Body(0.0, 500.0 - 1e-6, vy=v * 1.5), 0.01, WIDE)
    assert not faster.landed


@pytest.mark.parametrize("vy", [3000.0, 20000.0])
@pytest.mark.parametrize("dt", [0.0167, 0.1])
def test_no_tunnelling_through_the_floor(vy: float, dt: float) -> None:
    out = Outcome(Body(0.0, 0.0, vy=vy), False, 0.0)
    for _ in range(5000):
        out = step(out.body, dt, WIDE)
        assert out.body.y <= 500.0
        if out.landed:
            break
    assert out.landed and out.body.y == 500.0


def test_walls_reflect_with_loss() -> None:
    out = step(Body(990.0, 0.0, vx=1000.0), 0.1, WIDE)
    assert out.body.x <= 1000.0
    assert out.body.vx == pytest.approx(-1000.0 * WALL_BOUNCE)
    out = step(Body(10.0, 0.0, vx=-1000.0), 0.1, WIDE)
    assert out.body.x >= 0.0
    assert out.body.vx == pytest.approx(1000.0 * WALL_BOUNCE)


def test_no_tunnelling_through_walls() -> None:
    out = Outcome(Body(500.0, 0.0, vx=1e6, vy=-3000.0), False, 0.0)
    while not out.landed:
        out = step(out.body, 0.1, WIDE)
        assert 0.0 <= out.body.x <= 1000.0


def test_empty_x_range_pins_x() -> None:
    out = step(Body(50.0, 0.0, vx=300.0), 0.1, Bounds(10.0, 5.0, 500.0))
    assert out.body.x == 10.0


def test_floor_rising_above_the_body_lands_it_on_the_new_floor() -> None:
    out = step(Body(0.0, 400.0), 0.05, Bounds(0.0, 100.0, 300.0))
    assert out.landed and out.body.y == 300.0


def test_floor_dropping_lets_him_keep_falling() -> None:
    out = step(Body(0.0, 500.0, vy=-300.0), 0.05, Bounds(0.0, 100.0, 900.0))
    assert not out.landed and out.body.y < 900.0


@pytest.mark.parametrize("dt", [0.0, -1.0, math.nan, math.inf])
def test_odd_steps_change_nothing_or_stay_valid(dt: float) -> None:
    body = Body(10.0, 10.0, 5.0, 5.0)
    out = step(body, dt, WIDE)
    assert out.body == body


def test_long_gap_is_safe_and_fast() -> None:
    out = step(Body(10.0, 0.0), 3600.0, WIDE)  # direct call, even uncapped
    assert out.landed and out.body.y == 500.0


@pytest.mark.parametrize("fps", [10, 30, 144])
def test_frame_rate_barely_changes_the_outcome(fps: int) -> None:
    ref_t, _, ref_hits = simulate(Body(100.0, 0.0), WIDE, 240)
    t, out, hits = simulate(Body(100.0, 0.0), WIDE, fps)
    assert abs(t - ref_t) < 0.15
    assert hits == ref_hits
    assert out.body.y == 500.0


FLOORS = range(500, 1600, 11)
STEP_SIZES = [1 / 240, 1 / 60, 1 / 24, 0.1]
MAX_LANDING_IMPACT = MIN_BOUNCE_SPEED / FLOOR_BOUNCE


def drop_to(floor: float, dt: float) -> list[Outcome]:
    bounds = Bounds(0.0, 1000.0, floor)
    outs = [Outcome(Body(100.0, 0.0), False, 0.0)]
    while not outs[-1].landed and len(outs) < 5000:
        outs.append(step(outs[-1].body, dt, bounds))
    assert outs[-1].landed
    return outs


@pytest.mark.parametrize("dt", STEP_SIZES)
def test_floor_hits_are_exact_and_never_land_early(dt: float) -> None:
    ref = {f: drop_to(f, 1 / 240) for f in FLOORS}
    for floor in FLOORS:
        outs = drop_to(floor, dt)
        hits = [o.impact for o in outs if o.impact > 0.0]
        # the first fall is plain gravity: speed at the floor is sqrt(2 g h)
        assert hits[0] == pytest.approx(math.sqrt(2 * GRAVITY * floor), abs=15.0)
        if dt <= 1 / 24:  # one hit per step at most
            assert hits[-1] <= MAX_LANDING_IMPACT + 1.0, floor  # no early landing
        assert abs(len(outs) * dt - len(ref[floor]) / 240) < 0.2, floor


def test_floor_friction_slows_sideways_motion_at_each_bounce() -> None:
    out = step(Body(100.0, 499.9, vx=500.0, vy=1000.0), 0.01, WIDE)
    assert not out.landed
    assert out.body.vx == pytest.approx(500.0 * FLOOR_FRICTION)


def test_floor_rising_above_a_body_moving_up_stands_it_on_the_floor() -> None:
    out = step(Body(0.0, 400.0, vy=-300.0), 0.01, Bounds(0.0, 100.0, 300.0))
    assert out.landed
    assert (out.body.y, out.body.vx, out.body.vy) == (300.0, 0.0, 0.0)
    assert out.impact == 0.0  # not a hit: he was moving away


def test_terrain_lookup_changes_the_floor_where_he_is() -> None:
    from duskit.core.physics import Body, Bounds, step

    def at(x: float, y: float) -> Bounds:
        return Bounds(0, 1000, 300.0 if x >= 100 else 500.0)  # a higher floor right

    body = Body(90.0, 290.0, 500.0, 0.0)
    for dt in (1 / 30, 0.1):
        body = Body(90.0, 290.0, 500.0, 0.0)
        for _ in range(40):
            out = step(body, dt, Bounds(0, 1000, 500.0), at)
            body = out.body
            assert body.y <= 300.0  # he lands on the floor of the column he is in
            if out.landed:
                break
        assert out.landed and body.y == 300.0
    # Without the lookup the same throw would fall through to the far floor.
    plain = Body(90.0, 290.0, 500.0, 0.0)
    for _ in range(20):
        plain = step(plain, 0.1, Bounds(0, 1000, 500.0)).body
    assert plain.y > 300.0


def test_terrain_lookup_is_checked_again_at_the_end_of_the_step() -> None:
    from duskit.core.physics import Body, Bounds, step

    def at(x: float, y: float) -> Bounds:
        return Bounds(0, 1000, 300.0 if x >= 100.0 else 900.0)

    # He crosses x=100 in the very last substep, already below the new floor.
    out = step(Body(99.9, 302.0, 100.0, 0.0), 1 / 240, Bounds(0, 1000, 900.0), at)
    assert out.body.y <= 300.0
