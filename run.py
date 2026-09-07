#!/usr/bin/env python3
"""
Dog Direct entry point.

  python run.py            -> headless test/CLI mode (prints status, useful
                               for verifying the core works on a given machine
                               before any UI is wired up)
  python run.py --tray      -> tray UI (once dogdirect/tray_app.py exists)
  python run.py --port N    -> override the configured port for this run
  python run.py --iface X   -> override the configured interface name for this run

This file is also the target PyInstaller builds against (see build_scripts/).
"""

from __future__ import annotations

import argparse
import signal
import sys
import time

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

from dogdirect.app import DogDirectApp
from dogdirect.logging_setup import setup_logging
from dogdirect.single_instance import acquire


def print_status(status):
    if status.running:
        print(
            f"[OK] فعال — از طریق {status.bind_iface_name} ({status.bind_ip}) روی پورت {status.port}   "
            f"| اتصال فعال: {status.stats.active_connections}  کل: {status.stats.total_connections}  خطا: {status.stats.failed_connections}"
        )
    else:
        print(f"[STOPPED] خاموش" + (f" — خطا: {status.error}" if status.error else ""))


def run_headless(app: DogDirectApp):
    print("Dog Direct - حالت تست بدون رابط کاربری")
    print("اینترفیس‌های شبکه‌ی موجود:")
    for i in app.available_interfaces():
        print(f"  - {i['name']}: {i['ip']}")
    print()

    status = app.start()
    print_status(status)
    if not status.running:
        sys.exit(1)

    print("\nCtrl+C برای خروج")

    def handle_sigint(sig, frame):
        print("\nدر حال متوقف کردن...")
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
    parser = argparse.ArgumentParser(description="Dog Direct - split-tunnel local proxy")
    parser.add_argument("--tray", action="store_true", help="Run with the tray UI")
    parser.add_argument("--port", type=int, default=None, help="Override configured port")
    parser.add_argument("--iface", type=str, default=None, help="Override configured interface name")
    parser.add_argument("--console", action="store_true", help="Also log to console (headless mode always does)")
    args = parser.parse_args()

    if not acquire():
        print("Dog Direct از قبل در حال اجراست (already running).")
        sys.exit(1)

    setup_logging(console=args.console or not args.tray)

    app = DogDirectApp()
    if args.port:
        app.settings.port = args.port
    if args.iface:
        app.settings.interface_name = args.iface

    if args.tray:
        try:
            from dogdirect.tray_app import run_tray
        except ImportError:
            print("UI هنوز ساخته نشده - dogdirect/tray_app.py رو اضافه کن.")
            print("فعلاً در حالت headless اجرا می‌کنم تا هسته رو تست کنی:\n")
            run_headless(app)
            return
        run_tray(app)
    else:
        run_headless(app)


if __name__ == "__main__":
    main()
