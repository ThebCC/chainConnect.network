#!/usr/bin/env python3
"""Stdlib unit tests for scripts/dual_anchor.py and scripts/write_provenance.py."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.dual_anchor import compute_dual_anchor


class DualAnchorTests(unittest.TestCase):
    def test_dual_anchored_mode(self) -> None:
        res = compute_dual_anchor("2026-12-28T00:00:00Z", "aa" * 32, 2429324, "bb" * 32, 656015)
        self.assertEqual(res["mode"], "dual_anchored")
        self.assertFalse(res["degraded_single_chain"])
        self.assertEqual(len(res["anchor_sha256"]), 64)

    def test_degraded_single_chain_bcc_and_bccx(self) -> None:
        bcc_only = compute_dual_anchor("2026-12-28T00:00:00Z", "aa" * 32, 2429324, None, None)
        bccx_only = compute_dual_anchor("2026-12-28T00:00:00Z", None, None, "bb" * 32, 656015)
        self.assertEqual(bcc_only["mode"], "degraded_single_chain")
        self.assertTrue(bcc_only["degraded_single_chain"])
        self.assertEqual(bccx_only["mode"], "degraded_single_chain")
        self.assertTrue(bccx_only["degraded_single_chain"])
        self.assertNotEqual(bcc_only["anchor_sha256"], bccx_only["anchor_sha256"])

    def test_unavailable_mode(self) -> None:
        res = compute_dual_anchor("2026-12-28T00:00:00Z", None, None, None, None)
        self.assertEqual(res["mode"], "unavailable")
        self.assertTrue(res["degraded_single_chain"])


class ProvenanceTests(unittest.TestCase):
    def test_write_provenance_schema_and_sha256(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            sample = tmp_path / "peers-bcc.dat"
            raw = b"bcc-seed-fixture"
            sample.write_bytes(raw)
            out_json = tmp_path / "provenance.json"

            proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts/write_provenance.py"), str(out_json), str(sample)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], 1)
            self.assertEqual(len(payload["artifacts"]), 1)
            self.assertEqual(payload["artifacts"][0]["sha256"], hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    unittest.main()
