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


def keep_reachable(
    x: int,
    y: int,
    width: int,
    height: int,
    below: int,
    screens: Sequence[ScreenInfo],
) -> tuple[int, int]:
    """Window top-left moved just far enough to lie inside the work area of the
    screen nearest its centre (a gap or off-screen point picks that screen).
    He may straddle a seam into adjoining screens that share his rows. Unchanged
    without screens."""
    index = nearest_screen(x + width / 2, y + height / 2, screens)
    if index is None:
        return x, y
    area = screens[index].available
    low, high = adjoining_span(index, y, height, screens)
    return (
        clamp(x, low, high - width),
        clamp(y, area.y, ground_y(area) + below - height),
    )


def adjoining_span(
    index: int, y: int, height: int, screens: Sequence[ScreenInfo]
) -> tuple[int, int]:
    """x extent of screen ``index`` plus every screen touching it sideways (chained)
    whose work area shares rows with a window at ``y``."""
    area = screens[index].available
    low, high = area.x, area.right
    grown = True
    while grown:
        grown = False
        for s in screens:
            a = s.available
            shares_rows = a.y < y + height and y < a.bottom
            touches = a.x <= high and a.right >= low
            if shares_rows and touches and (a.x < low or a.right > high):
                low, high = min(low, a.x), max(high, a.right)
                grown = True
    return low, high


def merged_spans(screens: Sequence[ScreenInfo]) -> list[tuple[int, int]]:
    """Work-area x extents with touching or overlapping screens joined."""
    spans: list[tuple[int, int]] = []
    for a in sorted((s.available for s in screens), key=lambda r: r.x):
        if spans and a.x <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], a.right))
        else:
            spans.append((a.x, a.right))
    return spans


def skip_gap(
    x: int, direction: float, width: int, screens: Sequence[ScreenInfo]
) -> int:
    """Window ``x`` unchanged if it fits on the screens' work areas; if it lies in
    a gap between them, the edge of the next screen in the direction of travel
    (nearest edge when ``direction`` is 0). Outside all of them it is unchanged."""
    spans = [(lo, max(lo, hi - width)) for lo, hi in merged_spans(screens)]
    if not spans or any(lo <= x <= hi for lo, hi in spans):
        return x
    if x < spans[0][0] or x > spans[-1][1]:
        return x  # beyond the outermost screens: that is a wall, not a gap
    edges = [e for span in spans for e in span]
    if direction > 0:
        ahead = [e for e in edges if e > x]
        if ahead:
            return min(ahead)
    elif direction < 0:
        behind = [e for e in edges if e < x]
        if behind:
            return max(behind)
    return min(edges, key=lambda e: abs(e - x))


def air_range(width: int, screens: Sequence[ScreenInfo]) -> tuple[int, int] | None:
    """Lowest and highest window ``x`` over all screens: the walls of a flight,
    so a throw can cross from one monitor to the next."""
    if not screens:
        return None
    low = min(s.available.x for s in screens)
    high = max(s.available.right - width for s in screens)
    return low, max(low, high)


def walk_range(
    x: int, y: int, width: int, height: int, screens: Sequence[ScreenInfo]
) -> tuple[int, int] | None:
    """Lowest and highest window ``x`` on the work area of the nearest screen."""
    index = nearest_screen(x + width / 2, y + height / 2, screens)
    if index is None:
        return None
    area = screens[index].available
    return area.x, max(area.x, area.right - width)
