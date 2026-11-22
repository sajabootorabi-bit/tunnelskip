"""
A small borderless "flyout" panel that opens near the tray icon on a left
click - the compact status+controls card, styled after the Windows-tray
flyout look (dark card, status pill, toggle rows, a primary Dashboard
button). This is deliberately plain Tkinter (already a dependency via the
port dialog) rather than pulling in a whole webview engine.
"""

from __future__ import annotations

import threading
import tkinter as tk
import webbrowser

from .resources import asset_path

BG = "#14111a"
CARD = "#1f1a27"
CARD2 = "#251f30"
TEXT = "#f1edf7"
MUTED = "#a99fc0"
ACCENT = "#ff6b4a"
GREEN = "#2fd06b"
RED = "#ff5470"
GRAY = "#8b8494"

_popup_lock = threading.Lock()
_popup_open = False


def _rounded_rect(canvas, x1, y1, x2, y2, r, **kwargs):
    points = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


class ToggleRow(tk.Frame):
    def __init__(self, parent, label, initial, on_change):
        super().__init__(parent, bg=CARD)
        self._on_change = on_change
        self._state = initial

        tk.Label(self, text=label, bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="e").pack(
            side="right", fill="x", expand=True, padx=(0, 10)
        )
        self.canvas = tk.Canvas(self, width=42, height=22, bg=CARD, highlightthickness=0)
        self.canvas.pack(side="left")
        self.canvas.bind("<Button-1>", self._toggle)
        self._draw()

    def _draw(self):
        self.canvas.delete("all")
        on = self._state
        track = GREEN if on else GRAY
        _rounded_rect(self.canvas, 2, 2, 40, 20, 9, fill=track, outline="")
        knob_x = 31 if on else 11
        self.canvas.create_oval(knob_x - 8, 3, knob_x + 8, 19, fill="#ffffff", outline="")

    def _toggle(self, _event=None):
        self._state = not self._state
        self._draw()
        self._on_change(self._state)

    def set_state(self, state: bool):
        self._state = state
        self._draw()


