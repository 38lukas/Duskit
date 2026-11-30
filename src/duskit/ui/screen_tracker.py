"""Keeps Duskit standing on the taskbar as screens, DPI and work areas change."""

import contextlib
from typing import Any

from PySide6.QtCore import QObject, QRect, QTimer
from PySide6.QtWidgets import QWidget

from duskit.core.geometry import (
    Placement,
    Rect,
    ScreenInfo,
    place_on_ground,
    walk_range,
)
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

    def floor_y(self) -> int | None:
        """Window y that puts the feet on the ground here, None without a screen."""
        placed = self._placement()
        return None if placed is None else placed.y

    def walk_range(self) -> tuple[int, int] | None:
        """Lowest and highest window x on the current screen, None without one."""
        screens = [screen_info(s) for s in self.app.screens()]
        win: QWidget = self.window
        x, y = self._settled
        return walk_range(x, y, win.width(), win.height(), screens)
