#!/usr/bin/env python3
from __future__ import annotations

import socket
import struct
import sys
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
    def test_parse_address_entries_empty_and_zero_count(self) -> None:
        now = 1766000000
        self.assertEqual(mv._parse_address_entries(b"", 9239, now), ([], 0))
        self.assertEqual(mv._parse_address_entries(b"\x00", 9239, now), ([], 0))

    def test_parse_address_entries_normalizes_non_target_port_and_filters_private(self) -> None:
        now = 1766000000
        entries_raw = (
            _pack_addr_entry("144.202.27.52", 33088, now)
            + _pack_addr_entry("192.168.1.10", 9239, now)
            + _pack_addr_entry("86.152.244.209", 33089, now)
        )
        body = bytes([3]) + entries_raw
        entries, rejected = mv._parse_address_entries(body, 9239, now)
        self.assertEqual(rejected, 1)
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0][:2], ("144.202.27.52", 9239))
        self.assertEqual(entries[1][:2], ("86.152.244.209", 33089))

    def test_parse_seeds_default_fallback(self) -> None:
        parsed = mv._parse_seeds(mv.DEFAULT_SEEDS)
        hosts = [host for host, _port in parsed]
        self.assertEqual(hosts, ["chainconnect.network", "198.211.115.116", "159.65.9.178"])

    def test_filter_skew_outliers(self) -> None:
        self.assertEqual(mv._filter_skew_outliers([10, 15, 12, 999999]), [10, 12, 15])

    def test_session_memory_anchor_pruning_and_reset_guard(self) -> None:
        mem = mv.SessionMeshMemory()
        mem.runs = 10
        live_record = {
            "ip": "144.202.27.52",
            "port": 9239,
            "live": True,
            "confirmed_live": True,
            "instant_reset": False,
        }
        mem.record_probe(live_record, "325e6f86", 60013)
        self.assertEqual(len(mem.verified_anchors), 1)

        mem.runs = 10 + mv.ANCHOR_EXPIRY_RUNS + 1
        with mem.lock:
            mem.expire_old_anchors()
        self.assertEqual(len(mem.verified_anchors), 0)

        mem.verified_anchors[("144.202.27.52", 9239, "325e6f86", 60013)] = 99
        mem.runs = 1
        with mem.lock:
            mem.expire_old_anchors()
        self.assertEqual(len(mem.verified_anchors), 0)


if __name__ == "__main__":
    unittest.main()
