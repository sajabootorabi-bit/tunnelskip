"""
Persistent settings for TunnelSkip.

Stored as JSON under the per-user AppData folder so it survives updates and
works without admin rights:
  Windows: %APPDATA%\\TunnelSkip\\config.json
  macOS/Linux (future): ~/.config/tunnelskip/config.json
"""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict, dataclass
from typing import Optional

log = logging.getLogger("tunnelskip.config")

APP_NAME = "TunnelSkip"
DEFAULT_PORT = 9096


def _config_dir() -> str:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, APP_NAME)
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        return os.path.join(base, "tunnelskip")


def _config_path() -> str:
    return os.path.join(_config_dir(), "config.json")


def _log_path() -> str:
    return os.path.join(_config_dir(), "tunnelskip.log")


@dataclass
class Settings:
    port: int = DEFAULT_PORT
    interface_name: Optional[str] = None  # None = auto-detect on each start
    autostart: bool = False
    enabled_on_launch: bool = True  # start the proxy immediately when app opens

    @staticmethod
    def load() -> "Settings":
        path = _config_path()
        if not os.path.exists(path):
            return Settings()
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            known = {k: v for k, v in data.items() if k in Settings.__dataclass_fields__}
            return Settings(**known)
        except (json.JSONDecodeError, OSError) as e:
            log.warning(f"Could not read config ({e}); using defaults")
            return Settings()

    def save(self):
        os.makedirs(_config_dir(), exist_ok=True)
        path = _config_path()
        tmp_path = path + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(asdict(self), f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, path)  # atomic on both Windows and POSIX
        except OSError as e:
            log.error(f"Could not save config: {e}")
