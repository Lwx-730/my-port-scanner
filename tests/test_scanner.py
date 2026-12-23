"""Unit tests for scanner.py — standard library only, no network required."""

import os
import socket
import sys
import unittest
from unittest import mock

# Allow `import scanner` no matter where unittest is invoked from.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scanner


def _bound_port():
    """Bind an ephemeral local port and return (port, listening_socket)."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    return srv.getsockname()[1], srv


class TestResolveHost(unittest.TestCase):
    def test_localhost_is_ipv4(self):
        # Different hosts may map localhost to 127.0.0.1 or 127.0.1.1;
        # assert it resolves to a valid loopback IPv4, not a fixed string.
        ip = scanner.resolve_host("localhost")
        self.assertTrue(ip.startswith("127."))

    def test_ip_passthrough(self):
        # gethostbyname on a literal IPv4 returns it unchanged — no DNS needed.
        self.assertEqual(scanner.resolve_host("127.0.0.1"), "127.0.0.1")


class TestScanPort(unittest.TestCase):
    def test_open_port(self):
        port, srv = _bound_port()
        try:
            self.assertTrue(scanner.scan_port("127.0.0.1", port, 0.5))
        finally:
            srv.close()

    def test_closed_port(self):
        port, srv = _bound_port()
        srv.close()  # nothing listening now
        self.assertFalse(scanner.scan_port("127.0.0.1", port, 0.5))


class TestGetService(unittest.TestCase):
    def test_well_known_service(self):
        self.assertEqual(scanner.get_service(22), "ssh")

    def test_unknown_port(self):
        self.assertEqual(scanner.get_service(65000), "unknown")


class TestScanPorts(unittest.TestCase):
    def test_returns_sorted_open_ports(self):
        p1, s1 = _bound_port()
        p2, s2 = _bound_port()
        try:
            low, high = min(p1, p2), max(p1, p2)
            result = scanner.scan_ports("127.0.0.1", low, high, 10, 0.5)
            # Other services on the runner may hold ports in this range;
            # only require that our two ports are found and output is sorted.
            self.assertIn(p1, result)
            self.assertIn(p2, result)
            self.assertEqual(result, sorted(result))
        finally:
            s1.close()
            s2.close()


class TestParseArgs(unittest.TestCase):
    def test_defaults(self):
        with mock.patch.object(sys, "argv", ["scanner.py", "127.0.0.1"]):
            args = scanner.parse_args()
        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.start, 1)
        self.assertEqual(args.end, 1024)
        self.assertEqual(args.threads, 100)
        self.assertEqual(args.timeout, 0.5)
        self.assertIsNone(args.output)

    def test_custom(self):
        with mock.patch.object(
            sys, "argv",
            ["scanner.py", "localhost", "-s", "20", "-e", "25", "-t", "8", "-o", "json"]
        ):
            args = scanner.parse_args()
        self.assertEqual((args.start, args.end, args.threads), (20, 25, 8))
        self.assertEqual(args.output, "json")


class TestMainValidation(unittest.TestCase):
    def test_rejects_bad_range(self):
        with mock.patch.object(sys, "argv", ["scanner.py", "127.0.0.1", "-s", "100", "-e", "1"]):
            self.assertEqual(scanner.main(), 1)


if __name__ == "__main__":
    unittest.main()
