import struct

from PySide6.QtGui import QIcon

from duskit.app import ICON_PATH

EXPECTED_SIZES = {16, 24, 32, 48, 64, 128, 256}


def test_icon_has_expected_sizes() -> None:
    data = ICON_PATH.read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", data)
    assert (reserved, kind) == (0, 1)
    sizes = set()
    for i in range(count):
        w, h = struct.unpack_from("<BB", data, 6 + 16 * i)
        assert w == h
        sizes.add(w or 256)
    assert sizes == EXPECTED_SIZES


def test_icon_loads_in_qt(qapp: object) -> None:
    assert not QIcon(str(ICON_PATH)).isNull()
