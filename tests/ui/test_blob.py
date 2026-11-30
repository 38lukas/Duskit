import sys

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from duskit.app import build, start_position
from duskit.ui.blob import BLOB_SIZE, BODY_COLOR, BlobWindow
from duskit.ui.frame_driver import FrameDriver
from duskit.ui.win32_style import (
    WS_EX_NOACTIVATE,
    WS_EX_TOOLWINDOW,
    make_no_activate,
    no_activate_style,
)


@pytest.fixture
def blob(qtbot: QtBot) -> BlobWindow:
    window = BlobWindow()
    qtbot.addWidget(window)
    return window


def test_window_is_frameless_topmost_tool_without_focus(blob: BlobWindow) -> None:
    flags = blob.windowFlags()
    for flag in (
        Qt.WindowType.Tool,
        Qt.WindowType.FramelessWindowHint,
        Qt.WindowType.WindowStaysOnTopHint,
        Qt.WindowType.WindowDoesNotAcceptFocus,
    ):
        assert flags & flag == flag
    assert blob.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert blob.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert blob.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert blob.width() == blob.height() == BLOB_SIZE


def test_showing_does_not_steal_focus(qtbot: QtBot, blob: BlobWindow) -> None:
    blob.show()
    qtbot.waitExposed(blob)
    assert not blob.isActiveWindow()
    assert QApplication.activeWindow() is not blob


def test_mask_covers_body_but_not_corners(blob: BlobWindow) -> None:
    mask = blob.mask()
    centre = blob.rect().center()
    assert mask.contains(centre)
    assert mask.contains(QPoint(centre.x(), blob.height() - 6))
    for corner in (
        QPoint(0, 0),
        QPoint(blob.width() - 1, 0),
        QPoint(0, blob.height() - 1),
        QPoint(blob.width() - 1, blob.height() - 1),
    ):
        assert not mask.contains(corner)


def test_painted_pixels_stay_inside_mask(blob: BlobWindow) -> None:
    image = QImage(blob.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    mask = blob.mask()
    blob.clearMask()  # render unclipped, so the check is not tautological
    blob.render(image)
    painted = 0
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > 0:
                painted += 1
                assert mask.contains(QPoint(x, y)), (x, y)
    assert painted > 0
    assert image.pixelColor(blob.rect().center().x(), 20) == QColor(BODY_COLOR)


def test_context_menu_quit_emits_quit_requested(qtbot: QtBot, blob: BlobWindow) -> None:
    menu = blob.build_menu()
    actions = menu.actions()
    assert [a.text() for a in actions] == ["Quit"]
    with qtbot.waitSignal(blob.quit_requested, timeout=1000):
        actions[0].trigger()


def test_build_wires_quit_and_places_window_on_screen(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    quits: list[bool] = []
    monkeypatch.setattr(app, "quit", lambda: quits.append(True))
    window = build(app)
    qtbot.addWidget(window)
    window.build_menu().actions()[0].trigger()
    assert quits == [True]
    area = app.primaryScreen().availableGeometry()
    assert window.pos() == start_position(window, app)
    assert area.contains(window.geometry())
    driver = window.findChild(FrameDriver)
    assert driver is not None
    assert driver.timer.isActive()


def test_no_activate_style_adds_bits() -> None:
    style = no_activate_style(0x100)
    assert style & WS_EX_NOACTIVATE
    assert style & WS_EX_TOOLWINDOW
    assert style & 0x100


def test_make_no_activate_ignores_null_handle() -> None:
    assert make_no_activate(0) is False


@pytest.mark.skipif(sys.platform != "win32", reason="Win32 only")
def test_shown_window_has_no_activate_style(qtbot: QtBot, blob: BlobWindow) -> None:
    import ctypes

    blob.show()
    qtbot.waitExposed(blob)
    user32 = ctypes.WinDLL("user32")
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    ex_style = int(user32.GetWindowLongPtrW(int(blob.winId()), -20))
    assert ex_style & WS_EX_NOACTIVATE
    assert ex_style & WS_EX_TOOLWINDOW
