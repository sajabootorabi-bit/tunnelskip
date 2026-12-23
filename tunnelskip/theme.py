"""Colours, bundled font and display-scaling helpers shared by the UI."""

from __future__ import annotations

import logging
import sys

from .resources import asset_path

log = logging.getLogger("tunnelskip.theme")

BG = "#0B1220"
SURFACE = "#141D2E"
SURFACE_HI = "#1D2940"
BORDER = "#24324B"
TEXT = "#F2F5FA"
MUTED = "#94A3BD"
GREEN = "#22C55E"
GREEN_HI = "#3BD873"
RED = "#F0475B"
RED_BG = "#33202E"
OFF = "#45536D"

FONT = "Segoe UI"  # replaced by load_font() when Vazirmatn registers


def enable_dpi_awareness():
    """Without this Windows bitmap-stretches the panel, which looks blurry on
    any display scaled above 100%. Must run before the first window exists."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def load_font():
    """Register the bundled Vazirmatn for this process only (nothing is
    installed on the user's system)."""
    global FONT
    if sys.platform != "win32":
        return
    import ctypes
    FR_PRIVATE = 0x10
    added = 0
    for name in ("Vazirmatn-Regular.ttf", "Vazirmatn-Bold.ttf"):
        added += ctypes.windll.gdi32.AddFontResourceExW(asset_path(f"fonts/{name}"), FR_PRIVATE, 0)
    if added:
        FONT = "Vazirmatn"
    else:
        log.warning("Bundled font could not be loaded; using %s", FONT)


def round_window_corners(window):
    """Windows 11 rounded corners + shadow for a borderless window; a no-op
    on Windows 10, where the window simply stays square."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        preference = ctypes.c_int(2)  # DWMWCP_ROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(preference), 4)
    except (AttributeError, OSError):
        pass
