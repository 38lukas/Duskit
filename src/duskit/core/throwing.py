"""Drag threshold and throw velocity from recent pointer samples (logical px).

Pure maths; time comes from the injected Clock. Releasing after a pause, or
without enough movement to measure, gives no throw at all.
"""

import math
from collections import deque

from duskit.ports.clock import Clock

DRAG_THRESHOLD = 6.0  # px the pointer must travel from the press to start a drag
WINDOW = 0.12  # s of history used for the velocity
STALE = 0.08  # s without a sample before release: he was held still, no throw
MIN_SPAN = 0.01  # s between oldest and newest sample needed to measure speed
MAX_SPEED = 2400.0  # px/s cap on a throw


def past_threshold(dx: float, dy: float, threshold: float = DRAG_THRESHOLD) -> bool:
    """True once the pointer moved farther than ``threshold`` from the press."""
    return math.hypot(dx, dy) > threshold


class ThrowTracker:
    def __init__(self, clock: Clock, max_speed: float = MAX_SPEED) -> None:
        self._clock = clock
        self._max_speed = max_speed
        self._samples: deque[tuple[float, float, float]] = deque(maxlen=64)

    def reset(self) -> None:
        self._samples.clear()

    def add(self, x: float, y: float) -> None:
        now = self._clock.now()
        if not (math.isfinite(x) and math.isfinite(y)):
            return
        self._samples.append((now, x, y))
        while self._samples and now - self._samples[0][0] > WINDOW:
            self._samples.popleft()

    def release(self, x: float, y: float) -> tuple[float, float]:
        """Velocity at the moment of release at ``x, y``. If the pointer had been
        still for longer than ``STALE`` he was held, not flicked: no throw."""
        if not self._samples or self._clock.now() - self._samples[-1][0] > STALE:
            self.reset()
            return 0.0, 0.0
        self.add(x, y)
        return self.velocity()

    def velocity(self) -> tuple[float, float]:
        """Pointer velocity in px/s over the last ``WINDOW`` seconds, capped."""
        now = self._clock.now()
        recent = [s for s in self._samples if 0.0 <= now - s[0] <= WINDOW]
        if len(recent) < 2 or now - recent[-1][0] > STALE:
            return 0.0, 0.0
        (t0, x0, y0), (t1, x1, y1) = recent[0], recent[-1]
        span = t1 - t0
        if span < MIN_SPAN:
            return 0.0, 0.0
        vx, vy = (x1 - x0) / span, (y1 - y0) / span
        speed = math.hypot(vx, vy)
        if speed > self._max_speed:
            scale = self._max_speed / speed
            vx, vy = vx * scale, vy * scale
        return vx, vy
