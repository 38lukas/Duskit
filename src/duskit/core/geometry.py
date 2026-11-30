"""Screen geometry in Qt logical pixels: ground, clamping, nearest screen.

Rects are ``x, y, w, h`` with an exclusive far edge (``bottom`` is ``y + h``),
which avoids the inclusive ``QRect.bottom()`` off-by-one. Negative coordinates
are fine (monitors left of or above the primary one).
"""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h


@dataclass(frozen=True)
class ScreenInfo:
    geometry: Rect  # whole screen
    available: Rect  # work area, without the taskbar


@dataclass(frozen=True)
class Placement:
    x: int
    y: int
    screen: int  # index into the screen list


def ground_y(available: Rect) -> int:
    """First pixel row below the work area, where the feet rest."""
    return available.bottom


def clamp(value: int, low: int, high: int) -> int:
    """``value`` limited to ``[low, high]``; ``low`` wins if the range is empty."""
    return low if high < low else max(low, min(value, high))


def clamp_x(x: int, width: int, available: Rect) -> int:
    """Left edge for a window of ``width``, kept inside the work area."""
    return clamp(x, available.x, available.right - width)


def distance_to(px: float, py: float, rect: Rect) -> float:
    """Euclidean distance from a point to a rect; 0 when inside."""
    dx = max(rect.x - px, 0, px - rect.right)
    dy = max(rect.y - py, 0, py - rect.bottom)
    return float((dx * dx + dy * dy) ** 0.5)


def nearest_screen(px: float, py: float, screens: Sequence[ScreenInfo]) -> int | None:
    """Index of the screen closest to the point (first wins ties), or None."""
    best: int | None = None
    best_distance = 0.0
    for i, screen in enumerate(screens):
        d = distance_to(px, py, screen.geometry)
        if best is None or d < best_distance:
            best, best_distance = i, d
    return best


def place_on_ground(
    x: int,
    y: int,
    width: int,
    height: int,
    below: int,
    screens: Sequence[ScreenInfo],
) -> Placement | None:
    """Window top-left that stands on the nearest screen's ground.

    ``below`` is how many window rows lie under the feet (inset). The window
    centre is the "last position" used to pick the screen. ``x`` is kept but
    clamped into the work area. Returns None without screens.
    """
    index = nearest_screen(x + width / 2, y + height / 2, screens)
    if index is None:
        return None
    area = screens[index].available
    return Placement(clamp_x(x, width, area), ground_y(area) + below - height, index)


def walk_range(
    x: int, y: int, width: int, height: int, screens: Sequence[ScreenInfo]
) -> tuple[int, int] | None:
    """Lowest and highest window ``x`` on the work area of the nearest screen."""
    index = nearest_screen(x + width / 2, y + height / 2, screens)
    if index is None:
        return None
    area = screens[index].available
    return area.x, max(area.x, area.right - width)
