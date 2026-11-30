"""Win32 extended window styles Qt has no flag for. No-op off Windows."""

import sys

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000


def no_activate_style(ex_style: int) -> int:
    """Extended style that never activates and stays off the taskbar/Alt+Tab."""
    return ex_style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW


def make_no_activate(hwnd: int) -> bool:
    """Add WS_EX_NOACTIVATE to ``hwnd``. Returns True if the style was applied."""
    if sys.platform != "win32" or not hwnd:
        return False
    import ctypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowLongPtrW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_ssize_t,
    ]
    current = int(user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE))
    wanted = no_activate_style(current)
    if wanted != current:
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, wanted)
    return True
