"""Frame timer: asks the core Animator for a Pose and hands it to the window."""

from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QObject, QPoint, QTimer
from PySide6.QtGui import QCursor

from duskit.core.animation import Animator
from duskit.core.behavior import Behavior, Mode
from duskit.core.physics import Terrain
from duskit.ui.creature_window import CreatureWindow

FRAME_MS = 33  # ~30 fps; plenty for idle motion, cheap on CPU


class FrameDriver(QObject):
    def __init__(
        self,
        window: CreatureWindow,
        animator: Animator,
        cursor_pos: Callable[[], QPoint] = QCursor.pos,
        interval_ms: int = FRAME_MS,
        behavior: Behavior | None = None,
        walk_range: Callable[[], tuple[int, int] | None] = lambda: None,
        move_to: Callable[[int, int], None] | None = None,
        position: Callable[[], tuple[int, int]] | None = None,
        floor: Callable[[], int | None] = lambda: None,
        set_airborne: Callable[[bool], None] = lambda _: None,
        air_range: Callable[[], tuple[int, int] | None] = lambda: None,
        drag_range: Callable[[], tuple[int, int] | None] = lambda: None,
        skip_gaps: Callable[[int, int, float], int] = lambda x, y, vx: x,
        terrain: Callable[[], Terrain | None] = lambda: None,
    ) -> None:
        super().__init__(window)
        self._window = window
        self._animator = animator
        self._cursor_pos = cursor_pos
        self._behavior = behavior
        self._walk_range = walk_range
        self._air_range = air_range
        self._drag_range = drag_range
        self._skip_gaps = skip_gaps
        self._terrain = terrain
        self._move_to = move_to or window.move
        # Where he stands by his own account, not what the OS did to the window.
        self._position = position or (lambda: (window.x(), window.y()))
        self._floor = floor
        self._set_airborne = set_airborne
        self.timer = QTimer(self)
        self.timer.setInterval(interval_ms)
        self.timer.timeout.connect(self.step)

    def start(self) -> None:
        self.timer.start()

    def _bounds(self, mode: Mode) -> tuple[int, int] | None:
        """Flights and drags may cross screens; walking stays on one (D9)."""
        if mode is Mode.FALL:
            return self._air_range() or self._walk_range()
        if mode is Mode.DRAGGED:
            return self._drag_range() or self._walk_range()
        return self._walk_range()

    def step(self) -> None:
        facing = -1
        phase: float | None = None
        squash = 0.0
        if self._behavior is not None:
            mode, vx = self._behavior.mode, self._behavior.vx
            bounds = self._bounds(mode)
            if bounds is not None:
                x, y = self._position()
                terrain = self._terrain() if mode is Mode.FALL else None
                motion = self._behavior.tick(x, *bounds, y, self._floor(), terrain)
                if mode is Mode.FALL:  # never end up in a gap between screens
                    nx = self._skip_gaps(motion.x, motion.y, vx)
                    motion = replace(motion, x=nx)
                if (motion.x, motion.y) != (x, y):
                    self._move_to(motion.x, motion.y)
                self._set_airborne(motion.mode in (Mode.FALL, Mode.DRAGGED))
                facing = motion.facing
                squash = motion.squash
                phase = motion.phase if motion.mode is Mode.WALK else None
        eyes = self._window.mapToGlobal(self._window.eyes_center().toPoint())
        delta = self._cursor_pos() - eyes
        self._window.set_pose(
            self._animator.tick(delta.x(), delta.y(), facing, phase, squash)
        )
