#!/usr/bin/env python3
"""Fixture contract tests for peers.json public_opt_in_peers and BCC/BCCX routing."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.validate_feeds import validate_feed_dir


class DnsSeederFixtureTests(unittest.TestCase):
    def test_peers_json_opt_in_schema_and_routing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            peers_dir = root / "p2p-seed"
            peers_dir.mkdir(parents=True)
            payload = {
                "schema_version": 1,
                "chains": {
                    "BCC": {"port": 9239, "magic": "325e6f86", "public_opt_in_peers": ["193.123.187.215:9239"]},
                    "BCCX": {"port": 33089, "magic": "b8087209", "public_opt_in_peers": ["193.123.187.215:33089"]},
                },
            }
            (peers_dir / "peers.json").write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(validate_feed_dir(root), [])
            self.assertNotEqual(payload["chains"]["BCC"]["port"], payload["chains"]["BCCX"]["port"])
            self.assertNotEqual(payload["chains"]["BCC"]["magic"], payload["chains"]["BCCX"]["magic"])

    def test_rejects_rfc1918_leak(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            peers_dir = root / "p2p-seed"
            peers_dir.mkdir(parents=True)
            payload = {
                "chains": {
                    "BCC": {"public_opt_in_peers": ["192.168.1.50:9239"]},
                    "BCCX": {"public_opt_in_peers": []},
                }
            }
            (peers_dir / "peers.json").write_text(json.dumps(payload), encoding="utf-8")
            issues = validate_feed_dir(root)
            self.assertTrue(any("private" in m for m in issues))


if __name__ == "__main__":
    unittest.main()
