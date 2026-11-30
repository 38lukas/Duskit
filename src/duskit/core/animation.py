"""Idle animation: blinking, breathing and eyes that follow the cursor."""

import math
from dataclasses import dataclass

from duskit.ports.clock import Clock
from duskit.ports.rng import Rng

BREATH_PERIOD = 3.6
BREATH_AMPLITUDE = 0.035
BLINK_MIN_GAP = 2.0
BLINK_MAX_GAP = 6.0
BLINK_DURATION = 0.16
LOOK_REACH = 300.0
WALK_TILT = 3.0  # degrees of waddle either side; the click mask covers it


@dataclass(frozen=True)
class Pose:
    """What the UI paints. Scales are relative to rest; look is a vector with
    length <= 1 pointing towards the cursor; eye_open runs 0 (shut) to 1."""

    scale_x: float = 1.0
    scale_y: float = 1.0
    eye_open: float = 1.0
    look_x: float = 0.0
    look_y: float = 0.0
    facing: int = -1  # direction of travel: -1 left (art as drawn), 1 right
    tilt: float = 0.0  # degrees around the feet; positive leans clockwise


def breath_scale(
    t: float, period: float = BREATH_PERIOD, amplitude: float = BREATH_AMPLITUDE
) -> tuple[float, float]:
    """Squash and stretch: taller and thinner, then shorter and wider."""
    s = amplitude * math.sin(2.0 * math.pi * t / period)
    return 1.0 - s, 1.0 + s


def look_vector(dx: float, dy: float, reach: float = LOOK_REACH) -> tuple[float, float]:
    """Direction to the cursor, length growing with distance up to 1 at ``reach``."""
    dist = math.hypot(dx, dy)
    if dist == 0.0:
        return 0.0, 0.0
    m = min(dist / reach, 1.0)
    return dx / dist * m, dy / dist * m


def walk_cycle(phase: float) -> tuple[float, float, float]:
    """Scale x, scale y and tilt for a walk phase in strides (1 = two steps)."""
    sx, sy = breath_scale(phase, period=0.5)
    return sx, sy, WALK_TILT * math.sin(2.0 * math.pi * phase)


class BlinkScheduler:
    """Blinks at random intervals; openness dips 1 -> 0 -> 1 during a blink."""

    def __init__(
        self,
        rng: Rng,
        now: float,
        min_gap: float = BLINK_MIN_GAP,
        max_gap: float = BLINK_MAX_GAP,
        duration: float = BLINK_DURATION,
    ) -> None:
        self._rng = rng
        self._min_gap = min_gap
        self._max_gap = max_gap
        self._duration = duration
        self.next_blink = self._schedule(now)

    def _schedule(self, now: float) -> float:
        return now + self._rng.uniform(self._min_gap, self._max_gap)

    def openness(self, now: float) -> float:
        if now < self.next_blink:
            return 1.0
        progress = (now - self.next_blink) / self._duration
        if progress >= 1.0:
            self.next_blink = self._schedule(now)
            return 1.0
        return abs(1.0 - 2.0 * progress)


class Animator:
    """Combines blinking, breathing and gaze into one Pose per frame."""

    def __init__(self, clock: Clock, rng: Rng) -> None:
        self._clock = clock
        self._start = clock.now()
        self._blink = BlinkScheduler(rng, self._start)

    def tick(
        self,
        cursor_dx: float,
        cursor_dy: float,
        facing: int = -1,
        walk_phase: float | None = None,
    ) -> Pose:
        """``cursor_dx/dy``: cursor position relative to the eyes, in pixels.
        ``walk_phase`` replaces breathing with the walk cycle while walking."""
        now = self._clock.now()
        tilt = 0.0
        if walk_phase is None:
            sx, sy = breath_scale(now - self._start)
        else:
            sx, sy, tilt = walk_cycle(walk_phase)
        lx, ly = look_vector(cursor_dx, cursor_dy)
        return Pose(sx, sy, self._blink.openness(now), lx, ly, facing, tilt)
