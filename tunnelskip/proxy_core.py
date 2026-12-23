"""
Core proxy engine for TunnelSkip.

A local SOCKS5 + HTTP proxy that binds every outbound connection to a chosen
network interface's IP address, so traffic sent through it goes out directly
via that interface - bypassing whatever default route a VPN has installed -
regardless of whether the VPN/tunnel is active system-wide.

This module is UI-agnostic: it exposes a ProxyServer class that a tray app,
CLI, or anything else can start/stop and query for live stats.
"""

from __future__ import annotations

import asyncio
import errno
import logging
import socket
import struct
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from .direct_dns import FakeIPError, resolve

log = logging.getLogger("tunnelskip.core")

CONNECT_TIMEOUT = 8.0
CONNECT_RETRIES = 2
IDLE_TIMEOUT = 300  # seconds of no data before a leg is considered dead


@dataclass
class ProxyStats:
    active_connections: int = 0
    total_connections: int = 0
    failed_connections: int = 0
    last_error: Optional[str] = None
    bytes_up: int = 0      # app -> internet
    bytes_down: int = 0    # internet -> app


def list_interfaces() -> list[dict]:
    """Return [{name, ip}] for up, non-loopback IPv4 interfaces."""
    import psutil

    addrs = psutil.net_if_addrs()
    stats = psutil.net_if_stats()
    result = []
    for iface, addr_list in addrs.items():
        if iface in stats and not stats[iface].isup:
            continue
        for a in addr_list:
            if a.family == socket.AF_INET and not a.address.startswith("127.") and not a.address.startswith("169.254."):
                result.append({"name": iface, "ip": a.address})
    return result


def guess_primary_interface(interfaces: list[dict]) -> Optional[dict]:
    """Best-effort pick of the 'main' interface: prefer Wi-Fi/Ethernet-looking names."""
    preferred_keywords = ("wi-fi", "wifi", "wireless", "wlan", "ethernet", "lan")
    for kw in preferred_keywords:
        for i in interfaces:
            if kw in i["name"].lower():
                return i
    return interfaces[0] if interfaces else None


