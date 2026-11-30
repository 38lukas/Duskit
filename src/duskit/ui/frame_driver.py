"""Frame timer: asks the core Animator for a Pose and hands it to the window."""

from collections.abc import Callable

from PySide6.QtCore import QObject, QPoint, QTimer
from PySide6.QtGui import QCursor

from duskit.core.animation import Animator
from duskit.ui.creature_window import CreatureWindow

FRAME_MS = 33  # ~30 fps; plenty for idle motion, cheap on CPU


class FrameDriver(QObject):
    def __init__(
        self,
        window: CreatureWindow,
        animator: Animator,
        cursor_pos: Callable[[], QPoint] = QCursor.pos,
        interval_ms: int = FRAME_MS,
    ) -> None:
        super().__init__(window)
        self._window = window
        self._animator = animator
        self._cursor_pos = cursor_pos
        self.timer = QTimer(self)
        self.timer.setInterval(interval_ms)
        self.timer.timeout.connect(self.step)

    def start(self) -> None:
        self.timer.start()

    def step(self) -> None:
        eyes = self._window.mapToGlobal(self._window.eyes_center().toPoint())
        delta = self._cursor_pos() - eyes
        self._window.set_pose(self._animator.tick(delta.x(), delta.y()))
