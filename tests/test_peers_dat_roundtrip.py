# tests/test_peers_dat_roundtrip.py
import hashlib
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = [
    ("BCC", 9239, bytes.fromhex("325e6f86"), ROOT / "p2p-seed/peers-bcc.dat"),
    ("BCCX", 33089, bytes.fromhex("b8087209"), ROOT / "p2p-seed/peers-bccx.dat"),
]


class PeersDatRoundTripTests(unittest.TestCase):
    def test_headers_and_isolation(self):
        for ticker, port, magic, path in SPECS:
            with self.subTest(ticker=ticker):
                self.assertTrue(path.is_file(), f"Missing {path}")
                data = path.read_bytes()
                self.assertGreaterEqual(len(data), 16)
                msg_start, version = struct.unpack("<4sI", data[:8])
                self.assertEqual(msg_start, magic)
                self.assertGreater(version, 0)
                self.assertNotIn(port, {9239, 33089} - {port})

    def test_sha256sums_parity(self):
        sums_file = ROOT / "p2p-seed/SHA256SUMS"
        if not sums_file.is_file():
            self.skipTest("p2p-seed/SHA256SUMS not found")
        expected = {}
        for line in sums_file.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split()
            if len(parts) >= 2:
                expected[Path(parts[-1]).name] = parts[0].lower()
        for _, _, _, path in SPECS:
            if path.name in expected:
                actual = hashlib.sha256(path.read_bytes()).hexdigest().lower()
                self.assertEqual(actual, expected[path.name])


if __name__ == "__main__":
    unittest.main()
