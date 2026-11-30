"""Helper: where Duskit's lowest solid pixel lands in a rendered window."""

import math

from PySide6.QtGui import QImage

from duskit.ui.creature_window import CreatureWindow

SOLID_ALPHA = 128


def painted_bottom(window: CreatureWindow, dpr: float = 1.0) -> float:
    """First empty row below the painting, in logical px.

    The mask is cleared first: render() offsets and clips by it. The window is
    throwaway in tests, so it is not restored.
    """
    window.clearMask()
    side = math.ceil(window.width() * dpr)
    image = QImage(side, side, QImage.Format.Format_ARGB32)
    image.setDevicePixelRatio(dpr)
    image.fill(0)
    window.render(image)
    for row in range(side - 1, -1, -1):
        if any(
            image.pixelColor(col, row).alpha() >= SOLID_ALPHA for col in range(side)
        ):
            return (row + 1) / dpr
    raise AssertionError("nothing painted")
