"""
Tray UI for TunnelSkip - a system-tray icon, a flyout panel on left click and
a right-click menu. No always-on window.

Icon color = state at a glance:
  green = running        gray = stopped (no error)        red = error
"""

from __future__ import annotations

import logging
import os
import sys
import threading
import webbrowser

import pystray
from PIL import Image

from .app import AppStatus, TunnelSkipApp
from .config import _log_path
from .dashboard import DashboardServer
from .popup import show_popup
from .resources import asset_path
from .theme import enable_dpi_awareness, load_font
from .win_clipboard import copy_text

log = logging.getLogger("tunnelskip.tray")

GITHUB_URL = "https://github.com/sajabootorabi-bit/tunnelskip"
ONEDEGREE_URL = "https://onedegree.ir"
APP_TITLE = "TunnelSkip"

_ICON_CACHE: dict[str, Image.Image] = {}


def _icon_image(state: str) -> Image.Image:
    """state: 'green' | 'gray' | 'red'"""
    if state not in _ICON_CACHE:
        _ICON_CACHE[state] = Image.open(asset_path(f"tray_{state}.png")).convert("RGBA")
    return _ICON_CACHE[state]


def _status_text(status: AppStatus) -> str:
    if status.running:
        return (
            f"{APP_TITLE} — فعال\n"
            f"از طریق: {status.bind_iface_name} ({status.bind_ip})\n"
            f"پورت: {status.port}  |  اتصال فعال: {status.stats.active_connections}"
        )
    if status.error:
        return f"{APP_TITLE} — خطا\n{status.error}"
    return f"{APP_TITLE} — خاموش"


def _icon_state(status: AppStatus) -> str:
    if status.running:
        return "green"
    if status.error:
        return "red"
    return "gray"


# ---- small Tk helpers (created on demand, no persistent window) ------------

def _ask_port(current: int) -> int | None:
    import tkinter as tk
    from tkinter import simpledialog

    root = tk.Tk()
    root.withdraw()
    try:
        value = simpledialog.askinteger(
            APP_TITLE, "شماره پورت (۱۰۲۴ تا ۶۵۵۳۵):",
            initialvalue=current, minvalue=1024, maxvalue=65535, parent=root,
        )
        return value
    finally:
        root.destroy()


def _show_message(title: str, message: str):
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()
    try:
        messagebox.showinfo(title, message, parent=root)
    finally:
        root.destroy()


# ---- tray app ----------------------------------------------------------

class TrayApp:
    def __init__(self, app: TunnelSkipApp):
        self.app = app
        self.dashboard = DashboardServer(app, github_url=GITHUB_URL)
        self.icon = pystray.Icon(
            "tunnelskip",
            icon=_icon_image("gray"),
            title=APP_TITLE,
            menu=self._build_menu(),
        )
        self._shown = (None, None)  # (icon state, tooltip) currently displayed
        self.app.on_status_change = self._on_status_change

    # ---- menu -----------------------------------------------------------

    def _build_menu(self) -> pystray.Menu:
        return pystray.Menu(
            # Hidden + default: this is what fires on a plain left-click on
            # Windows, opening the flyout panel instead of (or in addition
            # to) the right-click menu below.
            pystray.MenuItem("باز کردن پنل", self._open_popup, default=True, visible=False),
            pystray.MenuItem(lambda item: _status_text(self.app.status()), None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                lambda item: "خاموش کردن" if self.app.status().running else "روشن کردن",
                self._toggle,
            ),
            pystray.MenuItem("انتخاب کارت شبکه", pystray.Menu(self._interface_items)),
            pystray.MenuItem("تنظیم پورت...", self._set_port),
            pystray.MenuItem("کپی آدرس پروکسی", self._copy_address),
            pystray.MenuItem(
                "اجرا با روشن شدن ویندوز",
                self._toggle_autostart,
                checked=lambda item: self.app.settings.autostart,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("تنظیمات و راهنمای اتصال", self._open_dashboard),
            pystray.MenuItem("نمایش لاگ", self._view_log),
            pystray.MenuItem("صفحه‌ی گیت‌هاب", self._open_github),
            pystray.MenuItem("ساخته‌شده توسط یک درجه", self._open_onedegree),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("خروج", self._quit),
        )

    def _interface_items(self):
        current = self.app.settings.interface_name
        yield pystray.MenuItem(
            "خودکار (پیشنهادی)",
            lambda: self._select_interface(None),
            radio=True,
            checked=lambda item: current is None,
        )
        for iface in self.app.available_interfaces():
            name = iface["name"]
            yield pystray.MenuItem(
                f"{name}  ({iface['ip']})",
                lambda name=name: self._select_interface(name),
                radio=True,
                checked=lambda item, name=name: current == name,
            )

    # ---- actions ------------------------------------------------------

    def _open_popup(self):
        show_popup(self.app, self.dashboard)

    def _open_dashboard(self):
        url = self.dashboard.start()
        webbrowser.open(url)

    def _toggle(self):
        if self.app.status().running:
            self.app.stop()
        else:
            self.app.start()
        self._refresh()

    def _select_interface(self, name):
        self.app.set_interface(name)
        self._refresh()

    def _set_port(self):
        new_port = _ask_port(self.app.settings.port)
        if new_port:
            self.app.set_port(new_port)
        self._refresh()

    def _copy_address(self):
        addr = f"127.0.0.1:{self.app.settings.port}"
        ok = copy_text(addr)
        if not ok:
            _show_message(APP_TITLE, f"آدرس پروکسی:\n{addr}")

    def _toggle_autostart(self):
        self.app.set_autostart(not self.app.settings.autostart)
        self._refresh()

    def _view_log(self):
        path = _log_path()
        try:
            if sys.platform == "win32":
                os.startfile(path)
            else:
                webbrowser.open(f"file://{path}")
        except OSError:
            _show_message(APP_TITLE, f"فایل لاگ اینجاست:\n{path}")

    def _open_github(self):
        webbrowser.open(GITHUB_URL)

    def _open_onedegree(self):
        webbrowser.open(ONEDEGREE_URL)

    def _quit(self):
        self.app.stop()
        self.dashboard.stop()
        self.icon.stop()

    # ---- live status -----------------------------------------------------

    def _on_status_change(self, status: AppStatus):
        try:
            # Fires on every connection; pystray writes a temp .ico each time
            # the icon is assigned, so only touch what actually changed.
            state, title = _icon_state(status), _status_text(status)[:127]  # OS tooltip limit
            if state != self._shown[0]:
                self.icon.icon = _icon_image(state)
                self.icon.update_menu()
            if title != self._shown[1]:
                self.icon.title = title
            self._shown = (state, title)
        except Exception:
            log.exception("Failed to update tray icon from status change")

    def _refresh(self):
        try:
            self.icon.update_menu()
        except Exception:
            pass
        self._on_status_change(self.app.status())

    # ---- run ------------------------------------------------------------

    def run(self):
        def _setup(icon):
            icon.visible = True
            if self.app.settings.enabled_on_launch:
                self.app.start()
            self._refresh()

        self.icon.run(setup=_setup)


def run_tray(app: TunnelSkipApp):
    enable_dpi_awareness()
    load_font()
    TrayApp(app).run()
