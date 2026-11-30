"""Duskit's look: an original dusk salamander with frilled fins and a glow tail.

Everything is drawn on a 100 x 100 canvas with the ground at y = 100; callers
scale the painter.
"""

from dataclasses import replace

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QTransform

from duskit.core.animation import Pose

CANVAS = 100.0
OUTLINE_WIDTH = 2.0

BODY_COLOR = QColor(112, 88, 158)
OUTLINE_COLOR = QColor(50, 36, 80)
BELLY_COLOR = QColor(246, 214, 196)
FIN_COLOR = QColor(226, 122, 140)
FIN_RIB_COLOR = QColor(168, 78, 116)
GLOW_COLOR = QColor(255, 196, 92)
GLOW_CORE_COLOR = QColor(255, 238, 184)
BLUSH_COLOR = QColor(226, 122, 140, 130)
EYE_COLOR = QColor(250, 246, 255)
PUPIL_COLOR = QColor(28, 22, 44)

EYE_XS = (34.5, 65.5)
EYE_Y = 43.0
EYE_RX = 9.5
EYE_RY = 11.0
PUPIL_R = 7.4
SHUT_BELOW = 1.0

_MIRROR = QTransform(-1, 0, 0, 1, CANVAS, 0)


def _ellipse(x: float, y: float, rx: float, ry: float) -> QPainterPath:
    path = QPainterPath()
    path.addEllipse(QPointF(x, y), rx, ry)
    return path


def _head() -> QPainterPath:
    path = QPainterPath(QPointF(50, 17))
    path.cubicTo(69, 17, 81, 27, 83, 44)
    path.cubicTo(85, 60, 69, 68, 50, 68)
    path.cubicTo(31, 68, 15, 60, 17, 44)
    path.cubicTo(19, 27, 31, 17, 50, 17)
    return path


def _body() -> QPainterPath:
    path = QPainterPath(QPointF(50, 58))
    path.cubicTo(66, 58, 73, 76, 72, 86)
    path.cubicTo(71, 95, 61, 97, 50, 97)
    path.cubicTo(39, 97, 29, 95, 28, 86)
    path.cubicTo(27, 76, 34, 58, 50, 58)
    return path


def _tail() -> QPainterPath:
    path = QPainterPath(QPointF(58, 94))
    path.cubicTo(80, 99, 98, 92, 95, 72)
    path.cubicTo(94, 66, 86, 66, 86, 72)
    path.cubicTo(87, 84, 76, 85, 62, 78)
    path.closeSubpath()
    return path


def _fin() -> QPainterPath:
    """Left frill: a fan with three scalloped lobes."""
    path = QPainterPath(QPointF(29, 24))
    path.quadTo(18, 8, 9, 11)
    path.quadTo(5, 18, 10, 23)
    path.quadTo(1, 22, 2, 31)
    path.quadTo(4, 37, 10, 37)
    path.quadTo(4, 42, 8, 48)
    path.quadTo(14, 52, 22, 50)
    path.closeSubpath()
    return path


HEAD = _head()
BODY = _body()
TAIL = _tail()
TAIL_GLOW = _ellipse(90.5, 69, 7, 7)
FINS = (_fin(), _MIRROR.map(_fin()))
FEET = (_ellipse(37, 95, 9.5, 4), _ellipse(63, 95, 9.5, 4))
ARMS = (_ellipse(32, 78, 5, 7.5), _ellipse(68, 78, 5, 7.5))
BELLY = _ellipse(50, 83, 13.5, 13)
MUZZLE = _ellipse(50, 64, 18, 11)
CHEEKS = (_ellipse(26, 57, 4.5, 2.8), _ellipse(74, 57, 4.5, 2.8))
FRECKLES = ((43.5, 24.5, 1.7), (50.0, 23.0, 2.2), (56.5, 24.5, 1.7))

# Every part that reaches the outer edge; the click mask is built from these.
SILHOUETTE = (TAIL, TAIL_GLOW, *FINS, BODY, *FEET, *ARMS, HEAD)
SILHOUETTE_MIRRORED = tuple(_MIRROR.map(p) for p in SILHOUETTE)


