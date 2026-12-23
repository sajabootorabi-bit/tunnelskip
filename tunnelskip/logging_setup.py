"""Central logging setup - rotating file + optional console."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from .config import _log_path, _config_dir
import os


def setup_logging(console: bool = False, level: int = logging.INFO) -> str:
    """Configure the 'tunnelskip' logger tree. Returns the log file path."""
    os.makedirs(_config_dir(), exist_ok=True)
    log_path = _log_path()

    root = logging.getLogger("tunnelskip")
    root.setLevel(level)
    root.handlers.clear()

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    file_handler = RotatingFileHandler(log_path, maxBytes=5 * 1024 * 1024, backupCount=2, encoding="utf-8")
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)

    if console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(fmt)
        root.addHandler(console_handler)

    return log_path
