"""Duskit's body: a frameless, click-through, never-focused blob window."""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QBitmap,
    QBrush,
    QColor,
    QContextMenuEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QRegion,
    QShowEvent,
)
from PySide6.QtWidgets import QMenu, QWidget

from duskit.core.animation import BREATH_AMPLITUDE, Pose, breath_scale
from duskit.ui.win32_style import make_no_activate

BLOB_SIZE = 96
BODY_COLOR = QColor(92, 74, 140)
OUTLINE_COLOR = QColor(52, 40, 84)
EYE_COLOR = QColor(250, 246, 255)
PUPIL_COLOR = QColor(28, 22, 44)
# Antialiased edge pixels sit up to ~1 px outside the path; keep them in the mask.
MASK_MARGIN = 2.0
# Breathing phases sampled for the static mask, which covers every body shape.
MASK_SAMPLES = 16
EYE_XS = (0.36, 0.64)
EYE_Y = 0.48

WINDOW_FLAGS = (
    Qt.WindowType.Tool
    | Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.WindowDoesNotAcceptFocus
)


def blob_path(rect: QRectF) -> QPainterPath:
    """Soft dome with a slightly flattened base, fitted into ``rect``."""
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    path = QPainterPath()
    path.moveTo(x + w * 0.5, y)
    path.cubicTo(x + w * 0.88, y, x + w, y + h * 0.42, x + w, y + h * 0.7)
    path.cubicTo(x + w, y + h * 0.95, x + w * 0.8, y + h, x + w * 0.5, y + h)
    path.cubicTo(x + w * 0.2, y + h, x, y + h * 0.95, x, y + h * 0.7)
    path.cubicTo(x, y + h * 0.42, x + w * 0.12, y, x + w * 0.5, y)
    path.closeSubpath()
    return path


class BlobWindow(QWidget):
    """Topmost tool window that paints the blob and lets other clicks through."""

    quit_requested = Signal()

    def __init__(self, size: int = BLOB_SIZE) -> None:
        super().__init__(None, WINDOW_FLAGS)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(size, size)
        self.pose = Pose()
        self.setMask(self.hit_region())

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

    def body_path(self, pose: Pose | None = None) -> QPainterPath:
        return blob_path(self.body_rect(pose))

    def eyes_center(self) -> QPointF:
        """Midpoint between the eyes at rest, in widget coordinates."""
        body = self.body_rect(Pose())
        return QPointF(body.center().x(), body.y() + body.height() * EYE_Y)

    def hit_region(self) -> QRegion:
        """Region that receives input: every breathing shape plus a thin rim."""
        bitmap = QBitmap(self.size())
        bitmap.fill(Qt.GlobalColor.color0)
        painter = QPainter(bitmap)
        painter.setPen(QPen(Qt.GlobalColor.color1, 2.0 + MASK_MARGIN * 2))
        painter.setBrush(Qt.GlobalColor.color1)
        for i in range(MASK_SAMPLES):
            sx, sy = breath_scale(i / MASK_SAMPLES, period=1.0)
            painter.drawPath(self.body_path(Pose(scale_x=sx, scale_y=sy)))
        painter.end()
        return QRegion(bitmap)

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
        painter.setPen(QPen(OUTLINE_COLOR, 2.0))
        painter.setBrush(QBrush(BODY_COLOR))
        painter.drawPath(self.body_path())
        self._paint_eyes(painter)
        painter.end()

    def _paint_eyes(self, painter: QPainter) -> None:
        pose = self.pose
        body = self.body_rect()
        eye_r = body.width() * 0.11
        eye_ry = eye_r * 1.15 * pose.eye_open
        pupil_r = eye_r * 0.5
        reach = eye_r - pupil_r
        look = QPointF(pose.look_x * reach, pose.look_y * reach)
        eye_y = body.y() + body.height() * EYE_Y
        for fx in EYE_XS:
            centre = QPointF(body.x() + body.width() * fx, eye_y)
            if eye_ry < 1.0:  # shut: a closed lid line
                painter.setPen(QPen(PUPIL_COLOR, 1.5))
                painter.drawLine(centre - QPointF(eye_r, 0), centre + QPointF(eye_r, 0))
                continue
            eye = QPainterPath()
            eye.addEllipse(centre, eye_r, eye_ry)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(EYE_COLOR)
            painter.drawPath(eye)
            painter.save()
            painter.setClipPath(eye)
            painter.setBrush(PUPIL_COLOR)
            painter.drawEllipse(centre + look, pupil_r, pupil_r)
            painter.restore()
