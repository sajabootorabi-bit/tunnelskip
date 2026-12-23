"""
Local-only web dashboard: one HTML page (assets/dashboard.html), a JSON status
endpoint it polls, and a small action endpoint for the settings.

The server listens on 127.0.0.1 only, but any website open in the user's
browser can still send requests there. So: the Host header must be ours (blocks
DNS rebinding) and actions need a random per-run token that only our own page
contains (blocks cross-site requests).
"""

from __future__ import annotations

import json
import logging
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

from .resources import asset_path

log = logging.getLogger("tunnelskip.dashboard")

ASSETS = {
    "/asset/logo.svg": ("logo.svg", "image/svg+xml"),
    "/asset/fonts/Vazirmatn-Regular.ttf": ("fonts/Vazirmatn-Regular.ttf", "font/ttf"),
    "/asset/fonts/Vazirmatn-Bold.ttf": ("fonts/Vazirmatn-Bold.ttf", "font/ttf"),
}
MAX_BODY = 4096


class DashboardServer:
    def __init__(self, app, github_url: str = ""):
        self._app = app
        self._github_url = github_url
        self._token = secrets.token_urlsafe(24)
        self._lock = threading.Lock()
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._port: Optional[int] = None

    @property
    def url(self) -> Optional[str]:
        return f"http://127.0.0.1:{self._port}/" if self._port else None

    def is_running(self) -> bool:
        return self._httpd is not None

    # ---- data ---------------------------------------------------------

    def _status(self) -> dict:
        s = self._app.status()
        return {
            "running": s.running,
            "bind_ip": s.bind_ip,
            "bind_iface_name": s.bind_iface_name,
            "port": s.port,
            "error": s.error,
            "active_connections": s.stats.active_connections,
            "total_connections": s.stats.total_connections,
            "failed_connections": s.stats.failed_connections,
            "bytes_up": s.stats.bytes_up,
            "bytes_down": s.stats.bytes_down,
            "autostart": self._app.settings.autostart,
            "interface_name": self._app.settings.interface_name,
            "interfaces": self._app.available_interfaces(),
        }

    def _act(self, body: dict):
        """Apply one action; raises ValueError on anything malformed."""
        if not isinstance(body, dict) or len(body) != 1:
            raise ValueError("expected exactly one action")
        (name, value), = body.items()
        if name == "run" and isinstance(value, bool):
            self._app.start() if value else self._app.stop()
        elif name == "autostart" and isinstance(value, bool):
            self._app.set_autostart(value)
        elif name == "port" and type(value) is int and 1024 <= value <= 65535:
            self._app.set_port(value)
        elif name == "interface" and (
            value is None or value in [i["name"] for i in self._app.available_interfaces()]
        ):
            self._app.set_interface(value)
        else:
            raise ValueError(f"invalid action: {name}")

    # ---- server ---------------------------------------------------------

    def start(self) -> str:
        with self._lock:
            if self._httpd:
                return self.url
            # Ephemeral port: this is not the proxy port and nobody has to
            # remember it.
            self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
            self._httpd.daemon_threads = True
            self._port = self._httpd.server_address[1]
            threading.Thread(target=self._httpd.serve_forever, daemon=True).start()
            log.info(f"Dashboard serving on {self.url}")
            return self.url

    def stop(self):
        with self._lock:
            if self._httpd:
                self._httpd.shutdown()
                self._httpd.server_close()
                self._httpd = None
                self._port = None

    def _handler(self):
        dash = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass  # keep the app log clean

            def _send(self, code, body=b"", ctype="text/plain"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _send_status(self):
                self._send(200, json.dumps(dash._status()).encode("utf-8"), "application/json")

            def _host_ok(self):
                if self.headers.get("Host") == f"127.0.0.1:{dash._port}":
                    return True
                self._send(403)
                return False

            def do_GET(self):
                if not self._host_ok():
                    return
                if self.path == "/":
                    with open(asset_path("dashboard.html"), encoding="utf-8") as f:
                        page = f.read()
                    page = page.replace("__TOKEN__", dash._token).replace("__GITHUB__", dash._github_url)
                    self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")
                elif self.path == "/api/status":
                    self._send_status()
                elif self.path in ASSETS:
                    name, ctype = ASSETS[self.path]
                    with open(asset_path(name), "rb") as f:
                        self._send(200, f.read(), ctype)
                else:
                    self._send(404)

            def do_POST(self):
                if not self._host_ok():
                    return
                if self.path != "/api/action":
                    return self._send(404)
                if not secrets.compare_digest(self.headers.get("X-Token", ""), dash._token):
                    return self._send(403)
                try:
                    length = int(self.headers.get("Content-Length", 0))
                    if not 0 < length <= MAX_BODY:
                        raise ValueError("bad length")
                    dash._act(json.loads(self.rfile.read(length)))
                except ValueError as e:  # includes JSONDecodeError
                    return self._send(400, str(e).encode("utf-8"))
                self._send_status()

        return Handler
