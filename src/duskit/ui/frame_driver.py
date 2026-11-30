"""Frame timer: asks the core Animator for a Pose and hands it to the window."""

from collections.abc import Callable

from PySide6.QtCore import QObject, QPoint, QTimer
from PySide6.QtGui import QCursor

from duskit.core.animation import Animator
from duskit.core.behavior import Behavior, Mode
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
    ) -> None:
        super().__init__(window)
        self._window = window
        self._animator = animator
        self._cursor_pos = cursor_pos
        self._behavior = behavior
        self._walk_range = walk_range
        self._move_to = move_to or window.move
        # Where he stands by his own account, not what the OS did to the window.
        self._position = position or (lambda: (window.x(), window.y()))
        self.timer = QTimer(self)
        self.timer.setInterval(interval_ms)
        self.timer.timeout.connect(self.step)

    def start(self) -> None:
        self.timer.start()

    def step(self) -> None:
        facing = -1
        phase: float | None = None
        if self._behavior is not None:
            bounds = self._walk_range()
            if bounds is not None:
                x, y = self._position()
                motion = self._behavior.tick(x, *bounds)
                if motion.x != x:
                    self._move_to(motion.x, y)
                facing = motion.facing
                phase = motion.phase if motion.mode is Mode.WALK else None
        eyes = self._window.mapToGlobal(self._window.eyes_center().toPoint())
        delta = self._cursor_pos() - eyes
        self._window.set_pose(self._animator.tick(delta.x(), delta.y(), facing, phase))
