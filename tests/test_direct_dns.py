"""python -m unittest discover tests"""
import asyncio
import os
import socket
import struct
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tunnelskip import direct_dns as d


def fake_server(answer_ip):
    """One-shot UDP DNS server on loopback: a CNAME, then an A record."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    s.settimeout(5)

    def run():
        q, addr = s.recvfrom(512)
        head = q[:2] + struct.pack(">HHHHH", 0x8180, 1, 2, 0, 0) + q[12:]
        cname = b"\xc0\x0c" + struct.pack(">HHIH", 5, 1, 60, 4) + b"\x01x\xc0\x0c"
        a = b"\xc0\x0c" + struct.pack(">HHIH", 1, 1, 60, 4) + socket.inet_aton(answer_ip)
        s.sendto(head + cname + a, addr)
        s.close()

    threading.Thread(target=run, daemon=True).start()
    return s.getsockname()[1]


class ResolveTests(unittest.TestCase):
    def resolve(self, system, servers=("127.0.0.1",), port=9):
        def getaddrinfo(*a, **k):
            if isinstance(system, Exception):
                raise system
            return [(2, 1, 0, "", (ip, 0)) for ip in system]

        with mock.patch.object(socket, "getaddrinfo", getaddrinfo), \
                mock.patch.object(d, "adapter_dns_servers", lambda ip: list(servers)), \
                mock.patch.object(d, "DNS_PORT", port), mock.patch.object(d, "QUERY_TIMEOUT", 0.3):
            return asyncio.run(d.resolve("example.ir", "127.0.0.1"))

    def test_real_system_answer_is_used(self):
        self.assertEqual(self.resolve(["5.6.7.8", "198.18.0.4"]), ["5.6.7.8"])

    def test_fake_ip_falls_back_to_adapter_dns(self):
        self.assertEqual(self.resolve(["198.18.0.4"], port=fake_server("5.6.7.8")), ["5.6.7.8"])

    def test_system_failure_falls_back(self):
        self.assertEqual(self.resolve(socket.gaierror(11001, "x"), port=fake_server("5.6.7.8")), ["5.6.7.8"])

    def test_fake_ip_with_dns_blocked_is_explained(self):
        with self.assertRaises(d.FakeIPError):
            self.resolve(["198.18.0.4"])

    def test_unresolvable(self):
        with self.assertRaises(OSError) as c:
            self.resolve(socket.gaierror(11001, "x"), servers=())
        self.assertNotIsInstance(c.exception, d.FakeIPError)

    def test_garbage_response(self):
        for data in (b"", b"\0" * 12, struct.pack(">HHHHHH", 7, 0x8180, 1, 9, 0, 0) + b"\x05ab"):
            with self.assertRaises(ValueError):
                d.parse_answer(data, 7)


if __name__ == "__main__":
    unittest.main()
