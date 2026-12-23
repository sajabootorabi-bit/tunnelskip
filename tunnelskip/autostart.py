"""
Windows autostart via the per-user registry Run key (HKCU) - no admin rights
needed, no Startup-folder scripts, nothing that looks like a hidden launcher
chain to antivirus heuristics.

macOS/Linux: not implemented yet (roadmap item) - calls are safe no-ops there.
"""

from __future__ import annotations

import logging
import sys

log = logging.getLogger("tunnelskip.autostart")

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "TunnelSkip"


def _target_command() -> str:
    """The command line to register - the running exe itself when frozen
    (PyInstaller), or `pythonw.exe path\\to\\run.py` in dev."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --tray'
    else:
        import os
        pythonw = sys.executable.replace("python.exe", "pythonw.exe")
        entry = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "run.py")
        return f'"{pythonw}" "{entry}" --tray'


def is_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, RUN_VALUE_NAME)
            return True
    except FileNotFoundError:
        return False
    except OSError as e:
        log.warning(f"Could not read autostart registry key: {e}")
        return False


def enable():
    if sys.platform != "win32":
        log.info("Autostart not implemented on this platform yet")
        return
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, RUN_VALUE_NAME, 0, winreg.REG_SZ, _target_command())
        log.info("Autostart enabled")
    except OSError as e:
        log.error(f"Could not enable autostart: {e}")
        raise


def disable():
    if sys.platform != "win32":
        return
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, RUN_VALUE_NAME)
        log.info("Autostart disabled")
    except FileNotFoundError:
        pass
    except OSError as e:
        log.error(f"Could not disable autostart: {e}")
        raise