def paint_creature(painter: QPainter, pose: Pose) -> None:
    """Paint on the canvas; facing right mirrors the art (gaze stays on screen)."""
    painter.save()
    if pose.facing > 0:
        painter.setTransform(_MIRROR, True)
        pose = replace(pose, look_x=-pose.look_x)
    _paint_art(painter, pose)
    painter.restore()


def _paint_art(painter: QPainter, pose: Pose) -> None:
    outline = QPen(OUTLINE_COLOR, OUTLINE_WIDTH)
    outline.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

    def part(path: QPainterPath, color: QColor, outlined: bool = True) -> None:
        painter.setPen(outline if outlined else QPen(Qt.PenStyle.NoPen))
        painter.setBrush(color)
        painter.drawPath(path)

    part(TAIL, BODY_COLOR)
    part(TAIL_GLOW, GLOW_COLOR)
    part(_ellipse(89, 67, 2.8, 2.8), GLOW_CORE_COLOR, outlined=False)
    for fin in FINS:
        part(fin, FIN_COLOR)
    _paint_ribs(painter)
    part(BODY, BODY_COLOR)
    part(BELLY.intersected(BODY), BELLY_COLOR, outlined=False)
    for limb in (*FEET, *ARMS):
        part(limb, BODY_COLOR)
    part(HEAD, BODY_COLOR)
    part(MUZZLE.intersected(HEAD), BELLY_COLOR, outlined=False)
    part(HEAD, QColor(Qt.GlobalColor.transparent))
    for cheek in CHEEKS:
        part(cheek, BLUSH_COLOR, outlined=False)
    for x, y, r in FRECKLES:
        part(_ellipse(x, y, r, r), GLOW_COLOR, outlined=False)
    for x in EYE_XS:
        _paint_eye(painter, pose, x)
    _paint_mouth(painter)


def _line_pen(color: QColor, width: float) -> QPen:
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen


def _paint_ribs(painter: QPainter) -> None:
    painter.setPen(_line_pen(FIN_RIB_COLOR, 1.6))
    start = QPointF(24, 34)
    for tip in (QPointF(13, 16), QPointF(7, 30), QPointF(12, 44)):
        painter.drawLine(start, tip)
        painter.drawLine(_MIRROR.map(start), _MIRROR.map(tip))


def _paint_mouth(painter: QPainter) -> None:
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(_line_pen(OUTLINE_COLOR, 1.8))
    smirk = QPainterPath(QPointF(45, 58.5))
    smirk.cubicTo(47, 62, 53, 62, 56, 57.5)
    painter.drawPath(smirk)


def _paint_eye(painter: QPainter, pose: Pose, x: float) -> None:
    centre = QPointF(x, EYE_Y)
    ry = EYE_RY * pose.eye_open
    if ry < SHUT_BELOW:
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(_line_pen(OUTLINE_COLOR, 2.0))
        lid = QPainterPath(centre - QPointF(EYE_RX, 0))
        lid.quadTo(centre + QPointF(0, 7), centre + QPointF(EYE_RX, 0))
        painter.drawPath(lid)
        return
    eye = _ellipse(x, EYE_Y, EYE_RX, ry)
    look = QPointF(
        pose.look_x * (EYE_RX - PUPIL_R),
        pose.look_y * (EYE_RY - PUPIL_R),
    )
    painter.save()
    painter.setClipPath(eye, Qt.ClipOperation.IntersectClip)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(EYE_COLOR)
    painter.drawPath(eye)
    painter.setBrush(PUPIL_COLOR)
    painter.drawEllipse(centre + look, PUPIL_R, PUPIL_R)
    painter.setBrush(EYE_COLOR)
    painter.drawEllipse(centre + look + QPointF(-2.4, -2.8), 2.7, 2.7)
    painter.drawEllipse(centre + look + QPointF(2.6, 3.0), 1.3, 1.3)
    painter.restore()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(OUTLINE_COLOR, 1.4))
    painter.drawPath(eye)
