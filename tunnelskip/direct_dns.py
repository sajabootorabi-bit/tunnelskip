"""
Name resolution that survives VPNs running in TUN mode.

The system resolver is right almost always. The exception is "fake-ip" mode
(sing-box, Clash/mihomo, Xray): the VPN answers every lookup with a placeholder
from 198.18.0.0/15 that only means something inside its own tunnel, so
connecting to it through the physical adapter can never work. In that case, or
when the system lookup fails, ask the physical adapter's own DNS servers, from
that adapter's address.
"""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import secrets
import socket
import struct
import sys

log = logging.getLogger("tunnelskip.dns")

FAKE_IP_NET = ipaddress.ip_network("198.18.0.0/15")
QUERY_TIMEOUT = 2.0
DNS_PORT = 53


class FakeIPError(OSError):
    """The VPN only hands out placeholder addresses and blocks direct DNS."""


def is_fake_ip(ip: str) -> bool:
    return ipaddress.ip_address(ip) in FAKE_IP_NET


def adapter_dns_servers(bind_ip: str) -> list[str]:
    """IPv4 DNS servers configured on the adapter that owns bind_ip."""
    if sys.platform != "win32":
        return []
    import winreg

    root = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"

    def read(key, name):
        try:
            value = winreg.QueryValueEx(key, name)[0]
        except OSError:
            return []
        return value if isinstance(value, list) else value.replace(",", " ").split()

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root) as interfaces:
            for i in range(winreg.QueryInfoKey(interfaces)[0]):
                with winreg.OpenKey(interfaces, winreg.EnumKey(interfaces, i)) as key:
                    if bind_ip in read(key, "DhcpIPAddress") + read(key, "IPAddress"):
                        servers = read(key, "NameServer") or read(key, "DhcpNameServer")
                        return [s for s in servers if ":" not in s]
    except OSError as e:
        log.warning(f"Could not read the adapter's DNS servers: {e}")
    return []


def build_query(host: str, query_id: int) -> bytes:
    labels = host.rstrip(".").encode("idna").split(b".")
    name = b"".join(bytes([len(p)]) + p for p in labels) + b"\0"
    return struct.pack(">HHHHHH", query_id, 0x0100, 1, 0, 0, 0) + name + struct.pack(">HH", 1, 1)


def parse_answer(data: bytes, query_id: int) -> list[str]:
    """A records in a DNS response; raises ValueError if it isn't ours."""
    def skip_name(i):
        while data[i]:
            if data[i] >= 0xC0:  # compression pointer ends the name
                return i + 2
            i += data[i] + 1
        return i + 1

    try:
        rid, flags, questions, answers = struct.unpack(">HHHH", data[:8])
        if rid != query_id or not flags & 0x8000:
            raise ValueError("not a response to this query")
        i = 12
        for _ in range(questions):
            i = skip_name(i) + 4
        ips = []
        for _ in range(answers):
            i = skip_name(i)
            rtype, _cls, _ttl, length = struct.unpack(">HHIH", data[i:i + 10])
            i += 10
            if rtype == 1 and length == 4:
                ips.append(socket.inet_ntoa(data[i:i + 4]))
            i += length
        return ips
    except (struct.error, IndexError, OSError) as e:
        raise ValueError(f"malformed DNS response: {e}") from e


async def _query(host: str, server: str, bind_ip: str) -> list[str]:
    loop = asyncio.get_running_loop()
    query_id = secrets.randbelow(65536)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setblocking(False)
        sock.bind((bind_ip, 0))
        # connect() makes the OS drop datagrams from anyone but this server
        sock.connect((server, DNS_PORT))
        await loop.sock_sendall(sock, build_query(host, query_id))
        data = await asyncio.wait_for(loop.sock_recv(sock, 4096), QUERY_TIMEOUT)
        return [ip for ip in parse_answer(data, query_id) if not is_fake_ip(ip)]
    finally:
        sock.close()


async def resolve(host: str, bind_ip: str) -> list[str]:
    """IPv4 addresses for host that are reachable from bind_ip's network."""
    loop = asyncio.get_running_loop()
    system_error = None
    ips: list[str] = []
    try:
        infos = await loop.getaddrinfo(host, None, family=socket.AF_INET, type=socket.SOCK_STREAM)
        ips = list(dict.fromkeys(info[4][0] for info in infos))
    except (OSError, UnicodeError) as e:
        system_error = e
    real = [ip for ip in ips if not is_fake_ip(ip)]
    if real:
        return real

    for server in await loop.run_in_executor(None, adapter_dns_servers, bind_ip):
        try:
            found = await _query(host, server, bind_ip)
        except (OSError, ValueError, UnicodeError, asyncio.TimeoutError) as e:
            log.debug(f"DNS {server} for {host}: {e!r}")
            continue
        if found:
            return found

    if ips:
        raise FakeIPError(
            f"{host}: the VPN returns fake IPs and blocks direct DNS; turn off FakeIP / strict route in the VPN app"
        )
    raise OSError(f"Could not resolve {host}: {system_error}")
