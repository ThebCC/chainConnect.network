import hashlib, importlib.util, json, struct, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("blockpress", ROOT / "blockpress/blockpress.py")
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)


def scrypt_hex(h):
    return hashlib.scrypt(h, salt=h, n=1024, r=1, p=1, dklen=32)[::-1].hex()


class BlockPressHashTests(unittest.TestCase):
    def test_scanned_blocks_link_by_scrypt_hash(self):
        magic = bp.CHAINS["BCC"]["magic"]
        prev, data = bytes(32), b""
        for i in range(3):
            h = struct.pack("<I32s32sIII", 6, prev, bytes([i]) * 32, 1500000000 + i, 0x1E0FFFFF, i)
            data += magic + struct.pack("<I", 80) + h
            prev = bytes.fromhex(scrypt_hex(h))[::-1]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "blk0001.dat"
            p.write_bytes(data)
            blocks = bp.scan_blk_tail(str(p), magic, now_ts=1600000000)["blocks"]  # newest first
        self.assertEqual(len(blocks), 3)
        for newer, older in zip(blocks, blocks[1:]):
            self.assertEqual(newer["prev_hash"], older["hash"])

    def test_published_snapshot_hashes_match_its_headers(self):
        snap = json.loads((ROOT / "blockpress/dist/snapshot.json").read_text(encoding="utf-8"))
        for info in snap["chains"].values():
            for b in info["blocks"]:
                h = struct.pack("<I32s32sIII", b["version"], bytes.fromhex(b["prev_hash"])[::-1],
                                bytes.fromhex(b["merkle_root"])[::-1], b["timestamp"], int(b["bits"], 16), b["nonce"])
                self.assertEqual(b["hash"], scrypt_hex(h))


if __name__ == "__main__":
    unittest.main()
