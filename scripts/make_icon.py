"""Render src/duskit/assets/duskit.ico from paint_creature (no external art).

Run: uv run python scripts/make_icon.py
Small sizes crop to the head so the face stays readable.
"""

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter

from duskit.core.animation import Pose
from duskit.ui.creature_art import paint_creature

SIZES = (16, 24, 32, 48, 64, 128, 256)
HEAD_MAX = 48  # sizes up to this show only the head
ASSETS = Path(__file__).resolve().parent.parent / "src" / "duskit" / "assets"
OUT = ASSETS / "duskit.ico"


def render_png(size: int) -> bytes:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if size <= HEAD_MAX:
        side, left, top = 84.0, 8.0, 2.0  # head, fins and a bit of shoulder
    else:
        side, left, top = 100.0, 0.0, 0.0
    scale = size / side
    painter.scale(scale, scale)
    painter.translate(-left, -top)
    paint_creature(painter, Pose())
    painter.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buf, "PNG")
    return bytes(buf.data())


def build_ico(sizes: tuple[int, ...] = SIZES) -> bytes:
    pngs = [render_png(s) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for s, png in zip(sizes, pngs, strict=True):
        dim = 0 if s >= 256 else s
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset)
        offset += len(png)
    return header + entries + b"".join(pngs)


def main() -> int:
    args = [*sys.argv[:1], "-platform", "offscreen"]
    _app = QGuiApplication.instance() or QGuiApplication(args)
    OUT.write_bytes(build_ico())
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
