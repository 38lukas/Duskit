"""Duskit's window: frameless, click-through beside the body, never focused."""

import math

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QBitmap,
    QContextMenuEvent,
    QHideEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QRegion,
    QShowEvent,
    QTransform,
)
from PySide6.QtWidgets import QMenu, QWidget

from duskit.core.animation import (
    BREATH_AMPLITUDE,
    WALK_TILT,
    Pose,
    breath_scale,
    deform,
)
from duskit.core.throwing import past_threshold
from duskit.ui.creature_art import (
    CANVAS,
    EYE_Y,
    OUTLINE_WIDTH,
    SILHOUETTE,
    SILHOUETTE_MIRRORED,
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
# Foot offset from the body centre, relative to body width (with margin).
FOOT_SPAN = 0.15
# Squash (+) and stretch (-) steps sampled for the mask, upright only.
MASK_DEFORMS = tuple(i / 6 for i in range(-6, 7))
MASK_TILTS = (-WALK_TILT, -WALK_TILT / 2, 0.0, WALK_TILT / 2, WALK_TILT)

WINDOW_FLAGS = (
    Qt.WindowType.Tool
    | Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.WindowDoesNotAcceptFocus
)


class CreatureWindow(QWidget):
    """Topmost tool window that paints Duskit and lets other clicks through."""

    quit_requested = Signal()
    clicked = Signal()  # press and release without passing the drag threshold
    drag_started = Signal(int, int)  # pointer offset inside the window
    drag_moved = Signal(int, int)  # global pointer position
    drag_released = Signal(int, int)
    drag_cancelled = Signal()  # grab lost: no release will come

    def __init__(self, size: int = CREATURE_SIZE) -> None:
        super().__init__(None, WINDOW_FLAGS)
        self._press: QPoint | None = None
        self._grab = QPoint()
        self.dragging = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(size, size)
        self.pose = Pose()
        self._masks = {f: self.hit_region(f) for f in (-1, 1)}
        self.setMask(self._masks[self.pose.facing])

    def cancel_drag(self) -> None:
        """Forget a press or drag whose release never arrived (lost grab)."""
        if self._press is None:
            return
        dragging = self.dragging
        self._press, self.dragging = None, False
        if dragging:
            self.drag_cancelled.emit()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.globalPosition().toPoint()
            # Where he was grabbed, taken now: he may walk or fall until the drag
            # starts, and the pointer must stay on the same spot of his body.
            self._grab = self._press - self.pos()
            self.dragging = False

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._press is None:
            return
        if not event.buttons() & Qt.MouseButton.LeftButton:
            self.cancel_drag()  # the release was lost
            return
        pos = event.globalPosition().toPoint()
        if not self.dragging:
            d = pos - self._press
            if not past_threshold(d.x(), d.y()):
                return
            self.dragging = True
            self.drag_started.emit(self._grab.x(), self._grab.y())
        self.drag_moved.emit(pos.x(), pos.y())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._press is None:
            return
        dragging = self.dragging
        self._press, self.dragging = None, False
        pos = event.globalPosition().toPoint()
        if dragging:
            self.drag_released.emit(pos.x(), pos.y())
        else:
            self.clicked.emit()

    def hideEvent(self, event: QHideEvent) -> None:
        self.cancel_drag()
        super().hideEvent(event)

    def event(self, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.UngrabMouse, QEvent.Type.WindowDeactivate):
            self.cancel_drag()
        if event.type() == QEvent.Type.DevicePixelRatioChange:
            # Clear first: Qt may skip setting an equal mask again.
            self.clearMask()
            self._masks = {f: self.hit_region(f) for f in (-1, 1)}
            self.setMask(self._masks[self.pose.facing])
        return super().event(event)

    def set_pose(self, pose: Pose) -> None:
        if pose != self.pose:
            turned = pose.facing != self.pose.facing
            self.pose = pose
            if turned:
                self.setMask(self._masks[1 if pose.facing > 0 else -1])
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
        if pose is None:
            pose = self.pose
        transform = QTransform()
        if pose.tilt:
            # The lower foot stays on the ground, the other one lifts.
            lift = body.width() * FOOT_SPAN * abs(math.sin(math.radians(pose.tilt)))
            transform.translate(0, -lift)
            transform.translate(body.center().x(), body.bottom())
            transform.rotate(pose.tilt)
            transform.translate(-body.center().x(), -body.bottom())
        transform.translate(body.x(), body.y())
        return transform.scale(body.width() / CANVAS, body.height() / CANVAS)

    def eyes_center(self) -> QPointF:
        """Midpoint between the eyes at rest, in widget coordinates."""
        return self.art_transform(Pose()).map(QPointF(CANVAS / 2, EYE_Y))

    def hit_region(self, facing: int = -1) -> QRegion:
        """Region that receives input while facing ``facing``: every breathing
        shape, walk tilt, squash and stretch, plus a thin rim."""
        bitmap = QBitmap(self.size())
        bitmap.fill(Qt.GlobalColor.color0)
        painter = QPainter(bitmap)
        scale = max(1.0, self.width() / CANVAS)
        rim = OUTLINE_WIDTH * scale + MASK_MARGIN * 2
        painter.setPen(QPen(Qt.GlobalColor.color1, rim))
        painter.setBrush(Qt.GlobalColor.color1)
        silhouette = SILHOUETTE_MIRRORED if facing > 0 else SILHOUETTE
        for i in range(MASK_SAMPLES):
            sx, sy = breath_scale(i / MASK_SAMPLES, period=1.0)
            for tilt in MASK_TILTS:
                transform = self.art_transform(Pose(scale_x=sx, scale_y=sy, tilt=tilt))
                for part in silhouette:
                    painter.drawPath(transform.map(part))
        for q in MASK_DEFORMS:
            sx, sy = deform(q)
            transform = self.art_transform(Pose(scale_x=sx, scale_y=sy))
            for part in silhouette:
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
