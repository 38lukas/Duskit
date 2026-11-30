"""Falling and bouncing in logical px. Pure maths; y grows downwards.

``x`` and ``y`` are the window's top-left, so ``floor`` is the window ``y`` at
which his feet touch the ground line. Speeds are px/s and may be anything (a
later throw sets them); the floor and walls are hard limits, so no speed can
tunnel through them.
"""

import math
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


@dataclass(frozen=True)
class Outcome:
    body: Body
    landed: bool  # came to rest on the floor
    impact: float  # speed of the hardest floor hit in this step, 0 if none


def step(body: Body, dt: float, bounds: Bounds) -> Outcome:
    """Advance ``body`` by ``dt`` seconds inside ``bounds``.

    Stops at the first landing; the rest of the step is dropped. An empty x
    range (``right < left``) pins x to ``left``. ``dt`` is split into equal
    substeps (a whole number of them, so no float residue makes a tiny extra one).
    """
    x, y, vx, vy = body.x, body.y, body.vx, body.vy
    right = max(bounds.left, bounds.right)
    impact = 0.0
    if not (math.isfinite(dt) and dt > 0.0):
        return Outcome(body, False, 0.0)
    count = max(1, math.ceil(dt / SUBSTEP - 1e-9))
    h = dt / count
    for _ in range(count):
        x += vx * h
        y += vy * h + 0.5 * GRAVITY * h * h
        vy += GRAVITY * h
        if x < bounds.left:
            x, vx = bounds.left, abs(vx) * WALL_BOUNCE
        elif x > right:
            x, vx = right, -abs(vx) * WALL_BOUNCE
        if y > bounds.floor and vy <= 0.0:
            # The floor rose above him while he was moving up: stand on it.
            return Outcome(Body(x, bounds.floor, 0.0, 0.0), True, impact)
        if y >= bounds.floor and vy > 0.0:  # moving down onto the floor: a hit
            impact = max(impact, vy)
            y = bounds.floor
            up = vy * FLOOR_BOUNCE
            if up < MIN_BOUNCE_SPEED:
                return Outcome(Body(x, y, 0.0, 0.0), True, impact)
            vy, vx = -up, vx * FLOOR_FRICTION
    return Outcome(Body(x, y, vx, vy), False, impact)
