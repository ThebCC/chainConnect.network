#!/usr/bin/env python3
from __future__ import annotations

import socket
import struct
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import mesh_verify as mv


def _pack_addr_entry(ip_v4: str, port: int, timestamp: int) -> bytes:
    services = 1
    ip_bytes = b"\x00" * 10 + b"\xff\xff" + socket.inet_aton(ip_v4)
    return struct.pack("<IQ", timestamp, services) + ip_bytes + struct.pack(">H", port)


class TestMeshVerifyHeadless(unittest.TestCase):
    def test_parse_addr_body_empty_and_zero_count(self) -> None:
        now = 1766000000
        self.assertEqual(mv._parse_addr_body(b"", 9239, now), [])
        self.assertEqual(mv._parse_addr_body(b"\x00", 9239, now), [])

    def test_parse_addr_body_normalizes_port_and_filters_private(self) -> None:
        now = 1766000000
        entries_raw = (
            _pack_addr_entry("144.202.27.52", 33088, now)
            + _pack_addr_entry("192.168.1.10", 9239, now)
            + _pack_addr_entry("86.152.244.209", 33089, now)
        )
        body = bytes([3]) + entries_raw
        entries = mv._parse_addr_body(body, 9239, now)
        self.assertEqual(entries, [("144.202.27.52", 9239), ("86.152.244.209", 33089)])

    def test_parse_seeds_default(self) -> None:
        parsed = mv._parse_seeds(mv.DEFAULT_SEEDS)
        hosts = [host for host, _port in parsed]
        self.assertEqual(hosts, ["chainconnect.network", "144.202.27.52"])

    def test_compute_dual_anchor(self) -> None:
        self.assertIsNone(mv.compute_dual_anchor(None, 656029))
        anchor = mv.compute_dual_anchor(2430256, 656029)
        self.assertIsInstance(anchor, str)
        self.assertEqual(len(anchor), 16)

    def test_session_state_anchor_expiry(self) -> None:
        state = mv.SessionState()
        state.runs = 10
        state.record_anchors([{"ip": "144.202.27.52", "port": 9239, "live": True}])
        self.assertEqual(len(state.anchor_seeds()), 1)
        state.runs = 10 + mv.ANCHOR_EXPIRY_RUNS + 1
        self.assertEqual(state.anchor_seeds(), [])

    def test_discover_peers_immediate_stop(self) -> None:
        ev = threading.Event()
        ev.set()
        res = mv.discover_peers("127.0.0.1", max_hops=0, max_peers=2, timeout_s=0.1, stop_event=ev)
        self.assertIn("Stopped (partial)", res["summary"])


if __name__ == "__main__":
    unittest.main()