class ProxyServer:
    """Runs the SOCKS5+HTTP proxy in its own thread with its own asyncio loop."""

    def __init__(self, bind_ip: str, port: int = 9096, listen: str = "127.0.0.1",
                 on_stats: Optional[Callable[[ProxyStats], None]] = None,
                 on_bind_invalid: Optional[Callable[[], Optional[str]]] = None):
        # bind_ip is read fresh for every outbound connection, so the owner
        # may swap it at any time (e.g. the adapter got a new DHCP address)
        # without restarting the listener or dropping open connections.
        self.bind_ip = bind_ip
        self.port = port
        self.listen = listen
        self.on_stats = on_stats
        # Called when bind_ip is no longer assigned to any adapter (WinError
        # 10049); returns the adapter's current IP, or None if unknown.
        self.on_bind_invalid = on_bind_invalid
        self.stats = ProxyStats()

        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._server: Optional[asyncio.AbstractServer] = None
        self._stop_event: Optional[asyncio.Event] = None
        self._connect_sem = None  # created inside the loop
        self._last_bind_refresh = 0.0

        self._started_event = threading.Event()
        self.start_error: Optional[Exception] = None

    # ---- lifecycle -------------------------------------------------

    def start(self, wait_timeout: float = 3.0) -> bool:
        """Starts the proxy thread and waits briefly to confirm the listen
        socket actually bound (port free, permissions ok, etc). Returns True
        on confirmed success; False if it failed within wait_timeout (check
        .start_error for why) - it may still be worth checking again shortly
        after for slow environments."""
        if self._thread and self._thread.is_alive():
            return True
        self.start_error = None
        self._started_event.clear()
        self._thread = threading.Thread(target=self._run, name="tunnelskip-proxy", daemon=True)
        self._thread.start()
        self._started_event.wait(timeout=wait_timeout)
        return self.start_error is None and self._server is not None

    def stop(self, timeout: float = 5.0):
        loop = self._loop  # snapshot: _run()'s finally clears self._loop as it exits
        if loop and loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(self._shutdown(), loop)
            except RuntimeError:
                pass  # loop stopped between the check and the call
        # Always join if there's a thread - covers the case where the loop
        # already finished on its own (e.g. bind failure at startup) and
        # self._loop was cleared before we got here.
        if self._thread:
            self._thread.join(timeout=timeout)

    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    # ---- internals ---------------------------------------------------

    def _run(self):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._main())
        except Exception as e:
            log.exception("TunnelSkip proxy crashed")
            self.start_error = self.start_error or e
        finally:
            self._started_event.set()  # in case _main() never got to start_server
            self._loop.close()
            self._loop = None

    async def _shutdown(self):
        if self._stop_event:
            self._stop_event.set()

    async def _main(self):
        self._connect_sem = asyncio.Semaphore(40)
        self._stop_event = asyncio.Event()

        try:
            self._server = await asyncio.start_server(self._handle_client, self.listen, self.port)
        except OSError as e:
            self.start_error = e
            log.error(f"Could not start listening on {self.listen}:{self.port}: {e}")
            self._started_event.set()
            return

        log.info(f"TunnelSkip listening on {self.listen}:{self.port}, binding out via {self.bind_ip}")
        self._started_event.set()

        await self._stop_event.wait()

        # Drop open connections explicitly. Server.wait_closed() waits for
        # every client to hang up by itself (Python 3.12+), so one idle
        # keep-alive connection would keep a "stopped" proxy running.
        self._server.close()
        current = asyncio.current_task()
        tasks = [t for t in asyncio.all_tasks() if t is not current]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await asyncio.sleep(0)  # let the transports' close callbacks run

    def _push_stats(self):
        if self.on_stats:
            try:
                self.on_stats(self.stats)
            except Exception:
                pass

    # ---- connection handling -----------------------------------------

    async def _open_bound_connection(self, host: str, port: int):
        async with self._connect_sem:
            last_exc = None
            for attempt in range(CONNECT_RETRIES + 1):
                try:
                    return await self._try_connect_once(host, port)
                except FakeIPError as e:
                    log.warning(str(e))
                    raise  # retrying cannot help; the VPN's settings must change
                except (OSError, asyncio.TimeoutError) as e:
                    last_exc = e
                    if attempt < CONNECT_RETRIES:
                        await asyncio.sleep(0.15 * (attempt + 1))
                        continue
            raise last_exc

    async def _try_connect_once(self, host: str, port: int):
        loop = asyncio.get_event_loop()
        last_exc = None
        for ip in await resolve(host, self.bind_ip):
            sockaddr = (ip, port)
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                s.bind((self.bind_ip, 0))
                s.setblocking(False)
                await asyncio.wait_for(loop.sock_connect(s, sockaddr), timeout=CONNECT_TIMEOUT)
                reader, writer = await asyncio.open_connection(sock=s)
                return reader, writer
            except (OSError, asyncio.TimeoutError) as e:
                last_exc = e
                s.close()
                if getattr(e, "winerror", None) == 10049 or getattr(e, "errno", None) == errno.EADDRNOTAVAIL:
                    # Our source IP vanished (network switch / new DHCP
                    # lease). Re-resolve now so the caller's retry uses the
                    # adapter's new address instead of failing until restart.
                    self._refresh_bind_ip()
                    break
                continue
        raise last_exc or OSError(f"Could not resolve/connect to {host}:{port}")

    def _refresh_bind_ip(self):
        now = time.monotonic()
        if not self.on_bind_invalid or now - self._last_bind_refresh < 1.0:
            return
        self._last_bind_refresh = now
        try:
            new_ip = self.on_bind_invalid()
        except Exception:
            log.exception("Re-resolving the outbound interface failed")
            return
        if new_ip and new_ip != self.bind_ip:
            log.warning(f"Outbound IP changed: {self.bind_ip} -> {new_ip}")
            self.bind_ip = new_ip

    async def _pipe(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, counter: str):
        try:
            while True:
                try:
                    data = await asyncio.wait_for(reader.read(65536), timeout=IDLE_TIMEOUT)
                except asyncio.TimeoutError:
                    break
                if not data:
                    break
                writer.write(data)
                await writer.drain()
                setattr(self.stats, counter, getattr(self.stats, counter) + len(data))
        except (ConnectionResetError, BrokenPipeError, OSError):
            pass
        finally:
            try:
                writer.close()
            except OSError:
                pass

    async def _handle_client(self, client_reader, client_writer):
        self.stats.active_connections += 1
        self._push_stats()
        try:
            try:
                first_byte = await client_reader.readexactly(1)
            except (asyncio.IncompleteReadError, ConnectionResetError, OSError):
                return

            if first_byte == b"\x05":
                await self._handle_socks5(client_reader, client_writer, first_byte)
            else:
                rest_of_line = await client_reader.readline()
                first_line = first_byte + rest_of_line
                await self._handle_http(client_reader, client_writer, first_line)
        finally:
            self.stats.active_connections -= 1
            self._push_stats()
            try:
                client_writer.close()
            except OSError:
                pass

    async def _handle_socks5(self, client_reader, client_writer, first_byte):
        try:
            nmethods = (await client_reader.readexactly(1))[0]
            if first_byte[0] != 5:
                return
            await client_reader.readexactly(nmethods)
            client_writer.write(bytes([5, 0]))
            await client_writer.drain()

            data = await client_reader.readexactly(4)
            _, cmd, _, atyp = data
            if cmd != 1:
                client_writer.write(bytes([5, 7, 0, 1]) + b"\x00" * 6)
                await client_writer.drain()
                return

            if atyp == 1:
                host = socket.inet_ntoa(await client_reader.readexactly(4))
            elif atyp == 3:
                length = (await client_reader.readexactly(1))[0]
                host = (await client_reader.readexactly(length)).decode()
            elif atyp == 4:
                host = socket.inet_ntop(socket.AF_INET6, await client_reader.readexactly(16))
            else:
                return

            port = struct.unpack(">H", await client_reader.readexactly(2))[0]

            self.stats.total_connections += 1
            try:
                remote_reader, remote_writer = await self._open_bound_connection(host, port)
            except OSError as e:
                self.stats.failed_connections += 1
                self.stats.last_error = f"{host}:{port} - {e}"
                client_writer.write(bytes([5, 5, 0, 1]) + b"\x00" * 6)
                await client_writer.drain()
                return

            client_writer.write(bytes([5, 0, 0, 1]) + socket.inet_aton("0.0.0.0") + struct.pack(">H", 0))
            await client_writer.drain()

            await asyncio.gather(
                self._pipe(client_reader, remote_writer, "bytes_up"),
                self._pipe(remote_reader, client_writer, "bytes_down"),
            )
        except (asyncio.IncompleteReadError, ConnectionResetError, OSError):
            pass

    async def _handle_http(self, client_reader, client_writer, first_line: bytes):
        try:
            headers = [first_line]
            while True:
                line = await client_reader.readline()
                headers.append(line)
                if line in (b"\r\n", b"\n", b""):
                    break

            method, target, _ = first_line.decode(errors="ignore").split(" ", 2)

            if method.upper() == "CONNECT":
                host, port_s = target.split(":")
                port = int(port_s)
            else:
                host = None
                for h in headers[1:]:
                    if h.lower().startswith(b"host:"):
                        host = h.split(b":", 1)[1].strip().decode()
                        break
                if not host:
                    client_writer.write(b"HTTP/1.1 400 Bad Request\r\n\r\n")
                    await client_writer.drain()
                    return
                port = 80
                if ":" in host:
                    host, port_s = host.split(":")
                    port = int(port_s)

            self.stats.total_connections += 1
            try:
                remote_reader, remote_writer = await self._open_bound_connection(host, port)
            except OSError as e:
                self.stats.failed_connections += 1
                self.stats.last_error = f"{host}:{port} - {e}"
                client_writer.write(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
                await client_writer.drain()
                return

            if method.upper() == "CONNECT":
                client_writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                await client_writer.drain()
            else:
                remote_writer.write(b"".join(headers))
                await remote_writer.drain()

            await asyncio.gather(
                self._pipe(client_reader, remote_writer, "bytes_up"),
                self._pipe(remote_reader, client_writer, "bytes_down"),
            )
        except (asyncio.IncompleteReadError, ConnectionResetError, OSError, ValueError):
            pass
