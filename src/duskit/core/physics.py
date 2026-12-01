"""Falling and bouncing in logical px. Pure maths; y grows downwards.

``x`` and ``y`` are the window's top-left, so ``floor`` is the window ``y`` at
which his feet touch the ground line. Speeds are px/s and may be anything (a
later throw sets them); the floor and walls are hard limits, so no speed can
tunnel through them.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

GRAVITY = 2400.0  # px/s^2
FLOOR_BOUNCE = 0.45  # share of the impact speed kept going up
WALL_BOUNCE = 0.6
FLOOR_FRICTION = 0.8  # share of vx kept at each floor hit
MIN_BOUNCE_SPEED = 140.0  # a bounce slower than this is a landing (~4 px high)
SUBSTEP = 1.0 / 240.0  # longest inner step: nearly the same result at 10 or 60 fps


@dataclass(frozen=True)
class Body:
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0


@dataclass(frozen=True)
class Bounds:
    left: float
    right: float
    floor: float


Terrain = Callable[[float, float], Bounds]  # bounds in force where a body is


@dataclass(frozen=True)
class Outcome:
    body: Body
    landed: bool  # came to rest on the floor
    impact: float  # speed of the hardest floor hit in this step, 0 if none


def _contact(
    y: float, vx: float, vy: float, impact: float, floor: float
) -> tuple[float, float, float, float, bool, bool]:
    """Floor contact at height ``y``: ``(y, vx, vy, impact, resting, done)``."""
    if y > floor and vy <= 0.0:
        # The floor rose above him while he was moving up: stand on it.
        return floor, 0.0, 0.0, impact, True, True
    if y >= floor and vy > 0.0:  # moving down onto the floor: a hit
        impact = max(impact, vy)
        up = vy * FLOOR_BOUNCE
        if up < MIN_BOUNCE_SPEED:
            return floor, 0.0, 0.0, impact, True, True
        return floor, vx * FLOOR_FRICTION, -up, impact, False, False
    return y, vx, vy, impact, False, False


def step(body: Body, dt: float, bounds: Bounds, at: Terrain | None = None) -> Outcome:
    """Advance ``body`` by ``dt`` seconds inside ``bounds``.

    Stops at the first landing; the rest of the step is dropped. An empty x
    range (``right < left``) pins x to ``left``. ``dt`` is split into equal
    substeps (a whole number of them, so no float residue makes a tiny extra one).
    With ``at``, the bounds are looked up where he is at the start of every
    substep, and once more at the end, so a floor or wall that changes as he
    crosses from one screen to the next acts at the right moment, however long
    the frame.
    """
    x, y, vx, vy = body.x, body.y, body.vx, body.vy
    impact = 0.0
    if not (math.isfinite(dt) and dt > 0.0):
        return Outcome(body, False, 0.0)
    count = max(1, math.ceil(dt / SUBSTEP - 1e-9))
    h = dt / count
    for _ in range(count):
        if at is not None:
            bounds = at(x, y)
        right = max(bounds.left, bounds.right)
        x += vx * h
        y += vy * h + 0.5 * GRAVITY * h * h
        vy += GRAVITY * h
        if x < bounds.left:
            x, vx = bounds.left, abs(vx) * WALL_BOUNCE
        elif x > right:
            x, vx = right, -abs(vx) * WALL_BOUNCE
        y, vx, vy, impact, resting, done = _contact(y, vx, vy, impact, bounds.floor)
        if done:
            return Outcome(Body(x, y, vx, vy), resting, impact)
    if at is not None:
        y, vx, vy, impact, resting, done = _contact(y, vx, vy, impact, at(x, y).floor)
        if done:
            return Outcome(Body(x, y, vx, vy), resting, impact)
    return Outcome(Body(x, y, vx, vy), False, impact)