class PopupPanel(tk.Toplevel):
    def __init__(self, app, dashboard, master):
        super().__init__(master)
        self.app = app
        self.dashboard = dashboard

        self.overrideredirect(True)
        self.configure(bg=BG)
        self.attributes("-topmost", True)
        try:
            self.attributes("-alpha", 0.0)  # fade-in-ish; avoids a raw flash
        except tk.TclError:
            pass

        # Chain onto whatever status callback is already wired (the tray
        # icon's own live-update), rather than clobbering it - both need to
        # keep firing while this panel is open.
        self._prev_status_cb = self.app.on_status_change

        self._build()
        self._place_near_tray()
        self.after(10, lambda: self.attributes("-alpha", 1.0))

        # Close on click-away, but only after the panel has actually held
        # focus once: a raw <FocusOut> binding also fires for child widgets
        # and when focus_force() loses the race against the tray's own
        # window, which closed the panel the instant it appeared.
        self._had_focus = False
        self.bind("<Destroy>", self._on_destroy, add="+")
        self.focus_force()
        self.after(150, self._watch_focus)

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

    def _on_destroy(self, event):
        if event.widget is self:
            self.app.on_status_change = self._prev_status_cb

    # ---- layout ---------------------------------------------------------

    def _build(self):
        outer = tk.Frame(self, bg=BG, padx=1, pady=1)
        outer.pack(fill="both", expand=True)

        card = tk.Frame(outer, bg=CARD, padx=16, pady=14)
        card.pack(fill="both", expand=True)

        header = tk.Frame(card, bg=CARD)
        header.pack(fill="x")

        try:
            from PIL import Image, ImageTk
            img = Image.open(asset_path("dog_brand.png")).convert("RGBA").resize((32, 32))
            self._icon_img = ImageTk.PhotoImage(img)
            tk.Label(header, image=self._icon_img, bg=CARD).pack(side="right", padx=(0, 10))
        except Exception:
            pass

        title_box = tk.Frame(header, bg=CARD)
        title_box.pack(side="right", fill="x", expand=True)
        tk.Label(title_box, text="Dog Direct", bg=CARD, fg=TEXT, font=("Segoe UI", 12, "bold"), anchor="e").pack(fill="x")

        status = self.app.status()
        sub_text, sub_color = self._status_line(status)
        self._sub_label = tk.Label(title_box, text=sub_text, bg=CARD, fg=sub_color, font=("Segoe UI", 9), anchor="e")
        self._sub_label.pack(fill="x")

        close_btn = tk.Label(header, text="✕", bg=CARD, fg=MUTED, font=("Segoe UI", 10), cursor="hand2")
        close_btn.pack(side="left")
        close_btn.bind("<Button-1>", lambda e: self.destroy())

        tk.Frame(card, bg="#2f2838", height=1).pack(fill="x", pady=12)

        # stats mini-grid
        stats_box = tk.Frame(card, bg=CARD)
        stats_box.pack(fill="x", pady=(0, 10))
        iface_text = status.bind_iface_name or "—"
        self._stat_iface = self._stat_tile(stats_box, "اینترفیس", iface_text, 0)
        self._stat_port = self._stat_tile(stats_box, "پورت", str(status.port), 1)

        # toggle rows
        self.run_toggle = ToggleRow(card, "روشن", status.running, self._on_toggle_run)
        self.run_toggle.pack(fill="x", pady=4)

        self.autostart_toggle = ToggleRow(
            card, "اجرا در استارتاپ ویندوز", self.app.settings.autostart, self._on_toggle_autostart
        )
        self.autostart_toggle.pack(fill="x", pady=4)

        tk.Frame(card, bg="#2f2838", height=1).pack(fill="x", pady=12)

        dash_btn = tk.Label(
            card, text="داشبورد", bg=ACCENT, fg="#ffffff", font=("Segoe UI", 10, "bold"),
            pady=8, cursor="hand2",
        )
        dash_btn.pack(fill="x")
        dash_btn.bind("<Button-1>", lambda e: self._open_dashboard())

        self.app.on_status_change = self._dispatch_status_change

    def _stat_tile(self, parent, label, value, col):
        tile = tk.Frame(parent, bg=CARD2, padx=10, pady=8)
        tile.grid(row=0, column=col, sticky="ew", padx=4)
        parent.grid_columnconfigure(col, weight=1)
        tk.Label(tile, text=label, bg=CARD2, fg=MUTED, font=("Segoe UI", 8), anchor="e").pack(fill="x")
        val = tk.Label(tile, text=value, bg=CARD2, fg=TEXT, font=("Segoe UI", 11, "bold"), anchor="e")
        val.pack(fill="x")
        return val

    def _status_line(self, status):
        if status.running:
            return f"فعال — {status.stats.active_connections} اتصال", GREEN
        if status.error:
            return "خطا", RED
        return "خاموش", GRAY

    # ---- actions ----------------------------------------------------------

    def _on_toggle_run(self, want_on: bool):
        if want_on:
            self.app.start()
        else:
            self.app.stop()

    def _on_toggle_autostart(self, want_on: bool):
        self.app.set_autostart(want_on)

    def _open_dashboard(self):
        url = self.dashboard.start()
        webbrowser.open(url)

    def _dispatch_status_change(self, status):
        # This fires from the proxy's own thread; hop onto the Tk thread
        # before touching any widget, and still let the tray icon's own
        # callback (if any) run.
        if self._prev_status_cb:
            self._prev_status_cb(status)
        try:
            self.after(0, self._apply_status, status)
        except (tk.TclError, RuntimeError):
            pass  # window already gone

    def _apply_status(self, status):
        try:
            text, color = self._status_line(status)
            self._sub_label.configure(text=text, fg=color)
            self._stat_iface.configure(text=status.bind_iface_name or "—")
            self._stat_port.configure(text=str(status.port))
            self.run_toggle.set_state(status.running)
        except tk.TclError:
            pass  # window already destroyed

    # ---- positioning --------------------------------------------------

    def _place_near_tray(self):
        self.update_idletasks()
        w, h = 300, self.winfo_reqheight()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        margin = 12
        x = sw - w - margin
        y = sh - h - 56  # clear the taskbar
        self.geometry(f"{w}x{h}+{x}+{y}")


def show_popup(app, dashboard):
    """Open the flyout panel. Runs in its own short-lived Tk interpreter on
    a dedicated thread, so it never has to share an event loop with
    pystray's own message loop. A second call while one is already open is
    a no-op (closing it happens by clicking outside or the X)."""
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
            panel.bind("<Destroy>", lambda e: root.quit() if e.widget is panel else None)
            root.mainloop()
            try:
                root.destroy()
            except tk.TclError:
                pass
        finally:
            with _popup_lock:
                _popup_open = False

    threading.Thread(target=_run, daemon=True).start()
