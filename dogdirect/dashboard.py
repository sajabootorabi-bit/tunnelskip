"""
Local-only web dashboard. A tiny stdlib http.server serving one HTML page
(dark, RTL, matches the tray popup's look) plus a JSON status endpoint that
the page polls - no extra dependency, no data ever leaves 127.0.0.1.
"""

from __future__ import annotations

import json
import logging
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

log = logging.getLogger("dogdirect.dashboard")

PAGE = """<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<title>Dog Direct - داشبورد</title>
<style>
  :root {
    --bg: #14111a; --card: #1f1a27; --card2: #251f30; --text: #f1edf7;
    --muted: #a99fc0; --accent: #ff6b4a; --green: #2fd06b; --red: #ff5470; --gray: #8b8494;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--bg); color: var(--text);
    font-family: "Segoe UI", Tahoma, sans-serif; padding: 32px;
  }
  .wrap { max-width: 720px; margin: 0 auto; }
  header { display: flex; align-items: center; gap: 14px; margin-bottom: 24px; }
  header img { width: 44px; height: 44px; border-radius: 12px; }
  header h1 { font-size: 20px; margin: 0; }
  header .sub { color: var(--muted); font-size: 13px; }
  .card {
    background: var(--card); border-radius: 16px; padding: 20px 22px;
    margin-bottom: 16px; border: 1px solid #2f2838;
  }
  .status-row { display: flex; align-items: center; justify-content: space-between; }
  .dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; margin-left: 8px; }
  .dot.on { background: var(--green); box-shadow: 0 0 8px var(--green); }
  .dot.off { background: var(--gray); }
  .dot.err { background: var(--red); box-shadow: 0 0 8px var(--red); }
  .status-text { font-size: 17px; font-weight: 600; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 16px; }
  .stat { background: var(--card2); border-radius: 12px; padding: 12px 14px; }
  .stat .label { color: var(--muted); font-size: 12px; margin-bottom: 4px; }
  .stat .value { font-size: 18px; font-weight: 600; }
  .err-box { color: var(--red); font-size: 13px; margin-top: 10px; }
  footer { color: var(--muted); font-size: 12px; text-align: center; margin-top: 28px; }
</style>
</head>
<body>
  <div class="wrap">
    <header>
      <img src="/icon" alt="">
      <div>
        <h1>Dog Direct</h1>
        <div class="sub">داشبورد وضعیت زنده</div>
      </div>
    </header>

    <div class="card">
      <div class="status-row">
        <span class="status-text" id="status-text">در حال بارگذاری...</span>
        <span><span class="dot" id="dot"></span></span>
      </div>
      <div class="grid">
        <div class="stat"><div class="label">اینترفیس</div><div class="value" id="iface">—</div></div>
        <div class="stat"><div class="label">پورت</div><div class="value" id="port">—</div></div>
        <div class="stat"><div class="label">اتصال فعال</div><div class="value" id="active">—</div></div>
        <div class="stat"><div class="label">کل اتصال‌ها</div><div class="value" id="total">—</div></div>
      </div>
      <div class="err-box" id="err" style="display:none"></div>
    </div>

    <footer>به‌روزرسانی هر ۱ ثانیه · فقط روی 127.0.0.1 · ساخته‌شده توسط <a href="https://onedegree.ir" target="_blank" style="color:var(--accent)">یک درجه</a></footer>
  </div>

<script>
async function tick() {
  try {
    const r = await fetch('/api/status');
    const s = await r.json();
    document.getElementById('dot').className = 'dot ' + (s.running ? 'on' : (s.error ? 'err' : 'off'));
    document.getElementById('status-text').textContent = s.running ? 'فعال' : (s.error ? 'خطا' : 'خاموش');
    document.getElementById('iface').textContent = s.bind_iface_name || '—';
    document.getElementById('port').textContent = s.port;
    document.getElementById('active').textContent = s.active_connections;
    document.getElementById('total').textContent = s.total_connections;
    const errBox = document.getElementById('err');
    if (s.error) { errBox.style.display = 'block'; errBox.textContent = s.error; }
    else { errBox.style.display = 'none'; }
  } catch (e) { /* server closing, ignore */ }
}
tick();
setInterval(tick, 1000);
</script>
</body>
</html>
"""


class DashboardServer:
    def __init__(self, app, icon_path: Optional[str] = None):
        self._app = app
        self._icon_path = icon_path
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._port: Optional[int] = None

    @property
    def url(self) -> Optional[str]:
        return f"http://127.0.0.1:{self._port}/" if self._port else None

    def is_running(self) -> bool:
        return self._httpd is not None

    def start(self) -> str:
        if self._httpd:
            return self.url

        app = self._app
        icon_path = self._icon_path

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass  # keep the app log clean

            def do_GET(self):
                if self.path.startswith("/api/status"):
                    s = app.status()
                    payload = json.dumps({
                        "running": s.running,
                        "bind_ip": s.bind_ip,
                        "bind_iface_name": s.bind_iface_name,
                        "port": s.port,
                        "error": s.error,
                        "active_connections": s.stats.active_connections,
                        "total_connections": s.stats.total_connections,
                        "failed_connections": s.stats.failed_connections,
                    }).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                elif self.path.startswith("/icon"):
                    try:
                        data = open(icon_path, "rb").read()
                        self.send_response(200)
                        self.send_header("Content-Type", "image/png")
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                    except OSError:
                        self.send_response(404)
                        self.end_headers()
                else:
                    body = PAGE.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

        # Bind to an ephemeral local-only port - no need to remember it or
        # let the user configure it, this is not the proxy port.
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._httpd = httpd
        self._port = httpd.server_address[1]
        self._thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        self._thread.start()
        log.info(f"Dashboard serving on {self.url}")
        return self.url

    def stop(self):
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
            self._port = None
