"""Deterministic behaviour: a small state machine that idles, wanders and falls.

Time and randomness are injected. A new state adds a ``Mode`` member and an
entry in ``Behavior._handlers``.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from duskit.core.animation import fall_stretch, landing_squash
from duskit.core.physics import Body, Bounds, Terrain, step
from duskit.ports.clock import Clock
from duskit.ports.rng import Rng

WALK_SPEED = 45.0  # logical px per second
STRIDE_HZ = 1.6  # full strides (two steps) per second
IDLE_MIN = 2.0
IDLE_MAX = 7.0
WALK_MIN = 2.0
WALK_MAX = 6.0
WALK_CHANCE = 0.8  # after an idle spell
SQUASH_SPEED = 900.0  # impact speed (px/s) for a full landing squash
MIN_SQUASH = 0.8  # even a soft landing squashes this much (of full)
RISE_CLEARANCE = 6.0  # px of rise over which the squash fades out
SLIDE_SPEED = 240.0  # px/s off a screen seam, in the air and after landing
SLIDE_MAX = 160.0  # px; a bigger miss clamps at once
MAX_DT = 0.1  # longest step simulated; a gap (sleep, stall) must not teleport him


class Mode(Enum):
    IDLE = "idle"
    WALK = "walk"
    FALL = "fall"
    DRAGGED = "dragged"


@dataclass(frozen=True)
class Motion:
    mode: Mode
    facing: int  # -1 left, 1 right
    x: int  # window left edge to use
    phase: float  # walk phase in strides, 0 <= phase < 1
    y: int = 0  # window top edge to use
    squash: float = 0.0  # animation.deform() input: + squash, - stretch


def rounded(value: float) -> int:
    return math.floor(value + 0.5)


class Behavior:
    def __init__(self, clock: Clock, rng: Rng, x: float = 0.0, y: float = 0.0) -> None:
        self._clock = clock
        self._rng = rng
        self.mode = Mode.IDLE
        self.facing = -1
        self.x = x  # fractional, so slow speeds and short frames still add up
        self.phase = 0.0
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self._squash_at = -math.inf  # when the last impact happened
        self._squash_strength = 0.0
        self._fade = 0.0  # share of the squash still shown in the air
        self._last = clock.now()
        self._until = self._last + self._rng.uniform(IDLE_MIN, IDLE_MAX)
        self._handlers: dict[Mode, Callable[[float, float, int, int], None]] = {
            Mode.IDLE: self._idle,
            Mode.WALK: self._walk,
            Mode.FALL: self._fall,
            Mode.DRAGGED: self._dragged,
        }
        self._floor = y
        self._terrain: Terrain | None = None
        self._sliding = False  # set on landing: ease off a seam, don't snap

    def grab(self) -> None:
        """Picked up: the pointer moves him now; no walking, no physics."""
        self.mode = Mode.DRAGGED
        self._sliding = False
        self.vx = self.vy = 0.0
        self.phase = 0.0
        self._fade = 0.0

    def _dragged(self, now: float, dt: float, low: int, high: int) -> None:
        return

    def drop(self, x: float, y: float, vx: float = 0.0, vy: float = 0.0) -> None:
        """Let go in mid-air at ``x, y`` (window top-left) with a velocity."""
        self.mode = Mode.FALL
        self._sliding = False
        self.x = x if math.isfinite(x) else self.x
        self.y = y if math.isfinite(y) else self.y
        self.vx = vx if math.isfinite(vx) else 0.0
        self.vy = vy if math.isfinite(vy) else 0.0
        self.phase = 0.0
        self._fade = 0.0

    def tick(
        self,
        window_x: int,
        low: int,
        high: int,
        window_y: int | None = None,
        floor: int | None = None,
        terrain: Terrain | None = None,
    ) -> Motion:
        """Advance to now. ``window_x``/``window_y`` are where the window really
        is (a screen change may have moved it); ``low``/``high`` bound its x and
        ``floor`` is the window y that puts his feet on the ground. Without
        ``window_y`` he is treated as standing. ``terrain`` tells the walls and
        floor where he is, for flights across screens (see ``physics.step``)."""
        now = self._clock.now()
        dt = clamp_dt(now - self._last)
        self._last = now
        if window_x != rounded(self.x):
            self.x = float(window_x)
        if window_y is not None and window_y != rounded(self.y):
            self.y = float(window_y)
        self._floor = rounded(self.y) if floor is None else floor
        self._terrain = terrain
        low, high = self._keep_in_range(dt, low, max(low, high))
        self._handlers[self.mode](now, dt, low, high)
        return Motion(
            self.mode,
            self.facing,
            rounded(self.x),
            self.phase,
            rounded(self.y),
            self._deform(now),
        )

    def _keep_in_range(self, dt: float, low: int, high: int) -> tuple[int, int]:
        """Pull x into ``low..high``. A small miss (a screen seam, a floor that
        stopped being his) is eased off at ``SLIDE_SPEED`` in the air and after
        landing, and the walls widen to hold him meanwhile; anything bigger
        (a screen unplugged) or any other mode clamps at once. Returns the walls."""
        target = min(max(self.x, low), high)
        miss = abs(target - self.x)
        ground = self.mode in (Mode.IDLE, Mode.WALK) and self._sliding
        if miss == 0.0:
            self._sliding = self._sliding and self.mode is Mode.FALL
            return low, high
        if not (ground or self.mode is Mode.FALL) or miss > SLIDE_MAX:
            self.x = target
            return low, high
        step = SLIDE_SPEED * dt
        self.x = (
            target if miss <= step else self.x + math.copysign(step, target - self.x)
        )
        self._sliding = self._sliding and (self.x != target or self.mode is Mode.FALL)
        return min(low, math.floor(self.x)), max(high, math.ceil(self.x))

    def _deform(self, now: float) -> float:
        q = landing_squash(now - self._squash_at, self._squash_strength)
        if self.mode is not Mode.FALL:
            return q
        # In the air the squash fades out as he rises and stays gone until the
        # next hit; what is left is the stretch that follows his speed.
        return self._fade * q + (1.0 - self._fade) * fall_stretch(self.vy)

    def _lookup(self) -> Terrain | None:
        """The terrain, widened to hold wherever he already is: a body outside
        the walls (straddling a seam) is eased back by ``_keep_in_range``, not
        snapped by the physics."""
        terrain = self._terrain
        if terrain is None:
            return None

        def at(x: float, y: float) -> Bounds:
            b = terrain(x, y)
            low = min(b.left, math.floor(x))
            return Bounds(low, max(low, b.right, math.ceil(x)), b.floor)

        return at

    def _fall(self, now: float, dt: float, low: int, high: int) -> None:
        bounds = Bounds(low, max(low, high), self._floor)
        out = step(Body(self.x, self.y, self.vx, self.vy), dt, bounds, self._lookup())
        b = out.body
        self.x, self.y, self.vx, self.vy = b.x, b.y, b.vx, b.vy
        if b.vx:
            self.facing = 1 if b.vx > 0 else -1
        if out.impact > 0.0:
            self._squash_at = now
            self._squash_strength = max(MIN_SQUASH, min(1.0, out.impact / SQUASH_SPEED))
            self._fade = 1.0
        else:  # only ever fades: no squash again on the way back down
            clear = self._floor - self.y
            self._fade = min(self._fade, max(0.0, 1.0 - clear / RISE_CLEARANCE))
        if out.landed:
            self.mode = Mode.IDLE  # idle for a spell first: never walks mid-air
            self._sliding = True
            self._until = now + self._rng.uniform(IDLE_MIN, IDLE_MAX)

    def _idle(self, now: float, dt: float, low: int, high: int) -> None:
        if now < self._until:
            return
        if high > low and self._rng.uniform(0.0, 1.0) < WALK_CHANCE:
            self.mode = Mode.WALK
            self.facing = 1 if self._rng.uniform(0.0, 1.0) < 0.5 else -1
            self.phase = 0.0
            self._until = now + self._rng.uniform(WALK_MIN, WALK_MAX)
            self._walk(now, dt, low, high)
        else:
            self._until = now + self._rng.uniform(IDLE_MIN, IDLE_MAX)

    def _walk(self, now: float, dt: float, low: int, high: int) -> None:
        if now >= self._until or high <= low:
            self._stop(now)
            return
        self.x += self.facing * WALK_SPEED * dt
        self.phase = (self.phase + STRIDE_HZ * dt) % 1.0
        if self.x <= low:
            self.x, self.facing = float(low), 1
        elif self.x >= high:
            self.x, self.facing = float(high), -1

    def _stop(self, now: float) -> None:
        self.mode = Mode.IDLE
        self.phase = 0.0
        self._until = now + self._rng.uniform(IDLE_MIN, IDLE_MAX)


def clamp_dt(dt: float) -> float:
    return max(0.0, min(dt, MAX_DT))
