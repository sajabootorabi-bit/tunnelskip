"""
The flyout panel that opens next to the tray icon on a left click: status, one
main switch, the proxy address to copy, and a button to the full dashboard.

Drawn on a single Tk canvas. Rounded shapes are rendered with Pillow at 4x and
scaled down, because Tk's own canvas shapes are not antialiased.
"""

from __future__ import annotations

import logging
import threading
import tkinter as tk
import webbrowser

from PIL import Image, ImageDraw, ImageTk

from . import theme as t
from .resources import asset_path
from .win_clipboard import copy_text

log = logging.getLogger("tunnelskip.popup")

WIDTH = 340
PAD = 20
POLL_MS = 400

_popup_lock = threading.Lock()
_popup_open = False


class PopupPanel(tk.Toplevel):
    def __init__(self, app, dashboard, master):
        super().__init__(master)
        self.app = app
        self.dashboard = dashboard
        self.k = max(1.0, self.winfo_fpixels("1i") / 96)

        self._images: dict = {}
        self._drawn = None        # snapshot the canvas currently shows
        self._hover = None
        self._busy = False        # a start/stop is running in the background
        self._copied = False
        self._had_focus = False

        self.overrideredirect(True)
        self.configure(bg=t.BG)
        self.attributes("-topmost", True)
        self.canvas = tk.Canvas(self, bg=t.BG, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.bind("<Escape>", lambda e: self.destroy())

        self._refresh()
        self.update_idletasks()
        t.round_window_corners(self)

        # Close on click-away, but only once the panel has really held focus:
        # focus_force() can lose the race against the tray's own window, and
        # closing on that first miss would make the panel flash and vanish.
        self.focus_force()
        self.after(150, self._watch_focus)
        self.after(POLL_MS, self._poll)

    # ---- lifecycle ------------------------------------------------------

    def _watch_focus(self):
        try:
            focused = self.focus_displayof() is not None
        except (tk.TclError, KeyError):
            focused = False
        if focused:
            self._had_focus = True
        elif self._had_focus:
            self.destroy()
            return
        else:
            self.focus_force()
        self.after(250, self._watch_focus)

    def _poll(self):
        # Polling keeps every Tk call on this thread. The proxy thread must
        # never call into Tk: stop() waits for that thread, so the two would
        # deadlock.
        self._refresh()
        self.after(POLL_MS, self._poll)

    def _refresh(self, force=False):
        s = self.app.status()
        snapshot = (
            s.running, s.error, s.port, s.bind_iface_name, s.stats.active_connections,
            self.app.settings.autostart, self._busy, self._copied, self._hover,
        )
        if force or snapshot != self._drawn:
            self._drawn = snapshot
            self._draw(s)

    # ---- drawing helpers --------------------------------------------------

    def px(self, v) -> int:
        return round(v * self.k)

    def _rounded(self, w, h, r, fill, outline=None):
        key = (w, h, r, fill, outline)
        if key not in self._images:
            q = 4
            W, H = self.px(w), self.px(h)
            img = Image.new("RGBA", (W * q, H * q), (0, 0, 0, 0))
            ImageDraw.Draw(img).rounded_rectangle(
                (0, 0, W * q - 1, H * q - 1), radius=self.px(r) * q, fill=fill,
                outline=outline, width=self.px(1) * q if outline else 0,
            )
            self._images[key] = ImageTk.PhotoImage(img.resize((W, H), Image.LANCZOS), master=self)
        return self._images[key]

    def _box(self, x, y, w, h, r, fill, outline=None, tag=None):
        self.canvas.create_image(self.px(x), self.px(y), image=self._rounded(w, h, r, fill, outline),
                                 anchor="nw", tags=tag or ())

    def _text(self, x, y, text, size=13, color=t.TEXT, bold=False, anchor="e", tag=None, width=None, ltr=False):
        # Negative font size = pixels, so text scales exactly like the shapes.
        if not ltr:
            # Tk lays every string out left-to-right; the RLE/PDF pair keeps
            # Persian text with embedded Latin words in the right order.
            text = f"\u202b{text}\u202c"
        font = ("Segoe UI" if ltr else t.FONT, -self.px(size), "bold" if bold else "normal")
        kw = {"width": self.px(width), "justify": "right"} if width else {}
        return self.canvas.create_text(self.px(x), self.px(y), text=text, fill=color, font=font,
                                       anchor=anchor, tags=tag or (), **kw)

    def _clickable(self, tag, action):
        def enter(_e):
            self._hover = tag
            self.canvas.configure(cursor="hand2")

        def leave(_e):
            self._hover = None
            self.canvas.configure(cursor="")

        self.canvas.tag_bind(tag, "<Button-1>", lambda e: action())
        self.canvas.tag_bind(tag, "<Enter>", enter)
        self.canvas.tag_bind(tag, "<Leave>", leave)

    def _switch(self, x, y, on, tag, dim=False):
        self._box(x, y, 46, 26, 13, t.MUTED if dim else (t.GREEN if on else t.OFF), tag=tag)
        self._box(x + (23 if on else 3), y + 3, 20, 20, 10, "#FFFFFF", tag=tag)

    # ---- the panel --------------------------------------------------------

    def _draw(self, s):
        c = self.canvas
        c.delete("all")
        right, inner = WIDTH - PAD, WIDTH - 2 * PAD

        # header
        if "logo" not in self._images:
            size = self.px(40)
            logo = Image.open(asset_path("logo.png")).convert("RGBA").resize((size, size), Image.LANCZOS)
            self._images["logo"] = ImageTk.PhotoImage(logo, master=self)
        self._box(right - 42, 18, 42, 42, 10, t.BG, t.BORDER)
        c.create_image(self.px(right - 41), self.px(19), image=self._images["logo"], anchor="nw")
        self._text(right - 54, 30, "TunnelSkip", 16, bold=True, ltr=True)
        if self._busy:
            state, color = "یه لحظه…", t.MUTED
        elif s.running:
            state, color = "روشنه و کار می‌کنه", t.GREEN
        elif s.error:
            state, color = "روشن نشد", t.RED
        else:
            state, color = "خاموشه", t.MUTED
        self._text(right - 54, 50, state, 12, color)
        self._box(PAD - 6, 24, 30, 30, 8, t.SURFACE_HI if self._hover == "close" else t.BG, tag="close")
        self._text(PAD + 9, 38, "✕", 12, t.MUTED, anchor="center", tag="close", ltr=True)
        self._clickable("close", self.destroy)

        # main switch
        y = 78
        self._box(PAD, y, inner, 62, 12, t.SURFACE_HI if self._hover == "run" else t.SURFACE, t.BORDER, tag="run")
        self._text(right - 16, y + 22, "پروکسی", 14, bold=True, tag="run")
        via = f"خروجی از {s.bind_iface_name}" if s.running else "برای روشن کردن بزن"
        self._text(right - 16, y + 42, via, 11.5, t.MUTED, tag="run")
        self._switch(PAD + 16, y + 18, s.running, "run", dim=self._busy)
        self._clickable("run", self._toggle_run)
        y += 74

        # error, with the fix one click away
        if s.error and not s.running:
            item = self._text(right - 14, y + 12, s.error, 12, t.TEXT, anchor="ne", width=inner - 28)
            x0, y0, x1, y1 = c.bbox(item)
            h = round((y1 - y0) / self.k) + 24
            self._box(PAD, y, inner, h, 12, t.RED_BG, t.RED)
            c.tag_raise(item)
            y += h + 12

        # address + copy
        self._box(PAD, y, inner, 62, 12, t.SURFACE, t.BORDER)
        self._text(right - 16, y + 20, "آدرس برای برنامه‌ها (SOCKS5 و HTTP)", 11.5, t.MUTED)
        self._text(right - 16, y + 42, self._address(s), 15, bold=True, ltr=True)
        self._box(PAD + 12, y + 15, 64, 32, 8, t.GREEN if self._copied else (t.OFF if self._hover == "copy" else t.SURFACE_HI), tag="copy")
        self._text(PAD + 44, y + 31, "کپی شد" if self._copied else "کپی", 12, t.BG if self._copied else t.TEXT,
                   bold=True, anchor="center", tag="copy")
        self._clickable("copy", self._copy)
        y += 74

        # autostart
        self._text(right - 16, y + 16, "با روشن شدن ویندوز اجرا بشه", 13, tag="auto")
        self._switch(PAD + 16, y + 3, self.app.settings.autostart, "auto")
        self._clickable("auto", self._toggle_autostart)
        y += 46

        # dashboard
        self._box(PAD, y, inner, 42, 10, t.GREEN_HI if self._hover == "dash" else t.GREEN, tag="dash")
        self._text(WIDTH / 2, y + 21, "تنظیمات و راهنمای اتصال", 13, t.BG, bold=True, anchor="center", tag="dash")
        self._clickable("dash", self._open_dashboard)
        y += 42 + PAD

        self._place(y)

    def _place(self, height):
        w, h = self.px(WIDTH), self.px(height)
        x, y = self.winfo_screenwidth() - w - self.px(12), self.winfo_screenheight() - h - self.px(60)
        self.geometry(f"{w}x{h}+{x}+{y}")

    # ---- actions ----------------------------------------------------------

    def _address(self, s):
        return f"127.0.0.1:{s.port}"

    def _toggle_run(self):
        if self._busy:
            return
        self._busy = True
        action = self.app.stop if self.app.status().running else self.app.start

        def work():
            try:
                action()
            except Exception:
                log.exception("Toggling the proxy failed")
            finally:
                self._busy = False  # picked up by _poll

        threading.Thread(target=work, daemon=True).start()
        self._refresh()

    def _toggle_autostart(self):
        self.app.set_autostart(not self.app.settings.autostart)
        self._refresh()

    def _copy(self):
        self._copied = copy_text(self._address(self.app.status()))
        self._refresh()
        self.after(1500, self._copy_done)

    def _copy_done(self):
        self._copied = False
        self._refresh()

    def _open_dashboard(self):
        webbrowser.open(self.dashboard.start())
        self.destroy()


def show_popup(app, dashboard):
    """Open the panel in its own short-lived Tk interpreter on a dedicated
    thread, so it never shares an event loop with pystray. A no-op while one
    is already open."""
    global _popup_open
    with _popup_lock:
        if _popup_open:
            return
        _popup_open = True

    def _run():
        global _popup_open
        try:
            root = tk.Tk()
            root.withdraw()
            panel = PopupPanel(app, dashboard, root)
            panel.bind("<Destroy>", lambda e: root.quit() if e.widget is panel else None, add="+")
            root.mainloop()
            try:
                root.destroy()
            except tk.TclError:
                pass
        except Exception:
            log.exception("Panel crashed")
        finally:
            with _popup_lock:
                _popup_open = False

    threading.Thread(target=_run, daemon=True).start()
