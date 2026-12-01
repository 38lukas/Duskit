"""Keeps Duskit standing on the taskbar as screens, DPI and work areas change."""

import contextlib
from typing import Any

from PySide6.QtCore import QObject, QRect, QTimer
from PySide6.QtWidgets import QWidget

from duskit.core.behavior import rounded
from duskit.core.flight import flight_view
from duskit.core.geometry import (
    Placement,
    Rect,
    ScreenInfo,
    air_range,
    keep_reachable,
    place_on_ground,
    skip_gap,
    walk_range,
)
from duskit.core.physics import Bounds, Terrain
from duskit.ui.creature_window import FEET_BELOW, CreatureWindow

COALESCE_MS = 50
# Per-screen signals that can change the ground or the window's mask.
SCREEN_SIGNALS = (
    "availableGeometryChanged",
    "geometryChanged",
    "logicalDotsPerInchChanged",
    "physicalDotsPerInchChanged",
)


def to_rect(r: QRect) -> Rect:
    return Rect(r.x(), r.y(), r.width(), r.height())


def screen_info(screen: Any) -> ScreenInfo:
    return ScreenInfo(to_rect(screen.geometry()), to_rect(screen.availableGeometry()))


class ScreenTracker(QObject):
    """Re-places the window on the ground of the nearest screen after changes.

    ``app`` and its screens only need ``screens()`` and the Qt signals named
    above, so tests can pass fakes. Bursts of signals collapse into one update.
    """

    def __init__(
        self,
        app: Any,
        window: CreatureWindow,
        parent: QObject | None = None,
        coalesce_ms: int = COALESCE_MS,
    ) -> None:
        super().__init__(parent or window)
        self.app = app
        self.window = window
        self._connected: list[Any] = []
        self._settled = (window.x(), window.y())
        self.airborne = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(coalesce_ms)
        self._timer.timeout.connect(self.refresh)
        for name in ("screenAdded", "screenRemoved", "primaryScreenChanged"):
            getattr(app, name).connect(self._on_screens_changed)
        self._sync_screens()

    def _on_screens_changed(self, *_: object) -> None:
        self._sync_screens()
        self.schedule()

    def _sync_screens(self) -> None:
        """Connect to current screens, drop connections to vanished ones."""
        current = list(self.app.screens())
        for screen in [s for s in self._connected if s not in current]:
            self._disconnect(screen)
        for screen in current:
            if screen not in self._connected:
                for name in SCREEN_SIGNALS:
                    getattr(screen, name).connect(self.schedule)
                self._connected.append(screen)

    def _disconnect(self, screen: Any) -> None:
        self._connected.remove(screen)
        for name in SCREEN_SIGNALS:
            # The screen object may already be gone.
            with contextlib.suppress(RuntimeError, TypeError):
                getattr(screen, name).disconnect(self.schedule)

    def schedule(self, *_: object) -> None:
        """Request an update; repeated calls within the interval merge."""
        self._timer.start()

    def move_to(self, x: int, y: int) -> None:
        """Move the window and remember this as its settled position.

        Whoever moves the window (walking, dragging later) must go through
        here, so the tracker knows where Duskit was before the OS shuffles
        windows around on a monitor change.
        """
        self.window.move(x, y)
        self._settled = (x, y)

    @property
    def settled(self) -> tuple[int, int]:
        """Where Duskit last put himself; unaffected by OS window shuffling."""
        return self._settled

    def set_airborne(self, airborne: bool) -> None:
        """While airborne, refresh() keeps the height: he falls to the new floor."""
        self.airborne = airborne

    def _placement(self) -> Placement | None:
        screens = [screen_info(s) for s in self.app.screens()]
        win: QWidget = self.window
        x, y = self._settled
        return place_on_ground(x, y, win.width(), win.height(), FEET_BELOW, screens)

    def refresh(self) -> None:
        """Stand on the ground of the screen nearest the settled position; in
        the air only keep x inside the work area."""
        placed = self._placement()
        if placed is not None:
            self.move_to(placed.x, self._settled[1] if self.airborne else placed.y)

    def _flight(self) -> tuple[int, list[ScreenInfo]] | None:
        screens = [screen_info(s) for s in self.app.screens()]
        win: QWidget = self.window
        x, y = self._settled
        return flight_view(x, y, win.width(), win.height(), FEET_BELOW, screens)

    def floor_y(self) -> int | None:
        """Window y that puts the feet on the ground below him, None without a
        screen. A higher floor on another screen is not his floor until he is
        above it."""
        view = self._flight()
        return None if view is None else view[0]

    def terrain(self) -> Terrain | None:
        """Floor and walls wherever he is, for the physics to look up as he
        crosses screens; a snapshot of the screens, None without any."""
        screens = [screen_info(s) for s in self.app.screens()]
        win: QWidget = self.window
        w, h = win.width(), win.height()
        if not screens:
            return None

        def at(x: float, y: float) -> Bounds:
            view = flight_view(rounded(x), rounded(y), w, h, FEET_BELOW, screens)
            assert view is not None
            span = air_range(w, view[1])
            assert span is not None
            return Bounds(span[0], span[1], view[0])

        return at

    def skip_gaps(self, x: int, y: int, direction: float) -> int:
        """``x`` moved out of a gap between screens, onward in ``direction``."""
        win: QWidget = self.window
        view = flight_view(
            x,
            y,
            win.width(),
            win.height(),
            FEET_BELOW,
            [screen_info(s) for s in self.app.screens()],
        )
        return x if view is None else skip_gap(x, direction, win.width(), view[1])

    def clamp_drag(self, x: int, y: int) -> tuple[int, int]:
        """``x, y`` pulled into the work area of the nearest screen, so a drag
        (or a screen change mid-drag) never leaves him off-screen."""
        screens = [screen_info(s) for s in self.app.screens()]
        win: QWidget = self.window
        return keep_reachable(x, y, win.width(), win.height(), FEET_BELOW, screens)

    def air_range(self) -> tuple[int, int] | None:
        """Walls of a flight: the x span of the screens he may enter at his
        height. Screens with a higher floor are walls until he is above them."""
        view = self._flight()
        win: QWidget = self.window
        return None if view is None else air_range(win.width(), view[1])

    def drag_range(self) -> tuple[int, int] | None:
        """Walls while dragged: the x span of all screens together."""
        screens = [screen_info(s) for s in self.app.screens()]
        win: QWidget = self.window
        return air_range(win.width(), screens)

    def walk_range(self) -> tuple[int, int] | None:
        """Lowest and highest window x on the current screen, None without one."""
        screens = [screen_info(s) for s in self.app.screens()]
        win: QWidget = self.window
        x, y = self._settled
        return walk_range(x, y, win.width(), win.height(), screens)
