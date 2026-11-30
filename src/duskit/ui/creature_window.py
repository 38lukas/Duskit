"""Duskit's window: frameless, click-through beside the body, never focused."""

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QBitmap,
    QContextMenuEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QRegion,
    QShowEvent,
    QTransform,
)
from PySide6.QtWidgets import QMenu, QWidget

from duskit.core.animation import BREATH_AMPLITUDE, Pose, breath_scale
from duskit.ui.creature_art import (
    CANVAS,
    EYE_Y,
    OUTLINE_WIDTH,
    SILHOUETTE,
    paint_creature,
)
from duskit.ui.win32_style import make_no_activate

CREATURE_SIZE = 112
# Antialiased edge pixels sit up to ~1 px outside the path; keep them in the mask.
MASK_MARGIN = 2.0
# Breathing phases sampled for the static mask, which covers every body shape.
MASK_SAMPLES = 16
# Window rows below the lowest painted row. body_rect keeps MASK_MARGIN + 1 px
# under the body, and the feet outline (canvas y 99 + 1) ends at the canvas edge,
# so painted rows end exactly 3 logical px above the window bottom in every pose.
FEET_BELOW = 3

WINDOW_FLAGS = (
    Qt.WindowType.Tool
    | Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.WindowDoesNotAcceptFocus
)


class CreatureWindow(QWidget):
    """Topmost tool window that paints Duskit and lets other clicks through."""

    quit_requested = Signal()

    def __init__(self, size: int = CREATURE_SIZE) -> None:
        super().__init__(None, WINDOW_FLAGS)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(size, size)
        self.pose = Pose()
        self.setMask(self.hit_region())

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.DevicePixelRatioChange:
            # Clear first: Qt may skip setting an equal mask again.
            self.clearMask()
            self.setMask(self.hit_region())
        return super().event(event)

    def set_pose(self, pose: Pose) -> None:
        if pose != self.pose:
            self.pose = pose
            self.update()

    def body_rect(self, pose: Pose | None = None) -> QRectF:
        """Body for ``pose``, scaled around the bottom centre so the base stays
        put. At rest it is shrunk so the largest breath still fits the window."""
        if pose is None:
            pose = self.pose
        inset = MASK_MARGIN + 1.0
        full = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
        rest = 1.0 + BREATH_AMPLITUDE
        w = full.width() / rest * pose.scale_x
        h = full.height() / rest * pose.scale_y
        return QRectF(full.center().x() - w / 2, full.bottom() - h, w, h)

    def art_transform(self, pose: Pose | None = None) -> QTransform:
        """Maps the art canvas onto the body rectangle for ``pose``."""
        body = self.body_rect(pose)
        transform = QTransform.fromTranslate(body.x(), body.y())
        return transform.scale(body.width() / CANVAS, body.height() / CANVAS)

    def eyes_center(self) -> QPointF:
        """Midpoint between the eyes at rest, in widget coordinates."""
        return self.art_transform(Pose()).map(QPointF(CANVAS / 2, EYE_Y))

    def hit_region(self) -> QRegion:
        """Region that receives input: every breathing shape plus a thin rim."""
        bitmap = QBitmap(self.size())
        bitmap.fill(Qt.GlobalColor.color0)
        painter = QPainter(bitmap)
        scale = max(1.0, self.width() / CANVAS)
        rim = OUTLINE_WIDTH * scale + MASK_MARGIN * 2
        painter.setPen(QPen(Qt.GlobalColor.color1, rim))
        painter.setBrush(Qt.GlobalColor.color1)
        for i in range(MASK_SAMPLES):
            sx, sy = breath_scale(i / MASK_SAMPLES, period=1.0)
            transform = self.art_transform(Pose(scale_x=sx, scale_y=sy))
            for part in SILHOUETTE:
                painter.drawPath(transform.map(part))
        painter.end()
        # Nothing below the feet: that strip may overlap the taskbar.
        above_ground = QRegion(0, 0, self.width(), self.height() - FEET_BELOW)
        return QRegion(bitmap).intersected(above_ground)

    def build_menu(self) -> QMenu:
        menu = QMenu(self)
        quit_action = QAction("Quit", menu)
        quit_action.triggered.connect(self.quit_requested.emit)
        menu.addAction(quit_action)
        return menu

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        menu = self.build_menu()
        menu.exec(event.globalPos())
        menu.deleteLater()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        make_no_activate(int(self.winId()))

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setTransform(self.art_transform(), True)
        paint_creature(painter, self.pose)
        painter.end()
