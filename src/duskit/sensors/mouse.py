"""Physical state of the primary mouse button, for noticing a lost release.

Reads only that one button (never keys or the cursor position). Qt's own button
state is the last event it saw, which a lock screen or UAC prompt can leave stale.
"""

import ctypes
from typing import Any

SM_SWAPBUTTON = 23
VK_LBUTTON = 0x01
VK_RBUTTON = 0x02


def primary_button_down(api: Any = None) -> bool:
    """True while the primary button (left, or right if the buttons are swapped)
    is physically held. ``api`` needs ``GetSystemMetrics`` and ``GetAsyncKeyState``."""
    user32 = api if api is not None else ctypes.windll.user32  # type: ignore[attr-defined,unused-ignore]
    swapped = bool(user32.GetSystemMetrics(SM_SWAPBUTTON))
    key = VK_RBUTTON if swapped else VK_LBUTTON
    return bool(user32.GetAsyncKeyState(key) & 0x8000)
