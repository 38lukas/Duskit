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

from duskit.ui.win32_style import make_no_activate

BLOB_SIZE = 96
BODY_COLOR = QColor(92, 74, 140)
OUTLINE_COLOR = QColor(52, 40, 84)
EYE_COLOR = QColor(250, 246, 255)
PUPIL_COLOR = QColor(28, 22, 44)
# Antialiased edge pixels sit up to ~1 px outside the path; keep them in the mask.
MASK_MARGIN = 2.0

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
        self.setMask(self.hit_region())

    def body_rect(self) -> QRectF:
        inset = MASK_MARGIN + 1.0
        return QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)

    def body_path(self) -> QPainterPath:
        return blob_path(self.body_rect())

    def hit_region(self) -> QRegion:
        """Region that receives input: the body plus a thin antialiasing rim."""
        bitmap = QBitmap(self.size())
        bitmap.fill(Qt.GlobalColor.color0)
        painter = QPainter(bitmap)
        painter.setPen(QPen(Qt.GlobalColor.color1, 2.0 + MASK_MARGIN * 2))
        painter.setBrush(Qt.GlobalColor.color1)
        painter.drawPath(self.body_path())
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
        body = self.body_rect()
        eye_r = body.width() * 0.11
        pupil_r = eye_r * 0.5
        eye_y = body.y() + body.height() * 0.48
        painter.setPen(Qt.PenStyle.NoPen)
        for fx in (0.36, 0.64):
            centre = QPointF(body.x() + body.width() * fx, eye_y)
            painter.setBrush(EYE_COLOR)
            painter.drawEllipse(centre, eye_r, eye_r * 1.15)
            painter.setBrush(PUPIL_COLOR)
            painter.drawEllipse(centre + QPointF(0, eye_r * 0.2), pupil_r, pupil_r)
