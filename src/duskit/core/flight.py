"""Which floor and walls a body in the air meets (logical px, window top-left).

A screen whose floor lies above him is not a floor he can land on while he is
below that line: it is a wall at the screen edge. Rising through a higher
floor ignores it until he is above it. So a throw never teleports him up onto
another monitor's ground (different heights, offsets, portrait, stacked).
"""

from collections.abc import Sequence

from duskit.core.geometry import ScreenInfo, ground_y, nearest_screen


def floor_of(screen: ScreenInfo, height: int, below: int) -> int:
    """Window y that puts the feet on ``screen``'s ground."""
    return ground_y(screen.available) + below - height


def flight_view(
    x: int,
    y: int,
    width: int,
    height: int,
    below: int,
    screens: Sequence[ScreenInfo],
) -> tuple[int, list[ScreenInfo]] | None:
    """``(floor, reachable screens)`` for a body at ``x, y``; None without screens.

    Enterable screens are those whose floor is at or below him; the reachable
    ones are the chain of them around him (see ``connected``). The floor is the
    highest such floor among the screens under his centre column. If none
    qualifies (the ground rose above him, e.g. a bigger taskbar) he lands on the
    screen under him anyway, as that is the only ground there is.
    """
    if not screens:
        return None
    cx = x + width / 2
    ok = [s for s in screens if floor_of(s, height, below) >= y]
    column = [s for s in screens if s.available.x <= cx < s.available.right]
    if not column:
        index = nearest_screen(cx, y + height / 2, screens)
        assert index is not None
        column = [screens[index]]
    below_him = [s for s in column if s in ok]
    if below_him:
        chosen = min(below_him, key=lambda s: floor_of(s, height, below))
        return floor_of(chosen, height, below), connected(chosen, ok, screens)
    index = nearest_screen(cx, y + height / 2, column)
    assert index is not None
    chosen = column[index]
    return floor_of(chosen, height, below), connected(chosen, [*ok, chosen], screens)


def connected(
    start: ScreenInfo, enterable: Sequence[ScreenInfo], screens: Sequence[ScreenInfo]
) -> list[ScreenInfo]:
    """Enterable screens he can fly to from ``start`` without passing a screen he
    may not enter. Screens that touch or overlap in x chain together; a true gap
    (no screen at all in between) is hopped, but a blocked screen is a wall."""
    chain = [start]
    low, high = start.available.x, start.available.right
    while True:
        grown = [
            s
            for s in enterable
            if s not in chain and s.available.x <= high and s.available.right >= low
        ]
        if not grown:
            grown = _across_gap(chain, low, high, enterable, screens)
        if not grown:
            return chain
        chain += grown
        low = min(low, *(s.available.x for s in grown))
        high = max(high, *(s.available.right for s in grown))


def _across_gap(
    chain: list[ScreenInfo],
    low: int,
    high: int,
    enterable: Sequence[ScreenInfo],
    screens: Sequence[ScreenInfo],
) -> list[ScreenInfo]:
    """The enterable screens right behind a gap on either side, if the first
    screen beyond the chain on that side is one of them."""
    found: list[ScreenInfo] = []
    right = [s for s in screens if s.available.right > high and s not in chain]
    if right:
        edge = min(s.available.x for s in right)
        found += [s for s in right if s.available.x == edge and s in enterable]
    left = [s for s in screens if s.available.x < low and s not in chain]
    if left:
        edge = max(s.available.right for s in left)
        found += [s for s in left if s.available.right == edge and s in enterable]
    return [s for s in found if s.available.x > high or s.available.right < low]
