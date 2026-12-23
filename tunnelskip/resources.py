"""Locate bundled assets whether running from source or as a PyInstaller onefile exe."""

from __future__ import annotations

import os
import sys


def assets_dir() -> str:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        # PyInstaller onefile: files added via --add-data land here at runtime
        return os.path.join(sys._MEIPASS, "assets")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def asset_path(name: str) -> str:
    return os.path.join(assets_dir(), name)
