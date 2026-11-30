"""Deterministic behaviour: a small state machine that idles and wanders.

Time and randomness are injected. New states (falling, dragged) add a ``Mode``
member and an entry in ``Behavior._handlers``.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from duskit.ports.clock import Clock
from duskit.ports.rng import Rng

WALK_SPEED = 45.0  # logical px per second
STRIDE_HZ = 1.6  # full strides (two steps) per second
IDLE_MIN = 2.0
IDLE_MAX = 7.0
WALK_MIN = 2.0
WALK_MAX = 6.0
WALK_CHANCE = 0.8  # after an idle spell
MAX_DT = 0.1  # longest step simulated; a gap (sleep, stall) must not teleport him


class Mode(Enum):
    IDLE = "idle"
    WALK = "walk"


@dataclass(frozen=True)
class Motion:
    mode: Mode
    facing: int  # -1 left, 1 right
    x: int  # window left edge to use
    phase: float  # walk phase in strides, 0 <= phase < 1


def rounded(value: float) -> int:
    return math.floor(value + 0.5)


class Behavior:
    def __init__(self, clock: Clock, rng: Rng, x: float = 0.0) -> None:
        self._clock = clock
        self._rng = rng
        self.mode = Mode.IDLE
        self.facing = -1
        self.x = x  # fractional, so slow speeds and short frames still add up
        self.phase = 0.0
        self._last = clock.now()
        self._until = self._last + self._rng.uniform(IDLE_MIN, IDLE_MAX)
        self._handlers: dict[Mode, Callable[[float, float, int, int], None]] = {
            Mode.IDLE: self._idle,
            Mode.WALK: self._walk,
        }

    def tick(self, window_x: int, low: int, high: int) -> Motion:
        """Advance to now. ``window_x`` is where the window really is (it may
        have been moved by a screen change); ``low``/``high`` bound its x."""
        now = self._clock.now()
        dt = clamp_dt(now - self._last)
        self._last = now
        if window_x != rounded(self.x):
            self.x = float(window_x)
        self.x = min(max(self.x, low), max(low, high))
        self._handlers[self.mode](now, dt, low, high)
        return Motion(self.mode, self.facing, rounded(self.x), self.phase)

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
