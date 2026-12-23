#!/usr/bin/env python3
"""
TunnelSkip entry point.

  python run.py            -> headless test/CLI mode (prints status, useful
                               for verifying the core works on a given machine
                               before any UI is wired up)
  python run.py --tray      -> tray UI (once tunnelskip/tray_app.py exists)
  python run.py --port N    -> override the configured port for this run
  python run.py --iface X   -> override the configured interface name for this run

This file is also the target PyInstaller builds against (see build_scripts/).
"""

from __future__ import annotations

import argparse
import signal
import sys
import time


def _safe_print(*args, **kwargs):
    """print() but silent if there's no console to write to (e.g. a
    --windowed PyInstaller exe launched by double-click has sys.stdout=None)."""
    try:
        if sys.stdout is None:
            return
        print(*args, **kwargs)
    except Exception:
        pass

# Windows consoles often default to a legacy codepage (cp1252/cp1256) that
# can't encode Persian text, crashing any print() with non-ASCII chars.
# Force UTF-8 for stdout/stderr regardless of the host's console codepage.
if sys.platform == "win32":
    for _stream_name in ("stdout", "stderr"):
        _stream = getattr(sys, _stream_name)
        if _stream is not None and hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

from tunnelskip.app import TunnelSkipApp
from tunnelskip.logging_setup import setup_logging
from tunnelskip.single_instance import acquire


def print_status(status):
    if status.running:
        _safe_print(
            f"[OK] فعال — از طریق {status.bind_iface_name} ({status.bind_ip}) روی پورت {status.port}   "
            f"| اتصال فعال: {status.stats.active_connections}  کل: {status.stats.total_connections}  خطا: {status.stats.failed_connections}"
        )
    else:
        _safe_print(f"[STOPPED] خاموش" + (f" — خطا: {status.error}" if status.error else ""))


def run_headless(app: TunnelSkipApp):
    _safe_print("TunnelSkip - حالت تست بدون رابط کاربری")
    _safe_print("اینترفیس‌های شبکه‌ی موجود:")
    for i in app.available_interfaces():
        _safe_print(f"  - {i['name']}: {i['ip']}")
    _safe_print()

    status = app.start()
    print_status(status)
    if not status.running:
        sys.exit(1)

    _safe_print("\nCtrl+C برای خروج")

    def handle_sigint(sig, frame):
        _safe_print("\nدر حال متوقف کردن...")
        app.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_sigint)

    last_active = -1
    try:
        while True:
            time.sleep(2)
            s = app.status()
            if s.stats.active_connections != last_active:
                print_status(s)
                last_active = s.stats.active_connections
    except KeyboardInterrupt:
        app.stop()


def main():
    # A double-clicked --windowed exe has no console (sys.stdout is None),
    # so headless mode (which only prints) would silently do nothing. Default
    # to the tray UI whenever there's no console to talk to; --headless can
    # force the old CLI behavior for anyone running the exe from a terminal.
    frozen_no_console = getattr(sys, "frozen", False) and sys.stdout is None

    parser = argparse.ArgumentParser(description="TunnelSkip - split-tunnel local proxy")
    parser.add_argument("--tray", action="store_true", help="Run with the tray UI")
    parser.add_argument("--headless", action="store_true", help="Force CLI/headless mode even when frozen")
    parser.add_argument("--port", type=int, default=None, help="Override configured port")
    parser.add_argument("--iface", type=str, default=None, help="Override configured interface name")
    parser.add_argument("--console", action="store_true", help="Also log to console (headless mode always does)")
    args = parser.parse_args()

    use_tray = args.tray or (frozen_no_console and not args.headless)

    if not acquire():
        _safe_print("TunnelSkip از قبل در حال اجراست (already running).")
        sys.exit(1)

    setup_logging(console=args.console or not use_tray)

    app = TunnelSkipApp()
    if args.port:
        app.settings.port = args.port
    if args.iface:
        app.settings.interface_name = args.iface

    if use_tray:
        try:
            from tunnelskip.tray_app import run_tray
        except ImportError:
            _safe_print("UI هنوز ساخته نشده - tunnelskip/tray_app.py رو اضافه کن.")
            _safe_print("فعلاً در حالت headless اجرا می‌کنم تا هسته رو تست کنی:\n")
            run_headless(app)
            return
        run_tray(app)
    else:
        run_headless(app)


if __name__ == "__main__":
    main()
