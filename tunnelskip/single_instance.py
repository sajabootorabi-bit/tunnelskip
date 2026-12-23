"""
Prevent two copies of TunnelSkip running at once (double-click twice, or
autostart racing a manual launch). Uses a named OS mutex on Windows via
ctypes - no pywin32 dependency required.
"""

from __future__ import annotations

import logging
import sys

log = logging.getLogger("tunnelskip.single_instance")

_MUTEX_NAME = "Global\\TunnelSkip_SingleInstance_Mutex"
_handle = None


def acquire() -> bool:
    """Returns True if this is the only running instance (and holds the lock
    for the lifetime of the process); False if another instance already owns it."""
    global _handle
    if sys.platform != "win32":
        return True  # not implemented cross-platform yet; don't block startup

    import ctypes

    kernel32 = ctypes.windll.kernel32
    ERROR_ALREADY_EXISTS = 183

    _handle = kernel32.CreateMutexW(None, False, _MUTEX_NAME)
    last_error = kernel32.GetLastError()

    if not _handle:
        log.warning("Could not create single-instance mutex; continuing anyway")
        return True

    if last_error == ERROR_ALREADY_EXISTS:
        log.warning("Another instance of TunnelSkip is already running")
        return False

    return True
