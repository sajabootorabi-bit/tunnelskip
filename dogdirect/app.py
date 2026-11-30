"""
Top-level app controller for Dog Direct - the single object a UI (tray, CLI,
or a future GUI) talks to. Owns config, the proxy engine, and interface
selection/fallback logic so the same robust behavior is guaranteed no matter
what's driving it.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Callable, Optional

from . import autostart
from .config import Settings
from .proxy_core import ProxyServer, ProxyStats, guess_primary_interface, list_interfaces

log = logging.getLogger("dogdirect.app")

IP_WATCH_INTERVAL = 5.0  # seconds between checks of the outbound adapter's IP


@dataclass
class AppStatus:
    running: bool
    bind_ip: Optional[str]
    bind_iface_name: Optional[str]
    port: int
    error: Optional[str]
    stats: ProxyStats


class DogDirectApp:
    def __init__(self, on_status_change: Optional[Callable[[AppStatus], None]] = None):
        self.settings = Settings.load()
        self.on_status_change = on_status_change

        self._proxy: Optional[ProxyServer] = None
        self._bind_ip: Optional[str] = None
        self._bind_iface_name: Optional[str] = None
        self._last_error: Optional[str] = None
        self._ip_watch_stop = threading.Event()

    # ---- interface resolution -----------------------------------------

    def available_interfaces(self) -> list[dict]:
        """[{name, ip}, ...] - call this fresh each time; adapters can
        appear/disappear (USB dongles, VPN adapters toggling, etc)."""
        try:
            return list_interfaces()
        except Exception as e:
            log.error(f"Could not list network interfaces: {e}")
            return []

    def _resolve_bind_ip(self) -> tuple[Optional[str], Optional[str], Optional[str]]:
        """Returns (ip, interface_name, error). Honors the configured
        interface if it still exists; otherwise falls back to auto-detect
        and logs why, instead of failing outright - a renamed/removed
        adapter (different machine, USB dongle swapped, etc.) shouldn't
        brick the app."""
        interfaces = self.available_interfaces()
        if not interfaces:
            return None, None, "هیچ اینترفیس شبکه‌ی فعالی با IPv4 پیدا نشد (No active IPv4 network interface found)"

        if self.settings.interface_name:
            for i in interfaces:
                if i["name"] == self.settings.interface_name:
                    return i["ip"], i["name"], None
            log.warning(
                f"Configured interface '{self.settings.interface_name}' not found "
                f"(renamed/unplugged?); falling back to auto-detect"
            )

        chosen = guess_primary_interface(interfaces)
        if not chosen:
            return None, None, "اینترفیس مناسبی پیدا نشد (No suitable interface found)"
        return chosen["ip"], chosen["name"], None

    # ---- lifecycle -------------------------------------------------

    def start(self) -> AppStatus:
        if self._proxy and self._proxy.is_running():
            return self.status()

        bind_ip, iface_name, err = self._resolve_bind_ip()
        if err:
            self._last_error = err
            log.error(err)
            return self.status()

        self._bind_ip = bind_ip
        self._bind_iface_name = iface_name

        self._proxy = ProxyServer(
            bind_ip=bind_ip,
            port=self.settings.port,
            on_stats=self._on_stats,
            on_bind_invalid=self._current_bind_ip,
        )
        ok = self._proxy.start()
        if not ok:
            # Force a full join so the thread is unambiguously dead before we
            # report status - otherwise there's a brief race right after a
            # bind failure where is_running() can still read True.
            self._proxy.stop(timeout=2.0)
            err = self._proxy.start_error
            if isinstance(err, OSError) and getattr(err, "winerror", None) == 10048 or "10048" in str(err):
                self._last_error = f"پورت {self.settings.port} قبلاً توسط برنامه‌ی دیگه‌ای اشغال شده (port already in use)"
            elif isinstance(err, OSError) and getattr(err, "winerror", None) == 10013 or "10013" in str(err):
                # Hyper-V/WSL/Docker reserve shifting port ranges at boot;
                # binding inside one fails with an access error, not "in use".
                self._last_error = (
                    f"پورت {self.settings.port} توسط ویندوز (Hyper-V/WSL/Docker) رزرو شده؛ "
                    f"یه پورت دیگه انتخاب کن یا راهنمای README رو ببین (port reserved by Windows)"
                )
            else:
                self._last_error = f"راه‌اندازی proxy ناموفق بود: {err}"
            log.error(self._last_error)
        else:
            self._last_error = None
            log.info(f"Started: {bind_ip} ({iface_name}) : {self.settings.port}")
            self._start_ip_watch()

        self._notify()
        return self.status()

    def stop(self) -> AppStatus:
        self._ip_watch_stop.set()
        if self._proxy:
            self._proxy.stop()
        self._notify()
        return self.status()

    # ---- following the adapter's IP ------------------------------------

    def _current_bind_ip(self) -> Optional[str]:
        """Re-resolve the outbound adapter (same rules as at start) and, if
        its address moved - new Wi-Fi network, DHCP renewal, VPN reconnect
        reshuffling adapters - point the running proxy at the new one."""
        ip, iface_name, err = self._resolve_bind_ip()
        if err or not ip:
            return None
        if ip != self._bind_ip or iface_name != self._bind_iface_name:
            log.warning(f"Interface address changed: {self._bind_iface_name} {self._bind_ip} -> {iface_name} {ip}")
            self._bind_ip = ip
            self._bind_iface_name = iface_name
            if self._proxy:
                self._proxy.bind_ip = ip
            self._notify()
        return ip

    def _start_ip_watch(self):
        self._ip_watch_stop = threading.Event()
        stop_event = self._ip_watch_stop

        def _watch():
            while not stop_event.wait(IP_WATCH_INTERVAL):
                try:
                    self._current_bind_ip()
                except Exception:
                    log.exception("IP watch failed")

        threading.Thread(target=_watch, name="dogdirect-ipwatch", daemon=True).start()

    def restart(self) -> AppStatus:
        self.stop()
        return self.start()

    # ---- settings ----------------------------------------------------

    def set_port(self, port: int):
        self.settings.port = port
        self.settings.save()
        if self._proxy and self._proxy.is_running():
            self.restart()

    def set_interface(self, name: Optional[str]):
        """Pass None to go back to auto-detect."""
        self.settings.interface_name = name
        self.settings.save()
        if self._proxy and self._proxy.is_running():
            self.restart()

    def set_autostart(self, enabled: bool):
        try:
            if enabled:
                autostart.enable()
            else:
                autostart.disable()
            self.settings.autostart = enabled
            self.settings.save()
        except OSError as e:
            self._last_error = f"تغییر autostart ناموفق بود: {e}"
            log.error(self._last_error)

    # ---- status --------------------------------------------------------

    def status(self) -> AppStatus:
        running = bool(self._proxy and self._proxy.is_running())
        return AppStatus(
            running=running,
            bind_ip=self._bind_ip if running else None,
            bind_iface_name=self._bind_iface_name if running else None,
            port=self.settings.port,
            error=self._last_error,
            stats=self._proxy.stats if self._proxy else ProxyStats(),
        )

    def _on_stats(self, stats: ProxyStats):
        self._notify()

    def _notify(self):
        if self.on_status_change:
            try:
                self.on_status_change(self.status())
            except Exception:
                log.exception("on_status_change callback raised")
