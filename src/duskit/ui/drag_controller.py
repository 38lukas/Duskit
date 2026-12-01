"""Turns window drag signals into Behavior.grab() / drop() and moves via the tracker."""

from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer

from duskit.core.behavior import Behavior
from duskit.core.throwing import ThrowTracker
from duskit.ui.creature_window import CreatureWindow
from duskit.ui.screen_tracker import ScreenTracker

WATCHDOG_MS = 100  # how often a held drag checks that the button is really down


class DragController(QObject):
    def __init__(
        self,
        window: CreatureWindow,
        behavior: Behavior,
        tracker: ScreenTracker,
        throw: ThrowTracker,
        button_down: Callable[[], bool],
        watchdog_ms: int = WATCHDOG_MS,
    ) -> None:
        super().__init__(window)
        self._window = window
        self._behavior = behavior
        self._tracker = tracker
        self._throw = throw
        self._button_down = button_down
        self._grab = (0, 0)
        self._watchdog = QTimer(self)
        self._watchdog.setInterval(watchdog_ms)
        self._watchdog.timeout.connect(self._check_button)
        window.drag_started.connect(self._started)
        window.drag_moved.connect(self._moved)
        window.drag_released.connect(self._released)
        window.drag_cancelled.connect(self._cancelled)

    def _started(self, grab_x: int, grab_y: int) -> None:
        self._grab = (grab_x, grab_y)
        self._throw.reset()
        self._behavior.grab()
        self._tracker.set_airborne(True)  # refresh() must not snap him down
        self._watchdog.start()

    def _moved(self, x: int, y: int) -> None:
        self._throw.add(x, y)
        self._place(x - self._grab[0], y - self._grab[1])

    def _released(self, x: int, y: int) -> None:
        vx, vy = self._throw.release(x, y)
        self._let_go(vx, vy)

    def _cancelled(self) -> None:
        self._let_go(0.0, 0.0)

    def _check_button(self) -> None:
        if not self._button_down():
            self._window.cancel_drag()  # emits drag_cancelled while dragging

    def _place(self, x: int, y: int) -> None:
        self._tracker.move_to(*self._tracker.clamp_drag(x, y))

    def _let_go(self, vx: float, vy: float) -> None:
        self._watchdog.stop()
        self._throw.reset()
        self._place(*self._tracker.settled)  # screens may have changed mid-drag
        x, y = self._tracker.settled
        self._behavior.drop(x, y, vx, vy)
